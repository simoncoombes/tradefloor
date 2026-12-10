"""A Gymnasium-compatible environment.

``gymnasium`` and ``numpy`` are OPTIONAL. The core package depends on neither,
and importing this module without them raises a message saying what to install
rather than an ImportError from three frames down. The environment also works
without gymnasium installed at all, since it only subclasses ``gymnasium.Env``
when it is present, so the duck-typed reset/step contract is usable on its
own.

## Actions are target weights, not share counts

An action is a vector in ``[-1, 1]``, one entry per instrument, read as the
fraction of net worth to hold in that name. Negative is short.

Share counts are the obvious alternative, but the right number of shares
depends on price, which varies by two orders of
magnitude across a generated roster, and on net worth, which changes every
step. A policy emitting share counts would have to learn the price scale of
each instrument before it could learn anything about trading. Weights are
scale-free, bounded, and mean the same thing on day one and day two hundred.

The absolute weights can add up to more than ``max_leverage`` allows, and
``[1, 1, 1, 1, 1]`` asks for 5x under the default 2x cap. Such an action is
scaled down, every weight by the same factor, until its gross exposure is
``max_leverage / (1 + 0.01 * max_leverage)``, which is 1.96x under a 2x cap.
The gap below the cap leaves room for fills that cost up to 1% of what they
buy, so all five names are filled at 0.39 each and the step's ``info`` says
``scaled=True``. An action already under that level is traded as given.
When fills cost more than 1% the last trades can still meet the cap, which
refuses them, and ``info["rejected"]`` counts them.
Before 0.8.5 the env traded names in roster order until the cap refused
one, so ``[1, 1, 1, 1, 1]`` bought the first name at 1x and refused the
other four.

The step also trades every position it is shrinking before any it is
growing, so moving 1.9x out of one name and into another sells the first and
then buys the second. Before 0.8.5 the purchase came first whenever the new
name was earlier in the roster, and the cap refused it.

## A target is the whole holding

A weight is the target for everything the account holds in a name,
whatever put it there. On a model that lists single-name options an
option's exercise or assignment can hand an account shares it did not
order, or leave it short; the env's actions name stocks only, so
its own account is never assigned, but the rule is the same for any
holding: the next step trades the difference between the target and the
position as it stands.

## The reward is P&L for the step

The reward is the step's change in net worth in dollars, the same units as
``cash``. It is not cumulative. Cumulative reward double-counts every
earlier step and makes the return depend on episode length rather than on
skill.

It is measured AFTER the market moves, so it includes the cost of the agent's
own footprint. An environment that rewarded the paper value of a position at
the price it was bought at would pay for trading rather than for being right.

## The env holds the market; training code gets a view of it

The observation is an array and carries nothing but returns, holdings and
cash. The env object is different. Training code holds it, and until
0.8.5 ``env.engine`` was the live engine, with the true business-cycle
phase in ``state_snapshot()["economy"]``, the mispricing among its columns
and ``fork`` to run the market ahead. ``env.engine`` and ``env.portfolio``
are now the read-only :class:`~tradefloor.sandbox.MarketView` and
:class:`~tradefloor.sandbox.PortfolioView` every harness hands an agent,
and ``trusted_agents=True`` gives back the live objects, as it does for
:func:`tradefloor.evaluate`. The env itself steps the live engine either
way, so the market, the rewards and the observations are the same bytes
with the view or without it. See :mod:`tradefloor.sandbox`.

## Episodes end; they do not reset in place

``reset`` builds a new engine. A method that rewound would either rebuild the
engine anyway, which makes it a constructor, or try to restore mutable state
and eventually miss a field such as the maker inventory, the Box-Muller spare
or the GARCH state.

Which market the new engine runs follows the Gymnasium convention. The
first ``reset()`` runs the constructor's ``seed``. ``reset(seed=n)`` runs
seed ``n``. Every later ``reset()`` without a seed draws the next episode's
seed from the env's generator, seeded by the constructor's seed or by the
latest ``reset(seed=n)``, so
``for episode in range(1000): env.reset()`` meets 1000 markets and meets the
same 1000 on every run. ``info["seed"]`` is the seed the episode ran, and
``reset(seed=info["seed"])`` replays it. Until 0.8.5 a ``reset()`` without a
seed always replayed the constructor's market, even straight after
``reset(seed=99)``.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from ._core import check_seed
from ._core import (Engine, Instrument, Macro, ModelParams, OrderError,
                    ValidationError)
from .harness import open_day, session_clock
from .portfolio import Portfolio
from .sandbox import MarketView, PortfolioView
from .universe_util import as_universe

# A name that is "a module or None", and a base class that is "Env or object",
# are both things a type checker is right to object to -- and both are the
# correct runtime shape for an optional dependency. Ignored with the reason
# rather than contorting the runtime to satisfy the checker.
try:  # pragma: no cover - exercised by the absence path, not the presence one
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None  # type: ignore[assignment]

try:  # pragma: no cover
    import gymnasium as _gym

    _Base: type = _gym.Env
except ImportError:  # pragma: no cover
    _gym = None  # type: ignore[assignment]
    _Base = object


#: How to install what this module needs, named in every refusal. The
#: ``rl`` extra brings numpy and gymnasium together; naming only the module
#: that was missing sent people to install numpy and then meet the missing
#: gymnasium later, as a missing ``action_space``.
_INSTALL = "pip install 'tradefloor[rl]'"


def _require(module, name: str, extra: str = ""):
    if module is None:
        raise ImportError(
            f"tradefloor.gym needs numpy and gymnasium, and {name} is not "
            f"installed. Install them with: {_INSTALL}"
        )
    return module


#: `TradingEnv.fork`'s default: keep the episode's scenario.
_KEEP = object()


class TradingEnv(_Base):
    """A market as a reinforcement-learning environment.

    Observation: prices, holdings as fractions of net worth, and cash as a
    fraction of net worth. All ``float64`` and C-contiguous, as a ``Box``
    space wants.

    Prices are given as log returns since the previous step rather than as
    levels. A level of 512.44 tells a policy nothing without knowing what it
    was before, and the range across a generated roster spans two orders of
    magnitude. Returns are stationary and comparable across instruments.

    Action: a target weight in ``[-1, 1]`` per instrument, scaled down as a
    whole when the weights ask for more than ``max_leverage`` allows. Reward:
    the step's change in net worth, in dollars. The module docstring has the
    details of both.

    Further keywords, each defaulting to the behaviour above:

    - ``universe=None`` builds ``Universe.random(names, seed=roster_seed)``.
    - ``action_mode``: ``"weights"`` as above; ``"allocation"``, a
      ``Box(0, 1, (n + 1,))`` whose last entry is cash, normalised to sum
      to one (long only, gross at most 1); ``"discrete"``, ``Discrete(3)``
      on a one-name roster: 0 short, 1 flat, 2 long, a target weight of
      -1, 0 or +1.
    - ``reward``: ``"pnl"`` (dollars), ``"return"`` or ``"log_return"`` of
      net worth over the step, with optional ``turnover_penalty`` and
      ``drawdown_penalty`` shaping on the last two. See ``_reward``.
    - ``seeds``: a pool of training markets. Each is built once and forked
      at every reset that draws it. See :meth:`reset`.
    - ``render_mode="ansi"``: :meth:`render` returns one line of text.
    - ``margin_interest=True`` charges borrowed cash a day's interest at
      the policy rate before each close, as :func:`tradefloor.evaluate`
      does. Off by default here, which never charged it.

    ``info`` carries the account's own figures whatever the reward:
    ``pnl``, ``return``, ``turnover``, ``trading_cost`` and ``drawdown``.
    """

    # "ansi" is one line of text a step. The frame rate only paces a viewer
    # that plays the lines back; the market has no clock of its own here.
    metadata: dict[str, Any] = {"render_modes": ["ansi"], "render_fps": 4}

    def __init__(
        self,
        *,
        universe: Sequence[Instrument] | None = None,
        seed: int = 0,
        macro: Macro | None = None,
        days: int = 5,
        steps_per_day: int = 6,
        ticks_per_step: int = 65,
        cash: float = 1_000_000.0,
        max_leverage: float | None = 2.0,
        start: tuple[int, int, int] = (9, 30, 3),
        model: str | ModelParams | None = None,
        trusted_agents: bool = False,
        names: int = 8,
        roster_seed: int = 7,
        action_mode: str = "weights",
        reward: str = "pnl",
        turnover_penalty: float = 0.0,
        drawdown_penalty: float = 0.0,
        seeds: Sequence[int] | None = None,
        render_mode: str | None = None,
        margin_interest: bool = False,
        scenarios: Any = None,
        commission_bps: float = 0.0,
        borrow_bps: float = 0.0,
    ) -> None:
        _require(_np, "numpy")

        if universe is None:
            # The registered environments name their roster by size and seed,
            # so a spec stays plain JSON. `names=8, roster_seed=7` is the
            # roster notebook 05 and the PPO study use.
            from . import Universe
            universe = Universe.random(int(names), seed=int(roster_seed))
        if action_mode not in _ACTION_MODES:
            raise ValidationError(
                f"action_mode must be one of {', '.join(_ACTION_MODES)}, "
                f"got {action_mode!r}")
        if reward not in _REWARDS:
            raise ValidationError(
                f"reward must be one of {', '.join(_REWARDS)}, got {reward!r}")
        penalties = []
        for label, value in (("turnover_penalty", turnover_penalty),
                             ("drawdown_penalty", drawdown_penalty)):
            try:
                number = float(value)
            except (TypeError, ValueError):
                number = float("nan")
            if isinstance(value, bool) or not (math.isfinite(number) and number >= 0):
                raise ValidationError(
                    f"{label} must be a finite number, 0 or more, got {value!r}")
            penalties.append(number)
        turnover_penalty, drawdown_penalty = penalties
        if reward == "vector" and (turnover_penalty or drawdown_penalty):
            raise ValidationError(
                "reward='vector' reports turnover and drawdown as objectives "
                "of their own; weigh them there rather than with a penalty.")
        if reward == "pnl" and (turnover_penalty or drawdown_penalty):
            # A penalty is a fraction of net worth and P&L is dollars; adding
            # them would make the penalty's weight depend on starting cash.
            raise ValidationError(
                "turnover_penalty and drawdown_penalty need reward='return' "
                "or reward='log_return', which are fractions of net worth "
                "as the penalties are; reward='pnl' is in dollars.")
        # A mode this env does not draw is kept, not refused, as Gymnasium
        # does: `gym.make` warns about it, and render() returns None.
        # Stable-Baselines3's `make_vec_env` asks for "rgb_array" by default.
        self.action_mode = action_mode
        self.reward_mode = reward
        self.turnover_penalty = float(turnover_penalty)
        self.drawdown_penalty = float(drawdown_penalty)
        self.render_mode = render_mode
        #: Charge a day's interest on borrowed cash before each close, at the
        #: policy rate, as `tradefloor.evaluate` and `World` do
        #: (`Portfolio.accrue`). Off on a bare TradingEnv, which never
        #: charged it, so its episodes stay as they were; on for every
        #: registered id.
        self.margin_interest = bool(margin_interest)
        #: The portfolio's fee schedule (`Portfolio`): a commission in basis
        #: points of each fill's notional, and a stock-borrow fee in basis
        #: points a year on shorts, charged before each close. Both 0 by
        #: default, and on every registered id, so an episode is the one it
        #: always was. Checked here, before any market is built.
        Portfolio(commission_bps=commission_bps, borrow_bps=borrow_bps)
        self.commission_bps = float(commission_bps)
        self.borrow_bps = float(borrow_bps)
        #: The training markets, or None for a new market every episode.
        self.seeds = (None if seeds is None
                      else tuple(check_seed(int(s)) for s in seeds))
        if self.seeds is not None and not self.seeds:
            raise ValidationError("seeds must hold at least one seed, or be None")
        # Each pooled market's engine as built, before its first open. A
        # reset forks it, which is exact (the engine is copied, not rebuilt)
        # and skips the market prehistory a preset such as pt-v22 plays at
        # construction. About 42 KB a market over 8 names.
        self._openings: dict[int, Engine] = {}
        #: The scenarios an episode draws from: None for none, or a tuple
        #: whose entries are a Scenario, a packaged scenario's name, or None
        #: for an episode without one. See `_episode_scenario`.
        self.scenarios = _scenario_pool(scenarios)
        self._scenario: Any = None
        self._scenario_label: str | None = None
        # The episode day the scenario's own day 0 falls on: 0 from a reset,
        # the next open's day after a fork that attached one.
        self._scenario_day0 = 0
        # Levels a replaced scenario's open windows owe the engine, written
        # back at the next open (see `fork`).
        self._released: dict[str, Any] = {}

        self.universe = as_universe(universe)
        self.base_seed = check_seed(seed)
        self.macro = macro
        # The coefficient set every episode runs -- a preset name or a
        # ModelParams, fixed at construction like the universe. Per-episode
        # models would make a policy's replay buffer a mixture of markets
        # with nothing in the observation to tell them apart; train against
        # a different model by building a different env.
        self.model = model
        self.days = int(days)
        self.steps_per_day = int(steps_per_day)
        self.ticks_per_step = int(ticks_per_step)
        self.starting_cash = float(cash)
        self.max_leverage = max_leverage
        self.start = start
        #: ``env.engine`` and ``env.portfolio`` are the live objects rather
        #: than read-only views. See the module docstring.
        self.trusted_agents = bool(trusted_agents)

        for label, count in (("days", self.days),
                             ("steps_per_day", self.steps_per_day),
                             ("ticks_per_step", self.ticks_per_step)):
            if count < 1:
                raise ValidationError(f"{label} must be 1 or more, got {count}.")

        self.n = len(self.universe)
        self.max_steps = self.days * self.steps_per_day
        if action_mode == "discrete" and self.n != 1:
            raise ValidationError(
                f"action_mode='discrete' trades one name (short, flat or "
                f"long) and this roster has {self.n}. Pass names=1, or use "
                f"action_mode='weights' for a roster.")

        if _gym is not None:
            from gymnasium import spaces

            if action_mode == "weights":
                self.action_space = spaces.Box(
                    low=-1.0, high=1.0, shape=(self.n,), dtype=_np.float64
                )
            elif action_mode == "allocation":
                # One entry per name and a last one for cash, normalised to
                # sum to one. See `_targets`.
                self.action_space = spaces.Box(
                    low=0.0, high=1.0, shape=(self.n + 1,), dtype=_np.float64
                )
            else:
                # 0 short, 1 flat, 2 long: target weight -1, 0 or +1.
                self.action_space = spaces.Discrete(3)
            if reward == "vector":
                # MO-Gymnasium's convention: the vector's space, on the env.
                # The drawdown objective is -1 at a total loss from the
                # peak and lower once a leveraged account owes more than
                # it holds, so its floor is open too.
                self.reward_space = spaces.Box(
                    low=_np.array([-_np.inf, -_np.inf, -_np.inf]),
                    high=_np.array([_np.inf, 0.0, 0.0]), dtype=_np.float64)
                self.reward_dim = len(OBJECTIVES)
            # returns (n) + holdings (n) + cash fraction (1)
            #
            # Unbounded, and gymnasium's env_checker warns about it. The
            # warning is right to ask and the answer is that no finite bound
            # is true. A step is 65 ticks; the circuit breaker caps each tick
            # at 25% of the previous close, so a step's log return is bounded
            # only by 1.25**65 -- a number no policy should be told is the
            # range. Cash as a fraction of net worth can go negative when
            # levered and above one when net short.
            #
            # A bound the environment can exceed is worse than infinity, not
            # better: wrappers that normalise against the space would silently
            # emit out-of-range observations, and a clipping wrapper would
            # discard real information. Infinity is the honest declaration.
            self.observation_space = spaces.Box(
                low=-_np.inf, high=_np.inf, shape=(2 * self.n + 1,), dtype=_np.float64
            )

        # The live market, which only the env steps. `engine` and
        # `portfolio` below are what anything holding the env sees.
        self._engine: Engine | None = None
        self._portfolio: Portfolio | None = None
        self._shown: tuple[Any, Any] = (None, None)
        self._step = 0
        self._prev_prices = None
        self._prev_worth = 0.0
        # The episode's highest net worth so far, for the drawdown.
        self._peak = 0.0
        self._episode_seed: int | None = None
        # Whether a reset has seeded the generator that draws the seed of
        # each reset() given none. Until one has, reset() runs `base_seed`.
        self._seeded = False
        # That generator when gymnasium is absent. With it, the generator is
        # gymnasium's own `np_random`. See `_seed_generator`.
        self._fallback_rng = None

    @property
    def net_worth(self) -> float:
        """The account's net worth now, in dollars; 0.0 before :meth:`reset`."""
        if self._engine is None or self._portfolio is None:
            return 0.0
        return float(self._portfolio.net_worth(self._engine))

    @property
    def episode_seed(self) -> int | None:
        """The seed of the market this episode runs; None before :meth:`reset`."""
        return self._episode_seed

    @property
    def engine(self) -> Any:
        """This episode's market, as a read-only
        :class:`~tradefloor.sandbox.MarketView`; the live engine under
        ``trusted_agents=True``. None before :meth:`reset`."""
        return self._engine if self.trusted_agents else self._shown[0]

    @property
    def portfolio(self) -> Any:
        """This episode's book, as a read-only
        :class:`~tradefloor.sandbox.PortfolioView`; the live portfolio
        under ``trusted_agents=True``. None before :meth:`reset`."""
        return self._portfolio if self.trusted_agents else self._shown[1]

    # -- gym API ----------------------------------------------------------

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        """Start a fresh episode.

        ``seed`` selects the market. Passing a different one gives a different
        market, so an agent trained on one seed can be evaluated on a market
        it has not seen. Any integer from 0 to
        ``2**64 - 1``, checked before Gymnasium's own generator sees it, so a
        refusal names the engine's range rather than numpy's.

        With ``seed=None`` the first reset runs the constructor's seed, and
        each later one runs a new seed below ``2**32`` drawn from the env's
        generator. ``reset(seed=n)`` reseeds that generator, so the markets
        that follow it are the same on every run. ``info["seed"]`` is the
        seed the episode ran.

        With a pool of ``seeds``, every reset given no seed draws one of
        them, the first included: the constructor's ``seed`` (or the latest
        ``reset(seed=n)``) seeds the draw. ``reset(seed=n)`` runs market
        ``n`` when ``n`` is in the pool; outside it, ``n`` seeds the draw,
        so a vector env's per-worker seeds stay inside the pool.
        ``info["seed"]`` always names the market run.
        """
        if seed is not None:
            seed = check_seed(seed)
            self._seed_generator(seed)
            # With a pool, a seed outside it seeds the draw rather than
            # naming a market: SB3's vector envs and `make_vec` hand each
            # worker a seed of its own, and running those markets would
            # train outside the pool and build an engine for each.
            episode_seed = (seed if self.seeds is None or seed in self.seeds
                            else self._draw_seed())
        elif not self._seeded:
            self._seed_generator(self.base_seed)
            episode_seed = (self.base_seed if self.seeds is None
                            else self._draw_seed())
        else:
            episode_seed = self._draw_seed()
        self._seeded = True
        self._episode_seed = episode_seed
        self._episode_scenario(options)

        engine = self._build(episode_seed)
        portfolio = Portfolio(cash=self.starting_cash,
                              max_leverage=self.max_leverage,
                              commission_bps=self.commission_bps,
                              borrow_bps=self.borrow_bps)
        self._engine, self._portfolio = engine, portfolio
        # Built once per episode, so `env.engine` is one object for the
        # episode and a new one after the next reset, as it always was.
        self._shown = (MarketView(engine), PortfolioView(portfolio, engine))
        self._step = 0
        self._drive(engine, 0)
        open_day(engine)
        # The cash dividends the open made payable (none at an episode's
        # first open, and none on a model without dividends).
        portfolio.collect_dividends(engine)
        portfolio.settle_open(engine)
        self._prev_prices = self._prices()
        self._prev_worth = portfolio.net_worth(engine)
        self._peak = self._prev_worth
        # The info dict names the episode's market: the seed that drew it
        # and the model that priced it, so a training log can cite both.
        info = {"seed": episode_seed,
                "model_fingerprint": engine.model_fingerprint}
        if self.trusted_agents:
            # Only when set, so every sandboxed info dict is the one it was.
            info["trusted"] = True
        return self._observe(), info

    def step(self, action):
        if self._engine is None or self._portfolio is None:
            raise ValidationError("call reset() before step()")
        engine, portfolio = self._engine, self._portfolio

        action = self._targets(action)
        action, scaled = self._within_cap(action)

        worth_before = portfolio.net_worth(engine)
        rejected, traded, cost = self._rebalance(action)

        # The clock advances within the day, so an episode traverses trading
        # days rather than replaying each one's opening minutes. See
        # `harness.session_clock` for the measurement.
        engine.run_session(
            *session_clock(self.start, self._step % self.steps_per_day,
                           self.ticks_per_step),
            self.ticks_per_step,
            fills=portfolio.pending_flow())
        portfolio.clear_flow()

        self._step += 1
        if self._step % self.steps_per_day == 0:
            if self.margin_interest:
                # Before the close, as the harness books it: the day's
                # interest at the rate the day traded under (and the
                # borrow fee, which `accrue` charges after it).
                portfolio.accrue(engine)
            elif self.borrow_bps:
                portfolio.borrow_fee(engine)
            engine.close_market()
            # Variation margin and a margin call at the close; nothing without futures.
            portfolio.settle_close(engine)
            if self._step < self.max_steps:
                self._drive(engine, self._step // self.steps_per_day)
                open_day(engine)
                # Collected at the open, before the reward is marked, so the
                # ex-date drop and what the holder is paid net in one step.
                portfolio.collect_dividends(engine)
                portfolio.settle_open(engine)

        worth = portfolio.net_worth(engine)
        # Every reward is measured AFTER the market moved, so it includes
        # the cost of the agent's own footprint. See `_reward`.
        pnl = worth - self._prev_worth
        simple = pnl / self._prev_worth if self._prev_worth > 0 else 0.0
        peak_before = self._peak
        self._peak = max(self._peak, worth)
        drawdown_before = 1.0 - self._prev_worth / peak_before if peak_before > 0 else 0.0
        drawdown = 1.0 - worth / self._peak if self._peak > 0 else 0.0
        turnover = traded / worth_before if worth_before > 0 else 0.0
        reward = self._reward(worth, turnover, drawdown - drawdown_before)
        self._prev_worth = worth

        terminated = worth <= 0.0     # insolvent: the episode is genuinely over
        truncated = self._step >= self.max_steps and not terminated

        info = {
            "net_worth": worth,
            "cash": portfolio.cash,
            "leverage": portfolio.leverage(engine),
            "rejected": rejected,
            # True when the action's weights asked for more than the
            # leverage cap and were scaled down to fit. See `_within_cap`.
            "scaled": scaled,
            "step": self._step,
            # The account's own figures, whatever the reward: the step's P&L
            # in dollars and as a fraction of the net worth it started from.
            "pnl": pnl,
            "return": simple,
            # Dollars traded this step over the net worth before trading.
            "turnover": turnover,
            # What the fills paid against the last price before trading, in
            # dollars: spread and impact. Already inside `pnl`; reported, not
            # charged a second time.
            "trading_cost": cost,
            # How far net worth stands below the episode's peak, a fraction.
            "drawdown": drawdown,
        }
        if self.reward_mode != "vector":
            reward = float(reward)
        return self._observe(), reward, bool(terminated), bool(truncated), info

    def render(self):
        """One line of text under ``render_mode="ansi"``; None otherwise."""
        if self.render_mode != "ansi" or self._engine is None:
            return None
        assert self._portfolio is not None
        worth = self._portfolio.net_worth(self._engine)
        day = min(self._step // self.steps_per_day + 1, self.days)
        held = ", ".join(
            f"{t} {self._portfolio.positions[t].quantity:+.0f}"
            for t in self._engine.tickers
            if self._portfolio.positions.get(t, _Zero).quantity)
        return (f"seed {self._episode_seed} day {day} "
                f"step {self._step}/{self.max_steps} "
                f"net worth {worth:,.2f} cash {self._portfolio.cash:,.2f} "
                f"leverage {self._portfolio.leverage(self._engine):.2f} "
                f"[{held or 'flat'}]")

    # -- internals --------------------------------------------------------

    def _seed_generator(self, seed: int) -> None:
        """Seed the generator that draws the seed of a reset given none."""
        if _gym is not None:
            # Gymnasium keeps its own generator on the base class and its API
            # checker enforces that reset seeds it. That generator is the one
            # `_draw_seed` reads; the market itself draws nothing from it,
            # since all of its randomness lives in the engine's PCG32 stream.
            super().reset(seed=seed)
        else:
            # Built the way gymnasium's `seeding.np_random` builds its
            # generator, so the drawn seeds are the same with gymnasium
            # installed or without it.
            self._fallback_rng = _np.random.Generator(
                _np.random.PCG64(_np.random.SeedSequence(seed)))

    def _build(self, seed: int) -> Engine:
        """The episode's engine: a fork of the pooled opening, or a new build."""
        if self.seeds is None or seed not in self.seeds:
            return Engine(seed=seed, universe=self.universe,
                          macro_state=self.macro, model=self.model)
        opening = self._openings.get(seed)
        if opening is None:
            opening = Engine(seed=seed, universe=self.universe,
                             macro_state=self.macro, model=self.model)
            self._openings[seed] = opening
        # A copy of everything the engine holds, generator included, so the
        # episode is the one a new build would run, bit for bit
        # (`tests/test_gym_registry.py` checks it).
        return opening.fork(1)[0]

    def _targets(self, action):
        """The action as one target weight per name, clipped to its range."""
        if self.action_mode == "discrete":
            try:
                value = _np.asarray(action).reshape(-1)[0] if _np.ndim(action) else action
                if isinstance(value, (bool, _np.bool_)):
                    raise TypeError
                number = float(value)
            except (TypeError, ValueError, IndexError):
                raise ValidationError(
                    f"a discrete action is 0, 1 or 2, got {action!r}") from None
            # Refused rather than truncated: int(1.9) is 1, flat, and a
            # policy that meant "nearly long" would trade the wrong side.
            if number not in (0.0, 1.0, 2.0):
                raise ValidationError(f"a discrete action is 0, 1 or 2, got {action!r}")
            index = int(number)
            return _np.array([index - 1.0], dtype=_np.float64)

        width = self.n + 1 if self.action_mode == "allocation" else self.n
        action = _np.asarray(action, dtype=_np.float64).reshape(-1)
        if action.shape[0] != width:
            raise ValidationError(
                f"action has {action.shape[0]} entries, expected {width}"
            )
        if not _np.all(_np.isfinite(action)):
            raise ValidationError("action contains non-finite values")
        if self.action_mode == "weights":
            # Clipped rather than rejected. A policy emitting 1.3 early in
            # training is normal, and killing the episode for it would make
            # the environment teach optimiser hygiene instead of trading.
            return _np.clip(action, -1.0, 1.0)
        # Allocation: clipped to [0, 1], then each entry over their sum, the
        # last entry being cash. Every name's weight is its share of the
        # whole, so gross exposure is at most 1 and there is no short. An
        # action of all zeros holds cash.
        action = _np.clip(action, 0.0, 1.0)
        total = float(action.sum())
        if total <= 0.0:
            return _np.zeros(self.n, dtype=_np.float64)
        return action[:self.n] / total

    def _reward(self, worth: float, turnover: float,
                drawdown_increase: float) -> "float | _np.ndarray":
        """The step's reward under the configured profile.

        ``pnl``: the change in net worth, dollars. ``return``: that change
        over the net worth before it. ``log_return``: the log of the ratio,
        so an episode's rewards sum to the log of its growth. An insolvent
        step's ratio is floored at ``1e-12`` (a log reward of about -27.6),
        since the log of zero or less has no value; the episode ends there.

        The penalties are shaping, not costs: fills' costs are already in
        net worth, so the reward pays them once. ``turnover_penalty`` times
        the step's turnover, and ``drawdown_penalty`` times how much the
        drawdown below the episode's peak grew this step, are subtracted.

        ``vector`` returns three objectives (:data:`OBJECTIVES`) for
        MO-Gymnasium: the log return as above; minus the turnover, which
        measures how much the policy trades and not what trading cost
        (already inside the log return, so no cost is counted twice); and
        minus the growth of the drawdown, 0 or less (-1 is the whole peak
        lost, and a leveraged account can go below). Its space is
        ``reward_space``.
        """
        prev = self._prev_worth
        if self.reward_mode == "pnl":
            return worth - prev
        ratio = worth / prev if prev > 0 else 1.0
        if self.reward_mode == "vector":
            return _np.array([float(_np.log(max(ratio, _LOG_FLOOR))),
                              -turnover, -max(drawdown_increase, 0.0)],
                             dtype=_np.float64)
        if self.reward_mode == "return":
            base = ratio - 1.0
        else:
            base = float(_np.log(max(ratio, _LOG_FLOOR)))
        return (base - self.turnover_penalty * turnover
                - self.drawdown_penalty * max(drawdown_increase, 0.0))

    def _draw_seed(self) -> int:
        """The next episode's seed, drawn from the seeded generator."""
        rng = self.np_random if _gym is not None else self._fallback_rng
        if self.seeds is not None:
            return self.seeds[int(rng.integers(len(self.seeds)))]
        # Below 2**32: plenty of markets for any training run, and short
        # enough to read in a log and to survive a JSON round trip through
        # JavaScript, whose numbers lose integers above 2**53.
        return int(rng.integers(2**32))

    def _within_cap(self, weights):
        """See :func:`_cap`."""
        return _cap(weights, self.max_leverage)

    def _prices(self):
        # Asserted rather than assumed: these helpers are only reachable after
        # reset(), but nothing enforced that across a method boundary, and a
        # helper called early would have failed on None with a worse message.
        assert self._engine is not None, "engine not built - call reset()"
        return _prices_of(self._engine, self.n)

    def _rebalance(self, weights) -> tuple[int, float, float]:
        """See :func:`_rebalance_book`."""
        assert self._engine is not None and self._portfolio is not None
        return _rebalance_book(self._engine, self._portfolio, weights,
                               self._prices())

    def _observe(self):
        assert self._engine is not None and self._portfolio is not None
        prices = self._prices()
        returns = _log_returns(prices, self._prev_prices)
        self._prev_prices = prices
        return _account_observation(self._engine, self._portfolio, prices, returns)

    def __getattr__(self, name: str) -> Any:
        # Only reached when normal lookup fails. With gymnasium installed
        # `__init__` sets both spaces, so this refuses them only without it:
        # the env steps without gymnasium, but a trainer that reads
        # `action_space` failed on a bare missing attribute.
        if name in ("action_space", "observation_space"):
            raise AttributeError(
                f"TradingEnv has no {name} without gymnasium, which defines "
                f"the spaces. Install it with: {_INSTALL}")
        raise AttributeError(
            f"{type(self).__name__!r} object has no attribute {name!r}")

    # -- research interface: forks and scenarios ---------------------------

    @property
    def scenario_label(self) -> str | None:
        """The label of the scenario this episode runs, or None.

        On the env rather than in ``info`` or the observation, so a policy
        is not told which stress path its market is on.
        """
        return self._scenario_label

    def fork(self, count: int = 1, *, scenario: Any = _KEEP) -> list["TradingEnv"]:
        """``count`` independent copies of this env, mid-episode, as it stands.

        Each copy holds a copy of the engine (exact: every column, the
        generator position and the day's news), a copy of the account, and
        the episode's counters, so stepping a copy with the actions the
        original takes gives the original's observations and rewards, bit
        for bit. The copies share no state with the original or each other.

        ``scenario`` replaces the episode's scenario in the copies from the
        next open on (the scenario's day 0 is that open), keeping the
        current one when not passed: a Scenario, a packaged scenario's
        name, or None for no scenario from the next open. The rest of the
        current day runs as it would have. A replaced scenario's holds and
        ramps still open end at that open, with the level each found put back.

        This is a research tool, outside the Gymnasium interface. A policy
        that steps a copy before acting has seen the market ahead, so a
        benchmark policy must never be handed one. The copy's engine counts
        the fork (``engine.copy_count``), which is what the sandbox's tamper
        check reads.
        """
        if self._engine is None or self._portfolio is None:
            raise ValidationError("call reset() before fork()")
        if count < 1:
            raise ValidationError(f"count must be at least 1, got {count}")
        import copy

        engines = self._engine.fork(count)
        out = []
        for engine in engines:
            twin = copy.copy(self)
            twin._engine = engine
            twin._portfolio = copy.deepcopy(self._portfolio)
            twin._shown = (MarketView(engine), PortfolioView(twin._portfolio, engine))
            twin._prev_prices = None if self._prev_prices is None else self._prev_prices.copy()
            twin._openings = dict(self._openings)
            twin._fallback_rng = copy.deepcopy(self._fallback_rng)
            # The spaces carry generators of their own (``sample()``).
            twin.action_space = copy.deepcopy(self.action_space)
            twin.observation_space = copy.deepcopy(self.observation_space)
            if hasattr(self, "reward_space"):
                twin.reward_space = copy.deepcopy(self.reward_space)
            if _gym is not None and getattr(self, "_np_random", None) is not None:
                twin._np_random = copy.deepcopy(self._np_random)
            if scenario is _KEEP:
                twin._scenario = copy.deepcopy(self._scenario)
                twin._released = dict(self._released)
            else:
                twin._scenario, twin._scenario_label = _fresh_scenario(scenario)
                # The replaced scenario's open holds and ramps end at the
                # next open. On a field nothing else moves (quoted depth,
                # tariffs) its own release would have put the level back
                # when the window closed, and it no longer runs to do so.
                twin._released = _open_windows(
                    self._scenario, self._step // self.steps_per_day
                    - self._scenario_day0, self._released)
                # The day already open is `step // steps_per_day` (a reset
                # opens day 0, and the step that closes a day opens the
                # next), so the next open is the one after it.
                twin._scenario_day0 = self._step // self.steps_per_day + 1
            out.append(twin)
        return out

    def _episode_scenario(self, options: dict | None) -> None:
        """Pick this episode's scenario: the options' choice, or a draw."""
        chosen: Any = None
        if options and "scenario" in options:
            chosen = options["scenario"]
        elif self.scenarios is not None:
            if len(self.scenarios) == 1:
                chosen = self.scenarios[0]
            else:
                rng = self.np_random if _gym is not None else self._fallback_rng
                chosen = self.scenarios[int(rng.integers(len(self.scenarios)))]
        self._scenario, self._scenario_label = _fresh_scenario(chosen)
        self._scenario_day0 = 0
        self._released = {}

    def _drive(self, engine: Engine, day: int) -> None:
        """Apply the scenario's interventions for episode ``day``, before its open."""
        if self._released and day >= self._scenario_day0:
            from .interventions import TARGETS

            for target, level in self._released.items():
                TARGETS[target].write(engine, level)
            self._released = {}
        if self._scenario is not None and day >= self._scenario_day0:
            self._scenario.apply(engine, day - self._scenario_day0)

    def close(self):
        self._engine = None
        self._portfolio = None
        self._shown = (None, None)
        self._openings.clear()


#: What `TradingEnv._within_cap` allows a fill to cost, as a fraction of
#: what it buys, when it scales an over-cap action. Measured on 540 trades
#: from flat (3 to 20 names, six random rosters each, all-ones and random
#: signed actions, the default 2x cap), fills cost at most 0.40% of what they
#: bought at the default 1,000,000 of cash, 0.88% at 10,000,000 and 1.0% at
#: 100,000,000, where the thinnest books filled only part of each order. The
#: cap refused none of the 540.
_FILL_COST = 0.01


class _ZeroPosition:
    """Stand-in for an unheld instrument, so lookups need no branch."""

    __slots__ = ()
    quantity = 0.0


_Zero = _ZeroPosition()

def _fresh_scenario(item: Any) -> tuple[Any, str | None]:
    """A scenario ready for one run, and its label: a copy, never shared,
    because a scenario keeps the trail of what it fired."""
    if item is None:
        return None, None
    import copy

    from .scenario import Scenario

    if isinstance(item, str):
        scenario = Scenario.load(item)
    elif isinstance(item, Scenario):
        scenario = copy.deepcopy(item)
    else:
        raise ValidationError(
            f"a scenario is a tradefloor.Scenario, a packaged scenario's "
            f"name or None, got {type(item).__name__}")
    return scenario, (scenario.name or (item if isinstance(item, str) else None))


def _open_windows(scenario: Any, day: int, pending: dict[str, Any]) -> dict[str, Any]:
    """The levels to put back when ``scenario`` stops at the next open.

    A scenario keeps, per field nothing else moves, the level before its
    first hold or ramp on it (``_baselines``), and drops it at the release.
    What is left on scenario ``day`` is a window still open, unless a
    permanent shock on the same field has begun, which is meant to stay.
    ``pending`` is a release this env already owes, and its levels come
    from earlier, so they win.
    """
    out = dict(pending)
    if scenario is None or day < 0:
        return out
    stays = {item.target for item in scenario.interventions
             if item.shape == "permanent" and item.at <= day}
    for target, level in scenario._baselines.items():
        if target not in stays:
            out.setdefault(target, level)
    return out


def _scenario_pool(scenarios: Any) -> tuple | None:
    if scenarios is None:
        return None
    if isinstance(scenarios, str) or not hasattr(scenarios, "__iter__"):
        scenarios = (scenarios,)
    pool = tuple(scenarios)
    if not pool:
        raise ValidationError("scenarios must hold at least one entry, or be None")
    for item in pool:
        _fresh_scenario(item)           # refuses a bad entry now, not mid-run
    return pool


# -- the account's arithmetic, shared with tradefloor.marl ------------------

def _cap(weights, max_leverage):
    """The target weights, scaled down if they ask for more than the cap.

    Returns the weights and whether they were scaled. An action whose
    absolute weights sum past the cap is scaled as a whole to a gross of
    ``max_leverage / (1 + _FILL_COST * max_leverage)``: the most a book
    can hold at the cap after paying fills that cost ``_FILL_COST`` of
    what they buy. Scaling every weight by one factor keeps the action's
    proportions, so the position a policy gets does not depend on which
    name comes first in the roster.
    """
    if max_leverage is None:
        return weights, False
    room = max_leverage / (1.0 + _FILL_COST * max_leverage)
    gross = float(_np.abs(weights).sum())
    if gross <= room:
        return weights, False
    return weights * (room / gross), True


def _prices_of(engine: Engine, n: int):
    import struct
    return _np.array(struct.unpack("<%dd" % n, engine.prices()), dtype=_np.float64)


def _log_returns(prices, previous):
    # Log returns, not levels: a level says nothing without its history,
    # and the range across a roster spans two orders of magnitude.
    with _np.errstate(divide="ignore", invalid="ignore"):
        returns = _np.log(prices / previous)
    return _np.nan_to_num(returns, nan=0.0, posinf=0.0, neginf=0.0)


def _rebalance_book(engine: Engine, portfolio: Portfolio, weights,
                    prices) -> tuple[int, float, float]:
    """Trade ``portfolio`` towards the target weights.

    Returns how many trades were refused, the dollars traded, and what
    the fills paid against the last price before trading.
    """
    worth = portfolio.net_worth(engine)
    shrinking, growing = [], []
    for i, ticker in enumerate(engine.tickers):
        if prices[i] <= 0:
            continue
        target = weights[i] * worth / prices[i]
        held = portfolio.positions.get(ticker, _Zero).quantity
        delta = target - held
        # A threshold, so floating-point dust does not generate a trade
        # every step. One share is the smallest unit anyone would act on.
        if abs(delta) < 1.0:
            continue
        (shrinking if abs(target) < abs(held) else growing).append(
            (ticker, delta))
    # Every trade that shrinks a position goes before any that grows one.
    # In roster order, a move from one name at 1.9x into another at 1.9x
    # bought first when the new name came first, and the cap refused it.
    rejected = 0
    traded = cost = 0.0
    last = dict(zip(engine.tickers, prices))
    for ticker, delta in shrinking + growing:
        try:
            fill = portfolio.execute(engine, ticker, delta)
            quantity = float(fill.get("quantity", 0.0))
            traded += abs(float(fill.get("notional", 0.0)))
            cost += quantity * (float(fill.get("price", last[ticker])) - last[ticker])
        except (OrderError, ValidationError):
            # A refused trade is information, not a failure. Being unable
            # to reach a target -- because the book is thin or leverage is
            # capped -- is a fact about the action, and the agent should
            # experience it rather than have the episode die.
            rejected += 1
    return rejected, traded, cost


def _account_observation(engine: Engine, portfolio: Portfolio, prices, returns):
    """Returns, holdings over net worth, and cash over net worth."""
    worth = portfolio.net_worth(engine)
    denom = worth if worth > 0 else 1.0
    holdings = _np.array(
        [portfolio.positions.get(t, _Zero).quantity * p / denom
         for t, p in zip(engine.tickers, prices)],
        dtype=_np.float64,
    )
    cash_fraction = _np.array([portfolio.cash / denom], dtype=_np.float64)
    return _np.ascontiguousarray(
        _np.concatenate([returns, holdings, cash_fraction]), dtype=_np.float64
    )


#: What an action means. See `TradingEnv._targets`.
_ACTION_MODES = ("weights", "allocation", "discrete")
#: What a step pays. See `TradingEnv._reward`.
_REWARDS = ("pnl", "return", "log_return", "vector")
#: The least growth ratio a log reward reads, for an insolvent step.
_LOG_FLOOR = 1e-12

#: Market seeds for evaluation. A reset given no seed draws below 2**32, so
#: no training episode an env's generator draws can land on one of these;
#: every seed here is at or above 2**32. A study that picks its own training
#: seeds keeps them below 2**32 and this stays disjoint.
HELD_OUT_SEEDS = range(2**32, 2**32 + 10_000)

#: The preset every registered environment pins. A registered id's markets
#: must not move when the library's default preset does, so a new default
#: preset is a new version of each id, not a change to this one.
REGISTERED_MODEL = "pt-v22"

_COMMON = {
    "names": 8,
    "roster_seed": 7,
    "days": 20,
    "steps_per_day": 6,
    "ticks_per_step": 65,
    "cash": 1_000_000.0,
    "model": REGISTERED_MODEL,
    "reward": "log_return",
    "margin_interest": True,
}

#: Each registered id and the constructor arguments it fixes. Any of them
#: can be overridden at ``gym.make(id, **kwargs)``; an overridden env is
#: not the registered benchmark and should be reported as its arguments.
REGISTERED: dict[str, dict[str, Any]] = {
    "Tradefloor/Trading-v0": {**_COMMON, "action_mode": "weights",
                              "max_leverage": 2.0},
    "Tradefloor/Portfolio-v0": {**_COMMON, "action_mode": "allocation",
                                "max_leverage": 2.0},
    "Tradefloor/SingleName-v0": {**_COMMON, "names": 1,
                                 "action_mode": "discrete",
                                 "max_leverage": 2.0},
}


#: The objectives ``reward="vector"`` returns, in order. See `TradingEnv._reward`.
OBJECTIVES = ("log_return", "neg_turnover", "neg_drawdown_increase")


if _gym is not None:
    class AccountInfo(_gym.Wrapper, _gym.utils.RecordConstructorArgs):
        """A tradefloor env whose reset ``info`` has every step's keys.

        Minari stores infos only when every one has the same keys. A reset's
        info names the seed and the model, which Minari's episode metadata
        and :func:`tradefloor.rl.collect_dataset`'s description already
        carry, so under this wrapper a reset reports the account at the
        start instead: its net worth, cash and leverage as the portfolio
        reads them, and zero for everything a step has not done yet.
        """

        def __init__(self, env):
            _gym.utils.RecordConstructorArgs.__init__(self)
            _gym.Wrapper.__init__(self, env)

        def reset(self, **kwargs):
            obs, _ = self.env.reset(**kwargs)
            inner = self.env.unwrapped
            book, engine = inner._portfolio, inner._engine
            worth = float(book.net_worth(engine))
            return obs, {"net_worth": worth, "cash": float(book.cash),
                         "leverage": float(book.leverage(engine)),
                         "rejected": 0, "scaled": False, "step": 0,
                         "pnl": 0.0, "return": 0.0, "turnover": 0.0,
                         "trading_cost": 0.0, "drawdown": 0.0}


#: The multi-objective id: ``Portfolio-v0`` with ``reward="vector"``.
MO_ID = "Tradefloor/PortfolioMO-v0"


def register_envs() -> list[str]:
    """Register the environments in :data:`REGISTERED` with Gymnasium.

    Runs when this module is imported, so ``import tradefloor.gym`` is all
    ``gym.make("Tradefloor/Trading-v0")`` needs, and
    ``gym.make("tradefloor.gym:Tradefloor/Trading-v0")`` imports it for you.
    An id already registered is left alone, so calling it twice is harmless.
    Returns the ids registered by this call.
    """
    gym = _require(_gym, "gymnasium")
    added = []
    for env_id, kwargs in REGISTERED.items():
        if env_id in gym.registry:
            continue
        gym.register(id=env_id, entry_point="tradefloor.gym:TradingEnv",
                     kwargs=dict(kwargs))
        added.append(env_id)
    if MO_ID not in gym.registry:
        # Gymnasium's checker requires a scalar reward, so it is off for
        # this id, as mo_gymnasium.make turns it off for its own.
        gym.register(id=MO_ID, entry_point="tradefloor.gym:TradingEnv",
                     kwargs={**REGISTERED["Tradefloor/Portfolio-v0"],
                             "reward": "vector"},
                     disable_env_checker=True)
        added.append(MO_ID)
    return added


if _gym is not None and _np is not None:
    register_envs()
