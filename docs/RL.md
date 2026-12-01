# Reinforcement learning

tradefloor registers Gymnasium environments over its market. Each episode
runs on a market computed from a seed, the agent's orders fill against the
simulated book and move its price, and a trained policy can be scored on
seeds it never trained on.

```
pip install "tradefloor[rl]"
```

```python
import gymnasium as gym
import tradefloor.gym  # registers the Tradefloor/ ids

env = gym.make("Tradefloor/Trading-v0")
observation, info = env.reset(seed=42)
for _ in range(1000):
    action = env.action_space.sample()
    observation, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        observation, info = env.reset()
env.close()
```

`gym.make("tradefloor.gym:Tradefloor/Trading-v0")` works without the
import, because Gymnasium imports the module named before the colon.

## The environments

Every id is one class, `tradefloor.gym.TradingEnv`, with its arguments
fixed in `tradefloor.gym.REGISTERED`. All three share the engine, the
roster, the episode length and the reward; they differ in what an action
means.

| | `Tradefloor/Trading-v0` | `Tradefloor/Portfolio-v0` | `Tradefloor/SingleName-v0` |
|---|---|---|---|
| for | long and short trading across a roster | long-only allocation with cash | one name, for discrete-action methods such as DQN |
| roster | `Universe.random(8, seed=7)` | `Universe.random(8, seed=7)` | `Universe.random(1, seed=7)` |
| action space | `Box(-1, 1, (8,), float64)` | `Box(0, 1, (9,), float64)` | `Discrete(3)` |
| observation space | `Box(-inf, inf, (17,), float64)` | `Box(-inf, inf, (17,), float64)` | `Box(-inf, inf, (3,), float64)` |

Shared settings:

| | |
|---|---|
| preset | `pt-v22`, pinned in the spec. A later default preset becomes a new version of each id. |
| starting cash | $1,000,000 |
| episode | 20 trading days of 6 decisions, 120 steps |
| one step | 65 engine ticks, a sixth of a 390-minute session |
| reward | `log_return`: the log of net worth after the step over net worth before it |
| leverage cap | 2x gross |
| borrowing | a negative cash balance pays a day's interest at the policy rate before each close (`margin_interest=True`), as `tf.evaluate` charges it; cash earns nothing |
| render modes | `ansi` (one line of text a step) |

### Observation

A float64 vector, C-contiguous, with no NaN or infinity:

| entries | meaning |
|---|---|
| `0 .. n-1` | each name's log return since the previous step; 0 on the first observation |
| `n .. 2n-1` | each name's holding as a fraction of net worth, negative when short |
| `2n` | cash as a fraction of net worth; above 1 when net short, below 0 when borrowing |

The space is unbounded. A step's log return is bounded only by the circuit
breaker compounded over 65 ticks, and cash as a fraction of net worth is
unbounded as net worth approaches zero, so no finite bound is true. A bound
the env can exceed would make normalising wrappers emit out-of-range values.
Gymnasium's checker warns about the infinite bounds, and those are its only
warnings. Wrap with `gymnasium.wrappers.NormalizeObservation` if the
algorithm needs scaled inputs, and freeze its statistics for evaluation.

The observation holds nothing about the market ahead: no future price, no
business-cycle phase, no generator state. `env.unwrapped.engine` and
`env.unwrapped.portfolio` are read-only views unless the env was built with
`trusted_agents=True`.

### Actions

- **Trading-v0**: a target weight of net worth per name, clipped to
  `[-1, 1]`, negative for short. When the absolute weights sum past the
  leverage cap, every weight is scaled by one factor down to 1.96x gross,
  leaving room for fills that cost up to 1%. `info["scaled"]` says so.
- **Portfolio-v0**: one entry per name and a last entry for cash, clipped to
  `[0, 1]` and divided by their sum. Each name's weight is its share of the
  total, so there is no short and gross exposure is at most 1. All zeros
  holds cash. The fills' costs can take cash slightly below zero.
- **SingleName-v0**: 0 short, 1 flat, 2 long, a target weight of -1, 0 or
  +1 of net worth.

A target is the whole holding. Each step trades the difference between the
target and the position, selling before buying, at the prices the book
gives: a large order walks the book and pays for it. A trade the leverage
cap or the book refuses is counted in `info["rejected"]` and the episode
continues.

### Reward

`reward=` takes one of three profiles:

| profile | a step pays |
|---|---|
| `pnl` | net worth after minus before, in dollars (the default of a bare `TradingEnv`) |
| `return` | that difference over net worth before |
| `log_return` | the log of after over before, so an episode's rewards sum to the log of its growth (the registered default) |

