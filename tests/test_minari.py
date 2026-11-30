"""`tradefloor.rl.collect_dataset`: a local Minari dataset, nothing uploaded."""

import pytest

np = pytest.importorskip("numpy")
gym = pytest.importorskip("gymnasium")
minari = pytest.importorskip("minari")

import tradefloor.gym as tgym  # noqa: E402
from tradefloor import ValidationError, rl  # noqa: E402

FAST = {"names": 3, "days": 1, "model": "pt-v20"}


@pytest.fixture(autouse=True)
def local_store(tmp_path, monkeypatch):
    monkeypatch.setenv("MINARI_DATASETS_PATH", str(tmp_path))


def make():
    return gym.make("Tradefloor/Portfolio-v0", **FAST)


def test_a_dataset_holds_one_episode_per_seed_and_rebuilds_them():
    env = make()
    data = rl.collect_dataset(rl.equal_weight(env), env, [5, 6, 7],
                              "tradefloor/test/equal-weight-v0",
                              record_infos=True)
    assert data.total_episodes == 3 and data.total_steps == 18
    loaded = minari.load_dataset("tradefloor/test/equal-weight-v0")
    episode = next(loaded.iterate_episodes([0]))
    # The first episode's observations are market 5's, step for step.
    replay = make()
    obs, _ = replay.reset(seed=5)
    assert np.array_equal(episode.observations[0], obs)
    obs, reward, *_ = replay.step(rl.equal_weight(replay).act(obs))
    assert np.array_equal(episode.observations[1], obs)
    assert episode.rewards[0] == reward
    meta = loaded.storage.metadata
    assert "pt-v20" in meta["description"] and "seeds 5 to 7" in meta["description"]
    assert not meta.get("author")
    # Minari rebuilds the env from the stored spec.
    assert loaded.recover_environment().spec.id == "Tradefloor/Portfolio-v0"


def test_held_out_seeds_are_refused_unless_asked_for():
    env = make()
    seed = int(tgym.HELD_OUT_SEEDS[0])
    with pytest.raises(ValidationError, match="held-out"):
        rl.collect_dataset(rl.cash(env), env, [seed], "tradefloor/test/cash-v0")
    data = rl.collect_dataset(rl.cash(env), env, [seed], "tradefloor/test/cash-v0",
                              allow_held_out=True)
    assert data.total_episodes == 1


def test_the_eval_env_keeps_the_settings_and_the_env_stays_open():
    env = make()
    env.reset(seed=11)
    before = env.unwrapped.np_random.bit_generator.state
    rl.collect_dataset(rl.cash(env), env, [1, 2], "tradefloor/test/eval-v0")
    # The caller's env is still usable, and its training draws are where they were.
    assert env.unwrapped.np_random.bit_generator.state == before
    env.reset(seed=3)
    loaded = minari.load_dataset("tradefloor/test/eval-v0")
    rebuilt = loaded.recover_environment(eval_env=True)
    assert rebuilt.unwrapped.n == 3 and rebuilt.unwrapped.model == "pt-v20"
    assert rebuilt.observation_space == env.observation_space


def test_an_existing_id_is_refused_before_any_episode_runs():
    env = make()
    rl.collect_dataset(rl.cash(env), env, [1], "tradefloor/test/twice-v0")

    class Explodes:
        def act(self, obs):
            raise AssertionError("ran an episode")

    with pytest.raises(ValidationError, match="already exists"):
        rl.collect_dataset(Explodes(), env, [2], "tradefloor/test/twice-v0")


def test_far_apart_seeds_are_described_without_building_the_range():
    env = make()
    data = rl.collect_dataset(rl.cash(env), env, [1, 10**12],
                              "tradefloor/test/far-v0")
    assert "seeds [1, 1000000000000]" in data.storage.metadata["description"]


def test_the_reset_info_reads_the_account():
    env = tgym.AccountInfo(make())
    _, info = env.reset(seed=2)
    book = env.unwrapped._portfolio
    assert info["cash"] == book.cash
    assert info["leverage"] == book.leverage(env.unwrapped._engine)
