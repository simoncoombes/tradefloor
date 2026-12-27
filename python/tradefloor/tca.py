"""Transaction cost analysis against a market where you never traded.

In real TCA the benchmark does not exist. You want to know what you would
have paid had you not traded, and you cannot observe it, because your
trading is part of why the prices you see happened. So the industry
estimates it (arrival price, VWAP, a fitted impact model), and each of
those is a proxy for a counterfactual nobody can run.

This module runs it. Both worlds share the seed, universe, macro and
session. In one the trader executes and in the other nobody does. Every
fill is then priced against what that instrument was doing in the world
where the trader never existed.

## Two channels, and they are not the same size

Trading moves the price through two separate mechanisms.

**The book channel.** An order matches against resting liquidity with
price-time priority. A large order walks up the levels and pays worse prices
as it goes. Nothing multiplies size by a coefficient. The order consumes
what is there, and most of a big trade's cost comes from this channel.

**The information channel.** Order imbalance feeds the factor model as a
signal, moving the mispricing itself. This one persists. The book recovers
as liquidity replenishes, but a shift in `s` is a new level. A step's fills
reach it once, on the tick after they filled (``fills=`` on
``run_session``). Until 0.8.5 they were held on every tick of the step,
which counted each order 65 times at six steps a day.

The two channels decay differently, and execution models are built on
that distinction. Outside a simulator the split is fitted from data under
strong assumptions. Here both worlds run and the split is measured.

Check the bounds before sizing an experiment. Under the shipped default
the information channel's imbalance term is clamped per tick. Below about
1.33x the instrument's average minute volume a floor applies
and the term is flat, above 10x it is capped and flat again, and between
them it scales. Both constants live in ``order_imbalance`` in
``rust/src/market/factors.rs``. Setting ``order_flow_impact_law`` to 1.0
replaces both clamps with the measured law (linear in participation
below the knee, square root above it), so the term never goes flat. The
band between the clamps is identical either way.

Compare names with care. Under the shipped default the term divides by the
instrument's depth twice, once in the participation and once after it, so
the same participation costs a thin name far more than a liquid one. On a
hand-built roster with average minute volumes of 154 and 230,769 shares the
ratio is 1,500. Setting ``order_flow_depth_law`` to 1.0 divides once, so
equal participation is an equal move in ``s`` on every name above the
100-share minute floor. A name trading a million shares a day is charged
the same under either setting.

A second bound sits outside the cost law. The session breaker holds a
name inside ``price_breaker_fraction`` of its previous close, 25 per cent
by default. It clamps the price, so a railed run carries the same impact
vector as any other railed run. The size at which it bites depends on the
instrument: on a thin name it can be between ten and a hundred times
average minute volume, and on a liquid one past a thousand. A cost read at
extreme size on a thin name is therefore a breaker reading. Check the
close against the bound before quoting one.

In practice an ``analyse`` run hits a harder bound first. The book caps
the fill at the displayed depth, and identical fills mean identical flow
and identical numbers. Measured on this build, with ``analyse`` and a
single first-step buy of the first name of ``Universe.random(20,
seed=7)``, sim seed 2026, one six-step day, reading ``impact_bps`` on that
name, requests of 20x and 100x the average minute volume (498 and 2,490
shares) both fill the same 483 shares and land exactly the same 74.79 bps
of end-of-run impact (315.00 under 0.8.1, which held the flow on every
tick of the step). The response depends on what fills, whatever size you
ask for.

Most of that 74.79 is not the buy's permanent impact, which moves `s` by
about 3 bps here. It comes from the tape. The print chases the model
price with a gap of tens of basis points, so any change to the model price, however
small, re-deals where the print sits inside that gap from then on. Read a
single run's ``impact_bps`` as permanent impact plus that noise, and read
the permanent part from ``Engine.attribution("order_flow_impact")``.

## What the number means

The number is implementation shortfall, signed so positive is always a
cost:

    shortfall = Σ quantity × (fill price − counterfactual price at that step)

A buyer who paid more than the untraded world's price has a positive
shortfall. So does a seller who received less.

## This is an execution measure, not a strategy P&L

Measured on this build, on the first instrument of ``Universe.random(20,
seed=7)``, one six-step day, buying 1% of ADV (97 shares) at the first
step, holding costs **+20.18 bps**, identically on every one of the eight
suite seeds (2026, 1, 2, 3, 4, 5, 7, 11), because the entry lands at step
zero, before the two worlds can diverge. Selling the same 97 shares three
steps later costs again, and the round trip ends between **+12.7 and +28.8
bps** of the notional it traded across those seeds, median +18.0, positive
on all eight.

Until 0.8.5 the same round trip came back negative on seven of the eight,
median -6.2 bps, and this docstring called that correct, on the grounds
that the entry pushed the price up, the impact persisted, and the exit
sold into it. In fact the harness counted the entry's flow on every tick
of the step, so the exit sold into 65 times the impact the order made. An agent
cannot sell into more of its own impact than its order causes, and a
single order's permanent impact is smaller than what the book charges to
trade it, so a round trip against its own footprint is a cost.

Shortfall answers "what did each execution cost against a market where I
never traded", which is the execution desk's question. It does not answer
"did this strategy make money". For that, read `pnl` from
:func:`tradefloor.evaluate`, which marks the portfolio to the market the agent
actually created. A strategy can pay a positive shortfall on every trade
and still profit from the market's own moves.

Use :meth:`Execution.by_step` to see each leg's cost separately.
"""

