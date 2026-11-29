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
steps and vector environments on the machine it runs on.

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
