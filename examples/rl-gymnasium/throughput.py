"""Measure how fast the registered environments step and reset.

    python examples/rl-gymnasium/throughput.py
    python examples/rl-gymnasium/throughput.py --envs 1 4 8 --steps 600

It times, on this machine:

- `reset()` on a new market, which builds an engine (on pt-v22 that plays
  the market's prehistory), and `reset()` on a pooled market, which forks a
  stored opening;
- `step()` alone, from inside an episode;
- `gym.make_vec` in sync and async mode at each `--envs` count, as steps
  per second summed over the environments, every env on its own pool.

The load average is printed beside the numbers, because a busy machine
slows every row and a reader needs to know it was busy. Nothing is written.
"""
from __future__ import annotations

import argparse
import os
import platform
import statistics
import time

ENV_ID = "Tradefloor/Trading-v0"


def _load() -> str:
    try:
        return " ".join(f"{x:.1f}" for x in os.getloadavg())
    except OSError:  # pragma: no cover - not every platform has it
        return "n/a"


def measure(*, env_id: str = ENV_ID, resets: int = 5, steps: int = 300,
            envs: tuple[int, ...] = (1, 2, 4, 8), modes=("sync", "async"),
            **kwargs) -> dict:
    import gymnasium as gym
    import numpy as np

    import tradefloor as tf
    import tradefloor.gym as tgym

    out: dict = {"env_id": env_id, "kwargs": kwargs,
                 "tradefloor": tf.__version__,
                 "machine": f"{platform.system()} {platform.machine()}",
                 "cpus": os.cpu_count(), "load_before": _load()}

    env = gym.make(env_id, **kwargs)
    new = []
    for i in range(resets):
        t = time.perf_counter()
        env.reset(seed=int(tgym.HELD_OUT_SEEDS[i]))
        new.append(time.perf_counter() - t)
    out["reset_new_market_s"] = statistics.median(new)

    pooled_env = gym.make(env_id, seeds=[0], **kwargs)
    pooled_env.reset(seed=0)                     # builds the opening once
    pooled = []
    for _ in range(resets):
        t = time.perf_counter()
        pooled_env.reset(seed=0)
        pooled.append(time.perf_counter() - t)
    out["reset_pooled_s"] = statistics.median(pooled)

    rng = np.random.default_rng(0)
    pooled_env.reset(seed=0)
    elapsed, done_steps = 0.0, 0
    while done_steps < steps:
        a = pooled_env.action_space.sample()
        t = time.perf_counter()
        _, _, te, tr, _ = pooled_env.step(a)
        elapsed += time.perf_counter() - t
        done_steps += 1
        if te or tr:
            pooled_env.reset(seed=0)
    out["step_s"] = elapsed / done_steps
    del rng

    rows = []
    for mode in modes:
        for n in envs:
            vec = gym.make_vec(env_id, num_envs=n, vectorization_mode=mode,
                               seeds=[0], **kwargs)
            # Seeds the draws; every worker then draws its pool's one market
            # and builds it here, before the clock starts, so an autoreset
            # inside the timing forks rather than builds.
            vec.reset(seed=0)
            vec.step(vec.action_space.sample())  # every worker warm
            t = time.perf_counter()
            per_env = max(1, steps // n)
            for _ in range(per_env):
                vec.step(vec.action_space.sample())
            wall = time.perf_counter() - t
            vec.close()
            rows.append({"mode": mode, "envs": n,
                         "steps_per_s": per_env * n / wall})
    out["vector"] = rows
    out["load_after"] = _load()
    return out


def render(result: dict) -> str:
    lines = [f"{result['env_id']} on {result['machine']}, {result['cpus']} CPUs, "
             f"tradefloor {result['tradefloor']}, load {result['load_before']} "
             f"-> {result['load_after']}",
             f"reset, new market   {1000 * result['reset_new_market_s']:9.1f} ms",
             f"reset, pooled       {1000 * result['reset_pooled_s']:9.1f} ms",
             f"step                {1000 * result['step_s']:9.2f} ms"]
    for row in result["vector"]:
        lines.append(f"{row['mode']:<5} x{row['envs']:<3}         "
                     f"{row['steps_per_s']:9.0f} steps/s")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--envs", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--resets", type=int, default=5)
    args = parser.parse_args()
    print(render(measure(envs=tuple(args.envs), steps=args.steps,
                         resets=args.resets)))
