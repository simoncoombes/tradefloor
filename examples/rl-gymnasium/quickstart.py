"""Train PPO on a registered environment and score it on held-out markets.

The round trip the Gymnasium environments exist for: `gym.make` builds the
environment, Stable-Baselines3 trains on a pool of training markets, and
`tradefloor.rl.compare` scores the trained policy beside cash, equal weight
and random actions on markets no training episode met.

    pip install "tradefloor[rl]" stable-baselines3
    python examples/rl-gymnasium/quickstart.py

It prints the table and writes `artifacts/results.json` beside this file,
with the versions, the preset, the seeds and the training budget.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import platform
import time

ENV_ID = "Tradefloor/Portfolio-v0"

#: The training markets: a pool, so each market's opening is built once and
#: forked at every reset that draws it. Below 2**32, so disjoint from
#: `tradefloor.gym.HELD_OUT_SEEDS` by construction.
TRAIN_SEEDS = tuple(range(32))
TIMESTEPS = 12_288
N_STEPS = 1_024
BATCH_SIZE = 128
POLICY_SEED = 0
EVAL_COUNT = 10


def main(*, timesteps: int = TIMESTEPS, eval_count: int = EVAL_COUNT,
         n_steps: int = N_STEPS, days: int | None = None,
         write: bool = True) -> dict:
    try:
        import gymnasium as gym
        import torch
        from stable_baselines3 import PPO
    except ImportError as exc:  # pragma: no cover - the install path
        raise SystemExit(
            f"{exc.name} is missing. This example needs: "
            "pip install 'tradefloor[rl]' stable-baselines3") from exc

    import tradefloor as tf
    import tradefloor.gym as tgym
    from tradefloor import rl

    torch.set_num_threads(1)
    overrides = {} if days is None else {"days": days}
    eval_seeds = list(tgym.HELD_OUT_SEEDS[:eval_count])
    if set(TRAIN_SEEDS) & set(eval_seeds):
        raise SystemExit("a training seed is also a held-out seed")

    train_env = gym.make(ENV_ID, seeds=TRAIN_SEEDS, seed=POLICY_SEED, **overrides)
    eval_env = gym.make(ENV_ID, **overrides)

    model = PPO("MlpPolicy", train_env, n_steps=n_steps,
                batch_size=min(BATCH_SIZE, n_steps), seed=POLICY_SEED,
                device="cpu", verbose=0)
    untrained = rl.compare({"PPO before training": rl.from_sb3(model)},
                           eval_env, eval_seeds).results["PPO before training"]

    started = time.perf_counter()
    model.learn(total_timesteps=timesteps)
    train_seconds = time.perf_counter() - started

    comparison = rl.compare(
        {"cash": rl.cash(eval_env),
         "equal weight": rl.equal_weight(eval_env),
         "random": rl.random_actions(eval_env, seed=0),
         "PPO after training": rl.from_sb3(model)},
        eval_env, eval_seeds)
    comparison.results["PPO before training"] = untrained

    import gymnasium
    import stable_baselines3

    record = {
        "env_id": ENV_ID,
        "env": comparison.results["cash"].env,
        "train_seeds": list(TRAIN_SEEDS),
        "eval_seeds": eval_seeds,
        "timesteps_requested": timesteps,
        "timesteps_run": int(model.num_timesteps),
        "n_steps": n_steps,
        "policy_seed": POLICY_SEED,
        "train_seconds": round(train_seconds, 1),
        "versions": {"tradefloor": tf.__version__,
                     "gymnasium": gymnasium.__version__,
                     "stable_baselines3": stable_baselines3.__version__,
                     "torch": torch.__version__,
                     "python": platform.python_version()},
        "machine": f"{platform.system()} {platform.machine()}",
        "comparison": comparison.to_dict(),
    }
    print(comparison.table())
    print(f"\n{record['timesteps_run']} training steps in {train_seconds:.0f} s "
          f"on {record['machine']}; preset {record['env']['model']}; "
          f"{len(eval_seeds)} held-out seeds.")
    if write:
        out = pathlib.Path(__file__).resolve().parent / "artifacts"
        out.mkdir(exist_ok=True)
        (out / "results.json").write_text(json.dumps(record, indent=1))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--timesteps", type=int, default=TIMESTEPS)
    parser.add_argument("--eval-count", type=int, default=EVAL_COUNT)
    args = parser.parse_args()
    main(timesteps=args.timesteps, eval_count=args.eval_count)
