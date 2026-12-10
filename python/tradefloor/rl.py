"""Score a trained policy on markets it has not seen.

The other half of :mod:`tradefloor.gym`. A policy trained anywhere, by
Stable-Baselines3, by a hand-written PyTorch loop or by nobody at all, comes
back here and is run on held-out seeds of the same environment, and the
account's own figures are reported beside the reward it was trained on.

```python
import gymnasium as gym
import tradefloor.gym
from tradefloor import rl

env = gym.make("Tradefloor/Trading-v0")
scores = rl.compare(
    {"cash": rl.cash(env), "equal weight": rl.equal_weight(env),
     "ppo": rl.from_sb3(model)},
    env, seeds=tradefloor.gym.HELD_OUT_SEEDS[:20])
print(scores.table())
```

## A policy is anything with ``act``

:class:`Policy` asks for one method, ``act(observation) -> action``, and an
optional ``reset()`` called at the start of every episode, where a recurrent
policy clears its state. A plain function of the observation is wrapped as
one. Nothing here imports an RL framework: :func:`from_sb3` touches only the
``predict`` method of the model it is handed.

## Loading a model is the caller's act

An SB3 ``.zip`` holds pickled Python, and unpickling a file runs whatever
code it carries. This module never opens a path. Load the model yourself,
from a file you trust, and hand the object to :func:`from_sb3`.

## What a score is

Each episode is scored from the account, not from the summed reward: the
return is net worth at the end over net worth at the start, less one. A
reward with turnover or drawdown shaping sums to something else, and the
reward a policy was trained on is not its result. Sharpe and Sortino are
per-step figures scaled by the square root of the steps in 252 trading
days; over a 120-step episode they are noisy, and they describe a simulated
market, not any real one.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping, Protocol, runtime_checkable

from ._arith import ordered_sum
from ._core import ValidationError

__all__ = [
    "Policy", "EpisodeScore", "Evaluation", "Comparison",
    "as_policy", "from_sb3", "cash", "equal_weight", "random_actions",
    "evaluate_policy", "compare", "stress_test", "StressTest",
    "collect_dataset", "validation_callback", "VALIDATION_SEEDS",
]


@runtime_checkable
class Policy(Protocol):
    """What :func:`evaluate_policy` runs: ``act``, and optionally ``reset``."""

    def act(self, observation: Any) -> Any: ...


class _FunctionPolicy:
    def __init__(self, fn: Callable[[Any], Any], name: str | None = None):
        self._fn = fn
        self.name = name or getattr(fn, "__name__", "policy")

    def act(self, observation):
        return self._fn(observation)

    def __repr__(self) -> str:
        return f"<policy {self.name}>"


def as_policy(policy: Any) -> Any:
    """``policy`` itself if it has ``act``, a wrapper if it is a function."""
    if hasattr(policy, "act") and callable(policy.act):
        return policy
    if callable(policy):
        return _FunctionPolicy(policy)
    raise ValidationError(
        f"a policy needs an act(observation) method or must be callable, "
        f"got {type(policy).__name__}")


class _SB3Policy:
    """A Stable-Baselines3 model's ``predict``, with recurrent state kept."""

    def __init__(self, model: Any, deterministic: bool,
                 normalize: Callable[[Any], Any] | None):
        if not hasattr(model, "predict"):
            raise ValidationError(
                f"from_sb3 needs a loaded model with a predict method, got "
                f"{type(model).__name__}. Load it yourself, for example "
                f"PPO.load(path), from a file you trust.")
        self.model = model
        self.deterministic = bool(deterministic)
        self.normalize = normalize
        self.name = type(model).__name__
        self.reset()

    def reset(self) -> None:
        self._state = None
        self._start = True

    def fork(self) -> "_SB3Policy":
        """A copy that shares the network and carries the hidden state."""
        import copy

        return copy.copy(self)

    def act(self, observation):
        import numpy as np

        obs = observation if self.normalize is None else self.normalize(observation)
        action, self._state = self.model.predict(
            obs, state=self._state,
            episode_start=np.array([self._start]),
            deterministic=self.deterministic)
        self._start = False
        return action


