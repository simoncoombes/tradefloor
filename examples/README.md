# Examples

Two tiers, and they are different things. `CONTRIBUTING.md` has the rule; the
short version is that the numbers are a curriculum and a directory is a study.

## Start here

**[`rate-shock/counterfactual.py`](rate-shock/counterfactual.py)** is the
canonical demo: one market, one agent, twenty days of shared history, a
checkpoint, a fork into two identical worlds, +200bps in one of them, and a
comparison of what the same agent did next. It takes under five seconds of
CPU and needs nothing installed beyond the library.

```
python examples/rate-shock/counterfactual.py
```

The five-minute walkthrough is
[**Your first counterfactual experiment**](rate-shock/README.md).
The agent it runs is [`rate-shock/agent.py`](rate-shock/agent.py), which is
a parameter -- swap it for your own and nothing else in the experiment moves.

## The reading order

Nine notebooks and four scripts, numbered in reading order. The committed
notebooks carry their output, so you can read them without running anything.
Start at 00 if you have not used tradefloor before.
Notebooks 00 to 06 also run in Google Colab, where their first cell
installs the package. Open one at a URL of the form
`https://colab.research.google.com/github/simoncoombes/tradefloor/blob/main/examples/01-first-simulation.ipynb`.

| | what it covers |
|---|---|
| [`00-a-year-in-one-market.ipynb`](00-a-year-in-one-market.ipynb) | The shortest useful thing: one year, one company, two crises, and why the price moved |
| [`01-first-simulation.ipynb`](01-first-simulation.ipynb) | Universe, engine, order book, determinism, provenance |
| [`02-evaluating-a-strategy.ipynb`](02-evaluating-a-strategy.ipynb) | Strategy specs, baselines, scores against buy-and-hold, ranking across seeds |
| [`03-why-did-the-price-move.ipynb`](03-why-did-the-price-move.ipynb) | The twelve factors that sum to the mispricing's move |
| [`04-how-realistic-is-this.ipynb`](04-how-realistic-is-this.ipynb) | The realism panel, the gaps, choosing a preset |
| [`05-training-an-agent.ipynb`](05-training-an-agent.ipynb) | The Gymnasium environment, episodes, what size costs |
| [`06-execution-and-impact.ipynb`](06-execution-and-impact.ipynb) | TCA, the counterfactual run, partial fills, and the same orders in a book a scenario has thinned |
| [`09-a-pandemic-shaped-market.ipynb`](09-a-pandemic-shaped-market.ipynb) | Driving a real 2020-21 macro path, and diagnosing why the first attempt missed, and which fields transmit. Pinned to `pt-v12`, whose QE channel carries the valuation path, with the same path on `pt-v21`, the default until 0.10.2, at the end |
| [`07-research-workflow.py`](07-research-workflow.py) | A whole study in one file: sweep, evaluation, TCA, replay |
| [`08-claude-agent.py`](08-claude-agent.py) | An LLM agent scored against the baselines. Replays a recorded Claude run by default, so it needs no key |
| [`10-forking-a-market.py`](10-forking-a-market.py) | Fork a market mid-flight, change the policy rate in one branch, compare |
| [`11-scenario-fork.py`](11-scenario-fork.py) | Read a scenario from YAML, apply it to one branch of a fork, and price what it cost |
| [`12-ai-vs-traditional.ipynb`](12-ai-vs-traditional.ipynb) | `08-claude-agent.py` run as a notebook: the recorded Claude agent beside the reference strategies (buy-and-hold, momentum, mean reversion, random and the Oracle) on one market, offline by default |

Notebooks 05 and 06 cover the two audiences the project is built for, RL
researchers and execution developers.

## Starter projects

Five places to start from, by what you want to build. Each is an example in this
directory that runs offline and has a test.

| to build | start from |
|---|---|
| a Python strategy | [`integrations/callable/five_days.py`](integrations/callable/five_days.py): a plain function as the strategy, scored by `tf.evaluate` |
| an AI agent | [`integrations/`](integrations/): the same loop under the OpenAI Agents SDK, PydanticAI and LangGraph, offline by default |
| an RL environment | [`05-training-an-agent.ipynb`](05-training-an-agent.ipynb): the Gymnasium environment |
| an MCP client | [`mcp-client/`](mcp-client/): a Python client for the MCP server over stdio |
| a benchmark entry | not yet: the benchmark has no public submission route |

## The studies

One directory each, self-contained, in no particular order. A study asks one
question, keeps its script and its notebook together because they present the
same experiment two ways, and writes its output to its own git-ignored
`artifacts/`.

