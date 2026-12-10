"""Several learning agents trading in one market, as a PettingZoo ParallelEnv.

```python
from tradefloor.marl import MarketEnv

env = MarketEnv(agents=3, seed=0)
observations, infos = env.reset(seed=42)
while env.agents:
    actions = {a: env.action_space(a).sample() for a in env.agents}
    observations, rewards, terminations, truncations, infos = env.step(actions)
```

It needs ``numpy`` and ``gymnasium`` (``pip install "tradefloor[rl]"``).
``pettingzoo`` is optional: ``pip install pettingzoo``. Without it the
class still runs, and only the API test helpers need the package.

## One market, one book, several accounts

Every agent holds its own :class:`~tradefloor.portfolio.Portfolio` (its
own cash, positions, leverage cap and borrowing charge) on one engine. An
agent's action is a target weight per name, as in
``Tradefloor/Trading-v0``, and its trades fill against the same order books
as every other agent's, so one agent's buying raises the price the next
one pays. The step's combined flow reaches the session as one footprint,
the way :class:`tradefloor.World` runs a cohort.

The simulator's own participants (the market makers and the background
flow) keep trading throughout. The learning agents trade inside that
market; they are not the whole of it.

## Simultaneous moves, and who goes first

The Parallel API is the honest shape: every agent sees the same prices,
and all of them choose before any executes. Execution then needs an order,
since a fill takes book levels the next order would have met. On a model
with ``book_arrival_shuffle`` on (pt-v22, the registered preset) the order
is the engine's own seeded shuffle, fresh each step, as ``World`` uses it.
On a model without it the env shuffles with a generator of its own seeded
from the episode's seed, the day and the step, so no agent goes first by
its name and the episode still replays.

## What an agent sees

The observation is ``Tradefloor/Trading-v0``'s: each name's log return
since the last step, the agent's own holdings over its own net worth, and
its own cash over its net worth. Nothing about any other agent's account or
orders reaches it. ``infos[agent]`` carries the agent's own figures only.

## Rewards and endings

Each agent's reward is the log of its own net worth after the step over
before it. An agent whose net worth reaches zero is terminated and leaves
``env.agents``; the others trade on. Its account stays in the market and
places no more orders: its positions still pay dividends, borrowing still
charges interest, and a margin call still closes its contracts. Every
remaining agent is truncated together after the last step, and a step after
that is refused.
"""

from __future__ import annotations

import math
from typing import Any

from ._core import Engine, ValidationError, check_seed
from .gym import (_FILL_COST, _LOG_FLOOR, _account_observation, _cap,  # noqa: F401
                  _log_returns, _prices_of, _rebalance_book, _require, _np)
from .harness import open_day, session_clock
from .portfolio import Portfolio

try:  # pragma: no cover
    from pettingzoo import ParallelEnv as _Base
except ImportError:  # pragma: no cover
    _Base = object  # type: ignore[assignment,misc]

#: The preset the default construction pins, as the Gymnasium ids do.
DEFAULT_MODEL = "pt-v22"