def from_sb3(model: Any, *, deterministic: bool = True,
             normalize: Any = None) -> Any:
    """A loaded Stable-Baselines3 model as a :class:`Policy`.

    ``deterministic=True`` takes the mode of the policy's distribution, the
    usual choice for evaluation. ``normalize`` is a ``VecNormalize`` the
    model was trained behind (a copy of its statistics as they stand is
    applied; the VecNormalize itself is not changed) or any function of
    the observation. A recurrent model's hidden state is carried across steps
    and cleared at each episode's start.
    """
    if normalize is not None and hasattr(normalize, "obs_rms"):
        normalize = _frozen_normalizer(normalize)
    return _SB3Policy(model, deterministic, normalize)


def _frozen_normalizer(vec: Any) -> Callable[[Any], Any]:
    """``vec.normalize_obs`` on a copy of its statistics as they stand.

    The caller's VecNormalize is left alone: setting its ``training`` off
    would stop its statistics updating for the rest of a run that is
    scored part way through.
    """
    import copy

    import numpy as np

    if not getattr(vec, "norm_obs", True):
        return lambda obs: obs
    rms = copy.deepcopy(vec.obs_rms)
    if isinstance(rms, dict):
        raise ValidationError(
            "from_sb3 normalises a Box observation; this VecNormalize holds "
            "per-key statistics for a Dict observation")
    clip, eps = float(vec.clip_obs), float(vec.epsilon)
    return lambda obs: np.clip((obs - rms.mean) / np.sqrt(rms.var + eps),
                               -clip, clip)


def _mode(env: Any) -> tuple[str, int]:
    inner = getattr(env, "unwrapped", env)
    mode = getattr(inner, "action_mode", None)
    n = getattr(inner, "n", None)
    if mode is None or n is None:
        raise ValidationError(
            "this baseline reads the env's action_mode and roster size; "
            f"{type(inner).__name__} is not a tradefloor TradingEnv")
    return mode, int(n)


class _Constant:
    def __init__(self, action: Any, name: str):
        self._action = action
        self.name = name

    def act(self, observation):
        return self._action

    def __repr__(self) -> str:
        return f"<policy {self.name}>"


def cash(env: Any) -> Any:
    """Hold nothing: every weight 0, all of an allocation in cash, or flat."""
    import numpy as np

    mode, n = _mode(env)
    if mode == "weights":
        return _Constant(np.zeros(n), "cash")
    if mode == "allocation":
        return _Constant(np.r_[np.zeros(n), 1.0], "cash")
    return _Constant(1, "cash")


def equal_weight(env: Any) -> Any:
    """Every name at ``1/n`` of net worth, re-targeted every step; long one
    name under the discrete mode."""
    import numpy as np

    mode, n = _mode(env)
    if mode == "weights":
        return _Constant(np.full(n, 1.0 / n), "equal weight")
    if mode == "allocation":
        return _Constant(np.r_[np.full(n, 1.0 / n), 0.0], "equal weight")
    return _Constant(2, "equal weight")


class _Random:
    def __init__(self, space: Any, seed: int):
        self.space = space
        self.seed = int(seed)
        self.name = "random"
        self.space.seed(self.seed)

    def reset(self) -> None:
        pass

    def fork(self) -> "_Random":
        """A copy whose draws continue from where this one's stand."""
        import copy

        twin = copy.copy(self)
        twin.space = copy.deepcopy(self.space)
        return twin

    def act(self, observation):
        return self.space.sample()


def random_actions(env: Any, seed: int = 0) -> Any:
    """Uniform draws from a copy of the env's action space, seeded once."""
    import copy

    return _Random(copy.deepcopy(env.action_space), seed)


@dataclass
class EpisodeScore:
    """One episode, scored from the account."""

    seed: int
    steps: int
    start_worth: float
    end_worth: float
    total_return: float
    max_drawdown: float
    sharpe: float | None
    sortino: float | None
    mean_gross: float
    turnover: float
    trading_cost: float
    rejected: int
    scaled_steps: int
    insolvent: bool
    #: The rewards summed; one total per objective for a vector reward.
    reward_sum: float | list[float]

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class Evaluation:
    """Every episode of one policy, and their summary."""

    policy: str
    env: dict[str, Any]
    episodes: list[EpisodeScore] = field(default_factory=list)

    @property
    def returns(self) -> list[float]:
        return [e.total_return for e in self.episodes]

    def summary(self) -> dict[str, Any]:
        r = self.returns
        if not r:
            return {"policy": self.policy, "episodes": 0}
        return {
            "policy": self.policy,
            "episodes": len(r),
            "median_return": statistics.median(r),
            "mean_return": statistics.fmean(r),
            "stdev_return": statistics.stdev(r) if len(r) > 1 else 0.0,
            "worst_return": min(r),
            "best_return": max(r),
            "worst_drawdown": max(e.max_drawdown for e in self.episodes),
            "mean_turnover": statistics.fmean(e.turnover for e in self.episodes),
            "mean_gross": statistics.fmean(e.mean_gross for e in self.episodes),
            "insolvent": sum(1 for e in self.episodes if e.insolvent),
            "rejected": int(ordered_sum(e.rejected for e in self.episodes)),
        }

    def to_dict(self) -> dict[str, Any]:
        return {"policy": self.policy, "env": self.env,
                "summary": self.summary(),
                "episodes": [e.to_dict() for e in self.episodes]}


