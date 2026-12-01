"""`tradefloor.rl`: scoring a policy on held-out markets.

The SB3 tests at the bottom skip without stable-baselines3, which no extra
installs; the nightly suite installs it (see suite.yml's rl job).
"""

import math
import os

import pytest

np = pytest.importorskip("numpy")
gym = pytest.importorskip("gymnasium")

import tradefloor.gym as tgym  # noqa: E402
from tradefloor import ValidationError, rl  # noqa: E402

SEEDS = list(tgym.HELD_OUT_SEEDS[:3])


def make(env_id="Tradefloor/Trading-v0", **kwargs):
    names = {} if env_id == "Tradefloor/SingleName-v0" else {"names": 3}
    return gym.make(env_id, **{"model": "pt-v20", "days": 1, **names, **kwargs})


def test_cash_scores_exactly_zero_on_every_env():
    for env_id in tgym.REGISTERED:
        env = make(env_id)
        result = rl.evaluate_policy(rl.cash(env), env, SEEDS)
        assert result.returns == [0.0] * len(SEEDS)
        assert result.summary()["worst_drawdown"] == 0.0


def test_the_score_is_the_account_not_the_shaped_reward():
    env = make(reward="return", turnover_penalty=1.0)
    plain = make(reward="return")
    shaped = rl.evaluate_policy(rl.equal_weight(env), env, SEEDS)
    base = rl.evaluate_policy(rl.equal_weight(plain), plain, SEEDS)
    assert shaped.returns == base.returns
    assert all(s.reward_sum < b.reward_sum
               for s, b in zip(shaped.episodes, base.episodes))


def test_an_episode_score_matches_a_hand_run_loop():
    env = make()
    policy = rl.equal_weight(env)
    result = rl.evaluate_policy(policy, env, [SEEDS[0]]).episodes[0]
    obs, _ = env.reset(seed=SEEDS[0])
    start = env.unwrapped.net_worth
    done = False
    steps = 0
    while not done:
        obs, _, te, tr, info = env.step(policy.act(obs))
        done = te or tr
        steps += 1
    assert result.steps == steps == 6
    assert result.total_return == pytest.approx(info["net_worth"] / start - 1)


def test_the_same_seeds_give_the_same_scores():
    env = make()
    a = rl.evaluate_policy(rl.random_actions(env, 4), env, SEEDS)
    b = rl.evaluate_policy(rl.random_actions(env, 4), env, SEEDS)
    assert a.returns == b.returns


def test_a_plain_function_is_a_policy():
    env = make()
    result = rl.evaluate_policy(lambda obs: np.zeros(3), env, SEEDS[:1])
    assert result.returns == [0.0]


def test_an_object_without_act_is_refused():
    with pytest.raises(ValidationError):
        rl.as_policy(42)


def test_a_registered_id_can_be_passed_by_name():
    result = rl.evaluate_policy(lambda obs: 1, "Tradefloor/SingleName-v0", [1])
    assert result.env["id"] == "Tradefloor/SingleName-v0"
    assert result.env["model"] == tgym.REGISTERED_MODEL


def test_compare_pairs_every_policy_with_the_reference():
    env = make()
    comparison = rl.compare(
        {"cash": rl.cash(env), "equal weight": rl.equal_weight(env),
         "random": rl.random_actions(env, 1)}, env, SEEDS)
    paired = comparison.paired()
    assert set(paired) == {"equal weight", "random"}
    for row in paired.values():
        assert row["wins"] + row["losses"] + row["ties"] == len(SEEDS)
    table = comparison.table()
    assert "reference" in table and "equal weight" in table
    assert comparison.to_dict()["reference"] == "cash"


class FakeRecurrentModel:
    """Stands in for an SB3 model: records what predict was handed."""

    def __init__(self):
        self.calls = []

    def predict(self, obs, state=None, episode_start=None, deterministic=False):
        self.calls.append((state, bool(episode_start[0]), deterministic))
        return np.zeros(3), (0 if state is None else state + 1)


