# PPO on a registered environment

`quickstart.py` is the round trip the registered environments exist for.
`gym.make("Tradefloor/Portfolio-v0")` builds the environment,
Stable-Baselines3 trains PPO on a pool of 32 training markets, and
`tradefloor.rl.compare` scores the trained policy on 10 held-out markets
beside cash, equal weight, random actions and the same network before
training.

```
pip install "tradefloor[rl]" stable-baselines3
python examples/rl-gymnasium/quickstart.py
```

It prints the table and writes `artifacts/results.json` with the versions,
the preset, the seeds and the training budget. `throughput.py` times resets,
steps and vector environments on the machine it runs on: by default all three
registered ids, sync and async vector envs at 1, 2, 4, 8 and 16 workers, each
timed three times, with `--json` to keep every number, the machine and where
`tradefloor` was installed from.

## Setup

| | |
|---|---|
| environment | `Tradefloor/Portfolio-v0`: 8 names, pt-v22, 20 days of 6 steps, long-only allocation with cash, `log_return` reward, interest on borrowed cash |
| training markets | seeds 0 to 31, a pool, each episode's seed drawn by the env's generator from seed 0 |
| held-out markets | the first 10 of `tradefloor.gym.HELD_OUT_SEEDS`, all at or above 2**32 |
| training | PPO, `MlpPolicy`, `n_steps=1024`, `batch_size=128`, policy seed 0, one torch thread, 12,288 steps |
| score | total return of the account over the episode, not the summed reward |

## Results

Measured on 2026-11-29 with tradefloor 0.11.0 built from `dev`,
stable-baselines3 2.9.2, torch 2.15.0, gymnasium 1.4.0 and Python 3.13 on
macOS arm64, on a machine running other work (load average 15 to 30 on 10
CPUs). Training took 193 s. Borrowed cash pays the policy rate, as the
registered environments charge it. Each row is the same
10 held-out markets.

| policy | median % | mean % | stdev % | worst % | worst drawdown % | turnover | vs cash |
|---|---|---|---|---|---|---|---|
| cash | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | |
| equal weight | 0.045 | -0.468 | 2.172 | -4.827 | 8.416 | 1.33 | 5-5 |
| random | -8.052 | -7.726 | 2.574 | -11.222 | 12.509 | 70.72 | 0-10 |
| PPO before training | -17.857 | -17.768 | 1.477 | -19.719 | 20.193 | 118.35 | 0-10 |
| PPO after training | -0.070 | 0.245 | 2.382 | -4.712 | 5.499 | 1.45 | 5-5 |

Turnover is dollars traded over net worth, summed over the episode's 120
steps. "vs cash" is seeds won and lost on total return.

The untrained network emits a different allocation every step, trades 118
times its net worth over the episode and loses 17.8% to trading costs. In
12,288 steps PPO learned to stop doing that. Its turnover fell to 1.45 and
its mean return rose to 0.245%. It did not learn anything that beats holding
cash or equal weight: it won 5 of the 10 seeds against each, which an exact
sign test reads as no difference (p = 1.0). Ten seeds and one training seed
cannot separate small differences, and a longer run is the next question.

## Throughput

