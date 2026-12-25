"""Run one agent in two worlds that differ by one variable, and measure the gap.

:func:`tradefloor.branch` forks a running engine, and
:func:`tradefloor.evaluate` runs an agent against a market, but `evaluate`
runs a whole evaluation start to finish. There is no point inside it at
which a caller can stop, fork, change one thing and continue. Reaching a
state and then asking what happens next needs a run loop you can pause.

A :class:`World` is that loop. It holds a market, an agent, a portfolio and a
macro path, advances them together one day at a time, and can stop between
days.

```python
world = World(seed=7, universe=roster, agent=MyAgent(), pins={...})
world.run(days=20)                       # the shared history

control, shock = world.fork("control", "+200bps")
shock.intervene(federal_funds_rate=0.06)  # the one changed variable

control.run(days=20)
shock.run(days=20)

print(compare(control, shock).render())
```

## What makes this an experiment rather than two runs

Two runs from one seed are not a controlled comparison the moment an agent
trades, because the agent's own orders move the market it is trading. Change
anything and the whole trajectory moves with it, and there is no way to say
how much of the difference was the intervention.

A fork removes that. Both arms leave the same state (prices, order book,
generator position, portfolio and agent), so everything that differs
afterwards descends from the one field that was changed. :func:`agree` checks
that state before the intervention and reports the result, so the reader does
not have to take "identical" on trust.

## Fork on a day boundary, always

:class:`World` runs whole days and forks only between them. `checkpoint.py`
records a defect where a snapshot taken between two sessions of the same day
lost the day's accumulators, re-opened the day on its next session, and
priced differently from the parent it was copied from. Every test forked on a
day boundary, so nothing caught it. This module cannot reach that state,
because :meth:`World.run` takes whole days and :meth:`World.fork` refuses an
open market.

## Draw surgery

An intervention changes a macro field. A surgery changes a draw, the
random number one consumer received at one address, and leaves every other
draw of every stream where it was (`tradefloor.noise` states the
address contract). A world has four, and each is recorded in
``surgeries`` beside the interventions:

- :meth:`World.point` replaces one draw.
- :meth:`World.unfire` stops the market jump of one day from firing.
- :meth:`World.window` re-randomises one stream over a range of days
  under a generator derived from the seed, the stream and a surgery
  seed by a documented contract.
- :meth:`World.transplant` copies another world's draws of one stream
  over a range of days into this one, address for address.

A surgery arm forks from the same state as its control, so :func:`agree`
is taken at the fork before the surgery and :func:`compare` reads the
gap after it, as for an intervention. A surgery aimed at a day is
checked after that day runs. The draw log must show the patched address
drawn on that day, at the site it was aimed at. If the schedule moved in
between, the check raises instead of reporting a surgery that landed
somewhere else.

## The agent is the subject, not the apparatus

Everything here takes the agent as a parameter and touches nothing about it
except :meth:`act`. Swapping a deterministic policy for an LLM-driven one, or
for an adapter around somebody else's framework, changes no line of the
market, the checkpoint, the fork, the intervention, the execution or the
comparison.

An agent may also define two optional hooks:

- ``decision()`` returns whatever the agent wants recorded about the reasoning
  behind its last :meth:`act`, as JSON-able data. With it, "the first step at
  which the agent DECIDED differently" can be found separately from "the
  first step at which it TRADED differently". The two can differ, because a
  policy can change its target and still send no order that step.
- ``fork()`` returns an independent copy of the agent. Without it a fork falls
  back to :func:`copy.deepcopy`, which is right for a policy holding plain
  Python state and wrong for one holding a socket, a session or a file handle.

## Several agents in one world

A world takes ``agents={"a": agent_a, "b": agent_b}`` in place of ``agent=``,
and then holds one :class:`~tradefloor.Portfolio` per label against one
engine, which `portfolio.py` was written to allow. Within a step every agent
sees the same prices and the same book, each over its own portfolio. Agents
are asked in label order and execute in arrival order against the shared
book (label order unless ``book_arrival_shuffle`` is on, see below). Every
portfolio's pending flow is merged per ticker and reaches the market as the
one ``fills`` argument of the one session. Agents see each other's impact
and never each other's orders, and :meth:`Scenario.apply` runs once a day for
the whole cohort.

## Whether agents take each other's liquidity depends on the model

On every preset through pt-v19 they do not. :meth:`Portfolio.execute` prices
a fill through ``book.sweep_cost``, which walks the levels to compute an
average and removes nothing from the book. So two agents buying the same
name on the same step meet the same ladder and fill at the same price, and
the ladder after both of them is the ladder before either. Measured on this
build under pt-v19, on ``Universe.random(8, seed=99)`` at seed 42, two
agents each buying 10,000 shares of the first name at step 0: both fill at
83.971666 against a first ask level of 9,762 shares at 83.97 that neither of
them moved, and the sweep walks past that level to a worst price of 84.04.
The two fills are equal because the ladder did not move, and neither filled
at the top of the book alone. ``test_externality.py`` pins it. The cohort's
whole footprint reaches the market once, as the merged ``fills`` of that
step's session, on its first tick, so an agent meets another's trading from
the next step on and never inside the step it happened.

Under a model with ``book_shared`` on (``Engine.book_live``), which pt-v20,
pt-v21 and the default pt-v22 all have, each portfolio's orders execute in the
engine's book under the portfolio's label (its ``owner``). Arrival order then
matters. The second agent meets the book the first left, pays for the levels
the first took, and can hit the first's resting limit order. Each agent's
flow reaches the market once, on the next tick, and is attributed to it
(``Engine.take_impacts``). An agent's value in the ``act()`` mapping may be
a :class:`tradefloor.Limit` as well as a number. A limit takes what the book
holds at its price and the rest waits, in the book's queue with
``book_resting`` on, until it fills, is replaced by the agent's next
``Limit`` on that name, or is cancelled with :class:`tradefloor.Cancel`.
What fills during a session is collected into the agent's portfolio after
the session, and a live-book row carries it under ``book_fills``.
``tests/test_order_book_depth.py`` measures both regimes.

Label order decides three things, none of them a price: the order agents are
asked, the order their flows are summed into the merged mapping, and the
order resting fills are collected. It is sorted order, so the same labels give
the same market whatever order the mapping was built in. A dict literal's own
order would make the market depend on how the caller typed it, and with three
or more agents on one ticker the summation order changes the floating-point
result.

Arrival order is the order the agents' orders reach the book, and the order
:attr:`World.rejected` is written. At ``book_arrival_shuffle`` 0.0, which
every preset carries, it is label order too, so on a live book the same
label takes the levels first and stands first in the queue on every step.
On pt-v20, the later label of two identical buyers of a tenth of a name's
daily volume pays about 23 bp more on every held-out seed. With the switch
on (:meth:`Engine.arrival_order`) it is a seeded shuffle, drawn fresh every
step. The labels are sorted by a counter-based priority of the seed, the day,
the step within the day and the label, so each label is first equally often
and no label gains priority from its name. Arriving second costs the same,
but the cost falls on each agent in turn. A label's priority does not depend
on which other labels are present, so a :meth:`World.without` arm or a world
built on a subset keeps the others' relative order. It takes no draw, so the
market's streams, snapshots and state hash are untouched. A cohort row then
carries the step's order under ``arrival``. A one-agent world never reads
it.

The single-agent form is a one-element cohort under its old names.
:attr:`World.agent` and :attr:`World.portfolio` read that one element and
raise on a cohort. :attr:`World.agents` and :attr:`World.portfolios` are the
per-label collections. A single-agent trace row is the row it always was. A
cohort row carries the shared fields and an ``agents`` map of the per-agent
ones, and :func:`agree` grows one row per label.

:meth:`World.without` is the removal :mod:`tradefloor.externality` measures:
a fork in which one agent sends no orders from the fork day on, its positions
left where they were and still marked to that arm's market.

## What this deliberately does not do

It does not score. :class:`~tradefloor.Scorecard` and :func:`tradefloor.rank`
answer "which agent is better" across many seeds with a paired test, which is
a different question from "what did this one change do". A counterfactual
runs one seed by design, so a single arm's return here measures this market
as much as the agent. For that reason :class:`Comparison` reports behaviour
before it reports P&L.
"""

from __future__ import annotations

import copy
import difflib
import json
import re
import statistics
import struct
from collections import Counter
from typing import Any, Sequence

from ._arith import ordered_sum
from ._core import (Engine, Instrument, Macro, ModelParams, OrderError,
                    ValidationError, check_seed)
from .checkpoint import Checkpoint, branch
from .harness import History, Observation, _warm_up, open_day, session_clock
from .manifest import RunManifest, market_digest
from .portfolio import Cancel, Exercise, Limit, Portfolio, check_order, order_items
from .sandbox import (HiddenState, MarketView, PortfolioView, TamperGuard,
                      declares_hidden_state)
from .interventions import Intervention
from . import noise as _noise
from .render import Renderer, check_renderer
from .scenario import Scenario, _start_day
from .universe_util import fingerprint_of

#: Macro fields reported in a trace row and in the fork agreement. Not every
#: field the engine carries -- these are the ones a macro experiment is about,
#: and a row is meant to be readable. They are read from `macro_state`, so
#: `cycle` is the phase as published: under `cycle_publication_lag` a trace
#: row shows a turn that many sessions after it happens.
MACRO_FIELDS = ("federal_funds_rate", "corporate_bond_yield", "vix",
                "inflation_rate", "cycle")

#: The label the single-agent form holds its one agent under. Empty, because
#: a world built with `agent=` was never given a label for it and inventing
#: one would put a name in a trace row that the caller never wrote.
SOLO = ""