def _env_record(env: Any) -> dict[str, Any]:
    inner = getattr(env, "unwrapped", env)
    spec = getattr(env, "spec", None)
    record: dict[str, Any] = {"id": getattr(spec, "id", None)}
    for key in ("action_mode", "reward_mode", "days", "steps_per_day",
                "ticks_per_step", "starting_cash", "max_leverage",
                "turnover_penalty", "drawdown_penalty"):
        if hasattr(inner, key):
            record[key] = getattr(inner, key)
    model = getattr(inner, "model", None)
    record["model"] = model if isinstance(model, (str, type(None))) else getattr(
        model, "fingerprint", repr(model))
    from . import __version__
    record["tradefloor"] = __version__
    return record


def _per_year(steps_per_day: int) -> float:
    return math.sqrt(252 * steps_per_day)


def _run_episode(policy: Any, env: Any, seed: int) -> EpisodeScore:
    obs, info = env.reset(seed=seed)
    if hasattr(policy, "reset"):
        policy.reset()
    inner = getattr(env, "unwrapped", env)
    start = float(inner.net_worth)
    worth, peak, max_dd = start, start, 0.0
    step_returns: list[float] = []
    gross: list[float] = []
    import numpy as np

    turnover = cost = reward_sum = 0.0
    vector_sum = None
    rejected = scaled = steps = 0
    terminated = truncated = False
    while not (terminated or truncated):
        obs, reward, terminated, truncated, info = env.step(policy.act(obs))
        steps += 1
        if np.ndim(reward) == 0:
            reward_sum += float(reward)
        else:
            step = np.asarray(reward, dtype=np.float64)
            vector_sum = step if vector_sum is None else vector_sum + step
        worth = float(info["net_worth"])
        step_returns.append(float(info.get("return", 0.0)))
        gross.append(abs(float(info.get("leverage", 0.0))))
        turnover += float(info.get("turnover", 0.0))
        cost += float(info.get("trading_cost", 0.0))
        rejected += int(info.get("rejected", 0))
        scaled += bool(info.get("scaled", False))
        peak = max(peak, worth)
        if peak > 0:
            max_dd = max(max_dd, 1.0 - worth / peak)
    scale = _per_year(int(getattr(inner, "steps_per_day", 1)))
    sharpe = sortino = None
    if len(step_returns) > 1:
        mean = statistics.fmean(step_returns)
        sd = statistics.stdev(step_returns)
        sharpe = mean / sd * scale if sd > 0 else None
        downside = [min(r, 0.0) for r in step_returns]
        dd = math.sqrt(statistics.fmean(d * d for d in downside))
        sortino = mean / dd * scale if dd > 0 else None
    return EpisodeScore(
        seed=int(seed), steps=steps, start_worth=start, end_worth=worth,
        total_return=worth / start - 1.0 if start > 0 else 0.0,
        max_drawdown=max_dd, sharpe=sharpe, sortino=sortino,
        mean_gross=statistics.fmean(gross) if gross else 0.0,
        turnover=turnover, trading_cost=cost, rejected=rejected,
        scaled_steps=scaled, insolvent=bool(terminated and worth <= 0),
        reward_sum=reward_sum if vector_sum is None
        else [float(x) for x in vector_sum])


