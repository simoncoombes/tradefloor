"""Train PPO from several seeds and score every run on 100 held-out markets.

The quickstart trains once, briefly, and scores on ten markets, which can't
tell a small edge from noise or one lucky seed from a method. This study
fixes its design before it runs:

- five PPO runs that differ only in the policy seed, each 200,000 steps
  requested (200,704 run: PPO trains in whole 2,048-step rollouts) on
  `Tradefloor/Portfolio-v0` over a pool of 256 training markets, behind
  `VecNormalize`;
- every run scored on the same 100 markets from
  `tradefloor.gym.HELD_OUT_SEEDS`, beside cash, equal weight and random
  actions, each run reported (none dropped or picked);
- the question: does a trained run beat equal weight on the held-out
  markets, by the exact sign test over the 100 paired markets, and in how
  many of the five runs?

    pip install "tradefloor[rl]" stable-baselines3 safetensors
    python examples/rl-gymnasium/study.py train --seed 0     # one run
    python examples/rl-gymnasium/study.py score              # every run found

`train` writes `artifacts/study/ppo-seed<k>/`: the policy's weights as
safetensors, VecNormalize's statistics as JSON and a record of the run.
Nothing is pickled, so loading a run executes no stored code. `score`
rebuilds each policy from those files, scores them and writes
`artifacts/study/results.json`.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import pathlib
import platform
import time

ENV_ID = "Tradefloor/Portfolio-v0"
TRAIN_SEEDS = tuple(range(256))
TIMESTEPS = 200_000
POLICY_SEEDS = (0, 1, 2, 3, 4)
EVAL_COUNT = 100
PPO_KWARGS = {"n_steps": 2_048, "batch_size": 256, "learning_rate": 3e-4,
              "gamma": 0.99, "gae_lambda": 0.95, "ent_coef": 0.0}
NORMALIZE = {"norm_obs": True, "norm_reward": True, "clip_obs": 10.0}
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "artifacts" / "study"


def _needs():
    try:
        import safetensors  # noqa: F401
        import stable_baselines3  # noqa: F401
        import torch  # noqa: F401
    except ImportError as exc:  # pragma: no cover - the install path
        raise SystemExit(
            f"{exc.name} is missing. This study needs: pip install "
            "'tradefloor[rl]' stable-baselines3 safetensors") from exc


def _versions() -> dict:
    import gymnasium
    import stable_baselines3
    import torch

    import tradefloor as tf

    return {"tradefloor": tf.__version__, "gymnasium": gymnasium.__version__,
            "stable_baselines3": stable_baselines3.__version__,
            "torch": torch.__version__, "python": platform.python_version()}


def train(seed: int, *, timesteps: int = TIMESTEPS, train_seeds=TRAIN_SEEDS,
          out: pathlib.Path = OUT, env_kwargs: dict | None = None,
          ppo_kwargs: dict | None = None) -> pathlib.Path:
    """One PPO run; returns the directory it wrote."""
    _needs()
    import gymnasium as gym
    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

    import tradefloor.gym as tgym

    torch.set_num_threads(1)
    held = set(tgym.HELD_OUT_SEEDS)
    if any(s in held for s in train_seeds):
        raise SystemExit("a training seed is also a held-out seed")
    kwargs = dict(env_kwargs or {})
    env = VecNormalize(DummyVecEnv([lambda: gym.make(
        ENV_ID, seeds=tuple(train_seeds), seed=seed, **kwargs)]), **NORMALIZE)
    try:
        model = PPO("MlpPolicy", env, seed=seed, device="cpu", verbose=0,
                    **{**PPO_KWARGS, **(ppo_kwargs or {})})
        started = time.perf_counter()
        model.learn(total_timesteps=timesteps)
        seconds = time.perf_counter() - started
        return _save(model, env, seed, timesteps, train_seeds, kwargs, ppo_kwargs,
                     seconds, out)
    finally:
        env.close()


def _save(model, env, seed, timesteps, train_seeds, kwargs, ppo_kwargs, seconds,
          out: pathlib.Path) -> pathlib.Path:
    """Write one run's weights, statistics and record; nothing pickled."""
    from safetensors.torch import save_file

    run = out / f"ppo-seed{seed}"
    run.mkdir(parents=True, exist_ok=True)
    state = {k: v.detach().cpu().contiguous() for k, v in model.policy.state_dict().items()}
    save_file(state, str(run / "policy.safetensors"))
    rms = env.obs_rms
    (run / "vecnormalize.json").write_text(json.dumps({
        "mean": rms.mean.tolist(), "var": rms.var.tolist(), "count": float(rms.count),
        "clip_obs": env.clip_obs, "epsilon": env.epsilon}, indent=1))
    (run / "train.json").write_text(json.dumps({
        "env_id": ENV_ID, "env_kwargs": kwargs, "policy_seed": seed,
        "train_seeds": [int(s) for s in train_seeds],
        "timesteps_requested": timesteps, "timesteps_run": int(model.num_timesteps),
        "ppo": {**PPO_KWARGS, **(ppo_kwargs or {})}, "normalize": NORMALIZE,
        "net_arch": "SB3 MlpPolicy default", "train_seconds": round(seconds, 1),
        "versions": _versions(),
        "machine": f"{platform.system()} {platform.machine()}"}, indent=1))
    return run