from __future__ import annotations

import struct
from typing import Any, Sequence

from ._arith import ordered_sum
from ._core import (Engine, Instrument, Macro, ModelParams, OrderError,
                    ValidationError)
from .harness import History, Observation, _warm_up, session_clock
from .portfolio import Cancel, Exercise, Limit, Portfolio, check_order, order_items
from .sandbox import (HiddenState, MarketView, PortfolioView, TamperGuard,
                      declares_hidden_state)
from .universe_util import as_universe, fingerprint_of


def _f64(buf: bytes) -> list[float]:
    return list(struct.unpack("<%dd" % (len(buf) // 8), buf))


#: How far a fill may fall short of its request, as a share of the request,
#: and still count as complete. The book matches in floating point, so an
#: order for 9,375.987599922682 shares can fill 9,375.98759992268: short by
#: 2e-12 shares, which the engine's own `partial` flag reports. One part in
#: a billion is far below a share on any order the harness can send.
PARTIAL_TOLERANCE = 1e-9


def _short_of_request(fill: dict) -> bool:
    """Whether a fill came up short of its request by more than rounding."""
    requested, filled = fill.get("requested"), fill.get("quantity")
    if requested is None or filled is None:
        return bool(fill.get("partial"))
    return abs(requested) - abs(filled) > PARTIAL_TOLERANCE * abs(requested)


class Execution:
    """What one trader's activity cost, measured against not having traded."""

    __slots__ = ("tickers", "fills", "baseline_path", "actual_path",
                 "baseline_final", "actual_final", "seed", "portfolio",
                 "steps", "universe_fingerprint", "model_fingerprint",
                 "history_days")

    def __init__(self, *, tickers, fills, baseline_path, actual_path, seed,
                 portfolio, steps, universe_fingerprint="",
                 model_fingerprint="", history_days=0):
        self.tickers = list(tickers)
        self.fills = list(fills)
        # One cross-section per decision step, in both worlds. The path rather
        # than the endpoint, because a fill has to be priced against what the
        # untraded market was doing AT THAT MOMENT -- comparing it to a closing
        # price would charge the trader for the market's own drift.
        self.baseline_path = baseline_path
        self.actual_path = actual_path
        self.baseline_final = baseline_path[-1] if baseline_path else []
        self.actual_final = actual_path[-1] if actual_path else []
        self.seed = seed
        self.portfolio = portfolio
        self.steps = steps
        # Which market this cost was paid in. A shortfall in basis points is
        # meaningless without the book it was paid against, and the book is a
        # property of the roster.
        self.universe_fingerprint = universe_fingerprint
        # And which MODEL priced it -- both worlds ran the same one, so this
        # is one value. A shipped preset's name or custom-XXXXXXXX, the same
        # honesty mechanism as Scorecard's: a cost measured under a modified
        # coefficient set can never present as one paid in the benchmark
        # market.
        self.model_fingerprint = model_fingerprint
        #: How many untraded days both worlds ran before day 0. The traded
        #: days of a run with a warm-up are later days of the seed's market.
        self.history_days = history_days

    # -- shortfall --------------------------------------------------------

    def shortfall(self, ticker: str | None = None) -> float:
        """Implementation shortfall in currency. Positive is a cost."""
        total = 0.0
        for fill in self.fills:
            if ticker is not None and fill["ticker"] != ticker:
                continue
            reference = self._reference(fill)
            if reference is None:
                continue
            # quantity is signed: positive bought, negative sold. Multiplying
            # by the price difference gives a cost in both directions without
            # a branch -- a seller who received less has a negative quantity
            # and a negative difference.
            total += fill["quantity"] * (fill["price"] - reference)
        return total

    def shortfall_bps(self, ticker: str | None = None) -> float:
        """Shortfall as basis points of the notional traded.

        Currency alone is not comparable between a $10m programme and a
        $100k one, and bps is the unit execution desks read.
        """
        notional = ordered_sum(
            abs(f["notional"]) for f in self.fills
            if ticker is None or f["ticker"] == ticker
        )
        if notional == 0:
            return 0.0
        return self.shortfall(ticker) / notional * 10_000

    def _reference(self, fill) -> float | None:
        """The untraded world's price for this instrument at this fill's step.

        The fill happened BEFORE the step's session ran, so it is priced
        against the cross-section the trader saw when deciding, at index `step`,
        not `step + 1`. Using the post-session price would credit the trader
        with the market's own move over the interval they traded in.
        """
        step = fill.get("step")
        if step is None or step >= len(self.baseline_path):
            return None
        try:
            i = self.tickers.index(fill["ticker"])
        except ValueError:
            return None
        return self.baseline_path[step][i]

    def by_step(self) -> list[tuple[int, float]]:
        """Shortfall per decision step, in currency.

        The total nets the entry against the exit. Their costs differ
        because the exit trades into a market the entry moved, and this
        shows each one.
        """
        buckets: dict[int, float] = {}
        for fill in self.fills:
            reference = self._reference(fill)
            if reference is None:
                continue
            step = fill["step"]
            buckets[step] = buckets.get(step, 0.0) +                 fill["quantity"] * (fill["price"] - reference)
        return sorted(buckets.items())

    def by_ticker(self) -> dict[str, float]:
        """Shortfall per instrument, in currency."""
        return {
            ticker: self.shortfall(ticker)
            for ticker in sorted({f["ticker"] for f in self.fills})
        }

    def partial_fills(self) -> list[dict]:
        """Fills that could not be completed at the size requested.

        Check this before believing a low shortfall. An order that only
        half filled only paid half the impact, and the untraded half cost
        nothing because it never happened. Measured on this build (half
        the ADV of the first name of ``Universe.random(20, seed=7)``, sim
        seed 2026), a request for 4,856 shares filled 483, because that was
        the whole displayed depth. A low shortfall from orders that did not
        fill should not be quoted.
        """
        return [f for f in self.fills if _short_of_request(f)]

    # -- impact decomposition ---------------------------------------------

    def impact_bps(self, ticker: str) -> float:
        """Total end-of-run price impact, in basis points."""
        i = self.tickers.index(ticker)
        base = self.baseline_final[i]
        return (self.actual_final[i] - base) / base * 10_000 if base else float("nan")

    def moved(self) -> dict[str, float]:
        """Every instrument whose final price differs, in bps.

        Includes names the trader never touched, and since the 2026-08 VIX
        coupling those are no longer guaranteed absent. Order flow still
        consumes no RNG draws, so an untraded name sees byte-identical
        noise. What remains is one non-noise channel, the market reacting
        to the trading. The fear gauge reacts same-day to the cap-weighted
        market return, VIX sets the shared factor's variance target, and
        the nudge reaches every name's volatility two closes later.

        Measured under pt-v12, with ``analyse(Momentum(), seed=7,
        universe=Universe.random(60, seed=11), days=10)``, defaults
        otherwise, 57 names traded, and all three it never touched moved,
        by -10.72, +2.00 and +1.97 bps, against a 9.71 bps median
        ``|impact_bps|`` across the traded names that moved. Under 0.8.1
        (pt-v19) the same run traded 54 and five of the six untouched names
        moved, the largest by -15.82 bps. Since 0.8.5, which applies each
        step's fills once instead of on every tick of the step, it trades
        57 and none of the three untouched names moves at all, because one
        agent's flow no longer moves the index far enough to reach the
        gauge. The channel is still there for flow that does, a standing
        ``flow_impact`` programme for instance.

        On pt-v12 the largest ripple was bigger than the median direct
        impact, so the channel is larger than rounding error. On pt-v12
        ``vix_return_source`` is 1.0, so the fear gauge reads the whole
        day's cap-weighted index return and not only the closing minute,
        and flow big enough to move the index reaches names it never
        touched at the same order of cost the book charges directly.
        The horizon bounds the channel, and the clamp does not. The
        reaction has to cross two closes, so on the same configuration one
        and two days leak nothing, three days leak nine untouched names and
        four leak eighteen. By ten days it is back to three only because the
        agent has traded 57 of the 60 and there is almost nothing left
        untouched. ``vix_return_clamp`` is 15.0 on pt-v12, in percent
        (``rust/src/economy/daily.rs``), which no ordinary close comes
        near, and the +/-0.03% clamp that once made the channel
        intermittent was a pt-v1..pt-v8 value. A one-day analysis does not
        see that channel, because its final prices come before the first
        repriced variance target.

        On pt-v20, pt-v21 and pt-v22, the default from 0.11.0, a faster form of it
        arrives at the first close. The close's macro step reads the
        session's index return (the VIX, the 10-year's flight to quality,
        the corporate yield that follows it), and
        ``macro_publication_repricing`` re-marks every name to that step
        before the final prices are read. On ``test_tca.py``'s one-day
        buy of 1 per cent of ADV it moves 18 of 19 untouched names by at
        most 3.4e-5 bps, against +0.80 on the traded name. Every
        cross-section before the close is identical on them, and the
        pins below take the final one back to identical, which is what
        ``test_tca.py`` asserts.

        When the untouched names must be byte-exact, pin VIX in both
        worlds, via ``scenario=Scenario().hold(vix=15.0)``, and on pt-v20,
        pt-v21 and pt-v22, the default from 0.11.0, pin the corporate bond yield
        too. Its flight to quality moves the 10-year with the session's
        index return, and the corporate yield follows the 10-year every
        session (``flight_to_quality_day``, ``corporate_yield_daily``). A
        pinned corporate yield holds through the close. ``hold(vix=15.0,
        corporate_bond_yield=0.055)`` was verified empty on the ten-day run
        above, where the VIX alone leaves one name 5e-6 bps apart. Anything
        here that was not traded and survives both pins means something
        leaked between the worlds.
        """
        out = {}
        for i, ticker in enumerate(self.tickers):
            if self.actual_final[i] != self.baseline_final[i]:
                out[ticker] = self.impact_bps(ticker)
        return out

    def untouched_moved(self) -> list[str]:
        """Names the trader never touched whose final price still differs.

        Empty under a pinned VIX and, on pt-v20, a pinned corporate bond
        yield, over any horizon. Without the pins, empty on a one-day
        analysis only where the close writes no price (every preset
        through pt-v19). pt-v20's close re-marks every name to the macro
        step the trade moved, so a one-day analysis carries that close's
        share of the fear-gauge and credit channel, and a multi-day one the
        rest. Either way a small remainder is that channel and is not a
        leak.
        See :meth:`moved` for the measurement and the bounds.
        """
        traded = {f["ticker"] for f in self.fills}
        return sorted(t for t in self.moved() if t not in traded)

    def as_dict(self) -> dict[str, Any]:
        traded = sorted({f["ticker"] for f in self.fills})
        return {
            "seed": self.seed,
            "universe_fingerprint": self.universe_fingerprint,
            "model_fingerprint": self.model_fingerprint,
            "steps": self.steps,
            # Only with a warm-up, so a run without one is the dict it was.
            **({"history_days": self.history_days}
               if self.history_days else {}),
            "fills": len(self.fills),
            "traded": traded,
            "notional": ordered_sum(abs(f["notional"]) for f in self.fills),
            "shortfall": self.shortfall(),
            "shortfall_bps": self.shortfall_bps(),
            "impact_bps": {t: self.impact_bps(t) for t in traded},
            "untouched_moved": self.untouched_moved(),
        }

    @property
    def provenance(self) -> dict[str, Any]:
        """Where this report came from (:func:`tradefloor.result_provenance.label`).

        Always with the execution caveat: everything here prices trading, which
        rests on structure not calibrated below 65 minutes. Not in
        :meth:`as_dict`; :meth:`to_record` adds it for export.
        """
        from . import result_provenance

        return result_provenance.label(
            model_fingerprint=self.model_fingerprint or "",
            universe_fingerprint=self.universe_fingerprint or "",
            seeds=[] if self.seed is None or self.seed < 0 else [self.seed],
            execution=True)

    def to_record(self, verdict: Any = None) -> dict[str, Any]:
        """:meth:`as_dict` plus ``provenance`` (with ``verdict`` carried, if given)."""
        record = self.as_dict()
        prov = self.provenance
        if verdict is not None:
            from . import result_provenance

            prov["envelope"] = result_provenance.envelope_field(verdict)
        record["provenance"] = prov
        return record

    def __repr__(self) -> str:
        return (
            f"Execution(seed={self.seed}, fills={len(self.fills)}, "
            f"shortfall={self.shortfall():,.2f}, "
            f"{self.shortfall_bps():+.2f}bps)"
        )


def analyse(
    agent,
    *,
    seed: int,
    universe: Sequence[Instrument],
    macro: Macro | None = None,
    days: int = 1,
    steps_per_day: int = 6,
    ticks_per_step: int = 65,
    cash: float = 1_000_000.0,
    max_leverage: float | None = 2.0,
    start: tuple[int, int, int] = (9, 30, 3),
    scenario: Any = None,
    model: str | ModelParams | None = None,
    trusted_agents: bool = False,
    history_days: int = 0,
) -> Execution:
    """Run an agent, then run the same market without it, and price the gap.

    The trader exists in one run and not the other. Everything else is
    shared: seed, universe, macro, session length, tick schedule, and the
    ``scenario`` if one is given. Anything else that differed between them
    would surface as impact and be wrong.

    With a ``scenario`` you can ask what this execution cost during a
    shock, against the same shock without it, which real TCA cannot
    measure. Both worlds run the identical macro path, so the difference
    is still the trading.

    ``model`` selects the coefficient set, either a preset name or a
    :class:`tradefloor.ModelParams`, and both worlds run it, for the same
    reason they share a scenario. A shortfall priced against a baseline
    under a different model would measure the model gap.
    The :class:`Execution` records ``model_fingerprint``.

    The agent is sandboxed as :func:`tradefloor.evaluate` sandboxes it, with a
    read-only market view and portfolio view, ``obs.hidden`` for a
    ``privileged`` agent, and the live engine only under
    ``trusted_agents=True``. An agent that changes the market from inside
    ``act`` is refused with a :class:`ValidationError`, because a shortfall
    against a market the agent rewrote measures nothing.

    ``act`` returns what it returns to :func:`tradefloor.evaluate`, with
    one difference. A :class:`tradefloor.Limit` is refused with a
    :class:`ValidationError` naming the step, because the part of a limit
    order that waits fills inside a session, and the untraded world has a
    price for the step's start and none for the minute it filled. Send
    market orders here, or run the agent in :class:`tradefloor.World`,
    whose trace records each limit order's fills. A return that is not an
    order mapping raises the same way. An entry the market refuses,
    including a quantity that is not a number, is skipped, as refused
    trades always have been here.

    ``history_days=N`` runs the market for N days before day 0 with nobody
    trading, as :func:`tradefloor.evaluate` does, so an agent that needs a
    lookback has ``obs.history`` filled at its first decision. Both worlds
    start day 0 from that warmed market, and the :class:`Execution` records
    ``history_days``. No scenario applies during the warm-up. Left at 0,
    there is no warm-up.

    Both worlds are copies (:meth:`Engine.fork`) of one engine built once,
    which on pt-v20 saves one 755-day macro burn-in per call.

    Returns an :class:`Execution`. Its ``shortfall`` is priced against a
    market that never happened, which real TCA cannot observe.
    """
    universe = as_universe(universe)
    from . import _checks
    days = _checks.whole_number("days", days)
    steps_per_day = _checks.whole_number("steps_per_day", steps_per_day)
    ticks_per_step = _checks.whole_number("ticks_per_step", ticks_per_step)
    hour, minute, day_of_week = _checks.start_clock(start)
    history_days = _checks.history_days(history_days)
    tickers = None
    adv = [instrument.avg_volume for instrument in universe]

    # One construction, two copies of it. A copy of a fresh engine is the
    # same market to the bit, and on pt-v20 construction is the 755-day
    # macro burn-in. The warm-up runs once, before the copies, so both
    # worlds start day 0 from the same market.
    template = Engine(seed=seed, universe=universe, macro_state=macro,
                      model=model)
    history = History(history_days)
    _warm_up(template, history_days, steps_per_day=steps_per_day,
             ticks_per_step=ticks_per_step,
             start=(hour, minute, day_of_week), history=history)
    engine, quiet = template.fork(2)
    # Dropped so the only engine in this frame is the guarded one: an agent
    # that walks the stack for an engine would otherwise find the template
    # and copy it unseen.
    del template

    # -- world A: the trader exists ---------------------------------------
    tickers = engine.tickers
    portfolio = Portfolio(cash=cash, max_leverage=max_leverage)
    shown_engine = engine if trusted_agents else MarketView(engine)
    shown_portfolio = (portfolio if trusted_agents
                       else PortfolioView(portfolio, engine))
    hidden = HiddenState(engine) if declares_hidden_state(agent) else None
    guard = TamperGuard(engine, (portfolio,), trusted=trusted_agents)
    actual_path: list[list[float]] = []
    step = 0
    for day in range(days):
        if scenario is not None:
            scenario.apply(engine, day)
        engine.open_market()
        # The cash dividends this open made payable, as `evaluate` collects
        # them. Nothing on a model without dividends.
        portfolio.collect_dividends(engine)
        for _ in range(steps_per_day):
            prices = _f64(engine.prices())
            actual_path.append(prices)
            # The within-day tick the fill lands on: agents act at the START of
            # a step, so `ticks_per_step` ticks per completed step have
            # run this day. This is what makes the fills table joinable
            # to bars and truth on (day, tick, instrument_id).
            portfolio.stamp(day, step, (step % steps_per_day) * ticks_per_step)
            obs = Observation(step, day, list(tickers), list(prices),
                              shown_portfolio, shown_engine,
                              adv if trusted_agents else tuple(adv),
                              steps_per_day, hidden=hidden, history=history)
            with guard:
                orders = agent.act(obs)
            if guard.tampered:
                raise ValidationError(
                    f"step {step}: the agent changed or copied the market "
                    f"during act() "
                    f"({guard.what}), so there is no execution to price. "
                    "See tradefloor.sandbox.")
            try:
                entries = order_items(orders)
            except ValidationError as exc:
                raise ValidationError(f"step {step}: {exc}") from None
            for ticker, value in entries:
                try:
                    quantity = check_order(ticker, value)
                except ValidationError:
                    # Not an order, so not an execution: skipped like a
                    # refused one.
                    continue
                if isinstance(quantity, Exercise):
                    raise ValidationError(
                        f"step {step}: the agent sent {quantity!r} for "
                        f"{ticker!r}, and analyse() prices market orders "
                        "only. An exercise delivers shares at the close, "
                        "which no execution in the untraded world prices. "
                        "Run the agent in tradefloor.evaluate or "
                        "tradefloor.World.")
                if isinstance(quantity, Limit):
                    raise ValidationError(
                        f"step {step}: the agent sent {quantity!r} for "
                        f"{ticker!r}, and analyse() prices market orders "
                        "only. The part of a limit order that waits fills "
                        "inside a session, and the untraded world has no "
                        "price for the minute it filled. Send a number of "
                        "shares, or run the agent in tradefloor.World, whose "
                        "trace records each limit order's fills.")
                if quantity is None or isinstance(quantity, Cancel):
                    # A Cancel has nothing to cancel: no limit order is
                    # ever sent from here.
                    continue
                try:
                    portfolio.execute(engine, ticker, quantity)
                except (OrderError, ValidationError):
                    # A refused trade is not an execution and has no cost. It
                    # is the agent's problem, not the analysis's.
                    pass
            engine.run_session(*session_clock((hour, minute, day_of_week),
                                              step % steps_per_day,
                                              ticks_per_step),
                               ticks_per_step,
                               fills=portfolio.pending_flow())
            portfolio.clear_flow()
            step += 1
        history._close(engine, day)
        engine.close_market()
    actual_path.append(_f64(engine.prices()))

    # -- world B: nobody trades -------------------------------------------
    #
    # Run second, so an agent that raises does so before this work is spent.
    baseline_path: list[list[float]] = []
    for day in range(days):
        if scenario is not None:
            scenario.apply(quiet, day)
        quiet.open_market()
        for step in range(steps_per_day):
            baseline_path.append(_f64(quiet.prices()))
            # Identical clock to world A. The two worlds must differ only by
            # the agent's orders.
            quiet.run_session(*session_clock((hour, minute, day_of_week),
                                             step, ticks_per_step),
                              ticks_per_step)
        quiet.close_market()
    baseline_path.append(_f64(quiet.prices()))

    return Execution(
        tickers=tickers,
        fills=portfolio.fills,
        baseline_path=baseline_path,
        actual_path=actual_path,
        seed=seed,
        portfolio=portfolio,
        steps=step,
        universe_fingerprint=fingerprint_of(universe),
        model_fingerprint=engine.model_fingerprint,
        history_days=history_days,
    )