def evaluate_policy(policy: Any, env: Any, seeds: Iterable[int], *,
                    name: str | None = None) -> Evaluation:
    """Run ``policy`` for one episode on each seed and score the account.

    ``env`` is a built environment (``gym.make(...)``, wrappers included, so
    a policy trained behind a wrapper is scored behind the same one) or a
    registered id. Each seed is run with ``env.reset(seed=seed)``, so the
    markets are the same for every policy scored on the same seeds.
    """
    built = isinstance(env, str)
    if built:
        import gymnasium as gym
        from . import gym as _registers  # noqa: F401  registers the ids

        env = gym.make(env)
    try:
        seeds = [int(s) for s in seeds]
        if not seeds:
            raise ValidationError("seeds must hold at least one seed")
        _check_scoring_env(env, seeds)
        policy = as_policy(policy)
        result = Evaluation(policy=name or getattr(policy, "name", repr(policy)),
                            env=_env_record(env))
        with _generator_kept(env):
            for seed in seeds:
                result.episodes.append(_run_episode(policy, env, seed))
        return result
    finally:
        if built:
            env.close()


def _check_scoring_env(env: Any, seeds: list[int]) -> None:
    """Refuse an env with a seeds pool other than exactly the scored seeds.

    A seed outside the pool would run a pool market, not the market asked
    for, and a pool holding more than the scored seeds is most likely the
    training pool, which would report in-sample markets as an evaluation.
    A pool of exactly the scored seeds runs each one's own market, bit for
    bit as a fresh build, and builds each opening once however many
    policies are scored on it.
    """
    inner = getattr(env, "unwrapped", env)
    pool = getattr(inner, "seeds", None)
    if pool is None:
        return
    pool_set, wanted = set(pool), set(seeds)
    if pool_set != wanted:
        outside = sorted(wanted - pool_set)
        detail = (f"{len(outside)} scored seeds are outside it (from {outside[0]}), "
                  f"and those would run pool markets" if outside else
                  f"it holds {len(pool_set - wanted)} seeds beyond the scored "
                  f"ones, as a training pool does")
        raise ValidationError(
            f"the env's seeds pool is not the scored seeds: {detail}. Score on "
            f"an env built without a pool, or with a pool of exactly the "
            f"scored seeds.")


class _generator_kept:
    """Put the env's draw generator back after scoring.

    Scoring resets with each seed, which reseeds the generator that draws a
    training env's next markets. Scoring belongs on an env of its own; on
    a shared one, this keeps the training sequence where it was (the
    episode in progress is still replaced).
    """

    def __init__(self, env: Any):
        self.inner = getattr(env, "unwrapped", env)

    def __enter__(self):
        import copy

        self.saved = {k: copy.deepcopy(getattr(self.inner, k, None))
                      for k in ("_np_random", "_fallback_rng", "_seeded")}
        return self

    def __exit__(self, *exc):
        for key, value in self.saved.items():
            if hasattr(self.inner, key):
                setattr(self.inner, key, value)
        return False


@dataclass
class Comparison:
    """Several policies on the same seeds, each paired against a reference."""

    reference: str
    seeds: list[int]
    results: dict[str, Evaluation]
    #: Where these scores came from (:func:`tradefloor.result_provenance.label`):
    #: synthetic, the env's model, the seeds scored, with the execution caveat
    #: (every policy's return is net of its trading costs). Empty when built by hand.
    provenance: dict[str, Any] = field(default_factory=dict)

    def paired(self) -> dict[str, dict[str, Any]]:
        """Per policy: seeds won, lost and tied against the reference on
        total return, and the exact two-sided sign test over the untied."""
        from .facts import binomial_two_sided

        base = self.results[self.reference].returns
        out: dict[str, dict[str, Any]] = {}
        for label, res in self.results.items():
            if label == self.reference:
                continue
            wins = sum(1 for a, b in zip(res.returns, base) if a > b)
            losses = sum(1 for a, b in zip(res.returns, base) if a < b)
            n = wins + losses
            out[label] = {"wins": wins, "losses": losses,
                          "ties": len(base) - n,
                          "sign_test_p": binomial_two_sided(n, wins) if n else None}
        return out

    def table(self) -> str:
        """A plain-text table: one row per policy."""
        paired = self.paired()
        head = (f"{'policy':<22}{'median %':>10}{'mean %':>10}{'worst %':>10}"
                f"{'max dd %':>10}{'turnover':>10}  vs {self.reference}")
        lines = [head, "-" * len(head)]
        for label, res in self.results.items():
            s = res.summary()
            vs = paired.get(label)
            versus = ("reference" if vs is None else
                      f"{vs['wins']}-{vs['losses']}"
                      + (f" p={vs['sign_test_p']:.3f}" if vs["sign_test_p"] is not None else ""))
            lines.append(
                f"{label:<22}{100 * s['median_return']:>10.3f}"
                f"{100 * s['mean_return']:>10.3f}{100 * s['worst_return']:>10.3f}"
                f"{100 * s['worst_drawdown']:>10.3f}{s['mean_turnover']:>10.2f}  {versus}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        out = {"reference": self.reference, "seeds": self.seeds,
               "paired": self.paired(),
               "results": {k: v.to_dict() for k, v in self.results.items()}}
        if self.provenance:
            out["provenance"] = self.provenance
        return out