class _Frozen:
    """VecNormalize's observation statistics, read back from JSON."""

    def __init__(self, stats: dict):
        import numpy as np

        self.obs_rms = type("RMS", (), {})()
        self.obs_rms.mean = np.asarray(stats["mean"])
        self.obs_rms.var = np.asarray(stats["var"])
        self.clip_obs = float(stats["clip_obs"])
        self.epsilon = float(stats["epsilon"])
        self.norm_obs = True


def load(run: pathlib.Path, env):
    """A `tradefloor.rl` policy rebuilt from a run directory, no pickle read."""
    from safetensors.torch import load_file
    from stable_baselines3 import PPO

    from tradefloor import rl

    record = json.loads((run / "train.json").read_text())
    model = PPO("MlpPolicy", env, device="cpu", verbose=0,
                **{k: v for k, v in record["ppo"].items()})
    model.policy.load_state_dict(load_file(str(run / "policy.safetensors")))
    stats = json.loads((run / "vecnormalize.json").read_text())
    policy = rl.from_sb3(model, deterministic=True, normalize=_Frozen(stats))
    policy.name = f"PPO seed {record['policy_seed']}"
    return policy, record


def score(*, eval_count: int = EVAL_COUNT, out: pathlib.Path = OUT,
          env_kwargs: dict | None = None, write: bool = True) -> dict:
    """Score every run under ``out`` beside the reference policies."""
    _needs()
    import gymnasium as gym

    import tradefloor.gym as tgym
    from tradefloor import rl

    runs = sorted((p for p in out.glob("ppo-seed*") if (p / "train.json").exists()),
                  key=lambda p: int(p.name.removeprefix("ppo-seed")))
    if not runs:
        raise SystemExit(f"no runs under {out}; run `study.py train --seed k` first")
    if not 1 <= eval_count <= len(tgym.HELD_OUT_SEEDS):
        raise SystemExit(f"--eval-count must be 1 to {len(tgym.HELD_OUT_SEEDS)}, "
                         f"got {eval_count}")
    seeds = [int(s) for s in tgym.HELD_OUT_SEEDS[:eval_count]]
    # A pool of exactly the scored seeds: each market is built once and
    # forked for every policy, bit for bit as a fresh build.
    env = gym.make(ENV_ID, seeds=tuple(seeds), **(env_kwargs or {}))
    try:
        policies = {"cash": rl.cash(env), "equal weight": rl.equal_weight(env),
                    "random": rl.random_actions(env, seed=0)}
        records = {}
        for run in runs:
            policy, record = load(run, env)
            if set(record["train_seeds"]) & set(seeds):
                raise SystemExit(f"{run.name} trained on a held-out seed")
            policies[policy.name] = policy
            records[policy.name] = record
        started = time.perf_counter()
        against_cash = rl.compare(policies, env, seeds, reference="cash")
        # The same scores, paired against equal weight instead of cash.
        against_ew = dataclasses.replace(against_cash, reference="equal weight").paired()
        seconds = time.perf_counter() - started
        result = {"env_id": ENV_ID, "eval_seeds": seeds, "runs": records,
                  "score_seconds": round(seconds, 1), "versions": _versions(),
                  "machine": f"{platform.system()} {platform.machine()}",
                  "comparison": against_cash.to_dict(),
                  "vs_equal_weight": against_ew}
        print(against_cash.table())
    finally:
        env.close()
    if write:
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(result, indent=1, default=str))
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("train")
    t.add_argument("--seed", type=int, required=True)
    t.add_argument("--timesteps", type=int, default=TIMESTEPS)
    s = sub.add_parser("score")
    s.add_argument("--eval-count", type=int, default=EVAL_COUNT)
    args = parser.parse_args(argv)
    if args.command == "train":
        print(train(args.seed, timesteps=args.timesteps))
    else:
        score(eval_count=args.eval_count)


if __name__ == "__main__":
    main()