Net worth is marked after the market moves, so the reward includes what the
agent's own trading cost it. Two optional penalties shape `return` and
`log_return`, and both are refused with `pnl`, which is in dollars:

- `turnover_penalty` times the step's turnover (dollars traded over net
  worth before trading)
- `drawdown_penalty` times how much the drawdown below the episode's peak
  grew in the step

These are shaping, not costs. Fills' costs are already in net worth and are
not charged again. `info` reports the account whatever the reward: `pnl`,
`return`, `turnover`, `trading_cost` (what the fills paid against the last
price before trading, already inside `pnl`), `drawdown`, `net_worth`,
`cash`, `leverage`, `rejected`, `scaled` and `step`.

An insolvent step reads its ratio as `1e-12` under `log_return`, a reward of
about -27.6, because the log of zero has no value.

### Termination and truncation

`terminated` is true when net worth reaches zero or below. `truncated` is
true after the episode's last step (`days * steps_per_day`). No time limit
wrapper is added: the env truncates itself, so `gym.make(id, days=60)` runs
60 days.

## Seeds

`reset(seed=n)` runs market `n`: any integer from 0 to `2**64 - 1`. The
first `reset()` runs the constructor's `seed` (with a training pool, it
draws from the pool); each later `reset()` without one draws a market below
`2**32` from the env's generator, so a run meets
the same sequence of markets every time, and `info["seed"]` names each one.

`tradefloor.gym.HELD_OUT_SEEDS` is 10,000 seeds at and above `2**32`.
No seed drawn for training can be one of them, so a policy scored on them
is scored on markets it never met.

### Training pools

pt-v22 plays 504 sessions of market history when it builds an engine, which
takes 2.5 s over 8 names on an idle Graviton4 core, against 0.2 ms for a pooled reset
(`examples/rl-gymnasium/throughput.py` times it on yours; the example README's
"Throughput" table has the step and vector-env rates). Over 120-step episodes that is most of
the training time. A pool of training markets pays that cost once per market:

```python
env = gym.make("Tradefloor/Trading-v0", seeds=range(64))
```

Each pooled market is built once and forked at every reset that draws it.
A fork is a copy of the engine, so the episode is the one a new build runs,
bit for bit; the tests check this. With a pool, `reset(seed=n)` runs market
`n` only when `n` is in the pool; any other `n` seeds the draw, so the
per-worker seeds that `gym.make_vec` and SB3's `make_vec_env` hand out
stay inside it. `info["seed"]` names the market each episode ran. A pool trains on fewer markets, which is
the trade a pool makes, and holds about 42 KB per market over 8 names.

## Vector environments

`gym.make_vec(id, num_envs=n, vectorization_mode="sync" | "async")` works,
and so does Stable-Baselines3's `make_vec_env(id, n_envs=n)`. The engine
cannot be pickled, so an async worker builds its own env from the spec. Each
worker pays its own market builds; use a pool in each.

## Scoring a trained policy

`tradefloor.rl` runs any policy on chosen seeds and scores the account, not
the summed reward:

```python
import gymnasium as gym
from stable_baselines3 import PPO
import tradefloor.gym
from tradefloor import rl

model = PPO.load("my_policy.zip")    # a file you trust: it holds pickled code
env = gym.make("Tradefloor/Trading-v0")
scores = rl.compare(
    {"cash": rl.cash(env), "equal weight": rl.equal_weight(env),
     "ppo": rl.from_sb3(model)},
    env, seeds=tradefloor.gym.HELD_OUT_SEEDS[:20])
print(scores.table())
```

Score on an env of its own. `rl` refuses an env with a `seeds` pool unless
the pool is exactly the scored seeds: a seed outside the pool would run a
pool market, and a larger pool is most likely the training pool. A pool of
exactly the scored seeds runs each seed's own market, bit for bit as a
fresh build, and scoring several policies builds each market once
(`gym.make(..., seeds=HELD_OUT_SEEDS[:100])`). The env keeps every market
it built until it is closed, about 42 KB per market over 8 names. A policy is any
object with `act(observation)` and an optional `reset()`, or a plain
function. `rl.from_sb3` keeps a recurrent model's state across
an episode and applies a copy of a `VecNormalize`'s statistics, leaving
the `VecNormalize` itself as it was.
Each episode reports total return, maximum drawdown, Sharpe and Sortino
(per-step, scaled to 252 days, noisy over one episode), mean gross
exposure, turnover, trading cost, refused trades and insolvency.
`compare` pairs every policy with the first and gives the seeds won and lost
with an exact two-sided sign test.