def compare(policies: Mapping[str, Any], env: Any, seeds: Iterable[int], *,
            reference: str | None = None) -> Comparison:
    """Score every policy on the same seeds and pair each with ``reference``
    (the first policy when not named)."""
    seeds = [int(s) for s in seeds]
    if not policies:
        raise ValidationError("compare needs at least one policy")
    reference = reference or next(iter(policies))
    if reference not in policies:
        raise ValidationError(f"reference {reference!r} is not one of the policies")
    results = {label: evaluate_policy(p, env, seeds, name=label)
               for label, p in policies.items()}
    from . import result_provenance

    return Comparison(reference=reference, seeds=seeds, results=results,
                      provenance=result_provenance.label(
                          model_fingerprint=_env_model_fingerprint(env),
                          seeds=seeds, execution=True))


def _env_model_fingerprint(env: Any) -> str:
    """The fingerprint of the model an env prices with (its ``model``
    argument: a preset name, a ``ModelParams``, or None for the default)."""
    from ._core import ModelParams

    model = getattr(getattr(env, "unwrapped", env), "model", None)
    if isinstance(model, ModelParams):
        return model.fingerprint
    try:
        return (ModelParams.from_preset(model) if isinstance(model, str)
                else ModelParams.from_preset()).fingerprint
    except Exception:  # an env that is not tradefloor's names no model
        return ""


def _fork_policy(policy: Any) -> Any:
    """A policy for one branch: its own ``fork()``, else a deep copy.

    A recurrent policy's memory is part of the state a counterfactual
    starts from, so each branch continues from the memory the policy had
    at the fork, not from a reset.
    """
    if hasattr(policy, "fork") and callable(policy.fork):
        return policy.fork()
    import copy

    try:
        return copy.deepcopy(policy)
    except Exception as exc:
        raise ValidationError(
            f"stress_test runs one copy of the policy per branch, and "
            f"{type(policy).__name__} cannot be deep-copied ({exc}); give it "
            f"a fork() that returns a copy with its own memory") from exc


#: The wrappers `gym.make` adds that leave observations, actions and
#: rewards as the env made them.
_PLAIN_WRAPPERS = ("OrderEnforcing", "PassiveEnvChecker")


def _plain_env(env: Any) -> Any:
    """The TradingEnv under ``env``, refusing a wrapper that changes what
    the policy sees or does: a branch runs on a fork of the bare env, so
    the policy would meet raw observations there and nothing else."""
    layer = env
    while hasattr(layer, "env") and layer is not getattr(layer, "unwrapped", layer):
        if type(layer).__name__ not in _PLAIN_WRAPPERS:
            raise ValidationError(
                f"stress_test takes the env as gym.make returns it, and "
                f"{type(layer).__name__} wraps this one. A branch runs on a "
                f"fork of the bare env, which no wrapper sees. Put the "
                f"transform in the policy instead (from_sb3(normalize=...) "
                f"for a VecNormalize).")
        layer = layer.env
    return layer


