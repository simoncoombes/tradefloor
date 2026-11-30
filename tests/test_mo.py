"""`reward="vector"` and `Tradefloor/PortfolioMO-v0`, MO-Gymnasium's way."""

import math

import pytest

np = pytest.importorskip("numpy")
gym = pytest.importorskip("gymnasium")

import tradefloor.gym as tgym  # noqa: E402
from tradefloor import ValidationError  # noqa: E402

FAST = {"names": 3, "days": 2, "model": "pt-v20"}


def make(**kwargs):
    return gym.make(tgym.MO_ID, disable_env_checker=True, **{**FAST, **kwargs})


def test_the_mo_id_is_portfolio_v0_with_a_vector_reward():
    spec = gym.spec(tgym.MO_ID)
    base = dict(tgym.REGISTERED["Tradefloor/Portfolio-v0"])
    assert spec.kwargs == {**base, "reward": "vector"}
    assert spec.disable_env_checker


def test_each_objective_is_the_accounts_own_figure():
    env = make()
    env.reset(seed=4)
    start = env.unwrapped.net_worth
    rng = np.random.default_rng(0)
    total = 0.0
    drawdown = 0.0
    done = False
    while not done:
        _, r, te, tr, info = env.step(rng.uniform(0, 1, 4))
        assert r.shape == (3,) and env.unwrapped.reward_space.contains(r)
        assert r[0] == pytest.approx(math.log(1 + info["return"]))
        assert r[1] == -info["turnover"]
        assert r[2] == pytest.approx(-max(info["drawdown"] - drawdown, 0.0))
        drawdown = info["drawdown"]
        total += r[0]
        done = te or tr
    assert total == pytest.approx(math.log(info["net_worth"] / start))


def test_penalties_are_refused_beside_a_vector():
    with pytest.raises(ValidationError, match="objectives"):
        make(turnover_penalty=0.1)


def test_linear_reward_weighs_the_vector_back_to_one_number():
    mo = pytest.importorskip("mo_gymnasium")
    from gymnasium.utils.env_checker import check_env
    from mo_gymnasium.wrappers import LinearReward

    weight = np.array([1.0, 0.01, 0.5])
    plain, weighed = make(), LinearReward(mo.make(tgym.MO_ID, **FAST), weight=weight)
    plain.reset(seed=2)
    weighed.reset(seed=2)
    a = np.array([0.5, 0.2, 0.1, 0.2])
    _, vector, *_ = plain.step(a)
    _, scalar, *_ = weighed.step(a)
    assert scalar == pytest.approx(float(weight @ vector))
    check_env(LinearReward(mo.make(tgym.MO_ID, **FAST), weight=weight))


def test_a_policy_is_scored_on_the_vector_env():
    from tradefloor import rl

    env = make(days=1)
    result = rl.evaluate_policy(rl.equal_weight(env), env, tgym.HELD_OUT_SEEDS[:2])
    for episode in result.episodes:
        assert len(episode.reward_sum) == 3
        assert episode.reward_sum[0] == pytest.approx(math.log(1 + episode.total_return))


def test_a_fork_has_its_own_reward_space():
    env = make().unwrapped
    env.reset(seed=1)
    twin = env.fork(1)[0]
    assert twin.reward_space is not env.reward_space
    assert twin.reward_space == env.reward_space


def test_a_leveraged_account_can_fall_below_the_whole_peak():
    env = tgym.TradingEnv(reward="vector", **FAST)
    assert env.reward_space.low[2] == -np.inf