`examples/rl-gymnasium/quickstart.py` trains PPO on `Portfolio-v0` over a
pool of 32 markets and scores it this way, and `examples/rl-ppo/` is a
study of PPO on `TradingEnv` with its results.
`examples/rl-gymnasium/README.md` has a five-run PPO study on
`Portfolio-v0` and its follow-up, both negative results: every trained run
won fewer markets than equal weight on markets it hadn't met. Neither a turnover penalty
(0.0005 or 0.002) nor five times the training steps changed that, on 200
further markets under a rule fixed before any run. A penalty does cut
trading, from about 40-54 to 7-16 times net worth an episode.

### Checking a policy while it trains

`rl.validation_callback(env, seeds, every=2048)` is a Stable-Baselines3
callback. Every `every` steps it scores the policy being trained on its own
env and records the median and worst return, the worst drawdown and the
mean turnover in SB3's logger under `tradefloor/`; `history=[]` collects
them as a learning curve. `rl.VALIDATION_SEEDS` (from `2**33`) are apart
from training draws and from `HELD_OUT_SEEDS`, and the callback refuses
held-out seeds, so a run is tuned on one set and reported on another.
Its env is a separate `gym.make` env without a seeds pool, since
validating resets it. A model trained behind `VecNormalize` is scored
through its current statistics.

```python
curve = []
model.learn(100_000, callback=rl.validation_callback(
    gym.make("Tradefloor/Trading-v0"), rl.VALIDATION_SEEDS[:5], history=curve))
```

## Counterfactual tools

These are research tools. They sit beside the Gymnasium interface and do
not change what `reset` and `step` mean.

**Scenarios in training.** `scenarios=` gives every episode a stress path:
a `tf.Scenario`, a packaged scenario's name, or None for an episode
without one. With several, each reset draws one from the env's generator,
so a run meets the same sequence every time, and
`reset(options={"scenario": ...})` picks one. A packaged file counts its
days from the episode's first open, and most fire on day 50, after a
20-day episode has ended; move them with `.starting_at(day)`:

```python
import tradefloor as tf

paths = [None, tf.Scenario.load("liquidity_crisis").starting_at(5),
         tf.Scenario.load("rate_shock").starting_at(5)]
env = gym.make("Tradefloor/Trading-v0", seeds=range(64), scenarios=paths)
```

The episode's scenario is `env.unwrapped.scenario_label`. It is kept out of
`info` and the observation, so a policy is not told which path its market
is on.

**Forks.** `env.unwrapped.fork(count, scenario=...)` copies the env
mid-episode: the engine (every column, the generator position, the day's
news), the account and the counters. A copy stepped with the original's
actions gives the original's observations and rewards, bit for bit, and
copies share no state. `scenario=` replaces the path from the next open
on; the rest of the current day runs as it would have, and the replaced
path's holds and ramps still open end at that open. Two copies with the
same scenario and the same actions run the same future: the engine's
draws are copied with it, so differences between branches come from the
scenario or the actions. To draw a different random future from the same
state instead, fork the engine with a reseed (`Engine.fork(count,
reseed=k)`, docs/API.md, "Reseeded forks"); the env's own `fork` doesn't
pass a reseed through yet.

**Stress tests.** `rl.stress_test` runs a policy to a step, forks, and
finishes the episode in each branch with a copy of the policy, recurrent
memory included:

```python
import tradefloor.gym
from tradefloor import rl

scoring = gym.make("Tradefloor/Trading-v0")      # no seeds pool for scoring
test = rl.stress_test(
    policy, scoring, seeds=tradefloor.gym.HELD_OUT_SEEDS[:20], at_step=30,
    scenarios={"control": None,
               "liquidity crisis": tf.Scenario.load("liquidity_crisis").starting_at(0),
               "rate shock": tf.Scenario.load("rate_shock").starting_at(0)})
print(test.table())
```

`None` runs the market as it was going, the episode's own scenario
included. The env is the one `gym.make` returns: a branch runs on a fork of
the bare env, so `stress_test` refuses a wrapper that changes observations
or actions, and a normalisation belongs in the policy
(`rl.from_sb3(model, normalize=vec_normalize)`).

It reports each branch's return and drawdown from the fork on, and pairs
each branch with the first by seed. The branches of one seed share its
history, so the seed is the unit of the sign test, not the branch. A
policy never sees a branch before acting in it. Report a stress test as
what one policy did under named paths, apart from benchmark scores. A policy that stepped a fork before choosing its action
would have seen the market ahead; `engine.copy_count` counts every fork,
and the sandbox's tamper check reads it.