@dataclass
class StressTest:
    """One policy run to a fork point, then on in each branch, per seed.

    Every branch of a seed shares that seed's history up to the fork, so the
    branches of one seed are related observations, not independent ones:
    the seed is the unit, and :meth:`paired` counts seeds.
    """

    policy: str
    at_step: int
    reference: str
    seeds: list[int]
    #: branch label -> one entry per seed: the return after the fork (net
    #: worth at the end over net worth at the fork, less one), the whole
    #: episode's score, and the scenario's label.
    branches: dict[str, list[dict[str, Any]]]

    def after_fork(self, label: str) -> list[float]:
        return [row["return_after_fork"] for row in self.branches[label]]

    def paired(self) -> dict[str, dict[str, Any]]:
        """Per branch: seeds where it ended above, below or level with the
        reference branch, and the exact two-sided sign test."""
        from .facts import binomial_two_sided

        base = self.after_fork(self.reference)
        out = {}
        for label in self.branches:
            if label == self.reference:
                continue
            mine = self.after_fork(label)
            up = sum(1 for a, b in zip(mine, base) if a > b)
            down = sum(1 for a, b in zip(mine, base) if a < b)
            n = up + down
            out[label] = {"above": up, "below": down, "level": len(base) - n,
                          "sign_test_p": binomial_two_sided(n, up) if n else None}
        return out

    def table(self) -> str:
        paired = self.paired()
        head = (f"{'branch':<22}{'median %':>10}{'worst %':>10}{'worst dd %':>12}"
                f"  vs {self.reference}")
        lines = [f"{self.policy}, forked after step {self.at_step}, "
                 f"{len(self.seeds)} seeds; returns from the fork on", head,
                 "-" * len(head)]
        for label, rows in self.branches.items():
            after = [100 * r["return_after_fork"] for r in rows]
            dd = max(100 * r["max_drawdown_after_fork"] for r in rows)
            vs = paired.get(label)
            versus = ("reference" if vs is None else f"{vs['above']}-{vs['below']}"
                      + (f" p={vs['sign_test_p']:.3f}" if vs["sign_test_p"] is not None else ""))
            lines.append(f"{label:<22}{statistics.median(after):>10.3f}"
                         f"{min(after):>10.3f}{dd:>12.3f}  {versus}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {"policy": self.policy, "at_step": self.at_step,
                "reference": self.reference, "seeds": self.seeds,
                "paired": self.paired(), "branches": self.branches}


def stress_test(policy: Any, env: Any, seeds: Iterable[int], *, at_step: int,
                scenarios: Mapping[str, Any], name: str | None = None) -> StressTest:
    """Run ``policy`` to ``at_step``, fork, and finish the episode in each branch.

    ``scenarios`` maps a branch label to what the branch runs from the next
    open after the fork: a :class:`tradefloor.Scenario`, a packaged
    scenario's name, or None for the market as it was going (the episode's
    own scenario, if the env drew one, carries on). The first label is the
    reference. A packaged scenario counts its days from the
    fork, so ``Scenario.load("rate_shock").starting_at(0)`` fires at the
    first open; the file's own day 50 would fall after a 20-day episode.

    This is a counterfactual research track. The policy is never shown a
    branch before acting in it, but a stress test is not a benchmark score:
    report it as what one policy did under named stress paths.
    """
    inner = _plain_env(env)
    if not hasattr(inner, "fork"):
        raise ValidationError("stress_test needs a tradefloor TradingEnv")
    if not scenarios:
        raise ValidationError("stress_test needs at least one branch")
    if not 0 <= at_step < inner.max_steps:
        raise ValidationError(
            f"at_step must be from 0 to {inner.max_steps - 1}, got {at_step}")
    seeds = [int(s) for s in seeds]
    if not seeds:
        raise ValidationError("seeds must hold at least one seed")
    _check_scoring_env(env, seeds)
    policy = as_policy(policy)
    labels = list(scenarios)
    branches: dict[str, list[dict[str, Any]]] = {label: [] for label in labels}
    with _generator_kept(inner):
        for seed in seeds:
            _stress_one(policy, inner, seed, at_step, scenarios, labels, branches)
    return StressTest(policy=name or getattr(policy, "name", repr(policy)),
                      at_step=at_step, reference=labels[0], seeds=seeds,
                      branches=branches)


def _stress_one(policy: Any, inner: Any, seed: int, at_step: int,
                scenarios: Mapping[str, Any], labels: list[str],
                branches: dict[str, list[dict[str, Any]]]) -> None:
    """One seed of `stress_test`: run to the fork, then each branch."""
    obs, _ = inner.reset(seed=seed)
    if hasattr(policy, "reset"):
        policy.reset()
    start = inner.net_worth
    path = [start]
    done = False
    for _ in range(at_step):
        obs, _, te, tr, info = inner.step(policy.act(obs))
        path.append(float(info["net_worth"]))
        if te or tr:
            done = True
            break
    at_fork = inner.net_worth
    for label in labels:
        chosen = scenarios[label]
        twin = (inner.fork(1)[0] if chosen is None
                else inner.fork(1, scenario=chosen)[0])
        actor = _fork_policy(policy)
        branch_obs, worths, finished = obs, list(path), done
        while not finished:
            branch_obs, _, te, tr, info = twin.step(actor.act(branch_obs))
            worths.append(float(info["net_worth"]))
            finished = te or tr
        end = worths[-1]
        peak, dd = at_fork, 0.0
        for w in worths[len(path):]:
            peak = max(peak, w)
            if peak > 0:
                dd = max(dd, 1.0 - w / peak)
        branches[label].append({
            "seed": seed,
            "scenario": twin.scenario_label,
            "return_after_fork": end / at_fork - 1.0 if at_fork > 0 else 0.0,
            "total_return": end / start - 1.0 if start > 0 else 0.0,
            "max_drawdown_after_fork": dd,
            "insolvent": end <= 0.0,
        })
        twin.close()


