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

`throughput.py` on the same machine and load, `Trading-v0`, 8 names:

| | |
|---|---|
| reset onto a new market (pt-v22 plays its 504-session prehistory) | 2.9 s to 5.7 s |
| reset onto a pooled market (a fork of the stored opening) | 0.2 ms |
| one step (65 engine ticks) | 1.7 ms to 4.8 ms |

The spread is the load from other work. The vector environment rows varied
by more than ten times between two runs at this load, so they are left out
until they are measured on an idle machine.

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