class MarketEnv(_Base):
    """``agents`` trading accounts in one market. See the module docstring."""

    metadata = {"name": "tradefloor_market_v0", "render_modes": ["ansi"],
                "is_parallelizable": True, "render_fps": 4}

    def __init__(self, *, agents: int = 2, names: int = 8, roster_seed: int = 7,
                 universe=None, seed: int = 0, days: int = 20,
                 steps_per_day: int = 6, ticks_per_step: int = 65,
                 cash: float = 1_000_000.0, max_leverage: float | None = 2.0,
                 margin_interest: bool = True, model: Any = DEFAULT_MODEL,
                 start: tuple[int, int, int] = (9, 30, 3),
                 render_mode: str | None = None,
                 commission_bps: float = 0.0, borrow_bps: float = 0.0) -> None:
        _require(_np, "numpy")
        from .gym import _gym
        _require(_gym, "gymnasium")
        if int(agents) < 1:
            raise ValidationError(f"agents must be 1 or more, got {agents}")
        if universe is None:
            from . import Universe
            universe = Universe.random(int(names), seed=int(roster_seed))
        from .universe_util import as_universe
        self.universe = as_universe(universe)
        self.n = len(self.universe)
        self.possible_agents = [f"trader_{i}" for i in range(int(agents))]
        self.agents: list[str] = []
        self.base_seed = check_seed(seed)
        self.days, self.steps_per_day = int(days), int(steps_per_day)
        self.ticks_per_step = int(ticks_per_step)
        for label, count in (("days", self.days), ("steps_per_day", self.steps_per_day),
                             ("ticks_per_step", self.ticks_per_step)):
            if count < 1:
                raise ValidationError(f"{label} must be 1 or more, got {count}.")
        self.max_steps = self.days * self.steps_per_day
        self.starting_cash = float(cash)
        self.max_leverage = max_leverage
        self.margin_interest = bool(margin_interest)
        #: Every account's fee schedule (`Portfolio`): a commission in basis
        #: points of each fill's notional and a stock-borrow fee in basis
        #: points a year on shorts. Both 0 by default. Checked here.
        Portfolio(commission_bps=commission_bps, borrow_bps=borrow_bps)
        self.commission_bps = float(commission_bps)
        self.borrow_bps = float(borrow_bps)
        self.model = model
        self.start = start
        self.render_mode = render_mode
        self._engine: Engine | None = None
        self._view = None
        self._peak: dict[str, float] = {}
        self._books: dict[str, Portfolio] = {}
        self._worth: dict[str, float] = {}
        self._prev_prices = None
        self._step = 0
        self._episode_seed: int | None = None
        self._rng = _np.random.Generator(_np.random.PCG64(self.base_seed))
        self._seeded = False

        from gymnasium import spaces

        self.observation_spaces = {
            a: spaces.Box(-_np.inf, _np.inf, (2 * self.n + 1,), _np.float64)
            for a in self.possible_agents}
        self.action_spaces = {
            a: spaces.Box(-1.0, 1.0, (self.n,), _np.float64)
            for a in self.possible_agents}

    def observation_space(self, agent: str):
        return self.observation_spaces[agent]

    def action_space(self, agent: str):
        return self.action_spaces[agent]

    @property
    def engine(self):
        """The shared market as a read-only view, one per episode; None before reset."""
        return self._view

    def reset(self, seed: int | None = None, options: dict | None = None):
        if seed is not None:
            episode_seed = check_seed(seed)
            self._rng = _np.random.Generator(_np.random.PCG64(episode_seed))
        elif not self._seeded:
            episode_seed = self.base_seed
        else:
            # Below 2**32, as the single-agent env draws, so
            # tradefloor.gym.HELD_OUT_SEEDS stays unreachable here too.
            episode_seed = int(self._rng.integers(2**32))
        self._seeded = True
        self._episode_seed = episode_seed
        engine = Engine(seed=episode_seed, universe=self.universe, model=self.model)
        self._engine = engine
        from .sandbox import MarketView
        self._view = MarketView(engine)
        self.agents = list(self.possible_agents)
        self._books = {a: Portfolio(cash=self.starting_cash,
                                    max_leverage=self.max_leverage, owner=a,
                                    margin_interest=self.margin_interest,
                                    commission_bps=self.commission_bps,
                                    borrow_bps=self.borrow_bps)
                       for a in self.agents}
        self._step = 0
        open_day(engine)
        for a in self.agents:
            self._books[a].collect_dividends(engine)
            self._books[a].settle_open(engine)
        prices = _prices_of(engine, self.n)
        self._prev_prices = prices
        zero = _np.zeros(self.n, dtype=_np.float64)
        self._worth = {a: self._books[a].net_worth(engine) for a in self.agents}
        self._peak = dict(self._worth)
        observations = {a: _account_observation(engine, self._books[a], prices, zero)
                        for a in self.agents}
        infos = {a: {"seed": episode_seed,
                     "model_fingerprint": engine.model_fingerprint}
                 for a in self.agents}
        return observations, infos

    def _order(self, labels: list[str]) -> list[str]:
        """The step's execution order. See the module docstring."""
        assert self._engine is not None
        day, step_of_day = divmod(self._step, self.steps_per_day)
        if float(self._engine.model_params.get("book_arrival_shuffle", 0.0)) > 0.0:
            return list(self._engine.arrival_order(day, step_of_day, list(labels)))
        rng = _np.random.Generator(_np.random.PCG64(
            [self._episode_seed or 0, day, step_of_day]))
        return [labels[i] for i in rng.permutation(len(labels))]

    def step(self, actions: dict[str, Any]):
        if self._engine is None:
            raise ValidationError("call reset() before step()")
        if not self.agents:
            raise ValidationError(
                "the episode is over (no agent is left); call reset()")
        engine = self._engine
        unknown = set(actions) - set(self.agents)
        if unknown:
            raise ValidationError(f"actions for agents not in the market: {sorted(unknown)}")
        targets, scaled = {}, {}
        for a in self.agents:
            raw = actions.get(a)
            if raw is None:
                raise ValidationError(f"no action for {a}; every live agent acts each step")
            w = _np.asarray(raw, dtype=_np.float64).reshape(-1)
            if w.shape[0] != self.n or not _np.all(_np.isfinite(w)):
                raise ValidationError(
                    f"{a}'s action must be {self.n} finite weights, got {raw!r}")
            targets[a], scaled[a] = _cap(_np.clip(w, -1.0, 1.0), self.max_leverage)

        prices = _prices_of(engine, self.n)
        worth_before = {a: self._books[a].net_worth(engine) for a in self.agents}
        done: dict[str, tuple[int, float, float]] = {}
        order = self._order(list(self.agents))
        for a in order:
            done[a] = _rebalance_book(engine, self._books[a], targets[a], prices)

        engine.run_session(
            *session_clock(self.start, self._step % self.steps_per_day,
                           self.ticks_per_step),
            self.ticks_per_step, fills=self._merged_flow())
        for book in self._books.values():
            book.clear_flow()

        self._step += 1
        if self._step % self.steps_per_day == 0:
            # Every account, a departed one's too: its positions are still
            # in the market, and only its orders have stopped.
            books = [self._books[a] for a in self.possible_agents]
            if self.margin_interest:
                for book in books:
                    book.accrue(engine)       # the borrow fee too, after the interest
            elif self.borrow_bps:
                for book in books:
                    book.borrow_fee(engine)
            engine.close_market()
            for book in books:
                book.settle_close(engine)
            if self._step < self.max_steps:
                open_day(engine)
                for book in books:
                    book.collect_dividends(engine)
                    book.settle_open(engine)

        now = _prices_of(engine, self.n)
        returns = _log_returns(now, self._prev_prices)
        self._prev_prices = now
        observations, rewards, terminations, truncations, infos = {}, {}, {}, {}, {}
        last = self._step >= self.max_steps
        for a in self.agents:
            book = self._books[a]
            worth = book.net_worth(engine)
            prev = self._worth[a]
            ratio = worth / prev if prev > 0 else 1.0
            rewards[a] = float(math.log(max(ratio, _LOG_FLOOR)))
            self._worth[a] = worth
            self._peak[a] = max(self._peak[a], worth)
            peak = self._peak[a]
            terminations[a] = worth <= 0.0
            truncations[a] = last and not terminations[a]
            observations[a] = _account_observation(engine, book, now, returns)
            rejected, traded, cost = done[a]
            infos[a] = {"net_worth": worth, "cash": book.cash,
                        "leverage": book.leverage(engine), "rejected": rejected,
                        "scaled": scaled[a], "step": self._step,
                        "pnl": worth - prev, "return": ratio - 1.0,
                        "drawdown": 1.0 - worth / peak if peak > 0 else 0.0,
                        "turnover": traded / worth_before[a] if worth_before[a] > 0 else 0.0,
                        "trading_cost": cost,
                        "arrival": order.index(a)}
        self.agents = [a for a in self.agents
                       if not (terminations[a] or truncations[a])]
        return observations, rewards, terminations, truncations, infos

    def _merged_flow(self) -> dict[str, tuple[float, float]]:
        """Every account's pending flow, summed per ticker in label order."""
        merged: dict[str, tuple[float, float]] = {}
        for a in self.possible_agents:
            book = self._books.get(a)
            if book is None:
                continue
            for ticker, (buy, sell) in book.pending_flow().items():
                b, s = merged.get(ticker, (0.0, 0.0))
                merged[ticker] = (b + buy, s + sell)
        return merged

    def render(self):
        if self.render_mode != "ansi" or self._engine is None:
            return None
        parts = [f"{a} {self._books[a].net_worth(self._engine):,.0f}"
                 for a in self.possible_agents]
        return f"seed {self._episode_seed} step {self._step}/{self.max_steps} " + ", ".join(parts)

    def state(self):
        raise NotImplementedError(
            "MarketEnv has no global state array: the shared market is "
            "env.engine, a read-only view")

    def close(self):
        self._engine = None
        self._view = None
        self._books = {}
        self.agents = []