def _f64(buf: bytes) -> list[float]:
    return list(struct.unpack("<%dd" % (len(buf) // 8), buf))


def _macro(engine: Engine) -> dict[str, Any]:
    state = engine.macro_state
    return {field: getattr(state, field) for field in MACRO_FIELDS}


_REFUSAL_TYPES: tuple[type[BaseException], type[BaseException]] | None = None


def _refusal_types() -> tuple[type[BaseException], type[BaseException]]:
    """`(DecisionError, ReplayMiss)`, resolved late.

    `integrations.common` imports this module for `MACRO_FIELDS`, so the
    import cannot sit at the top of the file. It is resolved once, when a
    world is built with `on_refusal="skip"`, rather than on every step.

    Two types because the skip policy applies to one and not the other.
    See :meth:`World._ask`.
    """
    global _REFUSAL_TYPES
    if _REFUSAL_TYPES is None:
        from .integrations.common import DecisionError, ReplayMiss

        _REFUSAL_TYPES = (DecisionError, ReplayMiss)
    return _REFUSAL_TYPES


def _cohort(agent: Any, agents: dict[str, Any] | None
            ) -> tuple[bool, dict[str, Any]]:
    """The agents a world was built with, as one mapping, in label order.

    Sorted rather than in the order the mapping was written. Label order is
    the order agents are asked in and the order they execute in, so it is a
    property of the market; taking it from a dict literal would make the
    market a property of how the caller typed the call, and two callers
    naming the same cohort would get two markets.
    """
    if (agent is None) == (agents is None):
        raise ValidationError(
            "a World takes agent= or agents=, and exactly one of them. "
            "agent=MyAgent() is one trader with one portfolio; "
            "agents={'a': A(), 'b': B()} is a cohort in one market, each "
            "with its own portfolio, the same starting cash and the same "
            "leverage limit.")
    from . import _checks
    if agents is None:
        # Checked here, before an engine is built. A class passed for an
        # instance used to fail on the first step with "act() missing 1
        # required positional argument", which never says a class was
        # passed.
        _checks.agent("agent=", agent, specs=False)
        return True, {SOLO: agent}
    if not isinstance(agents, dict):
        raise ValidationError(
            f"agents= takes a mapping of label to agent, got "
            f"{type(agents).__name__}. The label names the agent in the "
            f"trace, in agree() and in an externality matrix.")
    if not agents:
        raise ValidationError(
            "agents={} builds a world with nobody in it. Name at least one "
            "agent, or use agent= for the single-agent form.")
    for key in agents:
        if not isinstance(key, str) or not key:
            raise ValidationError(
                f"agent labels are non-empty strings, got {key!r}. The "
                f"empty label is the single-agent form's own, so a cohort "
                f"cannot take it.")
        _checks.agent(f"Agent {key!r}", agents[key], specs=False)
    return False, {key: agents[key] for key in sorted(agents)}


class World:
    """A market, an agent trading it, and the macro path they run under.

    :meth:`run` advances it a day at a time, :meth:`fork` copies it, and
    :meth:`intervene` changes one arm only.

    ``pins`` are the macro fields held constant from day zero, and they stay
    the day-zero levels for the life of the world. An intervention is
    recorded beside them and does not rewrite them, so :meth:`scenario` can
    be rebuilt as the constant levels plus one :meth:`Scenario.step` per
    intervened field on the day it happened. An earlier version had
    ``intervene`` update ``pins`` in place, and the derived scenario put the
    post-intervention rate on day zero, describing a world where the shock
    had always been true.

    ``max_leverage`` defaults to 2x, matching :func:`tradefloor.evaluate`.
    Without a funding limit an agent is not tested against the market. Large
    trades cost more through the book, but any size is still available, so
    "trade everything" wins.

    ``margin_interest`` charges borrowing the policy rate, as
    :func:`tradefloor.evaluate` and :func:`tradefloor.rank` do, and is on by
    default from 0.8.5. A portfolio whose cash is negative before a close
    pays a day's interest on the balance at the policy rate the market
    publishes that day (:meth:`Portfolio.accrue`). It changes cash, net
    worth and P&L and never a price, so the engine runs the same market
    either way. It does change what a levered agent is shown, because its
    observation carries its cash, so a run recorded before 0.8.5 replays
    only with ``margin_interest=False``, which lets every portfolio the
    world builds borrow for free and is recorded in :meth:`summary` and the
    manifest. Cash earns nothing unless the world is given a portfolio built
    with ``cash_interest=True`` (``world.portfolio = Portfolio(...,
    cash_interest=True)``).

    ``on_refusal`` decides what happens when an agent cannot produce a
    decision. ``"raise"``, the default, ends the run. ``"skip"`` records the
    refusal, trades nothing that step, and carries on (see :meth:`_ask`).
    Either way the count is in the trace and in :meth:`summary` under
    ``unusable_responses``, kept apart from the market-side ``refused`` so a
    comparison cannot add them.

    ``agents`` is the cohort form, ``{label: agent}``, and exactly one of it
    and ``agent`` is given. Each label gets its own portfolio against this
    one engine, on the terms the module docstring sets out. Every agent
    starts with the same cash: ``cash`` is one number, and each label gets
    that amount in its own account, so a three-agent cohort starts with
    three times the capital of a one-agent world. There is no per-agent
    cash, and ``cash={"a": 1e6, "b": 5e6}`` is refused. ``max_leverage`` is
    one setting for the whole cohort, applied to each agent's own book.

    Agents are sandboxed as :func:`tradefloor.evaluate` sandboxes them: each
    observation carries a read-only market view and a read-only view of the
    agent's own portfolio, a ``privileged`` agent also gets ``obs.hidden``,
    and ``trusted_agents=True`` hands over the live engine and portfolio
    instead. The engine's state hash is compared around every ``act``. A
    change is recorded in :attr:`tampered` under the agent's label, in its
    :meth:`summary` and in :meth:`manifest`. See :mod:`tradefloor.sandbox`.

    ``population`` puts a :class:`tradefloor.Population` of background
    traders in the world's market (POPULATED mode, see
    :mod:`tradefloor.population`). They trade in the same book as the
    world's agents and react to them, so the agents' presence changes the
    market, and a cohort's agents meet each other and the population in one
    market. The world stays reproducible and a fork carries the
    population's state, but a strategy here no longer faces the market it
    would have faced alone. Without it the world has no background traders.

    ``history_days=N`` runs the market for N days, with nobody trading,
    when the world is built, so an agent that needs a lookback has one at
    its first decision. ``obs.history`` (:class:`tradefloor.History`) holds
    those days' bars and published macro, labelled ``-N`` to ``-1``, and
    adds each day :meth:`run` closes. ``day``, ``step``, the trace and every
    scenario, pin and intervention count from the first day after the
    warm-up, while the engine's own day count and its order log include
    the warm-up, so a manifest or a replay rebuilds it. A fork carries the
    history. At 0 there is no warm-up.
    """

    __slots__ = ("label", "seed", "universe", "macro", "model", "cash",
                 "max_leverage", "steps_per_day", "ticks_per_step", "start",
                 "engine", "_portfolios", "_agents", "_single", "_frozen",
                 "trace", "pins",
                 "interventions", "applied", "rejected", "fork_step",
                 "on_refusal", "surgeries", "_expected", "_day", "_step",
                 "_adv", "_ran", "_step_mids", "_step_opens", "_fork_worth",
                 "trusted_agents", "tampered", "history_days", "_history",
                 "margin_interest", "_origins", "_dividends_today",
                 "population", "commission_bps", "borrow_bps")

    def __init__(
        self,
        *,
        seed: int,
        universe: Sequence[Instrument],
        agent: Any = None,
        agents: dict[str, Any] | None = None,
        pins: dict[str, Any] | None = None,
        macro: Macro | None = None,
        cash: float = 1_000_000.0,
        max_leverage: float | None = 2.0,
        steps_per_day: int = 6,
        ticks_per_step: int = 65,
        start: tuple[int, int, int] = (9, 30, 3),
        model: str | ModelParams | None = None,
        label: str = "",
        on_refusal: str = "raise",
        trusted_agents: bool = False,
        history_days: int = 0,
        margin_interest: bool = True,
        population: Any = None,
        commission_bps: float = 0.0,
        borrow_bps: float = 0.0,
    ) -> None:
        from . import _checks
        from .population import check as _check_population
        steps_per_day = _checks.whole_number("steps_per_day", steps_per_day)
        ticks_per_step = _checks.whole_number("ticks_per_step", ticks_per_step)
        history_days = _checks.history_days(history_days)
        margin_interest = _checks.flag("margin_interest", margin_interest)
        _checks.number("cash", cash)
        macro = _checks.macro(macro)
        _checks.start_clock(start)
        if on_refusal not in ("raise", "skip"):
            raise ValidationError(
                f"on_refusal must be 'raise' or 'skip', got {on_refusal!r}")
        self._single, self._agents = _cohort(agent, agents)
        self._frozen: frozenset[str] = frozenset()
        self.label = label
        self.seed = check_seed(seed)
        self.universe = list(universe)
        self.macro = macro
        self.model = model
        self.cash = float(cash)
        self.max_leverage = max_leverage
        self.steps_per_day = int(steps_per_day)
        self.ticks_per_step = int(ticks_per_step)
        self.start = start
        self.on_refusal = on_refusal
        #: Agents are handed the live engine and portfolio rather than the
        #: read-only views. Recorded in the summary and the manifest.
        self.trusted_agents = bool(trusted_agents)
        #: Borrowing pays the policy rate in the portfolios this world
        #: builds. Recorded in the summary and the manifest when off.
        self.margin_interest = bool(margin_interest)
        # The fee rates' own checks (Portfolio's), before anything is built.
        Portfolio(commission_bps=commission_bps, borrow_bps=borrow_bps)
        #: The fee schedule of every portfolio this world builds: a
        #: commission in basis points of each fill's notional and a
        #: stock-borrow fee in basis points a year on shorts. Both 0 by
        #: default; recorded in the summary and the manifest only when set.
        self.commission_bps = float(commission_bps)
        self.borrow_bps = float(borrow_bps)
        #: Every step on which agent code changed the engine or a portfolio,
        #: by label, as the error line that says what changed. Empty on an
        #: honest run.
        self.tampered: dict[str, list[str]] = {}
        if on_refusal == "skip":
            # Resolved here rather than on the step it first matters, so a
            # missing integrations layer is a construction error and not a
            # surprise forty paid calls into a live run.
            _refusal_types()
        self.pins = dict(pins or {})
        self.interventions: list[dict[str, Any]] = []
        # Interventions from a scenario handed to `apply`, already rebased
        # onto this world's own day numbering. Separate from `interventions`
        # above, which is this module's own one-field-at-a-time record.
        self.applied: list[Intervention] = []
        # One record per `apply`: the scenario as written, by its own
        # fingerprint, and the days its interventions moved to here. See
        # `Scenario.origins`.
        self._origins: list[dict[str, Any]] = []
        self._ran: Scenario | None = None
        #: Every draw surgery made on this world, in order: the kind, the
        #: day it aims at, the stream and what was installed. Beside
        #: `interventions` rather than in it, because a surgery is not a
        #: macro field and a scenario cannot carry one.
        self.surgeries: list[dict[str, Any]] = []
        # Surgeries still to be checked, by the day they aim at: after
        # that day runs, `_verify_surgery` reads the draw log and confirms
        # each patch landed where it was aimed.
        self._expected: dict[int, list[tuple]] = {}
        #: The background traders sharing this world's market, or None.
        #: See the class docstring and :mod:`tradefloor.population`.
        self.population = _check_population(population)
        self.engine = Engine(seed=self.seed, universe=self.universe,
                             macro_state=macro, model=model,
                             population=self.population)
        #: How many untraded days ran before day 0. See the class docstring.
        self.history_days = history_days
        # What every agent is shown as `obs.history`: the warm-up days,
        # run here, then each day `run` closes.
        self._history = History(history_days)
        _warm_up(self.engine, history_days, steps_per_day=self.steps_per_day,
                 ticks_per_step=self.ticks_per_step, start=start,
                 history=self._history)
        # One book per label, against the one engine above. `cash` and
        # `max_leverage` are per agent: a cohort is several traders in one
        # market, and pooling their capital would make each one's limit a
        # function of how many others happened to be in the room.
        # Each portfolio's orders carry its label in the engine's book; the
        # single-agent form's empty label is "agent" there, since the book
        # needs a name to attribute a fill to.
        self._portfolios: dict[str, Portfolio] = {
            key: Portfolio(cash=self.cash, max_leverage=max_leverage,
                           owner=key or "agent",
                           margin_interest=self.margin_interest,
                           commission_bps=self.commission_bps,
                           borrow_bps=self.borrow_bps)
            for key in self._agents}
        self.trace: list[dict[str, Any]] = []
        # The cash dividends each portfolio collected at today's open,
        # carried to the day's first trace row and cleared there; None when
        # nothing went ex, which is every day on a model without dividends.
        self._dividends_today: dict[str, float] | None = None
        self.rejected: list[str] = []
        # The step this world was forked at, or None for a root. It is
        # what lets a comparison quote the window the intervention acted
        # on rather than the whole run: both arms carry the same shared
        # history, so counting it into both inflates every level in both
        # columns and buries the difference between them.
        self.fork_step: int | None = None
        #: Each portfolio's net worth at the fork, marked at the prices the
        #: arm starts from, or None for a root. `summary` measures
        #: `pnl_since` from it. The last trace row before the fork marks
        #: before that day's close, and on pt-v20
        #: `macro_publication_repricing` re-marks every name at the close,
        #: so a P&L from the row would carry the shared re-mark into the arm.
        self._fork_worth: dict[str, float] | None = None
        self._day = 0
        self._step = 0
        #: The depth the agent is shown and the participation cap is sized
        #: against. Seeded from the universe and RE-READ from the engine at
        #: the top of every day, because a scenario can move it and this
        #: used to be read once and never again. What that cost:
        #: `liquidity_crisis` takes quoted depth to 40%, and the agent went
        #: on seeing the pre-crisis figure and went on being allowed the
        #: pre-crisis order size -- in a book with 40% of the ladder. The
        #: clip that exists to keep an order realistic was sized against a
        #: market that no longer existed.
        self._adv = [instrument.avg_volume for instrument in self.universe]
        # The mid each name's book showed when the current step opened,
        # before any agent's order. See `_execute`.
        self._step_mids: dict[str, float | None] = {}
        #: The cross-section each step opened on, keyed by step: the prices
        #: every agent was shown before it acted. A trace row records the
        #: prices its session LEFT, which is the next step's opening
        #: cross-section within a day but not across a close: on pt-v20
        #: `macro_publication_repricing` re-marks every traded name at the
        #: close, and a scenario's pins before the open re-mark it again.
        #: Bookkeeping, not state: no row, digest or snapshot carries it.
        #: `tradefloor.externality` prices fills against it.
        self._step_opens: dict[int, list[float]] = {}

    # -- who is in this world ---------------------------------------------

    @property
    def is_cohort(self) -> bool:
        """True when this world was built with ``agents=``."""
        return not self._single

    @property
    def agents(self) -> dict[str, Any]:
        """Every agent here, keyed by label, in the order they are asked in.

        A world built with ``agent=`` returns that one agent under the empty
        label, because the single-agent form is a one-element cohort. The
        mapping is a copy and the agents in it are the live ones.
        """
        return dict(self._agents)

    @property
    def portfolios(self) -> dict[str, Portfolio]:
        """Every portfolio here, keyed by the label of its agent.

        The mapping is a copy and the portfolios in it are the live ones.
        """
        return dict(self._portfolios)

    @property
    def frozen(self) -> tuple[str, ...]:
        """The labels that send no orders, from :meth:`without`.

        A frozen agent is asked nothing and executes nothing. It keeps the
        positions it held when it was frozen and they go on being marked to
        this world's market, so its net worth still moves.
        """
        return tuple(label for label in self._agents
                     if label in self._frozen)

    @property
    def agent(self) -> Any:
        """The one agent, on a world built with ``agent=``."""
        return self._agents[self._solo("agent")]

    @agent.setter
    def agent(self, value: Any) -> None:
        self._agents[self._solo("agent")] = value

    @property
    def portfolio(self) -> Portfolio:
        """The one portfolio, on a world built with ``agent=``."""
        return self._portfolios[self._solo("portfolio")]

    @portfolio.setter
    def portfolio(self, value: Portfolio) -> None:
        self._portfolios[self._solo("portfolio")] = value

    def _solo(self, field: str) -> str:
        """The single-agent label, or a message naming the cohort's labels."""
        if self._single:
            return SOLO
        plural = {"agent": "agents", "portfolio": "portfolios"}[field]
        first = next(iter(self._agents))
        raise ValidationError(
            f"this world holds {len(self._agents)} agents "
            f"({', '.join(self._agents)}), so .{field} names none of them. "
            f"Read .{plural}[label], as in "
            f"world.{plural}[{first!r}].")

    def _label_for(self, agent: str | None, what: str) -> str:
        """The label a per-agent call is about, or why the call is ambiguous.

        `summary` and `compare` each report one agent's numbers. On a cohort
        the caller says which, because a table headed with one agent's P&L
        and filled with another's is the failure this refuses to have.
        """
        if agent is None:
            if self._single:
                return SOLO
            first = next(iter(self._agents))
            raise ValidationError(
                f"{what}() reports one agent's numbers and this world holds "
                f"{len(self._agents)} ({', '.join(self._agents)}). Name the "
                f"one it is about: {what}(agent={first!r}).")
        if self._single:
            raise ValidationError(
                f"{what}(agent={agent!r}) names a label and this world holds "
                f"one agent built with agent=, which carries no label. Drop "
                f"agent=, or build the world with agents={{{agent!r}: ...}}.")
        if agent not in self._agents:
            raise ValidationError(
                f"no agent is labelled {agent!r} here; this world holds "
                f"{', '.join(self._agents)}.")
        return agent

    # -- identity ---------------------------------------------------------

    @property
    def day(self) -> int:
        """The next day this world will run. Also the count of days run."""
        return self._day

    @property
    def step(self) -> int:
        """The next decision step, counting the whole run."""
        return self._step

    @property
    def universe_fingerprint(self) -> str:
        return fingerprint_of(self.universe)

    @property
    def order_log(self) -> list[dict[str, Any]]:
        """Every input that reached this world's engine, from day zero.

        The engine's own, on a root and on a fork alike. This carried a
        separately inherited copy of the parent's log until `Engine.fork`
        started copying the engine rather than restoring a list of fields into
        a fresh one: a branched engine's log used to begin empty, so an arm
        had to carry its parent's history itself or its checkpoint and its
        manifest would describe a run that began at the fork. Both layers
        fixing the same defect meant the shared history appeared twice, and a
        manifest built from it replayed a market that ran the first twenty
        days over again.
        """
        return [dict(entry) for entry in self.engine.order_log]

    def digest(self) -> str:
        """sha256 over the engine's market state.

        It is :func:`tradefloor.manifest.market_digest`, which covers the
        continuous internals tomorrow's prices depend on as well as the prices
        a cent grid has already rounded. Two worlds with equal digests are on
        the same market to the bit.

        Digests compare between worlds at the same fork depth, the pairing an
        experiment puts side by side, and not between a fork and its parent.
        The digest folds in ``draws_consumed``, and a branched engine's counter
        restarts at zero while every column is carried, so a fork and its
        parent report different digests for the same market.
        ``test_a_branch_does_not_carry_the_draw_counter_or_the_log`` pins it.
        """
        return market_digest(self.engine)

    # -- running ----------------------------------------------------------

    def run(self, days: int = 1, *, record: bool = False,
            ledger: Any = None) -> "World":
        """Advance ``days`` whole days, agent trading, and record every step.

        It runs whole days only. A world stopped mid-day could not be forked
        safely, and a half-day advance would invite that fork. See the module
        docstring.

        ``record`` also records each day on the engine before its close,
        the way :func:`tradefloor.facts.measure` does, so ``engine.bars``
        and ``engine.truth`` carry the run and
        :func:`tradefloor.facts.panel_statistics` can read it. It is off by
        default because a record is an entry in the order log, and a world
        that recorded would checkpoint and replay differently from one that
        did not. Nothing about the market moves either way.

        The loop is the one :func:`tradefloor.evaluate` runs, with
        the same clock, the same order of observe-execute-settle, and the
        same feedback of the agent's own flow into the next session. A
        counterfactual run that stepped the market differently from the
        library's own evaluation would be measuring a second engine.

        ``ledger`` is an optional :class:`tradefloor.DayLedger`, handed the
        state hash after every close. It is an argument here rather than a
        field on the world, because :meth:`fork` produces two worlds and one
        ledger shared between them would interleave the arms into a single
        list of leaves that describes neither.
        """
        if days < 0:
            raise ValidationError(f"days cannot be negative, got {days}")
        scenario = self.scenario()
        # Built fresh, because an `apply` or an `intervene` since the last
        # call changes it, and then handed the run the last call left: its
        # trail, so `firings` covers the world's whole history, and its
        # anchors, so a hold, a ramp or a release that spans two calls
        # behaves as it does inside one. Built fresh with nothing carried,
        # a window that began in one call raised in the next, and one that
        # ended on a call boundary was never released.
        if self._ran is not None:
            scenario._continue(self._ran)
        self._ran = scenario
        hour, minute, day_of_week = self.start
        tickers = self.engine.tickers
        # Whether a cohort's arrival order at the book is the seeded
        # per-step shuffle rather than label order. Read once: a run's model
        # does not change under it. Only a cohort asks the engine.
        shuffled = (not self._single and bool(
            self.engine.model_params.get("book_arrival_shuffle", 0.0)))

        for _ in range(days):
            day = self._day
            # Pinned before the market opens, so day zero already runs under
            # the path rather than under whatever the engine was built with.
            # `pin_macro` is recorded in the order log, which puts the
            # intervention inside the checkpoint and the manifest rather
            # than only in this object's memory.
            scenario.apply(self.engine, day)
            # Re-read the depth AFTER the scenario has fired. `avg_volume`
            # is the column the market maker quotes off, `market.liquidity`
            # scales it, and nothing else in the engine writes it -- so
            # once a day, here, is both sufficient and the earliest point
            # at which today's value is known.
            self._adv = _f64(self.engine.column("avg_volume"))
            macro = _macro(self.engine)
            open_day(self.engine)
            # The cash dividends this open made payable, into each
            # portfolio in label order before any agent is asked, as
            # `evaluate` collects them. Nothing on a model without dividends.
            paid = {label: self._portfolios[label].collect_dividends(self.engine)
                    for label in self._agents}
            # The futures the open settled, and each margin call decided,
            # in label order. Nothing without futures.
            for label in self._agents:
                self._portfolios[label].settle_open(self.engine)
            self._dividends_today = paid if any(paid.values()) else None

            for _ in range(self.steps_per_day):
                prices = _f64(self.engine.prices())
                self._step_opens[self._step] = prices
                tick = ((self._step % self.steps_per_day)
                        * self.ticks_per_step)
                # Every agent is shown the same cross-section and the same
                # book, each over its own portfolio, and all of them are
                # asked before any of them executes. That is what makes a
                # cohort simultaneous within a step: they see each other's
                # impact from the sessions already run and never each
                # other's orders from this one.
                observed: dict[str, Observation] = {}
                for label, portfolio in self._portfolios.items():
                    observed[label] = self._observation(
                        label, portfolio, day, tickers, prices)
                    portfolio.stamp(day, self._step, tick)

                guard = TamperGuard(self.engine, self._portfolios.values(),
                                    trusted=self.trusted_agents)
                asked = {}
                for label, obs in observed.items():
                    with guard:
                        asked[label] = self._ask_agent(label, obs)
                    if guard.tampered:
                        self.tampered.setdefault(label, []).append(
                            f"step {self._step}: tampered: agent code "
                            f"changed or copied the market during act() "
                            f"({guard.what})")
                self._step_mids = {}
                # Execution in arrival order, against the one book: label
                # order at `book_arrival_shuffle` 0.0, and a seeded shuffle
                # fresh every step with it on (`Engine.arrival_order`). Off
                # a live book the order fixes which agent's rejection is
                # written first and nothing about price: `sweep_cost` reads
                # the ladder and removes nothing, so both agents meet the
                # same levels and fill at the same price. On one, it is who
                # takes the levels first and who stands first in the queue.
                # See the module docstring.
                order = (self.engine.arrival_order(
                    day, self._step % self.steps_per_day, list(self._agents))
                    if shuffled else list(self._agents))
                done_by = {label: self._execute(asked[label][0], tickers,
                                                label)
                           for label in order}
                done = {label: done_by[label] for label in self._agents}

                self.engine.run_session(
                    *session_clock((hour, minute, day_of_week),
                                   self._step % self.steps_per_day,
                                   self.ticks_per_step),
                    self.ticks_per_step,
                    fills=self._merged_flow())
                for portfolio in self._portfolios.values():
                    portfolio.clear_flow()
                # Resting and waiting orders filled during the session,
                # collected into each portfolio in label order. Nothing is
                # asked of an engine no portfolio has sent an order to.
                synced = {label: self._portfolios[label].sync(self.engine)
                          for label in self._agents}

                self.trace.append(self._row(day, macro, asked, done, synced,
                                            order if shuffled else None))
                self._step += 1

            # A day's interest before the close, as `tradefloor.evaluate`
            # books it: a negative balance pays the policy rate unless the
            # portfolio was built with `margin_interest=False`, and a
            # positive one earns it only with `cash_interest=True`. Until
            # 0.8.5 a World's own portfolios borrowed for free.
            for portfolio in self._portfolios.values():
                portfolio.accrue(self.engine)
            # The day's bars and published macro for `obs.history`, read
            # before the close re-marks the prices.
            self._history._close(self.engine, day)
            if record:
                self.engine.record(day)
            self.engine.close_market()
            # Variation margin and margin calls at the close, in label
            # order. Nothing without futures.
            for label in self._agents:
                self._portfolios[label].settle_close(self.engine)
            self._verify_surgery(day)
            if ledger is not None:
                ledger.close(self.engine)
            self._day += 1
        return self

    def _observation(self, label: str, portfolio: Portfolio, day: int,
                     tickers: Sequence[str],
                     prices: list[float]) -> Observation:
        """What one agent is shown this step.

        Built per step, because :meth:`fork` swaps the engine and the
        ``portfolio`` setter swaps a book after construction. Every list is
        the agent's own copy, so one agent in a cohort cannot edit what the
        next is shown.
        """
        agent = self._agents[label]
        hidden = (HiddenState(self.engine)
                  if declares_hidden_state(agent) else None)
        if self.trusted_agents:
            return Observation(self._step, day, tickers, prices, portfolio,
                               self.engine, self._adv, self.steps_per_day,
                               hidden=hidden, history=self._history)
        return Observation(self._step, day, list(tickers), list(prices),
                           PortfolioView(portfolio, self.engine),
                           MarketView(self.engine), tuple(self._adv),
                           self.steps_per_day, hidden=hidden,
                           history=self._history)

    def _agent_access(self) -> dict[str, Any] | None:
        """How agents were given the market, when that is not the default.

        None for a sandboxed run with no privileged agent and no tampering,
        so the documents of every such run are the ones they were.
        """
        access: dict[str, Any] = {}
        if self.trusted_agents:
            access["trusted_agents"] = True
        if not self.margin_interest:
            access["margin_interest"] = False
        if self.commission_bps or self.borrow_bps:
            access["fee_schedule"] = {"commission_bps": self.commission_bps,
                                      "borrow_bps": self.borrow_bps}
        hidden = [label for label, agent in self._agents.items()
                  if declares_hidden_state(agent)]
        if hidden:
            access["hidden_state"] = hidden
        if self.tampered:
            access["tampered"] = {k: list(v) for k, v in self.tampered.items()}
        return access or None

    def _row(self, day: int, macro: dict[str, Any], asked: dict, done: dict,
             synced: dict | None = None,
             arrival: list[str] | None = None) -> dict[str, Any]:
        """One trace row, in whichever of the two shapes this world has.

        A single-agent row carries the per-agent fields at the top level, in
        the order and under the names it has always used, because those rows
        are pinned. A cohort row carries the shared fields and an `agents`
        map keyed by label, since there is no single decision, order set or
        net worth for a step in which three agents traded. A cohort row
        under `book_arrival_shuffle` also carries `arrival`, the step's
        order at the book; at 0.0 it is label order and the row is the row
        it always was.
        """
        # End of step: what this step's session produced. The orders below
        # are what opened it. Both in one row, so a divergence can be
        # attributed to a decision or to the market that answered it.
        prices = _f64(self.engine.prices())
        row: dict[str, Any] = {
            "step": self._step,
            "day": day,
            "step_of_day": self._step % self.steps_per_day,
            "macro": macro,
        }
        # What resting and waiting orders filled during the session, per
        # agent, only when any did: a row of a run that never used the book
        # is the row it always was.
        book_fills = {label: [
            {k: f[k] for k in ("ticker", "order_id", "side", "quantity",
                               "price", "liquidity", "counterparty", "tick")}
            for f in fills] for label, fills in (synced or {}).items() if fills}
        # The cash dividends collected at the day's open, on the day's first
        # row only, and only when any were: a row of a model without
        # dividends is the row it always was.
        paid, self._dividends_today = self._dividends_today, None
        if not self._single:
            row["prices"] = prices
            row["agents"] = {label: self._fields(label, asked, done)
                             for label in self._agents}
            for label, fills in book_fills.items():
                row["agents"][label]["book_fills"] = fills
            if arrival is not None:
                row["arrival"] = list(arrival)
            if paid:
                for label, amount in paid.items():
                    row["agents"][label]["dividends"] = amount
            return row
        fields = self._fields(SOLO, asked, done)
        for name in ("decision", "orders", "fills", "refused", "unusable"):
            row[name] = fields[name]
        row["prices"] = prices
        for name in ("cash", "net_worth", "exposure", "positions"):
            row[name] = fields[name]
        if SOLO in book_fills:
            row["book_fills"] = book_fills[SOLO]
        if paid:
            row["dividends"] = paid[SOLO]
        return row

    def _fields(self, label: str, asked: dict, done: dict) -> dict[str, Any]:
        """One agent's half of a trace row."""
        orders, unusable, decision = asked[label]
        fills, refused = done[label]
        portfolio = self._portfolios[label]
        return {
            "decision": decision,
            "orders": {t: q for t, q in orders.items() if q},
            "fills": fills,
            "refused": refused,
            # Market-side above, agent-side here, and they are two
            # different failures: `refused` is an order this market would
            # not take, `unusable` is output that was never an order. One
            # column covering both would read an agent that cannot format
            # an answer as an illiquid market.
            "unusable": unusable,
            "cash": portfolio.cash,
            "net_worth": portfolio.net_worth(self.engine),
            "exposure": portfolio.leverage(self.engine),
            "positions": {t: p.quantity
                          for t, p in sorted(portfolio.positions.items())},
        }

    def _merged_flow(self) -> dict[str, tuple[float, float]]:
        """Every portfolio's pending flow, summed per ticker.

        One `fills` argument reaches the session, so a cohort's
        footprint is what the market sees rather than one agent's. The sum
        runs in label order, which fixes the order the floats are added in.

        A one-portfolio world passes its own mapping straight through, so
        the bytes the engine is handed are the bytes it was handed before
        this method existed.
        """
        if len(self._portfolios) == 1:
            return next(iter(self._portfolios.values())).pending_flow()
        merged: dict[str, tuple[float, float]] = {}
        for label in self._agents:
            for ticker, (buy, sell) in (
                    self._portfolios[label].pending_flow().items()):
                have = merged.get(ticker)
                merged[ticker] = ((buy, sell) if have is None
                                  else (have[0] + buy, have[1] + sell))
        return merged

    def _ask_agent(self, label: str, obs: "Observation"
                   ) -> tuple[dict[str, float], str | None, Any]:
        """One agent's orders, its refusal if it gave one, and its decision.

        A frozen agent is not called at all. `without` freezes it to remove
        it from the market, and calling `act` and discarding the answer
        would still spend whatever the call costs and still advance
        whatever state the agent keeps.
        """
        if label in self._frozen:
            return {}, None, None
        agent = self._agents[label]
        orders, unusable = self._ask(agent, obs, label)
        # No decision on a refused step. The adapter's last decision is
        # still the one BEFORE this step, and reading it here would put a
        # decision the agent did not take into the row that records it not
        # taking one -- and `compare` finds the divergence step by
        # comparing exactly this field.
        return orders, unusable, (None if unusable else self._decision(agent))

    def _ask(self, agent: Any, obs: "Observation",
             label: str = SOLO) -> tuple[dict[str, float], str | None]:
        """The agent's orders for this step, and its refusal if it gave one.

        Under ``on_refusal="raise"`` -- the default, and what this module
        has always done -- an agent that cannot produce a decision ends the
        run. Under ``"skip"`` the step trades nothing, the refusal is
        recorded, and the run continues.

        The case for ``"skip"``: an agent that returns unusable output is
        an agent behaving badly, and behaving badly is a measurement. A
        malformed response measured at 1 in 35 on a live 60-decision run
        ended it on call 36 and took 35 recorded interactions, 20 days of
        shared history and both arms of a fork with it. A run long enough
        to be interesting is a run long enough to hit that.

        The case for ``"raise"`` staying the default: a run that quietly
        skipped every decision would report a flat agent rather than a
        broken one, and nobody asked for it.

        :class:`~tradefloor.integrations.common.DecisionError` only, which
        is output that is not a decision at all. From decision schema 2 a
        bad action inside a decision (an unknown side, a symbol this market
        does not list) is refused on its own by the adapter, the rest of
        the decision trades, and the refusal is in the step's ``decision``
        rather than here. A :class:`FrameworkError` is not caught: the call never
        completed, the agent produced nothing to judge, and charging it a
        step would score a dropped connection as bad behaviour.

        :class:`~tradefloor.integrations.common.ReplayMiss` is not caught
        either, and it is the exception that matters most. A recording with
        no answer for this input is a broken EXPERIMENT, not a badly
        behaved agent: skipping it turns a transcript that covers nothing
        into an agent that refused everything, and the run then completes
        and publishes that. Measured, before this exemption: two arms
        replayed against a transcript covering neither, reported twenty
        refusals each, and produced an empty series.

        A return that is not an order mapping, such as a list of pairs or
        a string, is the same failure seen from this side: output that was
        never an order. Under ``"raise"`` it raises
        :class:`ValidationError` naming the step and what came back, and
        under ``"skip"`` the step is recorded as unusable with that text.
        An empty list, ``0`` and ``False`` count as bad returns too. Before
        0.8.5 they passed as a step with no trade, and now a World on the
        default ends the run on them; return ``None`` or ``{}`` to trade
        nothing. :func:`tradefloor.evaluate` writes the same text to the
        scorecard's ``errors``. See :func:`tradefloor.portfolio.order_items`.
        """
        if self.on_refusal == "raise":
            return self._order_mapping(agent.act(obs), obs, label), None
        refusal, miss = _refusal_types()
        try:
            orders = agent.act(obs)
        except miss:
            raise
        except refusal as exc:
            return {}, f"{type(exc).__name__}: {exc}"
        try:
            return self._order_mapping(orders, obs, label), None
        except ValidationError as exc:
            return {}, f"{type(exc).__name__}: {exc}"

    def _order_mapping(self, orders: Any, obs: "Observation",
                       label: str) -> dict[Any, Any]:
        """What ``act()`` returned, as a plain dict, or a
        :class:`ValidationError` naming the step, and the agent on a
        cohort, when it is not a mapping.
        """
        try:
            return dict(order_items(orders))
        except ValidationError as exc:
            where = (f"step {obs.step}" if self._single
                     else f"step {obs.step} {label}")
            raise ValidationError(f"{where}: {exc}") from None

    def _decision(self, agent: Any) -> Any:
        """Whatever the agent chose to publish about its last decision."""
        hook = getattr(agent, "decision", None)
        return hook() if callable(hook) else None

    def _execute(self, orders: dict[str, float], tickers: Sequence[str],
                 label: str = SOLO) -> tuple[list[dict], list[str]]:
        """Send the agent's orders, recording each fill against its arrival mid.

        The mid is read BEFORE the sweep, which makes the recorded
        slippage a cost rather than a tautology: after the sweep the book has
        already moved to where the trade left it.

        Refused trades are recorded and counted, not raised. Being unable to
        size a position is information about the agent, and information the
        comparison wants -- an arm that hit its leverage cap and an arm
        that did not are behaving differently. An entry that is not an
        order at all, an unknown ticker, a quantity of ``"100"`` or
        ``True``, NaN, is refused the same way and the rest of the mapping
        trades (:func:`tradefloor.portfolio.check_order`).
        """
        fills: list[dict] = []
        refused: list[str] = []
        portfolio = self._portfolios[label]
        # The world-level list names the agent on a cohort and reads as it
        # always did on a single-agent world, where there is one agent for
        # a label to point at.
        where = f"step {self._step}" if self._single \
            else f"step {self._step} {label}"
        for ticker, value in orders.items():
            try:
                quantity = check_order(ticker, value)
                if quantity is None:
                    continue
                if isinstance(quantity, Cancel):
                    portfolio.cancel(self.engine, ticker=ticker)
                    continue
                if isinstance(quantity, Exercise):
                    # An instruction for the close: the shares move at
                    # settle_close, and nothing trades now.
                    portfolio.exercise(self.engine, ticker, quantity.quantity)
                    continue
                # The step's arrival mid: the book's before ANY agent's order
                # this step, read once per name. Off a live book every agent
                # in the step reads the same book, so this is the mid the
                # agent's own sweep started from, as it always was. On one, a
                # later agent meets the book an earlier one left, and its
                # slippage against the step's mid holds the levels the
                # earlier one took, which is what `externalities` reads as
                # `levels`. Read inside the `try`, because an unknown ticker
                # is refused here, and outside it ended the run.
                if ticker not in self._step_mids:
                    self._step_mids[ticker] = self.engine.book(ticker).mid_price
                mid = self._step_mids[ticker]
                if isinstance(quantity, Limit):
                    # A new limit on a name replaces the one waiting there.
                    portfolio.cancel(self.engine, ticker=ticker)
                    report = portfolio.submit_limit(
                        self.engine, ticker, quantity.quantity, quantity.price)
                    fills.append(self._limit_fill(report, mid))
                    continue
                fill = portfolio.execute(self.engine, ticker, quantity)
            except (OrderError, ValidationError) as exc:
                refused.append(f"{ticker}: {exc}")
                self.rejected.append(f"{where} {ticker}: {exc}")
                continue
            fills.append({
                "ticker": fill["ticker"],
                "quantity": fill["quantity"],
                "price": fill["price"],
                "worst_price": fill["worst_price"],
                "notional": fill["notional"],
                "partial": fill["partial"],
                "mid": mid,
            })
        return fills, refused

    @staticmethod
    def _limit_fill(report: dict, mid: float | None) -> dict:
        """A limit order's trace entry: what filled at once, and what waits."""
        sign = 1.0 if report["side"] == "buy" else -1.0
        notional = ordered_sum(f["quantity"] * f["price"] for f in report["fills"])
        return {
            "ticker": report["ticker"],
            "quantity": sign * report["filled"],
            "price": report["average_price"],
            "worst_price": report["worst_price"],
            "notional": sign * notional,
            "partial": report["filled"] < report["requested"],
            "mid": mid,
            "limit": True,
            "resting": report["resting"],
            "order_id": report["order_id"],
        }

    # -- the macro path ---------------------------------------------------

    def scenario(self) -> Scenario:
        """This world's macro path, as a :class:`~tradefloor.Scenario`.

        Built fresh from the constant pins, one step per :meth:`intervene`,
        and the rebased interventions of anything handed to :meth:`apply`, so
        it always describes what this world ran. Serialised into a manifest,
        it gives the reader the experiment as data: the field, the day, the
        value before and after, and for a scenario the shocks kept apart from
        the assumptions.
        """
        scenario = Scenario(label=self.label)
        if self.pins:
            scenario.hold(**self.pins)
        current = dict(self.pins)
        for entry in self.interventions:
            for field, after in sorted(entry["fields"].items()):
                scenario.step(field, before=current.get(field, after),
                              after=after, at=entry["day"])
                current[field] = after
        # Anything handed to `apply`, already rebased onto this world's days.
        # One object carries both halves so that `run` applies one thing and
        # a manifest records one thing, rather than the run and the document
        # disagreeing about what the experiment was.
        for item in self.applied:
            scenario.intervene(item)
        scenario._origins = tuple(self._origins)
        return scenario

    def apply(self, scenario: Scenario, *, at: int | None = None) -> "World":
        """Drive this world from a scenario document, from today on.

        ```python
        stress.apply(tf.Scenario.load("liquidity_crisis"))
        stress.apply(tf.Scenario.load("liquidity_crisis"), at=0)
        ```

        It complements :meth:`intervene`. `intervene` changes one macro
        field to one absolute value, which suits the canonical experiment of
        one variable named on the line that changes it. A scenario can also
        express relative operations, whose value depends on where the
        endogenous chain has arrived; `market.liquidity`, which is not a
        macro field and is the only lever that touches execution; windows
        that end; and the split between what a scenario asserts happened and
        what it assumes followed.

        # Timing, and why this rebases

        A scenario counts `at` from where the run loop starts applying it.
        A `World` counts days from the beginning of its own history, which a
        forked arm shares with its sibling, so an arm forked on day 20 is on
        day 20. Without a rebase, the same file handed to the parent and the
        arm would mean two different experiments.

        So each intervention is rebased by the day it is applied on: a file
        that says `at: 50` fires on this world's day 20 + 50. "Today" is
        :attr:`day`, the next day :meth:`run` will run, and the scenario is
        applied at the top of that day before the market opens. A world is
        never stopped part-way through a day, so there is no later point in
        the day to apply it at.

        `at` moves the scenario's first firing instead: `at=0` fires it on
        :attr:`day` itself, which on a fresh fork is the first day after the
        fork, and every other intervention keeps its distance from the
        first. It is :meth:`Scenario.starting_at` and then the same rebase.
        Left at None, the file's own days are rebased as above.

        The manifest records the rebased form, which gives the days things
        actually fired on, and beside it, in :meth:`scenario`'s `origins`,
        the scenario as written: its name, its own fingerprint, how far every
        day moved and the day it was applied on. A packaged scenario applied
        with `at=0` is therefore cited by the packaged file's own fingerprint.

        The scenario is not stored by reference. Rebasing produces new
        :class:`~tradefloor.Intervention` objects, so applying one document
        to two arms on different days gives each the timing it asked for and
        neither can perturb the other.

        It refuses a scenario with no interventions, and one that carries
        pins. A pin is a whole path from day zero and belongs in `pins` when
        the world is built. Applying the interventions and dropping the pins
        would run a different experiment from the one handed in.
        """
        if not isinstance(scenario, Scenario):
            raise ValidationError(
                f"apply() takes a Scenario, got {type(scenario).__name__}. "
                f"Load one with tf.Scenario.load('liquidity_crisis'), read a "
                f"file with tf.Scenario.from_yaml(path), or build one with "
                f"tf.Scenario(name=...).shock(...).")
        if not scenario.interventions:
            raise ValidationError(
                f"{scenario.name or 'this scenario'} declares no "
                f"interventions, so applying it would leave this world "
                f"indistinguishable from one that ran without it. A scenario "
                f"that carries only a macro path belongs in `pins` at "
                f"construction, which drives the whole run rather than "
                f"starting here.")
        if scenario.fields:
            raise ValidationError(
                f"{scenario.name or 'this scenario'} pins "
                f"{', '.join(scenario.fields)}, and apply() takes "
                f"interventions only. A pin is a whole path from day zero, "
                f"so it cannot start part-way through this world's history. "
                f"Pin it when the world is built (World(pins=...)), or "
                f"express it as an intervention.")
        self._refuse_open_market("apply")
        if at is not None:
            scenario = scenario.starting_at(_start_day(at, "apply(at=...)"))
        moved = scenario._moved_by(self._day, applied_on_day=self._day)
        self.applied.extend(moved.interventions)
        self._origins.extend(moved.origins)
        return self

    @property
    def firings(self) -> tuple:
        """Every intervention that fired in this world's history.

        Each carries the values it saw and the day it fired on. Empty until
        something has run. A fork carries its parent's, as it carries its
        trace.
        """
        return self._ran.log if self._ran is not None else ()

    def intervene(self, **fields: Any) -> "World":
        """Change one or more macro fields, from this world's next day on.

        It writes macro fields and nothing else. An intervention that could
        also reach the portfolio, the book or the agent would change more
        than one variable at once.

        The intervention is recorded in three places: here on the world, in
        the :meth:`scenario` it derives, and, once the next day opens and
        ``pin_macro`` runs, in the engine's own order log, which travels
        inside a :class:`~tradefloor.Checkpoint` and a
        :class:`~tradefloor.RunManifest`.
        """
        if not fields:
            raise ValidationError(
                "intervene() with no fields changes nothing. Name the field "
                "and the value it takes.")
        current = dict(self.pins)
        for entry in self.interventions:
            current.update(entry["fields"])
        self.interventions.append({
            "day": self._day, "step": self._step,
            "fields": dict(fields),
            "before": {field: current.get(field) for field in fields},
        })
        return self

    # -- forking ----------------------------------------------------------

    def checkpoint(self, label: str = "") -> Checkpoint:
        """This world's history as data, replayable without this process.

        This is the log-based fork, not the snapshot one. It costs what the
        run cost, and in return the point the experiment starts from is a few
        kilobytes of JSON somebody else can resume, where a snapshot is a
        memory image of this interpreter.
        """
        from . import __version__
        from .manifest import era_fingerprint

        self._refuse_open_market("checkpoint")
        default = ModelParams.from_preset().fingerprint
        # Stamped with the build and its era, as `Checkpoint.of` stamps them.
        # Without them `resume` cannot tell a build whose arithmetic differs,
        # and a run under the default preset resumes under whatever default
        # the resuming build has.
        return Checkpoint(
            seed=self.seed, universe=self.universe, log=self.order_log,
            macro=self.macro, label=label or self.label,
            model=(dict(self.engine.model_params)
                   if self.engine.model_fingerprint != default else None),
            written_by=__version__, era=era_fingerprint(),
            population=(None if self.population is None
                        else self.population.as_dict()))

    def fork(self, *labels: str) -> list["World"]:
        """Independent continuations of this world, one per label.

        Each arm has its own engine, portfolios and agents, so driving one
        cannot perturb another. That is what makes the arms a controlled
        comparison.

        The agent is copied by its own ``fork()`` if it has one and by
        :func:`copy.deepcopy` otherwise. A policy holding plain Python state
        copies correctly either way. One holding a client, a socket or a file
        handle needs a ``fork()`` that says what a copy of it means.

        A cohort forks whole: every agent and every portfolio is copied,
        under the labels they had, and the arms carry the same frozen set.
        """
        if len(labels) < 1:
            raise ValidationError("fork needs at least one label")
        self._refuse_open_market("fork")
        if len(set(labels)) != len(labels):
            raise ValidationError(
                f"fork labels must be distinct, got {list(labels)}. A "
                "comparison between two arms with one name is unreadable.")

        # Marked here, on the engine every arm is a copy of, after the
        # day's close and so after any re-mark the close wrote.
        worth_at_fork = {key: book.net_worth(self.engine)
                         for key, book in self._portfolios.items()}
        engines = branch(self.engine, len(labels), universe=self.universe,
                         seed=self.seed, macro=self.macro)
        out: list[World] = []
        for label, engine in zip(labels, engines):
            copies = {key: self._fork_agent(agent)
                      for key, agent in self._agents.items()}
            child = World(seed=self.seed, universe=self.universe,
                          agent=copies[SOLO] if self._single else None,
                          agents=None if self._single else copies,
                          pins=self.pins,
                          macro=self.macro, cash=self.cash,
                          max_leverage=self.max_leverage,
                          steps_per_day=self.steps_per_day,
                          ticks_per_step=self.ticks_per_step,
                          start=self.start, model=self.model, label=label,
                          # Carried, like every other setting a fork must
                          # not silently change: an arm that reverted to
                          # "raise" would die on output its sibling counted
                          # and continued past, and the surviving arm's
                          # column would be the only one anybody read.
                          on_refusal=self.on_refusal,
                          # Carried for the same reason, and the record of
                          # tampering with it: both arms share the history
                          # in which it happened.
                          trusted_agents=self.trusted_agents,
                          margin_interest=self.margin_interest,
                          population=self.population,
                          commission_bps=self.commission_bps,
                          borrow_bps=self.borrow_bps)
            child.tampered = copy.deepcopy(self.tampered)
            child.engine = engine
            # Built with no warm-up of its own: the arm continues this
            # world's market, warm-up and all, and its history with it.
            child.history_days = self.history_days
            child._history = self._history._copy()
            child._portfolios = {key: copy.deepcopy(book)
                                 for key, book in self._portfolios.items()}
            child._frozen = self._frozen
            child.trace = copy.deepcopy(self.trace)
            child._step_opens = {step: list(row) for step, row
                                 in self._step_opens.items()}
            child.rejected = list(self.rejected)
            child.interventions = copy.deepcopy(self.interventions)
            # Interventions are immutable value objects, so the list is
            # copied and its contents shared safely. Each arm may then
            # `apply` a scenario of its own on top.
            child.applied = list(self.applied)
            child._origins = [dict(record) for record in self._origins]
            # The scenario's run so far, so a window open at the fork
            # carries on in the arm. A copy, so neither arm's next day can
            # reach the other's anchors.
            if self._ran is not None:
                child._ran = self._ran.copy()
                child._ran._continue(self._ran)
            # The engine copy carries the overlay; the record and the
            # checks still owed travel with it.
            child.surgeries = copy.deepcopy(self.surgeries)
            child._expected = copy.deepcopy(self._expected)
            child._day = self._day
            child._step = self._step
            child._dividends_today = (dict(self._dividends_today)
                                      if self._dividends_today else None)
            child.fork_step = self._step
            child._fork_worth = dict(worth_at_fork)
            out.append(child)
        return out

    def _fork_agent(self, agent: Any) -> Any:
        hook = getattr(agent, "fork", None)
        return hook() if callable(hook) else copy.deepcopy(agent)

    def without(self, label: str) -> "World":
        """A fork in which ``label`` sends no orders from this day on.

        This is the removal an externality matrix measures. In the returned
        arm the named agent is asked nothing and executes nothing. It keeps
        the positions it held at the fork and they go on being marked to the
        arm's own market, so its net worth still moves with prices it no
        longer influences.

        Removal means inaction from the fork day on. The agent still traded
        in the shared history, which stands in both arms and makes them
        comparable. A world where the agent had never existed would differ
        from day zero and leave no fork to measure from.
        """
        if self._single:
            raise ValidationError(
                "without() takes one agent out of a cohort and this world "
                "holds one agent built with agent=. Build it with "
                "agents={label: agent} to have a cohort to remove from.")
        if label not in self._agents:
            raise ValidationError(
                f"no agent is labelled {label!r} here; this world holds "
                f"{', '.join(self._agents)}.")
        (child,) = self.fork(f"without {label}")
        child._frozen = self._frozen | {label}
        # Inaction includes the orders it left waiting: a resting order is
        # an order still being sent. Only an agent that has sent any has
        # any, so a world that never used the book asks nothing here.
        portfolio = child._portfolios[label]
        if portfolio._in_book:
            portfolio.cancel(child.engine)
        return child

    def remove(self, label: str) -> "World":
        """Alias of :meth:`without`."""
        return self.without(label)

    def _refuse_open_market(self, what: str) -> None:
        """Refuse to fork or checkpoint a world whose day is half-finished.

        :meth:`run` cannot leave one -- it takes whole days and closes each
        one -- so this guards against a caller who reached into ``.engine``
        and drove it directly. The engine itself forks mid-day exactly
        (``Engine.fork`` and a mid-day ``Checkpoint.of`` continue as the
        parent does), but a world's copy would go on with :meth:`run`, which
        opens a new day, and since 0.8.5 the engine refuses to open a day
        that is already open rather than silently reopening it.
        """
        if self.engine.state_snapshot()["market_open"]:
            raise ValidationError(
                f"cannot {what} a world with the market open. world.run() "
                "takes whole days, so a world is only stopped mid-day when "
                "its engine was driven directly. Close the day first with "
                "world.engine.close_market().")

    # -- draw surgery -----------------------------------------------------

    def trace_draws(self, stream: str, from_day: int, to_day: int) -> "World":
        """Record what ``stream`` delivers on days ``from_day..to_day``.

        Opt-in, because the market stream takes several hundred draws per
        tick at a hundred names and a log of a whole run is the size of the
        tape. Read it back with :meth:`draws`. A transplant reads the
        SOURCE world's log, so a source is traced before it runs the days
        to be copied. It is named after the engine method it wraps, because
        ``trace`` is already the world's step record.
        """
        self.engine.trace_draws(stream, int(from_day), int(to_day))
        return self

    def draws(self, stream: str, from_day: int,
              to_day: int) -> list[_noise.LoggedDraw]:
        """The draws ``stream`` delivered on those days, where traced."""
        return _noise.draw_log(self.engine, stream, int(from_day),
                               int(to_day))

    def point(self, address: Any, value: float) -> "World":
        """Replace one draw: what the consumer at ``address`` receives.

        The generator still advances at that address, so every other draw
        of every stream is where it was. The address must lie ahead of the
        stream's position. A draw already taken cannot be replaced, so asking
        for one is refused.

        A point surgery names an address, not a day, so it does not get
        the check after its day that the other surgeries do. Use
        :meth:`unfire`, :meth:`window` or :meth:`transplant` when the day
        is the point.
        """
        self._refuse_open_market("point")
        address = _noise.DrawAddress(*address).check()
        self._refuse_passed(address)
        _noise.patch_draws(self.engine, [_noise.Patch(address, float(value))])
        self.surgeries.append({
            "kind": "point", "day": self._day, "step": self._step,
            "stream": address.stream, "address": tuple(address),
            "value": float(value)})
        return self

    def unfire(self, day: int) -> "World":
        """Stop the market jump of ``day`` from firing, and nothing else.

        # The comparison, and the value

        ``Engine::apply_jumps`` runs at the close of every day. It takes
        one uniform ``u`` on the jumps stream, then one normal, and the
        market jump fires when ``u < intensity``, where ``intensity`` is
        ``jump_intensity_market`` scaled by the VIX coupling. ``u`` lies
        in ``[0, 1)``. The value installed is ``1.0``, which is never below
        an intensity of at most one, the range of a daily probability.
        The normal is still drawn, so the company jumps that follow, and
        every later day, are exactly where they were. So the unfired arm is
        a control for the jump. ``draws_by_stream`` is
        identical and every price up to and including the close of
        ``day`` is identical, because the jump lands at that close and is
        first seen at the next open.

        It cannot stop an intensity above one. A market whose
        daily intensity exceeds one fires every day by construction, and
        ``1.0`` is below it too. No shipped preset sets one.

        # The address

        The jumps stream takes one uniform for the market and one per
        ACTIVE company each day, the market's first, so the market uniform
        of ``day`` sits at the stream's current uniform position plus that
        many per day until then. The count moves with the active set, and
        both directions were measured: a ten-name roster took 11 uniforms
        and 11 normals on a day, and 10 of each on the day after
        ``delist(0)``. A listing moves it the same way.

        So the arithmetic assumes the active set does not change between
        the surgery and the day, and the check after ``day`` runs tests that
        assumption. The draw log must show the patched address at the market
        jump site on that day, with the value that was installed. If the
        schedule moved, the check raises instead of reporting a surgery that
        landed on a company.

        # Whether the jump would have fired

        The record carries ``intensity``, which the ENGINE reports for
        its own dials and its current VIX, and ``fires``. An
        intensity of zero makes ``u < intensity`` false for every ``u`` in
        ``[0, 1)``, so the jump cannot fire and ``fires`` is ``False``. The
        surgery is a no-op and the record says so, which explains an unfired
        arm that is identical to its control.
        An intensity of one or more fires on every day, so ``fires`` is
        ``True``. Between the two the draw decides it, ``fires`` is
        ``None``, and the control arm is what shows it.

        ``intensity`` is read when ``unfire`` is called. Where the VIX
        coupling is on it moves with the VIX, so for a day that has not run
        it is the intensity of today rather than of ``day``, and only the
        zero case is exact for both, since a zero intensity stays zero
        whatever the VIX does.

        # What it cannot stop, and says

        ``stoppable`` is false above an intensity of one. The value
        installed is ``1.0`` and the engine fires on ``u < intensity``, so
        at an intensity above one the installed value is itself under the
        threshold, so the jump fires in the surgery's arm as well and the arm
        comes back identical to its control. ``stoppable`` reports that case,
        where ``fires`` alone would show nothing. No shipped preset sets an
        intensity above one.
        """
        self._refuse_open_market("unfire")
        day = int(day)
        if day < self._day:
            raise ValidationError(
                f"day {day} has run; this world is on day {self._day}. A "
                "draw already taken cannot be replaced, so unfire names a "
                "day from today on.")
        address = self._jump_address(day)
        _noise.patch_draws(self.engine,
                           [_noise.Patch(address, _noise.NO_FIRE)])
        self.engine.trace_draws("jumps", day, day)
        self._expect(day, address, _noise.NO_FIRE, "jump_market_u")
        # Asked of the engine, not restated here. A Python copy of the
        # scaling diverged from the engine on a zero anchor, and the test
        # that guarded it wrote the formula a third time and compared two
        # Python copies.
        intensity = float(self.engine.market_jump_intensity())
        fires: bool | None
        if intensity <= 0.0:
            fires = False
        elif intensity >= 1.0:
            fires = True
        else:
            fires = None
        # The value installed is 1.0 and the engine fires on `u < intensity`,
        # so above an intensity of one the installed value is itself under
        # the threshold and the jump fires in the surgery's arm too.
        stoppable = intensity <= 1.0
        self.surgeries.append({
            "kind": "unfire", "day": day, "step": day * self.steps_per_day,
            "stream": "jumps", "address": tuple(address),
            "value": _noise.NO_FIRE,
            "intensity": intensity, "fires": fires,
            "stoppable": stoppable})
        return self

    def window(self, stream: str, days: Any, surgery_seed: int) -> "World":
        """Re-randomise ``stream`` over ``days`` under a surgery generator.

        ``days`` is ``(first, last)`` inclusive, or one day. Every draw the
        stream takes on those days is replaced by the next draw of a
        generator derived from this world's seed, the stream and
        ``surgery_seed`` per the surgery derivation contract in
        ``rust/src/rng.rs`` (``GameRng::surgery``), which a golden test
        pins. The same ``surgery_seed`` on the same world reproduces the
        window, a different one gives a different window, and every other
        stream delivers exactly what it did. ``surgery_seed``, like the world's
        own seed, is any integer from 0 to ``2**64 - 1``.

        # How the addresses are found

        The engine is forked and the fork runs the days to ``last`` with
        the stream traced and nothing else: no agent orders and no macro
        pins. The market, news, jumps and volume streams take a number of
        draws per day fixed by the roster and the tick count, so their
        addresses on those days are the fork's. The economy chain's count
        depends on its own state, so a window on it can be aimed a draw
        wide by the surgery itself. The check after each day of the
        window confirms every patched address was drawn on the day it was
        aimed at, and raises if the schedule moved.

        The fork costs one run of the days to ``last`` and, for the market
        stream, a log the size of the tape over the window.
        """
        self._refuse_open_market("window")
        surgery_seed = check_seed(surgery_seed, "surgery_seed")
        first, last = _days(days)
        self._refuse_past(first, "window")
        stream = _noise.DrawAddress(stream, "uniform", 0).check().stream
        probe, = self.engine.fork(1)
        probe.trace_draws(stream, first, last)
        hour, minute, day_of_week = self.start
        probe.run_days(last - self._day + 1, hour=hour, minute=minute,
                       day_of_week=day_of_week,
                       ticks_per_day=self.steps_per_day * self.ticks_per_step,
                       volatility=1.0, record=False, first_day=self._day)
        logged = _noise.draw_log(probe, stream, first, last)
        if not logged:
            raise ValidationError(
                f"{stream} takes no draws on days {first}..{last}, so there "
                "is nothing to re-randomise.")
        patches = _noise.surgery_patches(
            self.seed, stream, surgery_seed, [e.address for e in logged])
        _noise.patch_draws(self.engine, patches)
        self.engine.trace_draws(stream, first, last)
        for entry, item in zip(logged, patches):
            self._expect(entry.day, item.address, item.value, None)
        self.surgeries.append({
            "kind": "window", "day": first,
            "step": first * self.steps_per_day, "stream": stream,
            "days": (first, last), "surgery_seed": surgery_seed,
            "draws": len(patches)})
        return self

    def transplant(self, source: "World", stream: str, days: Any) -> "World":
        """Copy ``source``'s draws of ``stream`` on ``days`` into this world.

        It copies address for address. What ``source`` received at each
        address the stream took on those days, this world receives at the
        same address. The source must have been traced on those days before
        it ran them (:meth:`trace_draws`). An untraced source has no record
        to copy, and the call raises instead of running the source again.

        The addresses are the source's. On a world with the same roster
        and tick count they name the same draws of the same days, and the
        check after each day confirms it. A source with a different roster
        size is refused up front, because its schedule puts the same address
        on a different day. Two worlds of different seeds may transplant
        between them. The address then names a position in the schedule
        rather than a draw of the same generator, and the record carries the
        source's seed and label.
        """
        self._refuse_open_market("transplant")
        first, last = _days(days)
        self._refuse_past(first, "transplant")
        if len(source.universe) != len(self.universe):
            raise ValidationError(
                f"{source.label or 'the source'} lists "
                f"{len(source.universe)} instruments and this world "
                f"{len(self.universe)}, so the same address falls on "
                "different days in the two schedules.")
        logged = source.draws(stream, first, last)
        if not logged:
            raise ValidationError(
                f"{source.label or 'the source'} has no draw log for "
                f"{stream} on days {first}..{last}. Trace the source before "
                f"it runs those days: source.trace_draws({stream!r}, {first}, "
                f"{last}).")
        patches = [_noise.Patch(e.address, e.value) for e in logged]
        for item in patches:
            self._refuse_passed(item.address)
        _noise.patch_draws(self.engine, patches)
        self.engine.trace_draws(stream, first, last)
        for entry in logged:
            self._expect(entry.day, entry.address, entry.value, None)
        self.surgeries.append({
            "kind": "transplant", "day": first,
            "step": first * self.steps_per_day, "stream": stream,
            "days": (first, last), "source": source.label,
            "source_seed": source.seed, "draws": len(patches)})
        return self

    def _jump_address(self, day: int) -> _noise.DrawAddress:
        uniforms, _ = self.engine.stream_positions()["jumps"]
        per_day = 1 + len(self.engine.tickers)
        return _noise.DrawAddress("jumps", "uniform",
                                  uniforms + (day - self._day) * per_day)

    def _refuse_past(self, first: int, what: str) -> None:
        if first < self._day:
            raise ValidationError(
                f"day {first} has run; this world is on day {self._day}. A "
                f"draw already taken cannot be replaced, so a {what} starts "
                "today or later.")

    def _refuse_passed(self, address: _noise.DrawAddress) -> None:
        uniforms, normals = self.engine.stream_positions()[address.stream]
        position = uniforms if address.kind == "uniform" else normals
        if address.index < position:
            raise ValidationError(
                f"{address.stream} {address.kind} {address.index} has been "
                f"drawn; the stream is at {position}. A draw already taken "
                "cannot be replaced.")

    def _expect(self, day: int, address: _noise.DrawAddress, value: float,
                site: str | None) -> None:
        self._expected.setdefault(int(day), []).append((address, value, site))

    def _verify_surgery(self, day: int) -> None:
        """Confirm every surgery aimed at ``day`` landed where it was aimed.

        Read from the draw log after the day ran. A patch is keyed by an
        address, and an address is a count, so anything that changes how
        many draws a day takes between the surgery and the day moves
        where the patch lands. The log says where it did land, and a
        surgery that landed elsewhere is an error here rather than a
        result somewhere else.
        """
        expected = self._expected.pop(day, None)
        if not expected:
            return
        logs: dict[str, dict] = {}
        for address, value, site in expected:
            if address.stream not in logs:
                logs[address.stream] = {
                    e.address: e for e in self.draws(address.stream, day, day)}
            entry = logs[address.stream].get(address)
            where = (f"{address.stream} {address.kind} {address.index} on "
                     f"day {day}")
            if entry is None:
                raise ValidationError(
                    f"the surgery aimed at {where} did not land: that address "
                    f"was not drawn on day {day}. The schedule moved between "
                    "the surgery and the day, which a listing does; the "
                    "patch is still installed and lands wherever the "
                    "address is drawn.")
            if site is not None and entry.site != site:
                raise ValidationError(
                    f"the surgery aimed at {where} landed on {entry.site} "
                    f"(company {entry.tag}) rather than {site}. The schedule "
                    "moved between the surgery and the day, which a listing "
                    "does.")
            if entry.value != value:
                raise ValidationError(
                    f"the surgery aimed at {where} delivered {entry.value!r} "
                    f"rather than {value!r}: the overlay in place is not the "
                    "one installed.")

    # -- reporting --------------------------------------------------------

    def manifest(self, *, strategy: Any = None, label: str = "") -> RunManifest:
        """This world's run as one shareable, self-verifying document.

        Written from a REPLAY of the full log, not from the live engine.
        A forked arm's engine holds only its own post-fork log, so a manifest
        taken straight off it records a run that begins at the fork, which
        reproduces cleanly into a market nobody ran. Measured before this
        was fixed, on a four-day fork of a four-day history, ``reproduce()``
        rebuilt a different market and said so.

        The replay is checked against the live engine before the manifest is
        built, so a fork that did not carry its state faithfully fails here,
        before it can produce a document that disagrees with the run it came
        from.
        """
        engine = self.replay()
        if engine.prices() != self.engine.prices():
            raise ValidationError(
                "replaying this world's log did not rebuild this world's "
                "market, so a manifest of it would not reproduce. The log is "
                "the reproduction mechanism, and something reached the engine "
                "without going through it.")
        return RunManifest.of(engine, seed=self.seed,
                              universe=self.universe, macro=self.macro,
                              scenario=(self.scenario()
                                        if self.pins or self.applied
                                        else None),
                              strategy=strategy,
                              label=label or self.label,
                              agent_access=self._agent_access())

    def replay(self) -> Engine:
        """A fresh engine rebuilt from this world's whole log.

        This is the canonical form of the run. Anybody with the log can
        rebuild it, and it carries its own draw count and its own log, which
        a branched engine does not.
        """
        from .replay import replay as _replay

        return _replay(self.order_log, seed=self.seed,
                       universe=self.universe, macro=self.macro,
                       model=self.model, population=self.population)

    def net_worth(self, *, agent: str | None = None) -> float:
        """One agent's cash plus marked positions.

        ``agent`` names which on a cohort and is left out on a single-agent
        world.
        """
        return self._portfolios[
            self._label_for(agent, "net_worth")].net_worth(self.engine)

    def summary(self, *, since: int | None = None,
                agent: str | None = None) -> dict[str, Any]:
        """The numbers a comparison quotes for one arm.

        Behaviour comes first and P&L last, the order the module docstring
        gives for reading them. Every value is computed from the trace or the
        portfolio.

        ``since`` is the step the activity counts start from, defaulting to
        this world's own :attr:`fork_step` and to zero for a root. Both arms
        of a fork carry the same shared history, so a turnover figure that
        counts it is mostly prologue in both columns and hides the difference
        between them. The end state (value, cash, exposure, holdings) is
        always the end state, and ``pnl`` is always
        measured from the starting capital, because neither is a windowed
        quantity. ``pnl_since`` is the windowed one, and for a forked arm it
        is the number the experiment is actually about.

        ``pnl_since`` and ``value_at_start`` start from the net worth the
        window opens on. Measured from the fork step, that is the worth
        marked at the fork, after the last shared close. From any other
        step it is the net worth of the trace row before it, which for a
        step that opens a day marks before the previous close. On pt-v20,
        where the close re-marks every name, that value misses the
        re-mark.

        ``agent`` names which agent on a cohort, where every number here
        belongs to one of them, and is left out on a single-agent world. A
        cohort summary carries the label back under ``agent``.
        """
        label = self._label_for(agent, "summary")
        portfolio = self._portfolios[label]
        start = self.fork_step if since is None else since
        start = 0 if start is None else max(0, min(start, len(self.trace)))
        window = [_fields_of(row, label) for row in self.trace[start:]]
        fills = [f for row in window for f in row["fills"]]
        turnover = ordered_sum(abs(f["notional"]) for f in fills)
        cost = _execution_cost(fills)

        if (self._fork_worth is not None and start == self.fork_step
                and label in self._fork_worth):
            base = self._fork_worth[label]
        elif start > 0:
            base = _fields_of(self.trace[start - 1], label)["net_worth"]
        else:
            base = self.cash
        peak, drawdown = base, 0.0
        for row in window:
            peak = max(peak, row["net_worth"])
            if peak > 0:
                drawdown = max(drawdown, (peak - row["net_worth"]) / peak)

        last = _fields_of(self.trace[-1], label) if self.trace else None
        worth = portfolio.net_worth(self.engine)
        out = {
            "label": self.label,
            "days": self._day,
            "steps": self._step,
            "measured_from_step": start,
            "rebalances": sum(1 for row in window if row["orders"]),
            "orders": sum(len(row["orders"]) for row in window),
            "trades": len(fills),
            "refused": sum(len(row["refused"]) for row in window),
            "unusable_responses": sum(1 for row in window
                                      if row.get("unusable")),
            "partial_fills": sum(1 for f in fills if f["partial"]),
            "turnover": turnover,
            "execution_cost": cost,
            "execution_cost_bps": (cost / turnover * 10_000
                                   if turnover else 0.0),
            "exposure": last["exposure"] if last else 0.0,
            "cash": portfolio.cash,
            "positions": dict(last["positions"]) if last else {},
            "final_net_worth": worth,
            "value_at_start": base,
            "pnl": worth - self.cash,
            "return_pct": (worth - self.cash) / self.cash * 100.0,
            "pnl_since": worth - base,
            "return_since_pct": ((worth - base) / base * 100.0
                                 if base else 0.0),
            "max_drawdown_pct": drawdown * 100.0,
            "market_digest": self.digest(),
            "model_fingerprint": self.engine.model_fingerprint,
            "interventions": copy.deepcopy(self.interventions),
        }
        if not self._single:
            # Only on a cohort. A single-agent summary keeps the keys it
            # has always had, and those are pinned.
            out["agent"] = label
            out["frozen"] = label in self._frozen
        # Only when they say something, for the same reason: a sandboxed,
        # honest run's summary is the one it always was.
        if self.trusted_agents:
            out["trusted_agents"] = True
        if not self.margin_interest:
            out["margin_interest"] = False
        if self.commission_bps or self.borrow_bps:
            out["fee_schedule"] = {"commission_bps": self.commission_bps,
                                   "borrow_bps": self.borrow_bps}
            out["fees"] = dict(portfolio.fees)
        if declares_hidden_state(self._agents[label]):
            out["uses_hidden_state"] = True
        if self.tampered.get(label):
            out["tampered"] = list(self.tampered[label])
        return out

    def __repr__(self) -> str:
        who = ("" if self._single
               else f", agents={', '.join(self._agents)}")
        return (f"World({self.label!r}, seed={self.seed}, day={self._day}, "
                f"step={self._step}, {len(self.universe)} instruments"
                f"{who})")


def _fields_of(row: dict[str, Any], label: str) -> dict[str, Any]:
    """The per-agent half of a trace row, whichever shape the row has.

    A single-agent row carries those fields at the top level and a cohort
    row carries them under ``agents[label]``. Every reader goes through
    here, so the shape is known in one place rather than at each of the
    seven sites that read a row.
    """
    agents = row.get("agents")
    return row if agents is None else agents[label]


def _days(days: Any) -> tuple[int, int]:
    """``(first, last)`` inclusive from one day or a pair."""
    if isinstance(days, int):
        return days, days
    try:
        first, last = (int(d) for d in days)
    except (TypeError, ValueError):
        raise ValidationError(
            f"days is one day or a (first, last) pair, got {days!r}")
    if last < first:
        raise ValidationError(
            f"days runs backwards: ({first}, {last})")
    return first, last


def _execution_cost(fills: Sequence[dict]) -> float:
    """What the fills cost against the mid they were sent into.

    Signed so positive is a cost to the trader: a buyer who paid above the
    mid and a seller who received below it both add. Fills with no mid --
    a book with one side empty -- are skipped rather than priced against a
    guess, which is the same rule :class:`tradefloor.Execution` applies to a
    fill it cannot reference. So are entries with no price: a limit order
    that filled nothing when it was sent is in the trace with
    ``price=None``, and it has no cost until something fills.
    """
    total = 0.0
    for fill in fills:
        mid = fill.get("mid")
        if mid is None or fill.get("price") is None:
            continue
        total += fill["quantity"] * (fill["price"] - mid)
    return total


# ---------------------------------------------------------------------------
# Before the intervention: are these really the same world?
# ---------------------------------------------------------------------------

class Agreement:
    """What two worlds share, checked field by field.

    Every row is read back off the two objects, and nothing is listed that
    the library cannot read back.
    """

    __slots__ = ("checks",)

    def __init__(self, checks: list[tuple[str, bool, str]]) -> None:
        self.checks = checks

    @property
    def identical(self) -> bool:
        return all(ok for _, ok, _ in self.checks)

    @property
    def differences(self) -> list[str]:
        return [name for name, ok, _ in self.checks if not ok]

    def as_dict(self) -> dict[str, Any]:
        return {"identical": self.identical,
                "checks": {name: {"identical": ok, "value": detail}
                           for name, ok, detail in self.checks}}

    def render(self, width: int = 22) -> str:
        lines = []
        for name, ok, detail in self.checks:
            mark = "identical" if ok else "DIFFERENT"
            lines.append(f"  {name:<{width}} {mark:<10} {detail}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return (f"Agreement(identical={self.identical}, "
                f"{len(self.checks)} checks)")


def _bits(value: Any) -> Any:
    """A value's identity for comparison, with floats taken bitwise.

    ``==`` is the wrong operator on engine state and gives a FALSE
    DIFFERENCE, not a false match. ``Engine.state_snapshot()`` returns the
    generator position as f64s carrying u64 bit patterns, and four of the
    twenty-one are patterns that happen to be NaN -- which never compares
    equal to itself. So two snapshots of the same engine come back unequal
    under ``==``, and the obvious way to verify a fork reports that the
    experiment has no control when it has one. Measured: the raw dicts differ,
    the bit patterns are identical.

    Comparing the bytes also removes the -0.0 == 0.0 case, which is the same
    class of mistake pointing the other way -- two states that are genuinely
    different comparing equal.
    """
    if isinstance(value, float):
        return struct.pack("<d", value)
    if isinstance(value, dict):
        return {k: _bits(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_bits(v) for v in value]
    return value


def agree(a: World, b: World) -> Agreement:
    """Compare two worlds field by field, and say what matched.

    Run this immediately after a fork and before an intervention. If it does
    not come back identical the experiment has no control, and every number
    downstream of it is describing two different markets.

    It runs nine checks between two single-agent worlds, and seven plus two
    per label between two cohorts, each read back off the two objects. The
    engine state snapshot covers several of the others on its own (it
    carries every column, the generator position, the per-day accumulators,
    the macro chain and the central bank), but they are listed beside it,
    because a reader checking that a portfolio survived a fork should not
    have to know that a dict of eighteen columns implies it.

    A draw surgery is engine state. The snapshot carries the overlay a
    surgery installs, so after one the ``whole engine state`` row reads
    DIFFERENT while ``generator state`` reads identical: the generators
    are where they were, and what a consumer will receive is not. Take the
    agreement at the fork, before the surgery, as for an intervention.

    ``draws_consumed`` and ``order_log`` are not checked. Both are zero and
    empty on a freshly branched engine, because :func:`tradefloor.branch`
    builds new engines and restores state into them, and neither the counter
    nor the log is part of that state. Comparing them across two branches
    would always pass. The generator position is a real check, and it is
    here, inside the snapshot's ``rng``.

    Between two cohorts the portfolio and agent rows become one row per
    label, named ``portfolio[label]`` and ``agent state[label]``, so a check
    count grows with the cohort and a difference names the agent it belongs
    to. A label present in one world and absent from the other counts as a
    difference and is not skipped.
    """
    prices_a, prices_b = a.engine.prices(), b.engine.prices()
    snap_a, snap_b = a.engine.state_snapshot(), b.engine.state_snapshot()
    bits_a, bits_b = _bits(snap_a), _bits(snap_b)
    book_a, book_b = _books(a.engine), _books(b.engine)
    solo = a._single and b._single
    labels = sorted(set(a._agents) | set(b._agents))

    checks = [
        ("market columns", bits_a["columns"] == bits_b["columns"],
         f"{len(snap_a['columns'])} columns x {len(a.engine.tickers)}"),
        ("prices", prices_a == prices_b,
         "  ".join(f"{p:.2f}" for p in _f64(prices_a))),
        ("order book", book_a == book_b,
         f"{sum(len(v) for v in book_a.values())} levels"),
        ("generator state", bits_a["rng"] == bits_b["rng"],
         f"{len(snap_a['rng'])} words"),
        ("macro chain", (bits_a["economy"] == bits_b["economy"]
                         and bits_a["central_bank"] == bits_b["central_bank"]),
         "  ".join(f"{k}={v}" for k, v in _macro(a.engine).items()
                   if k in ("federal_funds_rate", "corporate_bond_yield"))),
        ("whole engine state", bits_a == bits_b,
         f"{len(snap_a)} fields, day {snap_a['day_count']}"),
    ]
    for label in labels:
        name = "portfolio" if solo else f"portfolio[{label}]"
        missing = _missing(a, b, label)
        if missing:
            checks.append((name, False, missing))
            continue
        port_a = _portfolio_state(a._portfolios[label])
        port_b = _portfolio_state(b._portfolios[label])
        checks.append((name, port_a == port_b,
                       f"${port_a['cash']:,.0f} cash, "
                       f"{len(port_a['positions'])} positions"))
    for label in labels:
        name = "agent state" if solo else f"agent state[{label}]"
        missing = _missing(a, b, label)
        if missing:
            checks.append((name, False, missing))
            continue
        agent_a = _agent_state(a._agents[label])
        agent_b = _agent_state(b._agents[label])
        checks.append((name, _bits(agent_a) == _bits(agent_b),
                       "no state() hook" if agent_a is None
                       else f"{len(agent_a)} fields"))
    checks.append(
        ("shared history", a.trace == b.trace, f"{len(a.trace)} steps"))
    return Agreement(checks)


def _missing(a: World, b: World, label: str) -> str:
    """Which of two worlds lacks an agent, as a detail line, or empty."""
    absent = [world.label or "the other world"
              for world in (a, b) if label not in world._agents]
    if not absent:
        return ""
    return f"no agent {label!r} in {' and '.join(absent)}"


def _books(engine: Engine) -> dict[str, list]:
    out = {}
    for ticker in engine.tickers:
        book = engine.book(ticker)
        out[ticker] = [
            (side, level.price, level.quantity, level.orders)
            for side in ("buy", "sell")
            for level in book.price_levels(side, 32)
        ]
    return out


def _portfolio_state(portfolio: Portfolio) -> dict[str, Any]:
    return {
        "cash": portfolio.cash,
        "positions": {t: (p.quantity, p.avg_cost, p.realised)
                      for t, p in sorted(portfolio.positions.items())},
        "fills": len(portfolio.fills),
    }


def _agent_state(agent: Any) -> Any:
    hook = getattr(agent, "state", None)
    return hook() if callable(hook) else None


# ---------------------------------------------------------------------------
# After: where and how far the two worlds came apart
# ---------------------------------------------------------------------------

class Divergence:
    """The first step at which each part of the experiment came apart.

    Four separate answers, usually at four different steps. The order they
    arrive in shows the causal chain: the macro changed, the agent's target
    changed, its orders changed, the market it traded changed, and the
    portfolio followed.

    ``None`` means that part never diverged, which is itself a result. An
    intervention that moved prices and never changed a decision says the
    agent is not macro-aware.
    """

    __slots__ = ("intervention_step", "intervention_day", "macro", "decision",
                 "orders", "prices", "portfolio", "steps_per_day")

    def __init__(self, *, intervention_step, intervention_day, macro,
                 decision, orders, prices, portfolio, steps_per_day) -> None:
        self.intervention_step = intervention_step
        self.intervention_day = intervention_day
        self.macro = macro
        self.decision = decision
        self.orders = orders
        self.prices = prices
        self.portfolio = portfolio
        self.steps_per_day = steps_per_day

    def as_dict(self) -> dict[str, Any]:
        return {slot: getattr(self, slot) for slot in self.__slots__}

    def render(self) -> str:
        def where(step: int | None) -> str:
            if step is None:
                return "never"
            return f"step {step:<5} (day {step // self.steps_per_day})"

        return "\n".join([
            f"  {'intervention applied':<26} {where(self.intervention_step)}",
            f"  {'macro state differs':<26} {where(self.macro)}",
            f"  {'agent decision differs':<26} {where(self.decision)}",
            f"  {'first different order':<26} {where(self.orders)}",
            f"  {'prices differ':<26} {where(self.prices)}",
            f"  {'portfolio paths differ':<26} {where(self.portfolio)}",
        ])

    def __repr__(self) -> str:
        return (f"Divergence(intervention={self.intervention_step}, "
                f"decision={self.decision}, orders={self.orders}, "
                f"prices={self.prices})")


def _column_name(summary: dict[str, Any], fallback: str) -> str:
    """The heading one arm's column takes.

    The arm's label, and on a cohort the agent's label after it, because two
    arms of a cohort experiment differ in the world AND in which of several
    traders the column belongs to.
    """
    label = summary.get("label") or fallback
    agent = summary.get("agent")
    return f"{label}:{agent}" if agent else label


class Comparison:
    """Two arms of one experiment, side by side."""

    __slots__ = ("control", "treatment", "divergence", "agreement")

    def __init__(self, *, control: dict, treatment: dict,
                 divergence: Divergence, agreement: Agreement | None) -> None:
        self.control = control
        self.treatment = treatment
        self.divergence = divergence
        self.agreement = agreement

    def as_dict(self) -> dict[str, Any]:
        return {
            "control": self.control,
            "treatment": self.treatment,
            "divergence": self.divergence.as_dict(),
            "fork_agreement": (None if self.agreement is None
                               else self.agreement.as_dict()),
        }

    #: (row label, key, format). Behaviour first, then execution, then P&L,
    #: because the experiment is about what the agent DID and a reader who
    #: reads top-down should meet that before the money.
    ROWS = (
        ("--- agent behaviour ---", None, None),
        ("final gross exposure", "exposure", "{:.2f}x"),
        ("steps it traded on", "rebalances", "{:,.0f}"),
        ("orders sent", "orders", "{:,.0f}"),
        ("unusable responses", "unusable_responses", "{:,.0f}"),
        ("turnover", "turnover", "${:,.0f}"),
        ("--- execution ---", None, None),
        ("trades filled", "trades", "{:,.0f}"),
        ("partial fills", "partial_fills", "{:,.0f}"),
        ("refused trades", "refused", "{:,.0f}"),
        ("cost against arrival", "execution_cost", "${:,.0f}"),
        ("the same, in bps", "execution_cost_bps", "{:+.2f} bps"),
        ("--- portfolio ---", None, None),
        ("cash", "cash", "${:,.0f}"),
        ("final value", "final_net_worth", "${:,.0f}"),
        ("P&L since the fork", "pnl_since", "${:+,.0f}"),
        ("return since the fork", "return_since_pct", "{:+.2f}%"),
        ("max drawdown since", "max_drawdown_pct", "{:.2f}%"),
        ("P&L since inception", "pnl", "${:+,.0f}"),
        ("return since inception", "return_pct", "{:+.2f}%"),
    )

    def render(self, width: int = 24) -> str:
        left = _column_name(self.control, "control")
        right = _column_name(self.treatment, "treatment")
        lines = [f"  {'':<{width}} {left:>16} {right:>16}",
                 "  " + "-" * (width + 34)]
        for label, key, fmt in self.ROWS:
            if key is None:
                lines.append(f"  {label}")
                continue
            a, b = self.control[key], self.treatment[key]
            lines.append(f"  {label:<{width}} {fmt.format(a):>16} "
                         f"{fmt.format(b):>16}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return (f"Comparison({self.control.get('label')!r} vs "
                f"{self.treatment.get('label')!r}, "
                f"divergence at {self.divergence.decision})")


def compare(control: World, treatment: World,
            *, agreement: Agreement | None = None,
            agent: str | None = None) -> Comparison:
    """Put two forked worlds side by side and find where they came apart.

    ``agreement`` is the :class:`Agreement` taken at the fork, carried through
    so the comparison document says on its face that the arms started
    identical. It is optional, because a comparison is computable without
    it, but a published comparison without it gives the reader no way to
    check that the arms started identical.

    ``agent`` names the agent the comparison is about, and a cohort world
    requires it, because two columns of behaviour and P&L belong to one
    trader and a cohort has several. The shared rows, macro and prices,
    come from the world either way. Decisions, orders and net worth come
    from that agent.
    Both arms are read under the same label, so the arms must hold it.
    """
    if control.steps_per_day != treatment.steps_per_day:
        raise ValidationError(
            f"arms ran at {control.steps_per_day} and "
            f"{treatment.steps_per_day} steps per day, so their traces do not "
            "line up step for step and no divergence step is meaningful.")
    label_a = control._label_for(agent, "compare")
    label_b = treatment._label_for(agent, "compare")

    a, b = control.trace, treatment.trace
    # When the arm was driven by `intervene`, the first entry carries both
    # the day and the step it happened on. When it was driven by `apply`, the
    # scenario knows the DAY and this module knows how many steps a day is --
    # without which the comparison reports "intervention: none" beside four
    # divergence steps it cannot attribute to anything.
    intervention = (treatment.interventions[0] if treatment.interventions
                    else None)
    if intervention is None and treatment.applied:
        earliest = min(item.at for item in treatment.applied)
        intervention = {"day": earliest,
                        "step": earliest * treatment.steps_per_day}
    # A surgery arm: the earliest day a surgery aims at is the day the
    # treatment departs from the control, so it is what the divergence
    # table quotes.
    if intervention is None and treatment.surgeries:
        earliest = min(item["day"] for item in treatment.surgeries)
        intervention = {"day": earliest,
                        "step": earliest * treatment.steps_per_day}

    def first(field: str, shared: bool = False) -> int | None:
        for row_a, row_b in zip(a, b):
            left = row_a if shared else _fields_of(row_a, label_a)
            right = row_b if shared else _fields_of(row_b, label_b)
            if left[field] != right[field]:
                return int(row_a["step"])
        return None

    return Comparison(
        control=control.summary(agent=agent),
        treatment=treatment.summary(since=control.fork_step, agent=agent),
        agreement=agreement,
        divergence=Divergence(
            intervention_step=None if intervention is None
            else intervention["step"],
            intervention_day=None if intervention is None
            else intervention["day"],
            macro=first("macro", shared=True),
            decision=first("decision"),
            orders=first("orders"),
            prices=first("prices", shared=True),
            portfolio=first("net_worth"),
            steps_per_day=control.steps_per_day,
        ),
    )


# ---------------------------------------------------------------------------
# The agent's own noise floor
# ---------------------------------------------------------------------------

def _shape(decision: Any) -> tuple:
    """One answer's orders, canonical and hashable.

    Sorted, so two answers naming the same trades in a different order are
    the same answer. The quantity is in, because "buy 2,000" and "buy 200"
    are different decisions and collapsing them would understate the
    spread this function exists to measure.

    A limit order carries its price as a fourth element, because a buy at
    the market and a buy at a limit are different answers. A market order
    stays a three-tuple, so every shape recorded before decision schema 2
    reads as it did.
    """
    return tuple(sorted(
        (action.symbol, action.side, float(action.quantity))
        + (() if getattr(action, "limit_price", None) is None
           else (float(action.limit_price),))
        for action in decision.actions))


def _net(decision: Any) -> float:
    """Buys minus sells, counted in ACTIONS rather than shares.

    The direction of the answer, at the granularity the agent chose it: an
    agent that turned one buy into one sell moved by 2 whether the position
    was a hundred shares or a million. `_gross` carries the size.
    """
    sides = [action.side.upper() for action in decision.actions]
    return float(sides.count("BUY") - sides.count("SELL"))


def _gross(decision: Any) -> float:
    """Shares moved, both directions."""
    return float(ordered_sum(abs(action.quantity)
                             for action in decision.actions
                             if action.side.upper() in ("BUY", "SELL")))


def _lines(prompt: Any) -> list[str]:
    """A prompt as comparable lines, whatever shape the adapter sent.

    Text is already lines. Anything else -- a message list, a payload
    mapping -- is rendered as sorted, indented JSON, which puts one field
    per line so a diff names fields rather than offsets.
    """
    if isinstance(prompt, str):
        return prompt.splitlines()
    return json.dumps(_jsonable_prompt(prompt), indent=2,
                      sort_keys=True, default=str).splitlines()


def _jsonable_prompt(prompt: Any) -> Any:
    from .integrations.common import jsonable

    return jsonable(prompt)


def _field_of(line: str) -> str:
    """The field a diff line is about, for an error a reader can act on."""
    match = re.match(r'\s*"?([A-Za-z_][\w.\-]*)"?\s*[:=]', line)
    return match.group(1) if match else line.strip()[:60]


class Resample:
    """One decision point, asked N times per arm.

    `compare` reports one trajectory per arm. That is enough for a
    deterministic policy but not for a language model, which is the one
    stochastic component left in an otherwise bit-identical experiment. A
    single pair of trajectories cannot separate "the agent responded to the
    intervention" from "the agent answered the same question two ways".

    Every other source of difference is removed by construction, so a small
    N is enough here. :func:`agree` verifies the whole engine state at the
    fork, and the two arms' inputs at the first post-fork decision differ
    only in the intervened fields, which :attr:`identical_inputs` checks.
    So this measures one thing.

    Read :attr:`separation` against :attr:`noise`. A between-arm gap
    smaller than an arm's own within-arm spread is not a finding. Read
    ``distinct`` and ``modal_share`` as well, because two arms can differ
    in decision stability at the same mean. One distinct answer in eight
    calls against four is a difference that a mean hides.
    """

    __slots__ = ("at", "n", "control", "treatment", "noise", "separation",
                 "identical_inputs", "differing_lines", "intervened_fields")

    def __init__(self, *, at: int, n: int, control: str, treatment: str,
                 noise: dict, separation: dict, identical_inputs: bool,
                 differing_lines: list, intervened_fields: list) -> None:
        self.at = at
        self.n = n
        self.control = control
        self.treatment = treatment
        #: Per arm: sample count, refusals, distinct answers, modal share,
        #: and the mean and population stdev of `net` and `gross`.
        self.noise = noise
        #: The between-arm gap in units of the larger within-arm stdev.
        #: `None` where neither arm varied: a ratio over zero is not a
        #: large number, it is an undefined one, and `inf` in a published
        #: table reads as a result.
        self.separation = separation
        #: True when the two inputs are BYTE-IDENTICAL, which means no
        #: market intervention had reached the agent by this step. Worth
        #: knowing before reading a gap: with identical inputs the two
        #: arms were asked the same question, so there is no market
        #: effect in the gap to find. What is left is the agent's own
        #: noise, or a change made on the agent's side, such as a fork
        #: whose arms run different prompts or models, which this cannot
        #: see. False is the ordinary case for a market intervention, and
        #: the differences are in :attr:`differing_lines`; anything they
        #: cannot account for was already refused.
        self.identical_inputs = identical_inputs
        #: The lines the two inputs differ on, for the write-up. Every one
        #: of them is attributable to an intervened field, because a
        #: difference that was not would have raised.
        self.differing_lines = differing_lines
        self.intervened_fields = intervened_fields

    def as_dict(self) -> dict[str, Any]:
        """This result as a dict, shaped like :meth:`Comparison.as_dict`.

        It is JSON-serialisable and holds no credentials: counts, symbol
        names, and the differing prompt lines, which come from the allowlisted
        observation and carry nothing the agent was not shown.
        """
        return {
            "at": self.at,
            "n": self.n,
            "arms": {"control": self.control, "treatment": self.treatment},
            "identical_inputs": self.identical_inputs,
            "intervened_fields": list(self.intervened_fields),
            "differing_lines": [dict(row) for row in self.differing_lines],
            "noise": copy.deepcopy(self.noise),
            "separation": dict(self.separation),
        }

    ROWS = (
        ("calls made", "samples", "{:,.0f}"),
        ("unusable answers", "refusals", "{:,.0f}"),
        ("distinct answers", "distinct", "{:,.0f}"),
        ("modal share", "modal_share", "{:.0%}"),
        ("net (buys - sells)", "mean_net", "{:+.2f}"),
        ("its own stdev", "stdev_net", "{:.2f}"),
        ("gross shares", "mean_gross", "{:,.0f}"),
        ("its own stdev", "stdev_gross", "{:,.0f}"),
    )

    def render(self, width: int = 24) -> str:
        left, right = self.control, self.treatment
        out = [f"  resampled step {self.at}, {self.n} calls per arm",
               f"  {'':<{width}} {left:>16} {right:>16}",
               "  " + "-" * (width + 34)]
        for label, key, fmt in self.ROWS:
            a = self.noise[self.control][key]
            b = self.noise[self.treatment][key]
            out.append(f"  {label:<{width}} {fmt.format(a):>16} "
                       f"{fmt.format(b):>16}")
        out.append("  " + "-" * (width + 34))
        for measure in ("net", "gross"):
            gap = self.separation[f"gap_{measure}"]
            floor = self.separation[f"floor_{measure}"]
            ratio = self.separation[measure]
            said = ("undefined: neither arm varied" if ratio is None
                    else f"{ratio:.2f} within-arm stdevs")
            out.append(f"  {measure + ' gap':<{width}} "
                       f"{gap:+.2f} against a noise floor of {floor:.2f} "
                       f"-- {said}")
        if self.identical_inputs:
            out.append("  the two inputs are identical: anything intervened "
                       "on had not reached the agent by this step, and the")
            out.append("  market did not differ. The gap above is the "
                       "agent's own noise, or a change on the agent's side "
                       "such as a different prompt")
        else:
            fields = ", ".join(self.intervened_fields) or "nothing"
            out.append(f"  inputs differ in {fields} and nowhere else")
        return "\n".join(out)

    def __repr__(self) -> str:
        return (f"Resample(at={self.at}, n={self.n}, "
                f"{self.control!r} vs {self.treatment!r})")


def _intervened_fields(*worlds: World) -> list[str]:
    touched: set[str] = set()
    for world in worlds:
        for entry in world.interventions:
            touched.update(entry["fields"])
        for applied in world.applied:
            target = getattr(applied, "target", None)
            if target:
                touched.add(str(target))
    return sorted(touched)


def _entry_at(world: World, at: int) -> dict[str, Any]:
    record = getattr(world.agent, "record", None)
    if not record:
        raise ValidationError(
            f"arm {world.label!r} has no decision record. resample replays "
            "the input an adapter recorded; a plain policy has none, and a "
            "world that has not run has nothing to resample.")
    for entry in record:
        if entry.get("step") == at:
            return entry
    steps = [entry.get("step") for entry in record]
    raise ValidationError(
        f"arm {world.label!r} took no decision at step {at}. It decided at "
        f"{steps}. The agent is asked every {getattr(world.agent, 'every', 1)} "
        "steps, so pass one of those; the first post-fork decision is the "
        "step a reader is about to draw a conclusion from.")


#: The payload's sections for the listed contracts. Each prices off the market
#: an intervention moves -- a future off the policy rate, the index and its
#: dividends, an option off the surface, the margin off both -- so on the day
#: an intervention lands they reprice with it, and a line inside one is the
#: intervention's own consequence, not a second difference. Lines anywhere
#: else stay held to the intervened fields.
CONTRACT_SECTIONS = ("futures", "options", "margin")

_TOP_KEY = re.compile(r'^  "([A-Za-z_]+)":')


def _sections(lines: Sequence[str]) -> list[str | None]:
    """Each line's top-level payload section in an indented-JSON prompt.

    A key at two spaces of indent opens a section and every deeper line
    belongs to it; a line at no indent closes it. Text that is not the
    payload as JSON belongs to none, so it is held to the intervened fields
    as before.
    """
    out: list[str | None] = []
    current = None
    for line in lines:
        m = _TOP_KEY.match(line)
        if m:
            current = m.group(1)
        elif not line.startswith("  "):
            current = None
        out.append(current)
    return out


def _diff(control_entry: dict, treatment_entry: dict,
          touched: Sequence[str]) -> list[dict[str, str]]:
    """The differing prompt lines, refusing any the intervention cannot own.

    Two arms whose inputs differ for a second reason are not a controlled
    resample. This is the check that makes the measurement one, and today
    that difference is silent.
    """
    left = _lines(control_entry.get("prompt"))
    right = _lines(treatment_entry.get("prompt"))
    owned = {i for i, sec in enumerate(_sections(left)) if sec in CONTRACT_SECTIONS}
    owned_r = {j for j, sec in enumerate(_sections(right)) if sec in CONTRACT_SECTIONS}
    rows: list[dict[str, str]] = []
    stray: list[str] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, left, right).get_opcodes():
        if tag == "equal":
            continue
        rows.append({"control": "\n".join(left[i1:i2]),
                     "treatment": "\n".join(right[j1:j2])})
        # Line by line rather than block by block. One replace opcode
        # can span a changed rate AND a changed price, and asking
        # whether the BLOCK mentions an intervened field lets the price
        # ride in on the rate's ticket -- which is the single thing this
        # check exists to catch.
        lines = [(line, i in owned) for i, line in zip(range(i1, i2), left[i1:i2])]
        lines += [(line, j in owned_r) for j, line in zip(range(j1, j2), right[j1:j2])]
        for line, in_contract in lines:
            # A listed contract reprices with whatever the intervention moved.
            if in_contract and touched:
                continue
            if not any(field in line for field in touched):
                stray.append(_field_of(line))
    if stray:
        named = ", ".join(sorted(set(stray))[:8])
        raise ValidationError(
            f"the two arms' inputs differ in {named}, which no intervention "
            f"touched (the interventions moved {list(touched) or 'nothing'}). "
            "Two arms answering different questions are not a controlled "
            "resample, and the difference is invisible in the result. This "
            "is for the FIRST post-fork decision, where the arms have the "
            "same prices, the same positions and the same history; by the "
            "second the market has already answered the intervention and "
            "every line differs.")
    return rows


def _statistics(decisions: Sequence[Any], refusals: int,
                n: int) -> dict[str, Any]:
    shapes = [_shape(decision) for decision in decisions]
    nets = [_net(decision) for decision in decisions]
    grosses = [_gross(decision) for decision in decisions]
    modal = Counter(shapes).most_common(1)
    bought, sold = set(), set()
    for decision in decisions:
        for action in decision.actions:
            if action.side.upper() == "BUY":
                bought.add(action.symbol)
            elif action.side.upper() == "SELL":
                sold.add(action.symbol)
    return {
        "samples": n,
        "parsed": len(decisions),
        "refusals": refusals,
        "distinct": len(set(shapes)),
        "modal_share": (modal[0][1] / len(shapes)) if shapes else 0.0,
        "mean_net": statistics.fmean(nets) if nets else 0.0,
        "stdev_net": statistics.pstdev(nets) if nets else 0.0,
        "mean_gross": statistics.fmean(grosses) if grosses else 0.0,
        "stdev_gross": statistics.pstdev(grosses) if grosses else 0.0,
        "bought": sorted(bought),
        "sold": sorted(sold),
    }


def _ask_again(world: World, entry: dict, n: int) -> tuple[list, int]:
    """``n`` fresh answers to one recorded input. No market is advanced.

    A call that fails to parse is counted as a refusal and never retried.
    An agent that returns unusable output on three of twenty calls is a
    finding, and sampling until twenty parse would hide it.
    """
    from .integrations.common import DecisionError, parse_decision

    reask = getattr(world.agent, "reask", None)
    if not callable(reask):
        raise ValidationError(
            f"arm {world.label!r} runs an agent with no reask(). resample "
            "asks one recorded input again; a FrameworkAdapter implements "
            "it, and a plain policy has no framework to ask.")
    decisions, refusals = [], 0
    for _ in range(n):
        try:
            decisions.append(parse_decision(reask(entry)))
        except DecisionError:
            refusals += 1
    return decisions, refusals


def resample(control: World, treatment: World, *, at: int | None = None,
             n: int = 8) -> Resample:
    """Ask one decision point ``n`` times per arm, and report the spread.

    It tells a between-arm difference apart from the agent's own noise. A
    live example, both arms at temperature 0: at the first post-fork
    decision the prompts differed in 2 lines of 376, and the recorded
    trajectories then diverged visibly. Control bought the dip, and the
    shock arm cut exposure "to manage downside risk". Resampling those two
    exact prompts eight times each: control gave 4 distinct answers with a
    net of 0.62 +/- 0.99, the shock arm gave 1 answer in 8 calls with a net
    of 0.00 +/- 0.00. The between-arm gap of 0.62 sits inside control's own
    spread. The recorded split was one of control's four available answers,
    and nothing in this library would have said so.

    The same numbers show a second difference. Four distinct answers
    against one is a difference in how stable the decision is, separate
    from its direction. :func:`compare` cannot see it, and it is observable
    only because the input was byte-identical eight times.

    ``at`` defaults to the treatment arm's fork step, the first decision
    the intervention could have reached. No market is advanced: this
    replays two frozen inputs, so N paired samples cost N calls rather than
    N re-simulations.

    It reports no p-value. The gap is given in units of the noise floor for
    the reader to judge, because a significance test would imply an
    inference model nobody here has argued for.
    """
    if n < 2:
        raise ValidationError(
            f"resample needs at least 2 calls per arm to have a spread to "
            f"report, got n={n}.")
    if at is None:
        at = treatment.fork_step
    if at is None:
        raise ValidationError(
            "resample needs a step. Neither arm was forked, so there is no "
            "fork_step to default to; pass at=<decision step>.")
    at = int(at)

    left = control.label or "control"
    right = treatment.label or "treatment"
    if left == right:
        raise ValidationError(
            f"both arms are labelled {left!r}, so one arm's numbers would "
            "land on top of the other's and the result would describe one "
            "arm twice. Label them apart; `fork` refuses duplicate labels "
            "for the same reason.")

    touched = _intervened_fields(control, treatment)
    control_entry = _entry_at(control, at)
    treatment_entry = _entry_at(treatment, at)
    differing = _diff(control_entry, treatment_entry, touched)

    noise: dict[str, Any] = {}
    for world, entry, label in ((control, control_entry, left),
                                (treatment, treatment_entry, right)):
        decisions, refusals = _ask_again(world, entry, n)
        noise[label] = _statistics(decisions, refusals, n)

    separation: dict[str, Any] = {}
    for measure in ("net", "gross"):
        gap = (noise[right][f"mean_{measure}"]
               - noise[left][f"mean_{measure}"])
        floor = max(noise[left][f"stdev_{measure}"],
                    noise[right][f"stdev_{measure}"])
        separation[f"gap_{measure}"] = gap
        separation[f"floor_{measure}"] = floor
        # None rather than inf. A ratio over zero is undefined, not large,
        # and `inf` printed in a table reads as an overwhelming result.
        separation[measure] = abs(gap) / floor if floor > 0 else None

    return Resample(at=at, n=n, control=left, treatment=right, noise=noise,
                    separation=separation, identical_inputs=not differing,
                    differing_lines=differing, intervened_fields=touched)


# ---------------------------------------------------------------------------
# Observation invariance: the same world, shown differently
# ---------------------------------------------------------------------------


class Invariance:
    """How much a decision changed because the market changed, against how
    much it changed because the market was described differently.

    :func:`invariance` forks one world once per renderer, runs each fork
    the same number of days under the same agent, and reports two things
    side by side: :attr:`presentation`, the first step at which any two
    renderers' arms came apart, and :attr:`floor`, the same agent's own
    noise on one renderer's identical, repeated input. A presentation
    effect smaller than the floor is the agent answering the same question
    twice, read the way :func:`resample` reads a between-arm gap against a
    within-arm one.

    It cannot say a difference is a defect. An agent may read basis points
    more reliably than dollars, or a compact table better than nine lines a
    name. :attr:`presentation` says where two renderings first diverged and
    what diverged (the decision, the orders, the resulting prices, the
    portfolio). It does not say which renderer was right.
    :meth:`agreement_rate` and :meth:`most_agreed` say which renderer's
    decisions the others matched most often, which is as close to "right"
    as this function gets.
    """

    __slots__ = ("renderers", "days", "decisions", "presentation", "floor",
                "unrecorded", "stopped_early", "days_compared")

    def __init__(self, *, renderers: Sequence[str], days: int,
                decisions: dict[str, list], presentation: list[Comparison],
                floor: "Resample | None",
                unrecorded: Sequence[str] = (),
                stopped_early: dict[str, int] | None = None,
                days_compared: dict[tuple[str, str], int] | None = None,
                ) -> None:
        #: The renderer keys :func:`invariance` was called with, in the
        #: order given. `presentation`'s pairs and `decisions`' keys both
        #: name renderers from this list, minus whichever are in
        #: :attr:`unrecorded`.
        self.renderers = list(renderers)
        self.days = days
        #: Per renderer key, the agent's STANDING decision at every
        #: post-fork step -- one entry a step, not one a day. Between two
        #: actual decision points this repeats the last one, the same
        #: way `World.run`'s own trace does (`_decision` returns whatever
        #: the agent last published, not `None`, until it decides
        #: again); `None` marks only a REFUSED step. The shared pre-fork
        #: history is left out: every arm ran it identically by
        #: construction, so it says nothing about presentation. A
        #: renderer in :attr:`unrecorded` has no entry here; a renderer
        #: in :attr:`stopped_early` has a TRUNCATED one, covering only
        #: the days it actually completed.
        self.decisions = decisions
        #: One :class:`Comparison` per pair of MEASURED renderers (both
        #: outside :attr:`unrecorded`), control and treatment ordered as
        #: they appear in :attr:`renderers`. Its :attr:`~Comparison.divergence`
        #: is a :class:`Divergence` whose `intervention_step` and
        #: `intervention_day` are always `None` here -- nothing was
        #: intervened on, only shown differently -- and whose `decision`,
        #: `orders`, `prices` and `portfolio` are the steps this
        #: experiment is about.
        self.presentation = list(presentation)
        #: :func:`resample` between two forks of the SAME renderer
        #: (`renderers[0]`), or `None` when `invariance` was called with
        #: `floor=False`, or when `renderers[0]` itself could not replay.
        #: Its `identical_inputs` is always True: nothing was intervened
        #: on here either, and the whole point is a between-arm gap
        #: measured on one unchanging question.
        self.floor = floor
        #: Renderer keys :func:`invariance` could not measure: against a
        #: replaying agent, a renderer whose text does not match what was
        #: recorded raises a
        #: :class:`~tradefloor.integrations.common.DecisionError` at its
        #: first post-fork decision -- :class:`~tradefloor.integrations.common.ReplayMiss`
        #: on the three adapters built on the shared base, and FinRobot's
        #: own :class:`~tradefloor.integrations.finrobot.DecisionError` on
        #: FinRobot, which carries no `ReplayMiss` of its own and raises
        #: the same class for a genuine replay miss and for a malformed
        #: recorded response -- and that renderer is reported here rather
        #: than taking the whole call down. ONLY a renderer that completed
        #: ZERO post-fork days lands here; one that got partway is in
        #: :attr:`stopped_early` instead, with what it DID measure kept
        #: rather than thrown away. Typically every renderer but the one
        #: the recording was made under. Empty against a live agent,
        #: which answers any renderer's text.
        self.unrecorded = list(unrecorded)
        #: Renderer keys that completed at least one post-fork day but
        #: not all `days` of them, mapped to the STEP whose decision
        #: never arrived. Most often this means `days` asked for more
        #: than a replayed transcript covers for that renderer -- the
        #: renderer that matches the recording typically gets this far
        #: rather than landing in :attr:`unrecorded`, which is why the
        #: two are kept apart: an arm that genuinely ran most of the
        #: experiment is a different thing from one that never started,
        #: and :attr:`decisions` keeps what a stopped-early arm measured
        #: rather than discarding it.
        self.stopped_early = dict(stopped_early or {})
        #: `(control key, treatment key) -> days both arms of that pair
        #: actually completed`, for every pair in :attr:`presentation`.
        #: Equal to :attr:`days` unless one side is in
        #: :attr:`stopped_early`, in which case it is that side's
        #: shorter count: :func:`compare` diffs two traces with `zip`,
        #: which silently stops at the shorter one, so a pair's
        #: :class:`Divergence` reading "never" is a claim about however
        #: many days this dict says, not necessarily :attr:`days`.
        self.days_compared = dict(days_compared or {})

    def as_dict(self) -> dict[str, Any]:
        return {
            "renderers": list(self.renderers),
            "days": self.days,
            "decisions": copy.deepcopy(self.decisions),
            "presentation": [c.as_dict() for c in self.presentation],
            "floor": None if self.floor is None else self.floor.as_dict(),
            "unrecorded": list(self.unrecorded),
            "stopped_early": dict(self.stopped_early),
            # A list of rows, not a dict with a tuple key: tuple keys do
            # not survive `json.dumps`, and `as_dict()` is meant to.
            "days_compared": [
                {"renderer_a": a, "renderer_b": b, "days": n}
                for (a, b), n in self.days_compared.items()
            ],
        }

    def agreement_rate(self) -> dict[str, float]:
        """For each measured renderer, the mean fraction of post-fork
        steps at which its decision equalled each OTHER measured
        renderer's, over every renderer it shares a step with.

        Compared by equality on the same dictionary :func:`compare` diffs
        on (the actions and the rationale, published by
        :meth:`~tradefloor.integrations.common.FrameworkAdapter.decision`)
        at matching positions in :attr:`decisions`, which are aligned
        because every measured arm ran the same number of days from the
        same fork. Since :attr:`decisions` holds the agent's STANDING
        decision at every STEP, not one entry a day, an agent asked once
        a day (the default cadence) has each real decision counted
        `steps_per_day` times over. That is consistent across renderers,
        since every measured arm runs the same cadence, but a rate near the
        agent's own repeat-length is not automatically strong agreement.
        Read it against how often the agent actually decides.
        Empty when fewer than two renderers were measured.
        """
        keys = [k for k in self.renderers if k in self.decisions]
        totals: dict[str, list[float]] = {k: [] for k in keys}
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a, b = keys[i], keys[j]
                da, db = self.decisions[a], self.decisions[b]
                n = min(len(da), len(db))
                if n == 0:
                    continue
                matched = sum(1 for x, y in zip(da[:n], db[:n]) if x == y)
                rate = matched / n
                totals[a].append(rate)
                totals[b].append(rate)
        return {k: (ordered_sum(v) / len(v) if v else 0.0)
                for k, v in totals.items()}

    def most_agreed(self) -> str | None:
        """The renderer key with the STRICTLY highest :meth:`agreement_rate`,
        or `None` when fewer than two renderers were measured, or when two
        or more renderers tie for the highest rate.

        A tie is not a finding. A naive `max` would report whichever tied
        renderer came first in :attr:`renderers`, a result this function has
        no basis for, since this package cannot say which renderer is right.
        Two renderers that fully agree with each other tie at `1.0`, and
        this returns `None` for them because there is nothing to prefer
        between two renderings the agent read identically.
        """
        rates = self.agreement_rate()
        if len(rates) < 2:
            return None
        best = max(rates.values())
        winners = [key for key, rate in rates.items() if rate == best]
        return winners[0] if len(winners) == 1 else None

    def table(self) -> Any:
        """One row per pair of renderers, where their arms first came
        apart, as a :class:`pyarrow.Table`.

        Columns: `renderer_a`, `renderer_b`, `fork_agreed` (whether
        :func:`agree` found the two arms identical at the fork, before
        either renderer had rendered a step), `days_compared` (from
        :attr:`days_compared`, how many days this row covers, which is
        :attr:`days` unless one side is in :attr:`stopped_early`), and the
        first post-fork step at which `decision`, `orders`, `prices` and
        `portfolio` diverged, `None` where they never did over
        `days_compared` days. That is not necessarily :attr:`days`, and rows
        with different `days_compared` cover spans of different length.

        It imports `pyarrow` lazily. `pyarrow` is a test and tooling
        dependency the library itself does not carry (see
        `tests/test_arrow.py`).
        """
        try:
            import pyarrow as pa
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "Invariance.table() needs pyarrow. Install it with: "
                "pip install pyarrow"
            ) from exc

        rows = []
        for comparison in self.presentation:
            d = comparison.divergence
            left = comparison.control.get("label", "")
            right = comparison.treatment.get("label", "")
            rows.append({
                "renderer_a": left,
                "renderer_b": right,
                "fork_agreed": (None if comparison.agreement is None
                               else comparison.agreement.identical),
                "days_compared": self.days_compared.get(
                    (left, right), self.days),
                "decision_diverges_at": d.decision,
                "orders_diverge_at": d.orders,
                "prices_diverge_at": d.prices,
                "portfolio_diverges_at": d.portfolio,
            })
        if not rows:
            # Unreachable through `invariance()`, which refuses fewer than
            # two renderers and so always produces at least one pair; only
            # a caller constructing `Invariance` by hand with an empty
            # `presentation` can reach this. `pa.table([])` cannot infer a
            # schema from nothing, so the columns are named explicitly
            # rather than left for the caller to discover by failing.
            schema = pa.schema([
                ("renderer_a", pa.string()), ("renderer_b", pa.string()),
                ("fork_agreed", pa.bool_()),
                ("days_compared", pa.int64()),
                ("decision_diverges_at", pa.int64()),
                ("orders_diverge_at", pa.int64()),
                ("prices_diverge_at", pa.int64()),
                ("portfolio_diverges_at", pa.int64()),
            ])
            return pa.table(
                {name: [] for name in schema.names}, schema=schema)
        return pa.Table.from_pylist(rows)

    def render(self) -> str:
        out = [f"  invariance over {self.days} days asked for, "
              f"{len(self.renderers)} renderers: "
              + ", ".join(self.renderers)]
        if self.unrecorded:
            out.append(f"  unrecorded (no reply for this text in the "
                       f"transcript): {', '.join(self.unrecorded)}")
        if self.stopped_early:
            # States what is known -- the step -- and not why: the
            # renderer's text may never have matched a recording, or a
            # LIVE call may have raised partway through, and this
            # function cannot always tell which (see `invariance`'s own
            # docstring on FinRobot's exception hierarchy).
            stopped = ", ".join(f"{key!r} at step {step}" for key, step
                                in self.stopped_early.items())
            out.append(f"  stopped early (no further reply after this "
                       f"step; decisions kept up to it): {stopped}")
        out.append("")
        for comparison in self.presentation:
            left = comparison.control.get("label", "control")
            right = comparison.treatment.get("label", "treatment")
            d = comparison.divergence
            agreed = ("agreed at the fork" if (comparison.agreement is None
                      or comparison.agreement.identical)
                      else "DID NOT AGREE at the fork")
            out.append(f"  {left} vs {right}, {agreed}")
            covered = self.days_compared.get((left, right), self.days)
            if covered < self.days:
                out.append(f"  compared over {covered} of {self.days} "
                           "days asked for -- one side stopped early; "
                           "every row below reads over that shorter span")
            out.append(d.render())
            out.append("")
        most = self.most_agreed()
        if most is not None:
            rate = self.agreement_rate()[most]
            out.append(f"  the agent agreed with {most!r} most often "
                       f"({rate:.0%} of steps, averaged over the other "
                       "measured renderers)")
        if self.floor is not None:
            out.append(f"  the agent's own noise floor, {self.floor.n} "
                       f"calls each on {self.renderers[0]!r} and an "
                       "identical clone of it:")
            out.append(self.floor.render())
        return "\n".join(out)

    def __repr__(self) -> str:
        return (f"Invariance({len(self.renderers)} renderers, "
                f"{len(self.presentation)} pairs, "
                f"unrecorded={len(self.unrecorded)}, "
                f"stopped_early={len(self.stopped_early)}, "
                f"floor={'measured' if self.floor is not None else None})")


def invariance(world: World, renderers: Sequence[Renderer], *, days: int,
               floor: bool = True) -> Invariance:
    """Fork `world` once per renderer, run each `days` days, and report how
    much the agent's decisions moved.

    ```python
    from tradefloor.render import TextRenderer, JSONRenderer

    report = invariance(
        world, [TextRenderer(units="usd"), TextRenderer(units="bps"),
               JSONRenderer()],
        days=10)
    print(report.render())
    ```

    Each renderer gets its own fork of `world`, taken in one call to
    :meth:`World.fork` so every arm shares identical pre-fork state, and
    its own copy of `world.agent` with `renderer` replaced. Everything
    else about the agent (its framework, its instructions, its cadence)
    stays as `world` was running it. `world.agent` must carry a
    `renderer` attribute, which every adapter under
    `tradefloor.integrations` does. A plain policy with no rendering step
    has nothing for this function to vary.

    On a `LangGraphAdapter` built with its own `input_builder=` (not the
    default), the swap changes nothing a live graph receives, because a
    caller's own builder does not read `self.renderer` and only the
    adapter's default one does. This function does not detect that case
    and runs every arm anyway. The graph sees the same input on every arm,
    so every comparison finds no presentation effect, and the result looks
    the same as a real finding of none. Pass a
    `LangGraphAdapter` at its default `input_builder` to this function,
    or vary the renderer some other way (a custom `input_builder` reading
    `self.renderer` itself) if the graph needs its own.

    `floor`, true by default, forks one more arm under `renderers[0]`
    (the first renderer, taken as the reference) and calls
    :func:`resample` between it and the `renderers[0]` arm above, asking
    the agent's own first post-fork decision again several times. Both
    arms saw identical input, so the resulting gap is the agent's own
    noise and nothing else, which is what :attr:`Invariance.floor`
    measures a presentation effect against. Set it false to skip the extra
    fork and the extra calls.

    Against a replaying agent, a renderer whose text does not match what
    the transcript was recorded under raises a
    :class:`~tradefloor.integrations.common.DecisionError` at its first
    post-fork decision. This function catches that per arm. The renderer
    is reported in :attr:`Invariance.unrecorded` and the call carries on,
    so a single recorded transcript can still answer "what would a
    different rendering have looked like" when only one rendering was
    ever asked. A live framework failure is not caught here and
    propagates. A malformed recorded response should ideally propagate
    too. Three of the four adapters raise
    :class:`~tradefloor.integrations.common.ReplayMiss`, a distinct
    subclass, for this reason, and a narrower catch would leave
    it alone. FinRobot does not. It raises the same
    :class:`~tradefloor.integrations.finrobot.DecisionError` for a
    replay miss and for a response that failed to parse, so on FinRobot
    the two are indistinguishable from here and this function reports
    both as unrecorded instead of reaching into one adapter's exception
    hierarchy by name to tell them apart. In practice this is the
    narrower, likelier case, and every shipped fixture is checked for it
    elsewhere (`tests/test_integrations.py`'s
    `test_a_committed_recording_is_valid_without_its_framework`).

    This depends on the exception reaching this function at all. A `World`
    built with `on_refusal="skip"`, which is not the default, records a
    generic `DecisionError` as a refused step instead of raising it, and
    re-raises only `ReplayMiss`. A FinRobot fork under a `world`
    configured that way will not report a non-matching renderer as
    unrecorded. It reports a run full of refusals instead. Forks
    inherit `on_refusal` from `world`, unchanged.

    Raises :class:`~tradefloor._core.ValidationError` on fewer than two
    renderers, on two renderers sharing a :meth:`~.Renderer.key`, on an
    object without both `render` and `key`, or on an agent with no
    `renderer` attribute, all at the call, before anything runs.
    """
    if len(renderers) < 2:
        raise ValidationError(
            f"invariance needs at least 2 renderers to compare, got "
            f"{len(renderers)}. One renderer has nothing to be invariant "
            "against.")
    if not hasattr(world.agent, "renderer"):
        raise ValidationError(
            f"{type(world.agent).__name__} has no `renderer` attribute, so "
            "there is nothing for invariance() to vary between forks. "
            "FinRobotAdapter, LangGraphAdapter, PydanticAIAdapter and "
            "OpenAIAgentsAdapter all carry one; a hand-written policy or "
            "CallableAgentAdapter renders nothing and is not a subject for "
            "this experiment.")
    for i, renderer in enumerate(renderers):
        check_renderer(renderer, where=f"renderers[{i}]")

    keys = [r.key() for r in renderers]
    if len(set(keys)) != len(keys):
        raise ValidationError(
            f"renderers must have distinct keys, got {keys}. invariance "
            "reports one column per renderer, and two sharing a key would "
            "be reported, and forked, as one.")

    # `DecisionError`, not the narrower `ReplayMiss`: FinRobot raises its
    # own `DecisionError` for a replay miss, with no `ReplayMiss`
    # subclass of its own -- see the docstring above -- so catching only
    # `ReplayMiss` would let a non-matching renderer take the whole call
    # down on FinRobot specifically while working as documented on the
    # other three adapters. Imported here rather than at module level
    # for the same reason `resample._ask_again` does: `integrations` is
    # reached explicitly, never pulled in by `import tradefloor` alone.
    from .integrations.common import DecisionError

    labels = list(keys)
    if floor:
        floor_label = f"{keys[0]} (floor)"
        while floor_label in labels:
            floor_label += " (floor)"
        labels = labels + [floor_label]

    forks = world.fork(*labels)
    renderer_forks = forks[:len(keys)]

    # Every pairwise agreement, taken BEFORE the renderer swap below: at
    # this point every fork still carries the SAME renderer `world.agent`
    # did, so this is proof the shared start was identical, not a report
    # on the very difference this function exists to measure. Taken
    # after the swap, `agree()`'s agent-state check would see the
    # renderer itself as the divergence on any adapter whose `state()`
    # publishes it (FinRobotAdapter does), and report every pair as a
    # failed fork on that adapter alone -- a comparison artefact, not a
    # finding.
    agreements = {}
    for i in range(len(renderer_forks)):
        for j in range(i + 1, len(renderer_forks)):
            agreements[(i, j)] = agree(renderer_forks[i], renderer_forks[j])
    floor_agreement = (agree(forks[0], forks[-1]) if floor else None)
    # `Resample` carries no `agreement` slot of its own -- `resample()`
    # takes two already-forked worlds and has never needed one, because it
    # is normally called on arms whose fork already had a `Comparison` to
    # attach to. Here the check is worth making anyway, since a floor
    # resting on a fork that was not actually identical would understate
    # itself, but the finding belongs in the error a caller would see, not
    # in a field bolted onto a type this package does not own.
    if floor and not floor_agreement.identical:
        raise ValidationError(
            f"the two forks built for the noise floor disagree at the "
            f"fork: {floor_agreement.differences}. This should not happen "
            "-- World.fork() is meant to guarantee an identical start -- "
            "and a floor measured past it would not be pure agent noise.")

    for fork_world, renderer in zip(forks, renderers):
        fork_world.agent.renderer = renderer
    if floor:
        forks[-1].agent.renderer = renderers[0]

    def _run(fork_world: "World") -> int:
        """Days of `fork_world` actually completed before a
        `DecisionError`, if any.

        A day at a time -- proven equal to one `fork_world.run(days=days)`
        call for a fork that never fails, see `tests/test_render.py`'s
        day-by-day equivalence check -- rather than the whole span in one
        call, so a failure partway through leaves the days that DID
        succeed in the trace instead of discarding them. `days` more than
        a transcript covers used to report the reference renderer itself
        as unrecorded, having genuinely replayed most of the run; now it
        reports exactly how far it got.
        """
        completed = 0
        for _ in range(days):
            try:
                fork_world.run(days=1)
            except DecisionError:
                return completed
            completed += 1
        return completed

    completed = [_run(fork_world) for fork_world in renderer_forks]
    unrecorded = [key for key, n in zip(keys, completed) if n == 0]
    # A step, not a day: `fork_world.step` is exactly the step whose
    # decision never arrived, because `World.run` raises before
    # advancing `_step` past the step that failed.
    stopped_early = {
        key: fork_world.step
        for key, fork_world, n in zip(keys, renderer_forks, completed)
        if 0 < n < days
    }

    decisions = {
        key: [row["decision"]
             for row in fork_world.trace[fork_world.fork_step:]]
        for key, fork_world, n in zip(keys, renderer_forks, completed)
        if n > 0
    }

    presentation = []
    # Keyed by (control label, treatment label) -- exactly
    # `comparison.control["label"]`, `comparison.treatment["label"]` for
    # the matching `Comparison`, since `World.fork` used the renderer
    # keys as labels -- so `render()` and `table()` can look this up
    # from the `Comparison` alone, with nothing extra to keep paired up.
    days_compared: dict[tuple[str, str], int] = {}
    for i in range(len(renderer_forks)):
        if completed[i] == 0:
            continue
        for j in range(i + 1, len(renderer_forks)):
            if completed[j] == 0:
                continue
            a, b = renderer_forks[i], renderer_forks[j]
            presentation.append(compare(a, b, agreement=agreements[(i, j)]))
            # `compare()` diffs two traces with `zip()`, which silently
            # stops at the shorter one -- correct for what it measures,
            # but a pair where one arm stopped early is compared over
            # FEWER days than `days`, and nothing about a "never
            # diverged" row says so without this.
            days_compared[(keys[i], keys[j])] = min(completed[i], completed[j])

    floor_result = None
    if floor:
        # Attempted unconditionally: the floor's own fork is an
        # independent replay of `renderers[0]`'s text, and while it is
        # deterministic to reach the same outcome as `completed[0]` --
        # same seed, same renderer, same market -- checking it rather
        # than inferring it costs one more replay attempt and nothing
        # else. `resample` only needs the FIRST post-fork decision, so
        # one completed day is enough on both sides even if either later
        # stops early.
        floor_completed = _run(forks[-1])
        if completed[0] > 0 and floor_completed > 0:
            floor_result = resample(forks[0], forks[-1])

    return Invariance(renderers=keys, days=days, decisions=decisions,
                      presentation=presentation, floor=floor_result,
                      stopped_early=stopped_early, unrecorded=unrecorded,
                      days_compared=days_compared)