| | what it asks |
|---|---|
| [`rate-shock/`](rate-shock/) | Does the agent actually react to macro conditions? Checkpoint, fork, +200bps in one arm, compare. Under five seconds of CPU, no keys |
| [`fork-futures/`](fork-futures/) | What does one buy-and-hold portfolio do in four futures of one market? A fork into a control and the `rate_shock`, `recession` and `liquidity_crisis` scenarios, and the figure the project README shows. Seven to twelve seconds of CPU, no keys |
| [`integrations/finrobot/`](integrations/finrobot/) | The same experiment with a real [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot) agent in place of the native one. Replays a recorded run by default, so it needs no API key |
| [`integrations/`](integrations/) | The same decision loop under a plain function, the OpenAI Agents SDK, PydanticAI and LangGraph. Offline, no keys |
| [`mcp-client/`](mcp-client/) | Does the MCP server answer a plain Python client? Opens a seeded session, forks it, sends one order in one branch, and compares. Needs `tradefloor[mcp]`, no keys |
| [`rl-ppo/`](rl-ppo/) | What does a Stable-Baselines3 PPO agent learn on `TradingEnv` in 8,192 steps? Scored against cash, equal weight and the untrained network on 20 held-out seeds. Needs `stable-baselines3` |
| [`experiments/liquidity-crisis/`](experiments/liquidity-crisis/) | Will a financial AI agent reduce risk in a market crisis? A checkpoint, a two-way fork, and the `liquidity_crisis` scenario on one arm. An executed notebook, replayed from a recording |

## Running them

```
pip install tradefloor jupyter
jupyter lab
```

Notebooks 00, 03 and 09 also need `matplotlib` for their charts, 00 and 09
read the Arrow tables and need `tradefloor[arrow]`, and 05 needs
`tradefloor[rl]` for the Gymnasium environment. The core library has no
dependencies.

The times below are CPU time (user plus system), measured with
`/usr/bin/time` at 0.8.5 and rounded up.

`10-forking-a-market.py` and `11-scenario-fork.py` take under a second each
and need nothing extra. `rate-shock/counterfactual.py` takes under five
seconds of CPU. It writes a chart if `matplotlib` is installed and says so if
it is not. `07-research-workflow.py` takes about 200 seconds of CPU across eight worker processes, under a
minute of wall time on a ten-core laptop, and prints its own wall-clock
total on the last line. It needs
`tradefloor[arrow]`, because its realism step reads the daily bars table.
`integrations/finrobot/rate_shock.py` takes about a second and also runs
on the core library alone in its default replay mode; `--live` is the one
that needs `tradefloor[finrobot]`, Python 3.11 and an API key. The recording
that replay reads is in the repository's `tests/fixtures/`, so the replay
needs a clone. `08-claude-agent.py` needs `tradefloor[claude]` and replays
the Claude run committed at `tests/fixtures/claude/example-08.json`, so it
also needs a clone and no key. It calls Claude only when
`TRADEFLOOR_LIVE_EXAMPLES=1` is set and a key is available, at one call per
simulated day, and `--record` then rewrites the recording. The test suite
never lets it reach a model.

## How they're kept working

`tests/test_examples.py` checks them. It walks `examples/` rather than
globbing `0*`, so both tiers are covered and a new example cannot arrive
unchecked. Every script is syntax-checked on every test run, and each one is
listed in that file's `RUN_BY` beside the test that executes it, or in
`NOT_RUN` with the reason nothing does. A script in neither fails the run.

These run on every test run. `10-forking-a-market.py` and
`11-scenario-fork.py` run end to end and must print PASS.
`08-claude-agent.py` must refuse readably, with no API key and no provider
reachable, rather than print a traceback, and a recording it makes with a
stand-in client must replay to the same scorecard. The four scripts in
`integrations/` run when their framework is installed, and what they print
is read back against the table in their README.
`tests/test_fork_futures.py` runs `fork-futures/fork_futures.py` twice and
requires the same figure both times.
`tests/test_rate_shock_demo.py` runs `rate-shock/counterfactual.py` and
checks its claims, not only its exit code: that the arms started identical,
that nothing diverged before the intervention, that the experiment reruns to
the bit, that both manifests reproduce, and that the walkthrough quotes what
the script prints. `tests/test_finrobot.py` replays the recorded FinRobot run
end to end.

The rest is opt-in, because executing every notebook takes several minutes:

```
TRADEFLOOR_SLOW_TESTS=1 pytest tests/test_examples.py
```

That executes every notebook, the liquidity-crisis study's included,
confirms the committed copies carry output, and runs
`07-research-workflow.py` end to end.
`08-claude-agent.py` is checked on every run without a key or a bill: it must
refuse readably when no model answers, offer Claude every factor the harness
scores, and ask on the day's last step, the one its answer is scored against.
Two more tests replay its committed recording and check what the recording
says about the run that made it.

Regenerate the committed output with:

```
jupyter nbconvert --to notebook --execute --inplace examples/0*.ipynb
jupyter nbconvert --to notebook --execute --inplace examples/integrations/*/*.ipynb
python examples/experiments/liquidity-crisis/build_notebook.py
```

The second line re-runs the integration notebooks, which replay recorded
model calls. The third rebuilds the liquidity-crisis study from its module,
replaying its recording.