`throughput.py` with its defaults on an otherwise idle AWS c8g.4xlarge (Graviton4, 16 vCPUs; `lscpu` reports
ARM part 0xd4f), Linux, Python 3.12, tradefloor 0.12.0 installed from PyPI, on 2026-12-01. The load average
stayed under 2 (the run's own workers). Every number, with each row's range over its three timings, is in
[`measurements/rl-throughput-c8g-4xlarge.json`](../../measurements/rl-throughput-c8g-4xlarge.json).

| | `Trading-v0` | `Portfolio-v0` | `SingleName-v0` |
|---|---:|---:|---:|
| reset onto a new market (pt-v22 plays its 504-session prehistory) | 2.53 s | 2.53 s | 1.75 s |
| reset onto a pooled market (a fork of the stored opening) | 0.2 ms | 0.2 ms | 0.2 ms |
| one step (65 engine ticks) | 1.65 ms | 1.60 ms | 0.86 ms |
| sync vector env, 1 env | 581 steps/s | 592 | 1,122 |
| sync vector env, 16 envs | 608 | 637 | 1,163 |
| async vector env, 1 env | 549 | 570 | 1,011 |
| async vector env, 2 envs | 1,082 | 1,111 | 1,973 |
| async vector env, 4 envs | 2,110 | 2,190 | 3,835 |
| async vector env, 8 envs | 4,034 | 4,168 | 7,219 |
| async vector env, 16 envs | 6,572 | 6,591 | 10,947 |

A sync vector env steps its envs one after another in one process, so it runs at one env's rate at any
count (shown at 1 and 16; 2, 4 and 8 are between). An async one runs each env in its own process: each
doubling of the envs to 8 gives 1.9 to 2.0 times the rate, and 16 envs on 16 vCPUs give 11 to 12 times
one env. Each row's three timings were within 4% of each other. A new market costs as much as 1,500 to
2,000 steps of an env, so pool the training markets (see [docs/RL.md](../../docs/RL.md), "Training pools").

## Limits

The markets are simulated, and a policy that profits here has learned this
model. One training seed was run. PPO's result depends on its seed, and
another seed can land elsewhere.

## A five-run study on 100 held-out markets

`study.py` puts more behind the quickstart's question. It tests whether
PPO trained on `Portfolio-v0` beats equal weight on markets it never met,
and counts the runs out of five that do. The design was fixed in the script
before any run.

```
python examples/rl-gymnasium/study.py train --seed 0    # and 1 to 4
python examples/rl-gymnasium/study.py score
```

| | |
|---|---|
| training | five PPO runs differing only in the policy seed (0 to 4), 200,704 steps each, `n_steps=2048`, `batch_size=256`, behind `VecNormalize` (observations and rewards), one torch thread |
| training markets | a pool of seeds 0 to 255 |
| held-out markets | the first 100 of `HELD_OUT_SEEDS` |
| saved runs | the policy's weights as safetensors and VecNormalize's statistics as JSON, so loading a run reads no pickle |

Measured on 2026-11-30 with tradefloor 0.12.0, stable-baselines3 2.9.2,
torch 2.15.0 and gymnasium 1.4.0 on macOS arm64, the five runs in parallel
on a shared machine, about 40 minutes each. Scoring the eight policies took
12 minutes, each market built once and forked for every policy.

| policy | median % | mean % | worst % | worst drawdown % | turnover | vs cash | vs equal weight |
|---|---|---|---|---|---|---|---|
| cash | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | | 39-61 |
| equal weight | 1.079 | 0.861 | -9.155 | 12.579 | 1.35 | 61-39 | |
| random | -6.233 | -6.501 | -16.869 | 17.667 | 70.45 | 4-96 | 0-100 |
| PPO seed 0 | -0.807 | -1.230 | -12.060 | 12.623 | 40.56 | 37-63 | 12-88 |
| PPO seed 1 | -1.219 | -1.254 | -15.509 | 15.562 | 43.58 | 33-67 | 21-79 |
| PPO seed 2 | -0.637 | -1.013 | -14.703 | 14.703 | 42.54 | 45-55 | 20-80 |
| PPO seed 3 | -1.425 | -1.799 | -15.232 | 17.633 | 48.37 | 27-73 | 12-88 |
| PPO seed 4 | -1.635 | -1.765 | -14.327 | 18.916 | 53.52 | 28-72 | 12-88 |

The answer is no, in all five runs. Each trained policy lost to equal
weight on at least 79 of the 100 markets (exact sign test, p below 1e-8 for
every run) and to cash on more markets than it beat it. The reason is in
the turnover column: every run trades 40 to 54 times its net worth over an
episode, against 1.35 for equal weight, and the fills' costs take more than
the policy earns. Equal weight beat cash on 61 of 100 (p = 0.035), so these
held-out markets rewarded holding.

What this does and does not show: PPO with these settings and this budget
does not learn to trade less here. A turnover penalty, a longer budget or a
different action design may change that, and each is a separate
experiment. One configuration was run, and nothing was tuned on the
held-out markets.

## A follow-up: a turnover penalty and a longer budget, on 200 new markets

The study named three changes that might help. This follow-up tried two of
them, a turnover penalty and a longer budget, each as its own arm of five
runs, and failed on both. The rule and every setting were fixed before any
run, and the result is published as it came out.

| arm | what changes from the study |
|---|---|
| penalty 0.0005 | `turnover_penalty=0.0005`: the reward loses 0.0005 times each step's turnover |
| penalty 0.002 | `turnover_penalty=0.002` |
| 5x budget | no penalty; 1,003,520 steps instead of 200,704 |

Everything else is the study's: `study.train` with its settings, policy seeds
0 to 4, the same training pool. Each arm is `study.train(seed,
env_kwargs={"turnover_penalty": ...})` or `study.train(seed,
timesteps=1_003_520)` from Python. The scoring repeats `study.score` on 200
markets none of the runs had met: `HELD_OUT_SEEDS[100:300]`, apart from the
study's first 100. The study's own five runs were scored again beside them
as a control.

**The rule.** A run beats equal weight if it wins more of the 200 paired
markets than it loses, and an exact two-sided sign test gives p below
0.05 / 15 (Bonferroni over the 15 new runs). An arm passes if at least 4 of
its 5 runs beat equal weight. The control is reported and decides nothing.

Measured on 2026-12-01 with tradefloor 0.12.0, stable-baselines3 2.9.2,
torch 2.15.0 and gymnasium 1.4.0 on Linux arm64, one torch thread per run.

| policy | median % | mean % | worst % | worst drawdown % | turnover | vs cash | vs equal weight |
|---|---|---|---|---|---|---|---|
| cash | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 |  | 73-127 |
| equal weight | 1.165 | 1.243 | -9.645 | 22.032 | 1.35 | 127-73 |  |
| random | -5.812 | -6.002 | -17.866 | 24.895 | 70.51 | 6-194 | 0-200 |
| PPO, penalty 0.0005, seed 0 | 0.043 | -0.155 | -10.859 | 17.905 | 22.60 | 102-98 | 59-141 |
| PPO, penalty 0.0005, seed 1 | -0.125 | -0.429 | -16.114 | 22.736 | 30.52 | 96-104 | 38-162 |
| PPO, penalty 0.0005, seed 2 | 0.017 | -0.187 | -12.844 | 18.631 | 23.52 | 100-100 | 50-150 |
| PPO, penalty 0.0005, seed 3 | -0.261 | -0.367 | -12.218 | 17.367 | 30.00 | 95-105 | 37-163 |
| PPO, penalty 0.0005, seed 4 | -0.498 | -0.720 | -17.989 | 23.384 | 37.92 | 89-111 | 30-170 |
| PPO, penalty 0.002, seed 0 | 1.020 | 0.715 | -12.319 | 16.101 | 7.11 | 122-78 | 72-128 |
| PPO, penalty 0.002, seed 1 | 0.548 | 0.366 | -12.725 | 18.797 | 16.14 | 115-85 | 59-141 |
| PPO, penalty 0.002, seed 2 | 0.682 | 0.564 | -11.511 | 17.314 | 8.16 | 115-85 | 70-130 |
| PPO, penalty 0.002, seed 3 | 0.490 | 0.734 | -12.554 | 17.972 | 8.55 | 125-75 | 80-120 |
| PPO, penalty 0.002, seed 4 | 0.636 | 0.381 | -13.471 | 19.906 | 15.93 | 123-77 | 69-131 |
| PPO, 5x budget, seed 0 | 0.360 | 0.076 | -16.323 | 21.281 | 22.08 | 109-91 | 59-141 |
| PPO, 5x budget, seed 1 | 0.323 | 0.122 | -12.237 | 17.638 | 23.21 | 112-88 | 48-152 |
| PPO, 5x budget, seed 2 | -0.003 | -0.008 | -15.642 | 18.233 | 22.59 | 100-100 | 54-146 |
| PPO, 5x budget, seed 3 | -0.057 | -0.286 | -14.774 | 17.114 | 30.48 | 98-102 | 40-160 |
| PPO, 5x budget, seed 4 | -0.277 | -0.414 | -16.647 | 20.986 | 32.69 | 93-107 | 44-156 |
| study run (control), seed 0 | -0.729 | -0.983 | -12.767 | 19.545 | 40.91 | 72-128 | 29-171 |
| study run (control), seed 1 | -0.519 | -0.898 | -16.281 | 22.253 | 44.41 | 80-120 | 27-173 |
| study run (control), seed 2 | -0.668 | -0.739 | -10.985 | 19.354 | 42.82 | 84-116 | 31-169 |
| study run (control), seed 3 | -1.113 | -1.271 | -13.169 | 17.666 | 48.34 | 72-128 | 17-183 |
| study run (control), seed 4 | -0.951 | -1.343 | -18.317 | 23.990 | 54.15 | 68-132 | 21-179 |

"vs cash" and "vs equal weight" are each the markets won and lost against
that policy on the same 200 markets. The verdict reads only the last column.

**All three arms fail: no run beats equal weight.** Every run won fewer of
the 200 markets than it lost against equal weight (30 to 80 wins). 14 of the
15 losses are significant at the rule's 0.05 / 15 (p from 6e-25 to 9e-5); the
15th, penalty 0.002 seed 3 at 80-120, has p = 0.0057. The control repeats
the study's loss on the new markets (17 to 31 wins).

What changed is the trading. With the 0.002 penalty the runs trade 7 to 16
times their net worth over an episode, against 41 to 54 for the control, and
they beat cash on 115 to 125 of the 200 markets. They still don't beat
equal weight. The smaller penalty and the longer budget trade 22 to 38
times and sit near cash.

What this does and does not show: at these budgets, neither a turnover
penalty nor five times the training steps gets PPO past equal weight here.
A larger penalty, a different action design or a different algorithm are
untested.