def test_from_sb3_carries_recurrent_state_and_clears_it_each_episode():
    model = FakeRecurrentModel()
    env = make()
    rl.evaluate_policy(rl.from_sb3(model), env, SEEDS[:2])
    assert len(model.calls) == 12
    first, second = model.calls[:6], model.calls[6:]
    for episode in (first, second):
        assert episode[0] == (None, True, True)
        assert [c[0] for c in episode[1:]] == [0, 1, 2, 3, 4]
        assert not any(c[1] for c in episode[1:])


def test_from_sb3_applies_a_copy_of_the_normalisers_statistics():
    class Stats:
        mean = np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        var = np.full(7, 4.0)

    class Norm:
        training = True
        norm_obs = True
        clip_obs = 10.0
        epsilon = 0.0
        obs_rms = Stats()

    seen = []

    class Model:
        def predict(self, obs, **_):
            seen.append(obs)
            return np.zeros(3), None

    norm = Norm()
    env = make()
    policy = rl.from_sb3(Model(), normalize=norm)
    norm.obs_rms.mean = np.zeros(7)            # later updates do not leak in
    rl.evaluate_policy(policy, env, SEEDS[:1])
    assert norm.training is True                 # the caller's object untouched
    obs, _ = env.reset(seed=SEEDS[0])
    assert np.allclose(seen[0], (obs - Stats.mean) / 2.0)


def test_scoring_refuses_a_pool_that_is_not_the_scored_seeds():
    with pytest.raises(ValidationError, match="outside it"):
        rl.evaluate_policy(lambda obs: np.zeros(3), make(seeds=[1]), SEEDS[:1])
    with pytest.raises(ValidationError, match="outside it"):
        rl.evaluate_policy(lambda obs: np.zeros(3), make(seeds=SEEDS[:1]), SEEDS[:2])
    # A training pool that happens to contain the scored seeds is refused too.
    with pytest.raises(ValidationError, match="beyond the scored"):
        rl.evaluate_policy(lambda obs: np.zeros(3), make(seeds=range(8)), [0, 1])


@pytest.mark.parametrize("model", ["pt-v20", "pt-v22"])
def test_a_pool_of_exactly_the_scored_seeds_scores_as_fresh_builds(model):
    pooled = make(seeds=SEEDS, model=model)
    fresh = make(model=model)
    policies = {"equal weight": rl.equal_weight(fresh),
                "random": rl.random_actions(fresh, seed=3)}
    a = rl.compare(policies, pooled, SEEDS).to_dict()
    policies = {"equal weight": rl.equal_weight(fresh),
                "random": rl.random_actions(fresh, seed=3)}
    b = rl.compare(policies, fresh, SEEDS).to_dict()
    for name in ("equal weight", "random"):
        assert a["results"][name]["episodes"] == b["results"][name]["episodes"]


def test_scoring_leaves_the_envs_draws_where_they_were():
    scored, untouched = make(), make()
    scored.reset(seed=5)
    untouched.reset(seed=5)
    rl.evaluate_policy(lambda obs: np.zeros(3), scored, SEEDS[:2])
    assert scored.reset()[1]["seed"] == untouched.reset()[1]["seed"]


def test_from_sb3_refuses_a_path():
    with pytest.raises(ValidationError, match="Load it yourself"):
        rl.from_sb3("model.zip")