def collect_dataset(policy: Any, env: Any, seeds: Iterable[int], dataset_id: str, *,
                    algorithm_name: str | None = None, description: str | None = None,
                    author: str | None = None, record_infos: bool = False,
                    allow_held_out: bool = False) -> Any:
    """Run ``policy`` on each seed and write the episodes as a Minari dataset.

    Needs ``pip install "minari[create,hdf5]" pillow``. The dataset is
    written where Minari keeps local datasets (``MINARI_DATASETS_PATH``, by
    default ``~/.minari/datasets``) and nothing is uploaded. ``dataset_id``
    follows Minari's ``namespace/name-vN`` form, for example
    ``"tradefloor/portfolio/equal-weight-v0"``, and an id already in the
    local store is refused before any episode runs.

    The description records the env id, the preset, the tradefloor version,
    the seeds and the policy, so a reader can rebuild every episode, and an
    env from ``gym.make`` is stored as the dataset's evaluation env with
    its settings. ``author`` is left out unless given. ``record_infos``
    stores each step's ``info``: the account's own figures, nothing about
    the market ahead.

    Seeds from :data:`tradefloor.gym.HELD_OUT_SEEDS` are refused unless
    ``allow_held_out=True``: a dataset trained on is a training set, and a
    held-out market in it would no longer be held out.

    An env passed in is left open and its draw generator where it was; one
    built here from an id is closed.
    """
    try:
        import minari
    except ImportError as exc:  # pragma: no cover - the install path
        raise ImportError(
            'collect_dataset needs minari: pip install "minari[create,hdf5]" pillow'
        ) from exc
    from . import __version__
    from .gym import HELD_OUT_SEEDS

    seeds = [int(s) for s in seeds]
    if not seeds:
        raise ValidationError("seeds must hold at least one seed")
    held = [s for s in seeds if s in HELD_OUT_SEEDS]
    if held and not allow_held_out:
        raise ValidationError(
            f"{len(held)} of these seeds are held-out evaluation seeds (from "
            f"{held[0]}); a dataset is training data. Pass allow_held_out=True "
            f"for an evaluation dataset.")
    if dataset_id in minari.list_local_datasets():
        raise ValidationError(
            f"a local dataset {dataset_id!r} already exists; pick a new id "
            f"or version, or delete it with minari.delete_dataset")
    built = isinstance(env, str)
    if built:
        import gymnasium as gym
        from . import gym as _registers  # noqa: F401  registers the ids

        env = gym.make(env)
    collector = None
    try:
        _check_scoring_env(env, seeds)
        policy = as_policy(policy)
        record = _env_record(env)
        spec = getattr(env, "spec", None)
        wrapped = env
        if record_infos:
            from .gym import AccountInfo

            wrapped = AccountInfo(env)
        collector = minari.DataCollector(wrapped, record_infos=record_infos)
        with _generator_kept(env):
            for seed in seeds:
                obs, _ = collector.reset(seed=seed)
                if hasattr(policy, "reset"):
                    policy.reset()
                done = False
                while not done:
                    obs, _, terminated, truncated, _ = collector.step(policy.act(obs))
                    done = terminated or truncated
        contiguous = all(b == a + 1 for a, b in zip(seeds, seeds[1:]))
        seed_text = (f"seeds {seeds[0]} to {seeds[-1]}" if contiguous
                     else f"seeds {seeds}")
        text = (f"Episodes of {record.get('id') or 'a tradefloor TradingEnv'} "
                f"(preset {record.get('model')}, tradefloor {__version__}), "
                f"one per market, {seed_text}, acted by "
                f"{getattr(policy, 'name', repr(policy))}. The markets are "
                f"simulated. Rebuild any episode with env.reset(seed=s).")
        if description:
            text = f"{text} {description}"
        kwargs: dict[str, Any] = {
            "algorithm_name": algorithm_name or getattr(policy, "name", "policy"),
            "code_permalink": "https://github.com/simoncoombes/tradefloor",
            "description": text,
            "requirements": [f"tradefloor=={__version__}"],
        }
        if author:
            kwargs["author"] = author
        if spec is not None:
            # The spec, not the bare id: it carries the settings the
            # episodes ran under, so the evaluation env matches them.
            kwargs["eval_env"] = spec
        dataset = collector.create_dataset(dataset_id, **kwargs)
    finally:
        if collector is not None:
            if built:
                collector.close()             # closes the env it wraps
            else:
                # DataCollector.close also closes the env, which is the
                # caller's; drop only the collector's own temporary files.
                tmp = getattr(collector, "_tmp_dir", None)
                if tmp is not None:
                    tmp.cleanup()
        elif built:
            env.close()
    return dataset