## Several objectives

`reward="vector"` returns three objectives per step, in
`tradefloor.gym.OBJECTIVES` order, with their space as `reward_space`, as
MO-Gymnasium expects:

| | objective | range |
|---|---|---|
| 0 | `log_return`: the log of net worth after the step over before it, costs and borrowing inside | below 0 to above 0 |
| 1 | `neg_turnover`: minus dollars traded over net worth before trading | 0 or less |
| 2 | `neg_drawdown_increase`: minus the growth of the drawdown below the episode's peak | 0 or less; -1 is the whole peak lost, and only a leveraged account goes below |

Objective 1 measures how much a policy trades, not what trading cost,
which is already inside objective 0; a weight on it is a preference for
trading less, and no cost is counted twice. `Tradefloor/PortfolioMO-v0` is
`Portfolio-v0` with the vector reward. Gymnasium's checker requires a
scalar reward, so build it with `mo_gymnasium.make`, or `gym.make` with
`disable_env_checker=True`:

```python
import mo_gymnasium as mo
import numpy as np
import tradefloor.gym
from mo_gymnasium.wrappers import LinearReward

env = mo.make("Tradefloor/PortfolioMO-v0")
scalar = LinearReward(env, weight=np.array([1.0, 0.01, 0.5]))
```

`LinearReward` gives a single-objective learner one weighting, and a
multi-objective method can read the vector itself.

## Offline datasets

`rl.collect_dataset` runs a policy on chosen seeds and writes the episodes
as a Minari dataset (`pip install "minari[create,hdf5]" pillow`) in
Minari's local folder, and uploads nothing.

```python
env = gym.make("Tradefloor/Portfolio-v0")
rl.collect_dataset(rl.equal_weight(env), env, seeds=range(100),
                   dataset_id="tradefloor/portfolio/equal-weight-v0")
```

The dataset's description names the env id, the preset, the tradefloor
version, the seeds and the policy, so every episode can be rebuilt with
`env.reset(seed=s)`, and `dataset.recover_environment()` rebuilds the env.
`record_infos=True` stores each step's account figures. Seeds from
`HELD_OUT_SEEDS` are refused unless `allow_held_out=True`, so a training
set cannot quietly hold the evaluation markets. No author is recorded
unless one is passed.

## Several agents in one market

`tradefloor.marl.MarketEnv` is a PettingZoo `ParallelEnv` (`pip install
pettingzoo`) with several trading accounts on one engine. It passes
PettingZoo's `parallel_api_test` and `parallel_seed_test`.

```python
from tradefloor.marl import MarketEnv

env = MarketEnv(agents=3)
observations, infos = env.reset(seed=42)
while env.agents:
    actions = {a: env.action_space(a).sample() for a in env.agents}
    observations, rewards, terminations, truncations, infos = env.step(actions)
```

| | |
|---|---|
| agents | `trader_0` to `trader_{k-1}`, each with its own $1,000,000 account, 2x cap and borrowing charge |
| market | the `Trading-v0` defaults: 8 names, pt-v22, 20 days of 6 steps |
| observation | per agent, `Trading-v0`'s: the shared returns, the agent's own holdings and cash over its own net worth |
| action | per agent, a target weight per name in `[-1, 1]` |
| reward | per agent, the log of its own net worth over the step |
| termination | an agent whose net worth reaches zero leaves `env.agents` and places no more orders; its account is still settled (interest, dividends, margin), and the rest trade on |
| truncation | every remaining agent, after the last step |

Every agent sees the same prices and all of them choose before any
executes. Their trades fill against the same books, so the agent that
executes second meets the levels the first left; the step's combined flow
then reaches the session as one footprint. On pt-v22 the execution order is
the engine's own seeded shuffle, fresh each step (`infos[agent]["arrival"]`
says where an agent came); on a preset without it the env shuffles with a
generator seeded from the episode, so no agent goes first by its name. The
simulator's market makers and background flow keep trading throughout, so
the agents trade inside a market rather than being the whole of it. No
agent sees another's account, orders or info. With one agent the env runs
`Trading-v0`'s episode bit for bit.

## Limits

- The markets are simulated. A policy that profits here has learned this
  model, and the model's measured limits are in
  [REALISM.md](REALISM.md).
- Training on a neural network is not deterministic across hardware and
  library versions even when the markets are. The markets replay exactly
  ([REPRODUCIBILITY.md](REPRODUCIBILITY.md)).
- A policy runs in the trainer's own Python process, with its access. Run
  a policy you did not write in a process of its own.