def test_the_throughput_script_measures_every_row():
    """examples/rl-gymnasium/throughput.py on pt-v20, two names, a few steps."""
    import importlib.util
    import pathlib

    path = (pathlib.Path(__file__).resolve().parent.parent
            / "examples" / "rl-gymnasium" / "throughput.py")
    spec = importlib.util.spec_from_file_location("rl_throughput", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.measure(resets=2, steps=8, envs=(1, 2), names=2,
                            model="pt-v20", days=1)
    assert len(result["vector"]) == 4
    assert all(row["steps_per_s"] > 0 for row in result["vector"])
    assert "reset, pooled" in module.render(result)


def test_the_throughput_script_times_each_id_and_names_the_package():
    """Every id, repeated vector rows with their range, and where tradefloor came from."""
    import importlib.util
    import json
    import pathlib

    path = (pathlib.Path(__file__).resolve().parent.parent
            / "examples" / "rl-gymnasium" / "throughput.py")
    spec = importlib.util.spec_from_file_location("rl_throughput", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    res = module.measure_ids(("Tradefloor/Trading-v0", "Tradefloor/Portfolio-v0"), resets=1, steps=4,
                             envs=(1, 2), modes=("sync",), reps=2, names=2, model="pt-v20", days=1)
    assert [r["env_id"] for r in res["results"]] == ["Tradefloor/Trading-v0", "Tradefloor/Portfolio-v0"]
    for r in res["results"]:
        assert [row["envs"] for row in r["vector"]] == [1, 2]
        for row in r["vector"]:
            lo, hi = row["steps_per_s_range"]
            assert row["reps"] == 2 and 0 < lo <= row["steps_per_s"] <= hi
    assert res["tradefloor_source"]["version"] and res["tradefloor_source"]["installed"]
    # each id's new-market resets are held-out seeds no other id met (a built market is reused within a process)
    a, b = (set(r["new_market_seeds"]) for r in res["results"])
    assert a and b and not a & b
    json.dumps(res)                                   # the --json record is plain JSON


# -- Stable-Baselines3, when installed ----------------------------------------

def _sb3():
    return pytest.importorskip("stable_baselines3")


@pytest.mark.parametrize("env_id,algo", [("Tradefloor/Trading-v0", "PPO"),
                                         ("Tradefloor/Portfolio-v0", "SAC"),
                                         ("Tradefloor/SingleName-v0", "DQN"),
                                         ("Tradefloor/Trading-v0", "A2C")])
def test_sb3_trains_saves_loads_and_is_scored(env_id, algo, tmp_path):
    sb3 = _sb3()
    import torch

    torch.set_num_threads(1)
    cls = getattr(sb3, algo)
    extra = {"PPO": {"n_steps": 32, "batch_size": 16},
             "A2C": {"n_steps": 8},
             "SAC": {"learning_starts": 8, "batch_size": 8},
             "DQN": {"learning_starts": 8, "batch_size": 8}}[algo]
    env = make(env_id, seeds=[1, 2])
    model = cls("MlpPolicy", env, seed=0, verbose=0, device="cpu", **extra)
    model.learn(total_timesteps=32)
    path = tmp_path / "policy.zip"
    model.save(path)
    loaded = cls.load(path, device="cpu")
    result = rl.evaluate_policy(rl.from_sb3(loaded), make(env_id), SEEDS[:2])
    assert len(result.episodes) == 2
    assert all(math.isfinite(r) for r in result.returns)


def test_sb3_env_checker_and_its_own_vector_env():
    _sb3()
    from stable_baselines3.common.env_checker import check_env
    from stable_baselines3.common.env_util import make_vec_env

    check_env(make().unwrapped, warn=True)
    vec = make_vec_env("Tradefloor/Trading-v0", n_envs=2, seed=0,
                       env_kwargs={"names": 3, "model": "pt-v20", "days": 1})
    obs = vec.reset()
    assert obs.shape == (2, 7)
    obs, reward, done, info = vec.step(np.zeros((2, 3)))
    assert reward.shape == (2,)
    vec.close()


@pytest.mark.skipif(
    not (os.environ.get("TRADEFLOOR_SLOW_TESTS")
         or os.environ.get("PRETIUM_SLOW_TESTS")),
    reason="builds pt-v22 markets and trains a network; set TRADEFLOOR_SLOW_TESTS=1")
def test_the_quickstart_trains_and_scores_on_held_out_seeds():
    """examples/rl-gymnasium/quickstart.py, on a budget of two rollouts."""
    _sb3()
    import importlib.util
    import pathlib

    path = (pathlib.Path(__file__).resolve().parent.parent
            / "examples" / "rl-gymnasium" / "quickstart.py")
    spec = importlib.util.spec_from_file_location("rl_quickstart", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    record = module.main(timesteps=64, eval_count=2, n_steps=32, days=1,
                         write=False)
    assert record["timesteps_run"] == 64
    results = record["comparison"]["results"]
    assert set(results) == {"cash", "equal weight", "random",
                            "PPO after training", "PPO before training"}
    assert results["cash"]["summary"]["median_return"] == 0.0
    assert not set(record["train_seeds"]) & set(record["eval_seeds"])


# -- stress tests -------------------------------------------------------------

def crisis():
    import tradefloor as tf

    return tf.Scenario.load("liquidity_crisis").starting_at(0)


def test_the_control_branch_is_the_straight_run():
    env = make(days=3)
    policy = rl.equal_weight(env)
    straight = rl.evaluate_policy(policy, env, SEEDS[:2]).returns
    test = rl.stress_test(policy, env, SEEDS[:2], at_step=7,
                          scenarios={"control": None, "crisis": crisis()})
    assert [row["total_return"] for row in test.branches["control"]] == straight
    paired = test.paired()["crisis"]
    assert paired["above"] + paired["below"] + paired["level"] == 2
    assert "crisis" in test.table()


def test_a_stress_test_forks_the_policy_with_its_memory():
    model = FakeRecurrentModel()
    env = make(days=1)
    rl.stress_test(rl.from_sb3(model), env, SEEDS[:1], at_step=3,
                   scenarios={"a": None, "b": None})
    states = [c[0] for c in model.calls]
    # Three steps before the fork, then each branch continues from state 2.
    assert states[:3] == [None, 0, 1]
    assert states[3:6] == [2, 3, 4] and states[6:9] == [2, 3, 4]


@pytest.mark.parametrize("bad", [{"at_step": -1}, {"at_step": 6}, {"scenarios": {}},
                                 {"seeds": [1]}])
def test_a_stress_test_refuses_a_bad_setup(bad):
    bad = dict(bad)
    env = make(days=1, seeds=bad.pop("seeds")) if "seeds" in bad else make(days=1)
    kwargs = {"at_step": 2, "scenarios": {"control": None}, **bad}
    with pytest.raises(ValidationError):
        rl.stress_test(rl.cash(env), env, SEEDS[:1], **kwargs)


def test_a_stress_test_keeps_the_episodes_own_scenario_on_a_none_branch():
    env = make(days=3, scenarios=[crisis()])
    policy = rl.equal_weight(env)
    straight = rl.evaluate_policy(policy, env, SEEDS[:2]).returns
    test = rl.stress_test(policy, env, SEEDS[:2], at_step=7,
                          scenarios={"control": None})
    assert [row["total_return"] for row in test.branches["control"]] == straight
    assert {row["scenario"] for row in test.branches["control"]} == {"liquidity_crisis"}


def test_a_stress_test_refuses_a_wrapper_that_changes_observations():
    env = gym.wrappers.NormalizeObservation(make(days=1))
    with pytest.raises(ValidationError, match="NormalizeObservation"):
        rl.stress_test(rl.cash(env), env, SEEDS[:1], at_step=1,
                       scenarios={"control": None})


def test_a_stress_test_keeps_the_training_draws():
    env = make(days=1)
    env.reset(seed=11)
    before = env.unwrapped.np_random.bit_generator.state
    rl.stress_test(rl.cash(env), env, SEEDS[:1], at_step=1,
                   scenarios={"control": None})
    assert env.unwrapped.np_random.bit_generator.state == before


class _Remembers:
    def __init__(self, n):
        self.n, self.seen = n, []

    def reset(self):
        self.seen = []

    def act(self, obs):
        self.seen.append(float(obs[0]))
        return np.zeros(self.n, dtype=np.float32)


def test_a_policy_without_fork_gets_its_own_memory_per_branch():
    env = make(days=1)
    policy = _Remembers(env.action_space.shape[0])
    rl.stress_test(policy, env, SEEDS[:1], at_step=2,
                   scenarios={"a": None, "b": None})
    # The branches ran on deep copies: the original saw only the run to the fork.
    assert len(policy.seen) == 2


def test_validation_seeds_are_apart_from_training_and_held_out():
    assert min(rl.VALIDATION_SEEDS) >= 2**32 + len(tgym.HELD_OUT_SEEDS)
    assert not set(rl.VALIDATION_SEEDS) & set(tgym.HELD_OUT_SEEDS)


def test_the_validation_callback_scores_during_training():
    sb3 = _sb3()
    import torch

    torch.set_num_threads(1)
    history = []
    eval_env = make()
    callback = rl.validation_callback(eval_env, rl.VALIDATION_SEEDS[:2],
                                      every=16, history=history)
    model = sb3.PPO("MlpPolicy", make(seeds=[1]), n_steps=16, batch_size=8,
                    seed=0, device="cpu", verbose=0)
    model.learn(total_timesteps=32, callback=callback)
    assert [h["timesteps"] for h in history] == [16, 32]
    assert all(h["episodes"] == 2 for h in history)


def test_the_validation_callback_refuses_held_out_seeds():
    _sb3()
    with pytest.raises(ValidationError, match="HELD_OUT"):
        rl.validation_callback(make(), tgym.HELD_OUT_SEEDS[:2])


def _ppo(sb3, env, **kwargs):
    import torch

    torch.set_num_threads(1)
    return sb3.PPO("MlpPolicy", env, n_steps=16, batch_size=8, seed=0,
                   device="cpu", verbose=0, **kwargs)


def test_the_validation_callback_counts_from_where_a_run_resumes():
    sb3 = _sb3()
    model = _ppo(sb3, make(seeds=[1]))
    model.learn(total_timesteps=32)
    history = []
    callback = rl.validation_callback(make(), rl.VALIDATION_SEEDS[:1],
                                      every=16, history=history)
    model.learn(total_timesteps=32, callback=callback, reset_num_timesteps=False)
    assert [h["timesteps"] for h in history] == [48, 64]


def test_the_validation_callback_scores_through_the_models_vec_normalize(monkeypatch):
    sb3 = _sb3()
    from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

    train = VecNormalize(DummyVecEnv([lambda: make(seeds=[1])]))
    model = _ppo(sb3, train)
    seen = []
    real = rl.from_sb3
    monkeypatch.setattr(rl, "from_sb3", lambda m, **kw: (seen.append(kw["normalize"]),
                                                         real(m, **kw))[1])
    model.learn(total_timesteps=16,
                callback=rl.validation_callback(make(), rl.VALIDATION_SEEDS[:1], every=16))
    assert seen == [train]


def test_the_validation_callback_refuses_a_bad_env_when_built():
    sb3 = _sb3()
    with pytest.raises(ValidationError, match="pool"):
        rl.validation_callback(make(seeds=[1, 2]))
    with pytest.raises(ValidationError, match="at least one"):
        rl.validation_callback(make(), [])
    with pytest.raises(ValidationError, match="0 or more"):
        rl.validation_callback(make(), [-1])
    from stable_baselines3.common.env_util import make_vec_env

    with pytest.raises(ValidationError, match="vector"):
        rl.validation_callback(make_vec_env(lambda: make(), n_envs=1))
    shared = make()
    model = _ppo(sb3, shared)
    with pytest.raises(ValidationError, match="trains on"):
        model.learn(total_timesteps=16,
                    callback=rl.validation_callback(shared, rl.VALIDATION_SEEDS[:1]))


def test_the_ppo_study_trains_saves_without_pickle_and_scores(tmp_path):
    _sb3()
    pytest.importorskip("safetensors")
    import importlib.util
    import pathlib

    path = (pathlib.Path(__file__).resolve().parent.parent
            / "examples" / "rl-gymnasium" / "study.py")
    spec = importlib.util.spec_from_file_location("rl_study", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    small = {"names": 3, "days": 1, "model": "pt-v20"}
    for seed in (0, 1):
        run = module.train(seed, timesteps=32, train_seeds=range(2), out=tmp_path,
                           env_kwargs=small, ppo_kwargs={"n_steps": 32, "batch_size": 16})
        assert sorted(p.name for p in run.iterdir()) == [
            "policy.safetensors", "train.json", "vecnormalize.json"]
    result = module.score(eval_count=2, out=tmp_path, env_kwargs=small, write=False)
    names = set(result["comparison"]["results"])
    assert names == {"cash", "equal weight", "random", "PPO seed 0", "PPO seed 1"}
    assert set(result["vs_equal_weight"]) >= {"PPO seed 0", "PPO seed 1"}
    # Loading twice gives the same policy: the weights and statistics round-trip.
    import gymnasium as gym
    env = gym.make("Tradefloor/Portfolio-v0", **small)
    obs, _ = env.reset(seed=5)
    a, _ = module.load(tmp_path / "ppo-seed0", env)
    b, _ = module.load(tmp_path / "ppo-seed0", env)
    assert a.act(obs).tobytes() == b.act(obs).tobytes()