#: Seeds for checking a policy during training, apart from both the seeds a
#: reset draws (below 2**32) and :data:`tradefloor.gym.HELD_OUT_SEEDS`
#: (2**32 onward, 10,000 of them): tune against these, report on those.
VALIDATION_SEEDS = range(2**33, 2**33 + 1_000)


def validation_callback(env: Any, seeds: Iterable[int] = VALIDATION_SEEDS[:5], *,
                        every: int = 2_048, deterministic: bool = True,
                        history: list | None = None, normalize: Any = None) -> Any:
    """A Stable-Baselines3 callback that scores the policy while it trains.

    Every ``every`` environment steps it runs the policy being trained on
    ``seeds`` through :func:`evaluate_policy`, on its own ``env`` (not the
    training env), and records the account's figures in SB3's logger under
    ``tradefloor/``: median and worst return, worst drawdown and mean
    turnover. ``history``, when given, receives each summary with the
    step count, for a learning curve without a tracking service.

    ``env`` is a single env of its own from ``gym.make``, built without a
    seeds pool: not a vector env and not one the model trains on, since
    validating resets it. A model that trains behind ``VecNormalize`` is
    scored through the statistics it has at each validation: the model's
    own VecNormalize by default, or ``normalize`` when given.

    Use :data:`VALIDATION_SEEDS` here and keep
    :data:`tradefloor.gym.HELD_OUT_SEEDS` for the final score, so the
    numbers a run is tuned against are not the numbers it reports.
    """
    try:
        from stable_baselines3.common.callbacks import BaseCallback
    except ImportError as exc:  # pragma: no cover - the install path
        raise ImportError("validation_callback needs stable-baselines3") from exc
    from .gym import HELD_OUT_SEEDS

    seeds = [int(s) for s in seeds]
    if not seeds:
        raise ValidationError("seeds must hold at least one seed")
    if any(s < 0 for s in seeds):
        raise ValidationError(f"seeds must be 0 or more, got {min(seeds)}")
    if hasattr(env, "num_envs"):
        raise ValidationError(
            "validation_callback takes a single env of its own (gym.make), "
            "not a vector env")
    _check_scoring_env(env, seeds)
    if any(s in HELD_OUT_SEEDS for s in seeds):
        raise ValidationError(
            "validation seeds must not be HELD_OUT_SEEDS, which are for the "
            "final score; use rl.VALIDATION_SEEDS")
    if every < 1:
        raise ValidationError(f"every must be 1 or more, got {every}")

    class _Validation(BaseCallback):
        def __init__(self):
            super().__init__()
            self._next = every

        def _on_training_start(self) -> None:
            # Counted from where this run starts, which is not 0 when
            # learn() continues with reset_num_timesteps=False.
            self._next = self.num_timesteps + every
            mine = getattr(env, "unwrapped", env)
            for trained in getattr(self.training_env, "envs", ()):
                if getattr(trained, "unwrapped", trained) is mine:
                    raise ValidationError(
                        "validation_callback's env is one the model trains "
                        "on, and validating would reset its episode; build "
                        "a separate env for it")

        def _on_step(self) -> bool:
            if self.num_timesteps < self._next:
                return True
            while self._next <= self.num_timesteps:
                self._next += every
            stats = normalize
            if stats is None:
                stats = self.model.get_vec_normalize_env()
            policy = from_sb3(self.model, deterministic=deterministic,
                              normalize=stats)
            summary = evaluate_policy(policy, env, seeds).summary()
            for key in ("median_return", "worst_return", "worst_drawdown",
                        "mean_turnover"):
                self.logger.record(f"tradefloor/{key}", summary[key])
            if history is not None:
                history.append({"timesteps": int(self.num_timesteps), **summary})
            return True

    return _Validation()
