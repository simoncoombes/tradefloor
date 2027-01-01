# tradefloor

tradefloor is an open-source market simulator for testing AI trading agents.
Each market is generated from a seed, so a language model meets prices that
no training set holds, and its orders fill against a limit order book and
move the price. A seed replays the same market on Linux, macOS and Windows,
and a running market forks into branches that each test one change. The
engine is written in Rust and has a Python API.

[![determinism](https://github.com/simoncoombes/tradefloor/actions/workflows/determinism.yml/badge.svg)](https://github.com/simoncoombes/tradefloor/actions/workflows/determinism.yml)
[![PyPI](https://img.shields.io/pypi/v/tradefloor.svg)](https://pypi.org/project/tradefloor/)
[![PyPI Downloads](https://static.pepy.tech/personalized-badge/tradefloor?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/tradefloor)
[![crates.io](https://img.shields.io/crates/v/tradefloor.svg)](https://crates.io/crates/tradefloor)
[![license: MIT OR Apache-2.0](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)
[![python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/simoncoombes/tradefloor/blob/main/examples/01-first-simulation.ipynb)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/simoncoombes/tradefloor/main/examples/fork-futures/figure/fork-futures-dark.svg">
  <img src="https://raw.githubusercontent.com/simoncoombes/tradefloor/main/examples/fork-futures/figure/fork-futures-light.svg" width="900" alt="One simulated market run for 40 days and then forked into four branches that run for 80 more days. A buy-and-hold portfolio ends at 109.8 on the control branch, 102.6 under the rate shock scenario, 85.3 under the liquidity crisis scenario and 76.9 under the recession scenario, with the starting capital as 100.">
</picture>

The figure is engine output on one seed, drawn by
[`examples/fork-futures/fork_futures.py`](https://github.com/simoncoombes/tradefloor/blob/main/examples/fork-futures/fork_futures.py).

## Benchmark results

Tradefloor Bench gives each entrant $1,000,000 to trade through the same 50
simulated years. Release 0005 of TAB-2026.2, published on 23 December 2026,
ran 10 AI models from Anthropic, Google and OpenAI beside 6 rule-based
baselines. No model's median alpha had a 95% interval entirely above zero.
The equal-weight baseline's interval was entirely above zero, and the
intervals of three models were entirely below it. The full table and every
run are published on [tradefloor.dev](https://tradefloor.dev), and
[the methodology](https://docs.tradefloor.dev/benchmark.html) is in the
docs.

## Purpose

A backtest replays one history. A language model may have read that history
during training, and an order placed in a backtest leaves the replayed price
where it was. tradefloor computes every price from a seed. So an agent meets
a market that no dataset holds, its orders move the price, and a running
market forks into branches that share one past. The prices are simulated,
and a result here says how an agent behaved in the model.
[Limits](#limits) names what to check before a result is used, and the
documentation is at https://docs.tradefloor.dev.

## Install

```
pip install tradefloor
```

There are wheels for Linux, macOS and Windows on CPython 3.11+, and no
dependencies. The same engine is a Rust crate (`cargo add tradefloor`).
Optional extras add the MCP server (`tradefloor[mcp]`), Arrow output
(`tradefloor[arrow]`), the Gymnasium environments (`tradefloor[rl]`) and one
extra per agent framework.

## Hosted app

The same engine runs at [app.tradefloor.dev](https://app.tradefloor.dev), with
nothing to install. In Claude, add a custom connector with the address
`https://app.tradefloor.dev/mcp` and sign in with your email address. Grok
Build (formerly Cursor) and other MCP clients take the same address, and other
agents and bots can use the HTTP API. The app is in beta, with limited free plans, and the
[hosted docs](https://docs.tradefloor.dev/hosted.html) list the API and the
limits.

## A first run

The same steps run in a browser in
[notebook 01 on Google Colab](https://colab.research.google.com/github/simoncoombes/tradefloor/blob/main/examples/01-first-simulation.ipynb),
which installs the package in its first cell.

```python
import tradefloor as tf

universe = tf.Universe.random(40, seed=111)

spec = tf.StrategySpec.momentum(lookback_days=1.0, top_k=5)
scores = tf.evaluate({"mine": spec}, seed=7, universe=universe, days=10)

scores["mine"].return_pct            # what it made
scores["mine"].impact_bps            # what its own footprint cost
scores["mine"].strategy_fingerprint  # sha256, cite this
scores["mine"].errors                # each step that raised or was refused
scores["mine"].sharpe                # annualised, from the daily closes
scores["mine"].sortino               # the same over the downside deviation
scores["mine"].expected_shortfall_pct  # mean loss on the worst 5% of days
scores["mine"].time_in_market        # share of steps holding a position
```

That result comes from one random market, so it says as much about the seed
as about the strategy. `tf.rank` compares strategies across many seeds with a
paired sign test ([docs/AGENTS.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/AGENTS.md)).
Trading is free of commission by default, and `commission_bps=` and
`borrow_bps=` on either call charge for fills and short positions.

If tradefloor is useful to you, please star
[the repository](https://github.com/simoncoombes/tradefloor), which helps other
people find it. A line or two on what you are testing with it is welcome in
[GitHub Discussions](https://github.com/simoncoombes/tradefloor/discussions).

## Forking a market

A `tf.World` holds a market, an agent and its portfolio. `world.run` advances
it, `world.fork` returns independent branches that share its history, and
`tf.compare` reads two branches side by side. This block runs the market in
the figure above and applies the packaged `rate_shock` scenario to one
branch:

```python
import tradefloor as tf

universe = tf.Universe.random(20, seed=11)
world = tf.World(seed=7, universe=universe,
                 agent=tf.baselines.BuyAndHold())
world.run(days=40)                          # a shared history

control, shock = world.fork("control", "rate_shock")
same = tf.agree(control, shock)             # checked before any change
shock.apply(tf.Scenario.load("rate_shock"), at=0)

control.run(days=80)
shock.run(days=80)
print(same)
print(tf.compare(control, shock, agreement=same).render())
```

`tf.agree` runs nine checks that two branches hold the same state, and
[docs/API.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/API.md) shows the printed comparison, the scenarios and the rate-shock demo.

## Futures and options

The default preset lists contracts beside the stocks: futures on the roster's
index, the policy rate and oil, and American options on every company. An
agent trades one by its symbol, and the account is margined at each close.
This prints the front future of each kind and the implied volatility at each
expiry of one company's options:

```python
import tradefloor as tf

engine = tf.Engine(seed=7, universe=tf.Universe.random(20, seed=11))
engine.run_days(1)                     # most contracts list at the first close

for c in engine.contracts():
    if c["kind"] == "future" and c["front"]:
        print(c["symbol"], engine.quote(c["symbol"])["price"])

name = engine.name_option_roots()[0]
for e in engine.option_expiries(name):
    print(name, e["expiry"], e["forward"], e["atm_iv"])
```

`engine.chain(name, expiry)` lists an expiry's options with their quotes and
Greeks. The docs cover [futures](https://docs.tradefloor.dev/futures.html),
[options](https://docs.tradefloor.dev/options.html) and
[margin](https://docs.tradefloor.dev/margin.html).

## Reinforcement learning

`pip install "tradefloor[rl]"` registers Gymnasium environments, and
`tradefloor.rl` scores a trained policy on markets it never trained on:

```python
import gymnasium as gym
import tradefloor.gym
from tradefloor import rl
from stable_baselines3 import PPO

env = gym.make("Tradefloor/Portfolio-v0", seeds=range(32))  # training markets
model = PPO("MlpPolicy", env).learn(20_000)

test = gym.make("Tradefloor/Portfolio-v0")
print(rl.compare({"cash": rl.cash(test), "ppo": rl.from_sb3(model)},
                 test, seeds=tradefloor.gym.HELD_OUT_SEEDS[:20]).table())
```

`Tradefloor/Trading-v0` trades long and short, `Tradefloor/Portfolio-v0`
allocates long-only with cash, and `Tradefloor/SingleName-v0` takes a
discrete action. [docs/RL.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/RL.md) gives each one's spaces, reward and
termination.

## Further reading

| | |
|---|---|
| [docs/AGENTS.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/AGENTS.md) | writing, scoring and comparing agents, the framework adapters and the sandbox limits |
| [examples/README.md](https://github.com/simoncoombes/tradefloor/blob/main/examples/README.md) | the thirteen numbered examples, the studies and the starter projects |
| [examples/integrations/](https://github.com/simoncoombes/tradefloor/tree/main/examples/integrations) | adapters for a plain callable, the OpenAI Agents SDK, the Anthropic SDK, PydanticAI, LangGraph and FinRobot, each run offline with no API key |
| [docs/RL.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/RL.md) | the Gymnasium environments, their spaces and rewards, training pools, vector envs and scoring a trained policy |
| [docs/MCP.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/MCP.md) | the MCP server: `pip install "tradefloor[mcp]"`, then `claude mcp add tradefloor -- tradefloor-mcp`, with entries for Claude Desktop, Grok Build (formerly Cursor) and VS Code |
| [`tradefloor ci compare`](https://github.com/simoncoombes/tradefloor/blob/main/python/tradefloor/ci.py) | a baseline and a candidate agent on the same seeds for a pull request, with a [reusable workflow](https://github.com/simoncoombes/tradefloor/blob/main/.github/workflows/evaluate.yml) |
| [docs/API.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/API.md) | the package contents, price attribution with `engine.truth()`, forks and scenarios |
| [docs/REALISM.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/REALISM.md) | the realism results and every measured limit |
| [docs/REPRODUCIBILITY.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/REPRODUCIBILITY.md) | what replays exactly, across platforms, releases and restored state |
| [docs/MODEL.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/MODEL.md) | the model as equations, with every coefficient's value on the default preset and where it came from |
| [docs/STATISTICS.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/STATISTICS.md) | the named sets of realism statistics |
| [docs/SUPPORT.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/SUPPORT.md) | which release lines get fixes, and for how long |
| [docs/EMBEDDING.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/EMBEDDING.md) | driving the Rust engine from a game or another host, and how much flow of its own the model takes |

<!-- mcp-name: io.github.simoncoombes/tradefloor -->

## Limits

- The prices are simulated. On pt-v22, the default, 19 of the 19 statistics
  of the one-year table are inside the range real markets show over a year,
  and [docs/REALISM.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/REALISM.md) has every measured limit.
- The read-only market view guards only against accidents, and agents in one
  `tf.evaluate` or `tf.rank` call share one Python process. Run each agent
  you did not write in its own process ([docs/AGENTS.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/AGENTS.md)).
- A result depends on its seed and its preset, so publish both with the
  version. The default preset is `pt-v22`, and
  [docs/REPRODUCIBILITY.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/REPRODUCIBILITY.md) says what replays exactly.
  `Scorecard.to_record()` writes both in a `provenance` field that also
  labels the result synthetic.

## Contributing

[CONTRIBUTING.md](https://github.com/simoncoombes/tradefloor/blob/main/CONTRIBUTING.md) explains how to build and test the project.
Its main rule is that any change to the simulated trajectory is a breaking
change, however small, so a model change ships as a new preset.
[CODE_OF_CONDUCT.md](https://github.com/simoncoombes/tradefloor/blob/main/CODE_OF_CONDUCT.md) sets the conduct expected in the project's spaces.
Report a vulnerability through GitHub's
[security advisory form](https://github.com/simoncoombes/tradefloor/security/advisories/new),
and [SECURITY.md](https://github.com/simoncoombes/tradefloor/blob/main/SECURITY.md) says what is in scope.
Bugs and questions go to [GitHub issues](https://github.com/simoncoombes/tradefloor/issues).

## Citing tradefloor

Cite the version you ran and name the preset. The same version can run
several presets, and results depend on the preset.
[CITATION.cff](https://github.com/simoncoombes/tradefloor/blob/main/CITATION.cff)
carries the same details, and GitHub's "Cite this repository" button reads
it. In the text, say which model you used, for example:
"tradefloor 0.13.2, preset pt-v22, specified in its docs/MODEL.md".

```bibtex
@software{tradefloor,
  author  = {Coombes, Simon},
  title   = {tradefloor: a deterministic market simulator with a limit order book},
  version = {0.13.2},
  year    = {2026},
  url     = {https://github.com/simoncoombes/tradefloor},
  doi     = {10.5281/zenodo.23091410},
  note    = {Model preset pt-v22}
}
```

## License

tradefloor is licensed under MIT OR Apache-2.0, at your option. See
[LICENSE-MIT](https://github.com/simoncoombes/tradefloor/blob/main/LICENSE-MIT)
and
[LICENSE-APACHE](https://github.com/simoncoombes/tradefloor/blob/main/LICENSE-APACHE).
GitHub's sidebar reads Apache-2.0 because its license detection picks one
file and stops. The grant that applies is the dual one, stated in
`pyproject.toml`, `rust/Cargo.toml` and this section.
