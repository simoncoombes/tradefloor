"""Measure how fast the registered environments step and reset.

    python examples/rl-gymnasium/throughput.py
    python examples/rl-gymnasium/throughput.py --ids Tradefloor/Trading-v0 --envs 1 4 8 --reps 3
    python examples/rl-gymnasium/throughput.py --json throughput.json

For each registered id (by default all three), it times, on this machine:

- `reset()` on a new market, which builds an engine (on pt-v22 that plays
  the market's prehistory), and `reset()` on a pooled market, which forks a
  stored opening. A market already built in the process is not built again
  for the same seed, so each id's new markets are held-out seeds no other id
  here has met;
- `step()` alone, from inside an episode;
- `gym.make_vec` in sync and async mode at each `--envs` count, as steps
  per second summed over the environments, every env on its own pool. Each
  count is timed `--reps` times and the median and range are reported,
  because one timing of a vector env can be far off on a busy machine.

The machine, its CPU count, the load average before and after each id, and
where `tradefloor` was imported from (a release from an index, or a local
build) are printed and, with `--json`, written beside the numbers, because a
reader needs all of them to use the numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import time

ENV_ID = "Tradefloor/Trading-v0"
IDS = ("Tradefloor/Trading-v0", "Tradefloor/Portfolio-v0", "Tradefloor/SingleName-v0")


def _load() -> str:
    try:
        return " ".join(f"{x:.1f}" for x in os.getloadavg())
    except OSError:  # pragma: no cover - not every platform has it
        return "n/a"


def _cpu() -> str:
    """The CPU's model name, where the platform says it."""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.lower().startswith(("model name", "cpu part", "hardware")):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "n/a"


def _source() -> dict:
    """Where `tradefloor` came from: its version, and whether the installed
    distribution is a local or editable build (a `direct_url.json`) or a
    release installed from an index."""
    from importlib import metadata

    import tradefloor as tf
    out = {"version": tf.__version__, "file": tf.__file__}
    try:
        direct = metadata.distribution("tradefloor").read_text("direct_url.json")
    except metadata.PackageNotFoundError:
        out["installed"] = "not an installed distribution"
        return out
    out["installed"] = "from an index (a release)" if not direct else f"local or direct: {json.loads(direct).get('url')}"
    return out


def measure(*, env_id: str = ENV_ID, resets: int = 5, steps: int = 300,
            envs: tuple[int, ...] = (1, 2, 4, 8), modes=("sync", "async"),
            reps: int = 1, vec_steps: int | None = None, seed_offset: int = 0,
            **kwargs) -> dict:
    """Time one id. ``vec_steps`` is the steps each vector row takes in all
    (at least 50 per env); without it a row takes ``steps``. A market built
    once in a process is not built again for the same seed and market
    arguments, so the new-market resets use held-out seeds from
    ``seed_offset`` on, and :func:`measure_ids` gives each id its own."""
    import gymnasium as gym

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
        env.reset(seed=int(tgym.HELD_OUT_SEEDS[seed_offset + i]))
        new.append(time.perf_counter() - t)
    env.close()
    out["new_market_seeds"] = [int(tgym.HELD_OUT_SEEDS[seed_offset + i]) for i in range(resets)]
    out["reset_new_market_s"] = statistics.median(new)
    out["reset_new_market_range_s"] = [min(new), max(new)]

    pooled_env = gym.make(env_id, seeds=[0], **kwargs)
    pooled_env.reset(seed=0)                     # builds the opening once
    pooled = []
    for _ in range(resets):
        t = time.perf_counter()
        pooled_env.reset(seed=0)
        pooled.append(time.perf_counter() - t)
    out["reset_pooled_s"] = statistics.median(pooled)
    out["reset_pooled_range_s"] = [min(pooled), max(pooled)]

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
    pooled_env.close()
    out["step_s"] = elapsed / done_steps

    rows = []
    total = steps if vec_steps is None else vec_steps
    for mode in modes:
        for n in envs:
            per_env = max(1 if vec_steps is None else 50, total // n)
            rates = []
            for _ in range(reps):
                vec = gym.make_vec(env_id, num_envs=n, vectorization_mode=mode,
                                   seeds=[0], **kwargs)
                # Every worker on the pool's one market, built here before the
                # clock starts, so an autoreset inside the timing forks it.
                vec.reset(seed=[0] * n)
                vec.step(vec.action_space.sample())  # every worker warm
                t = time.perf_counter()
                for _ in range(per_env):
                    vec.step(vec.action_space.sample())
                wall = time.perf_counter() - t
                vec.close()
                rates.append(per_env * n / wall)
            rows.append({"mode": mode, "envs": n, "steps_per_env": per_env,
                         "steps_per_s": statistics.median(rates),
                         "steps_per_s_range": [min(rates), max(rates)],
                         "reps": reps})
    out["vector"] = rows
    out["load_after"] = _load()
    return out


def measure_ids(ids=IDS, **kw) -> dict:
    """Time each id in turn, with the machine and the package's source once."""
    return {"machine": f"{platform.system()} {platform.machine()}", "cpu": _cpu(),
            "cpus": os.cpu_count(), "python": platform.python_version(),
            "tradefloor_source": _source(),
            "results": [measure(env_id=i, seed_offset=k * kw.get("resets", 5), **kw)
                        for k, i in enumerate(ids)]}


def render(result: dict) -> str:
    lines = [f"{result['env_id']} on {result['machine']}, {result['cpus']} CPUs, "
             f"tradefloor {result['tradefloor']}, load {result['load_before']} "
             f"-> {result['load_after']}",
             f"reset, new market   {1000 * result['reset_new_market_s']:9.1f} ms",
             f"reset, pooled       {1000 * result['reset_pooled_s']:9.1f} ms",
             f"step                {1000 * result['step_s']:9.2f} ms"]
    for row in result["vector"]:
        lo, hi = row.get("steps_per_s_range", [row["steps_per_s"]] * 2)
        lines.append(f"{row['mode']:<5} x{row['envs']:<3}         "
                     f"{row['steps_per_s']:9.0f} steps/s"
                     + (f"  ({lo:.0f} to {hi:.0f} over {row['reps']} runs)" if row.get("reps", 1) > 1 else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", nargs="+", default=list(IDS))
    parser.add_argument("--envs", type=int, nargs="+", default=[1, 2, 4, 8, 16])
    parser.add_argument("--steps", type=int, default=300, help="single-env steps timed")
    parser.add_argument("--vec-steps", type=int, default=2000,
                        help="steps per vector row in all (at least 50 per env)")
    parser.add_argument("--resets", type=int, default=5)
    parser.add_argument("--reps", type=int, default=3, help="timings of each vector row")
    parser.add_argument("--json", help="also write every number to this file")
    args = parser.parse_args()
    res = measure_ids(tuple(args.ids), envs=tuple(args.envs), steps=args.steps, resets=args.resets,
                      reps=args.reps, vec_steps=args.vec_steps)
    src = res["tradefloor_source"]
    print(f"{res['machine']}, {res['cpu']}, {res['cpus']} CPUs, Python {res['python']}; "
          f"tradefloor {src['version']} {src['installed']}")
    for r in res["results"]:
        print(); print(render(r))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(res, f, indent=1)
