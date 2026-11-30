"""The registered Gymnasium environments and the keywords behind them.

Most tests build on pt-v20, whose engines cost about a millisecond, and on
two or three names: what they check (spaces, the action's meaning, the
reward's arithmetic, seeding) does not depend on the preset. One test builds
a registered id exactly as registered, on its pinned preset.
"""

import math
import subprocess
import sys
import warnings

import pytest

np = pytest.importorskip("numpy")
gym = pytest.importorskip("gymnasium")

import tradefloor as tf  # noqa: E402
import tradefloor.gym as tgym  # noqa: E402
from tradefloor import ValidationError  # noqa: E402
from tradefloor.gym import HELD_OUT_SEEDS, REGISTERED, TradingEnv  # noqa: E402

FAST = {"model": "pt-v20", "days": 2}
IDS = list(REGISTERED)
#: The registered ids including the multi-objective one, which Gymnasium's
#: scalar-reward checker cannot run.
ALL_IDS = IDS + [tgym.MO_ID]


def make(env_id="Tradefloor/Trading-v0", **kwargs):
    names = {} if env_id == "Tradefloor/SingleName-v0" else {"names": 3}
    return gym.make(env_id, **{**FAST, **names, **kwargs})


def rollout(env, seed, actions):
    obs, info = env.reset(seed=seed)
    out = [obs.tobytes()]
    for a in actions:
        obs, r, te, tr, info = env.step(a)
        out.append((obs.tobytes(), r, te, tr))
        if te or tr:
            break
    return out


# -- registration -------------------------------------------------------------

def test_every_id_is_registered_on_import():
    for env_id in ALL_IDS:
        assert env_id in gym.registry
        assert gym.spec(env_id).entry_point == "tradefloor.gym:TradingEnv"


def test_each_id_pins_a_preset_the_library_ships():
    for env_id in ALL_IDS:
        assert gym.spec(env_id).kwargs["model"] == tgym.REGISTERED_MODEL
    assert tgym.REGISTERED_MODEL in tf.preset_names()


def test_the_specs_are_plain_json():
    for env_id in ALL_IDS:
        gym.spec(env_id).to_json()


def test_registering_twice_adds_nothing():
    assert tgym.register_envs() == []


def test_the_module_prefix_form_imports_and_registers_in_a_fresh_process():
    code = ("import gymnasium as gym; "
            "env = gym.make('tradefloor.gym:Tradefloor/Portfolio-v0', "
            "names=2, days=1, model='pt-v20'); "
            "print(env.spec.id)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                         text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "Tradefloor/Portfolio-v0"


@pytest.mark.parametrize("env_id", IDS)
def test_each_id_passes_the_gymnasium_checker(env_id):
    from gymnasium.utils.env_checker import check_env

    env = make(env_id, render_mode="ansi")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        check_env(env.unwrapped)
    messages = [str(w.message) for w in caught]
    # The only warnings are the two about the unbounded observation Box,
    # which TradingEnv declares on purpose (see its comment).
    assert all("infinity" in m for m in messages), messages


def test_a_registered_id_builds_as_registered():
    env = gym.make("Tradefloor/Trading-v0")
    obs, info = env.reset(seed=HELD_OUT_SEEDS[0])
    assert obs.shape == (17,) and env.action_space.shape == (8,)
    assert env.unwrapped.max_steps == 120
    assert env.unwrapped.reward_mode == "log_return"
    obs, reward, *_ = env.step(np.zeros(8))
    assert reward == 0.0
    env.close()


# -- rewards ------------------------------------------------------------------

def test_the_default_reward_is_unchanged_and_info_carries_the_account():
    env = TradingEnv(universe=tf.Universe.random(3, seed=7), seed=1, **FAST)
    env.reset()
    _, reward, _, _, info = env.step(np.full(3, 0.3))
    assert reward == pytest.approx(info["pnl"])
    for key in ("pnl", "return", "turnover", "trading_cost", "drawdown"):
        assert math.isfinite(info[key])
    assert info["turnover"] == pytest.approx(0.9, abs=0.02)
    assert info["trading_cost"] > 0


@pytest.mark.parametrize("mode", ["return", "log_return"])
def test_a_return_reward_is_the_change_in_net_worth_over_its_start(mode):
    env = make(reward=mode)
    env.reset(seed=5)
    start = env.unwrapped.net_worth
    total = 0.0
    rng = np.random.default_rng(0)
    worth = start
    done = False
    while not done:
        _, reward, te, tr, info = env.step(rng.uniform(-1, 1, 3))
        expect = info["net_worth"] / worth
        assert reward == pytest.approx(expect - 1 if mode == "return" else math.log(expect))
        worth = info["net_worth"]
        total += reward
        done = te or tr
    if mode == "log_return":
        assert total == pytest.approx(math.log(worth / start))


def test_a_zero_action_from_flat_earns_exactly_zero():
    env = make()
    env.reset(seed=2)
    for _ in range(4):
        _, reward, *_ , info = env.step(np.zeros(3))
        assert reward == 0.0 and info["turnover"] == 0.0


def test_penalties_are_subtracted_from_the_base_reward_and_counted_once():
    plain = make(reward="return")
    shaped = make(reward="return", turnover_penalty=0.5, drawdown_penalty=2.0)
    plain.reset(seed=9)
    shaped.reset(seed=9)
    rng = np.random.default_rng(3)
    peak_dd = 0.0
    for _ in range(6):
        a = rng.uniform(-1, 1, 3)
        _, r0, *_, i0 = plain.step(a)
        _, r1, *_, i1 = shaped.step(a)
        # Same market, same fills: the shaping changes the reward only.
        assert i0["net_worth"] == i1["net_worth"]
        growth = max(i1["drawdown"] - peak_dd, 0.0)
        assert r1 == pytest.approx(r0 - 0.5 * i1["turnover"] - 2.0 * growth)
        peak_dd = i1["drawdown"]


def test_penalties_on_a_dollar_reward_are_refused():
    with pytest.raises(ValidationError, match="reward='return'"):
        make(reward="pnl", turnover_penalty=0.1)


def test_a_penalty_given_as_text_is_read_as_its_number():
    assert make(reward="return", turnover_penalty="0.1").unwrapped.turnover_penalty == 0.1
    make(reward="pnl", turnover_penalty="0")       # zero is no penalty


@pytest.mark.parametrize("bad", [{"reward": "sharpe"}, {"action_mode": "shares"},
                                 {"turnover_penalty": -1.0},
                                 {"drawdown_penalty": float("nan")},
                                 {"turnover_penalty": "lots"},
                                 {"turnover_penalty": True},
                                 {"seeds": []}])
def test_unknown_settings_are_refused(bad):
    with pytest.raises(ValidationError):
        make(**bad)


def test_an_insolvent_step_ends_the_episode_with_a_finite_log_reward(monkeypatch):
    env = make()
    env.reset(seed=1)
    inner = env.unwrapped
    monkeypatch.setattr(type(inner._portfolio), "net_worth",
                        lambda self, engine: -5.0)
    _, reward, terminated, truncated, _ = env.step(np.zeros(3))
    assert terminated and not truncated
    assert reward == pytest.approx(math.log(1e-12))


# -- actions ------------------------------------------------------------------

def held_fractions(obs, n):
    return obs[n:2 * n]


def test_an_allocation_is_normalised_and_long_only():
    env = make("Tradefloor/Portfolio-v0")
    env.reset(seed=4)
    obs, *_ = env.step(np.array([2.0, 1.0, 0.0, 1.0]))  # clipped to [1,1,0,1]
    held = held_fractions(obs, 3)
    assert held == pytest.approx([1 / 3, 1 / 3, 0.0], abs=0.02)
    assert obs[-1] == pytest.approx(1 / 3, abs=0.02)
    obs, *_ = env.step(np.array([-1.0, 0.0, 0.0, 0.0]))  # all zero: cash
    assert held_fractions(obs, 3) == pytest.approx([0, 0, 0], abs=1e-3)


def test_a_random_allocation_never_goes_short_or_levered():
    env = make("Tradefloor/Portfolio-v0")
    env.reset(seed=8)
    for _ in range(12):
        obs, _, te, tr, info = env.step(env.action_space.sample())
        assert np.all(held_fractions(obs, 3) >= -1e-9)
        assert info["leverage"] <= 1.0 + 0.02
        if te or tr:
            break


@pytest.mark.parametrize("action,sign", [(0, -1), (1, 0), (2, 1), (np.int64(2), 1),
                                         (np.array([0]), -1)])
def test_a_discrete_action_is_short_flat_or_long(action, sign):
    env = make("Tradefloor/SingleName-v0")
    env.reset(seed=6)
    obs, *_ = env.step(action)
    assert held_fractions(obs, 1)[0] == pytest.approx(sign, abs=0.03)


@pytest.mark.parametrize("action", [3, -1, "long", None, 1.9, -0.5, True,
                                    np.float64(0.5)])
def test_a_discrete_action_outside_the_three_is_refused(action):
    env = make("Tradefloor/SingleName-v0")
    env.reset(seed=6)
    with pytest.raises(ValidationError):
        env.step(action)


def test_the_discrete_mode_needs_one_name():
    with pytest.raises(ValidationError, match="names=1"):
        make("Tradefloor/SingleName-v0", names=2)


# -- seeds --------------------------------------------------------------------

def test_a_pooled_market_is_the_market_a_fresh_build_runs():
    actions = [np.array([0.5, -0.3, 0.2])] * 12
    pooled = make(seeds=[11, 12])
    fresh = make()
    first = rollout(pooled, 11, actions)
    again = rollout(pooled, 11, actions)       # a second fork of the opening
    assert first == again == rollout(fresh, 11, actions)


def test_a_pooled_market_matches_a_fresh_build_on_the_prehistory_preset():
    # pt-v22 plays its prehistory at construction, which is what the pool
    # exists to skip; the fork must still be that engine to the bit.
    actions = [np.array([0.4, -0.4])] * 6
    kwargs = {"names": 2, "days": 1, "model": tgym.REGISTERED_MODEL}
    pooled = gym.make("Tradefloor/Trading-v0", seeds=[21], **kwargs)
    fresh = gym.make("Tradefloor/Trading-v0", **kwargs)
    assert rollout(pooled, 21, actions) == rollout(fresh, 21, actions)


def test_a_pool_draws_only_its_own_seeds_in_a_repeatable_order():
    def draws():
        env = make(seeds=[3, 5, 7], seed=0)
        return [env.reset()[1]["seed"] for _ in range(12)]

    first = draws()
    assert set(first) <= {3, 5, 7} and len(set(first)) > 1
    assert first == draws()


def test_a_pool_market_runs_when_named_and_any_other_seed_seeds_the_draw():
    env = make(seeds=[3, 4])
    assert env.reset(seed=4)[1]["seed"] == 4
    drawn = env.reset(seed=99)[1]["seed"]
    assert drawn in (3, 4)
    assert make(seeds=[3, 4]).reset(seed=99)[1]["seed"] == drawn


def test_vector_workers_seeded_apart_stay_inside_the_pool():
    envs = gym.make_vec("Tradefloor/Trading-v0", num_envs=3,
                        vectorization_mode="sync", seeds=[7, 8], **FAST,
                        names=3)
    _, info = envs.reset(seed=1000)                 # workers get 1000..1002
    assert set(info["seed"]) <= {7, 8}
    envs.close()


def test_held_out_seeds_cannot_be_drawn_for_training():
    env = make()
    env.reset(seed=0)
    drawn = [env.reset()[1]["seed"] for _ in range(20)]
    assert max(drawn) < 2**32 <= min(HELD_OUT_SEEDS)


# -- vector envs and wrappers -------------------------------------------------

@pytest.mark.parametrize("mode", ["sync", "async"])
def test_make_vec_steps_independent_markets(mode):
    envs = gym.make_vec("Tradefloor/Trading-v0", num_envs=2,
                        vectorization_mode=mode, names=3, model="pt-v20", days=1)
    try:
        obs, info = envs.reset(seed=[40, 41])
        assert obs.shape == (2, 7)
        assert list(info["seed"]) == [40, 41]
        a = np.array([[0.5, 0.0, 0.0], [0.0, 0.0, -0.5]])
        obs, reward, te, tr, info = envs.step(a)
        assert obs.shape == (2, 7) and reward.shape == (2,)
        assert reward[0] != reward[1]
        for _ in range(5):
            obs, reward, te, tr, info = envs.step(a)
        assert tr.all() and not te.any()
        # Next-step autoreset: the step after a truncation starts a new market.
        obs, reward, te, tr, info = envs.step(a)
        assert (reward == 0).all()
    finally:
        envs.close()


def test_standard_wrappers_compose():
    from gymnasium.wrappers import FrameStackObservation, NormalizeObservation

    env = FrameStackObservation(NormalizeObservation(make()), stack_size=4)
    obs, _ = env.reset(seed=3)
    assert obs.shape == (4, 7)
    obs, *_ = env.step(np.zeros(3))
    assert np.all(np.isfinite(obs))


# -- render and leakage -------------------------------------------------------

def test_ansi_render_is_one_line_and_none_without_a_mode():
    env = make(render_mode="ansi")
    env.reset(seed=1)
    env.step(np.array([0.5, 0.0, 0.0]))
    line = env.render()
    assert isinstance(line, str) and "\n" not in line and "seed 1" in line
    for mode in (None, "rgb_array"):
        other = TradingEnv(universe=tf.Universe.random(3, seed=7),
                           render_mode=mode, **FAST)
        other.reset(seed=1)
        assert other.render() is None


def test_info_names_the_account_and_nothing_about_the_market_ahead():
    env = make()
    _, info = env.reset(seed=2)
    assert set(info) == {"seed", "model_fingerprint"}
    _, *_, info = env.step(np.zeros(3))
    assert set(info) == {"net_worth", "cash", "leverage", "rejected", "scaled",
                         "step", "pnl", "return", "turnover", "trading_cost",
                         "drawdown"}


def test_registered_ids_charge_interest_on_borrowed_cash():
    assert all(gym.spec(i).kwargs["margin_interest"] for i in ALL_IDS)
    lever = np.array([0.9, 0.9, 0.0])           # 1.8x: cash goes negative
    free, charged = make(days=3, margin_interest=False), make(days=3)
    free.reset(seed=4)
    charged.reset(seed=4)
    for _ in range(18):
        _, _, _, _, a = free.step(lever)
        _, _, _, _, b = charged.step(lever)
    assert b["cash"] < 0
    assert b["net_worth"] < a["net_worth"]
    assert charged.unwrapped._portfolio.interest < 0


def test_cash_alone_earns_nothing_either_way():
    for flag in (False, True):
        env = make(days=2, margin_interest=flag)
        env.reset(seed=4)
        for _ in range(12):
            *_, info = env.step(np.zeros(3))
        assert info["net_worth"] == 1_000_000.0
# -- forks and scenarios ------------------------------------------------------

def crisis():
    return tf.Scenario.load("liquidity_crisis").starting_at(0)


def stepped(env, actions):
    return [env.step(a)[:4] for a in actions]


def test_a_fork_replays_its_parent_and_shares_nothing_with_it():
    env = make(days=3).unwrapped
    env.reset(seed=5)
    a = np.array([0.3, -0.2, 0.1])
    for _ in range(7):
        env.step(a)
    one, two = env.fork(2)
    rest = [a] * 11
    mine = [(o.tobytes(), r, te, tr) for o, r, te, tr in stepped(env, rest)]
    # `two` is stepped with other actions first; `one` must not notice.
    stepped(two, [np.array([-1.0, 1.0, 0.0])] * 5)
    theirs = [(o.tobytes(), r, te, tr) for o, r, te, tr in stepped(one, rest)]
    assert mine == theirs


def test_a_fork_with_a_scenario_diverges_from_the_next_open_only():
    env = make(days=4).unwrapped
    env.reset(seed=5)
    a = np.array([0.3, -0.2, 0.1])
    for _ in range(7):                           # day 2, one step in
        env.step(a)
    shocked = env.fork(1, scenario=crisis())[0]
    assert shocked.scenario_label == "liquidity_crisis"
    plain = [r for _, r, *_ in stepped(env, [a] * 10)]
    hit = [r for _, r, *_ in stepped(shocked, [a] * 10)]
    # Steps 8 to 11 finish day 2; step 12 closes it and opens day 3.
    assert plain[:4] == hit[:4]
    assert plain[4:] != hit[4:]


def test_a_fork_has_spaces_of_its_own():
    env = make(days=1).unwrapped
    env.reset(seed=5)
    twin = env.fork(1)[0]
    assert twin.action_space is not env.action_space
    assert twin.observation_space is not env.observation_space
    fresh = make(days=1).action_space
    for space in (env.action_space, twin.action_space, fresh):
        space.seed(3)
    twin.action_space.sample()
    # Sampling the twin's space leaves the original's draws where they were.
    assert env.action_space.sample().tobytes() == fresh.sample().tobytes()


def test_replacing_a_scenario_mid_hold_puts_the_depth_back_at_the_next_open():
    from tradefloor.interventions import TARGETS

    depth = TARGETS["market.liquidity"]
    env = make(days=4, scenarios=[crisis()]).unwrapped
    env.reset(seed=5)
    a = np.array([0.3, -0.2, 0.1])
    for _ in range(7):                           # day 1, one step in
        env.step(a)
    before = env._scenario._baselines["market.liquidity"]
    shocked = np.asarray(depth.read(env._engine))
    assert not np.allclose(shocked, before)
    calm = env.fork(1, scenario=None)[0]
    stepped(calm, [a] * 4)                       # still day 1
    assert np.array_equal(np.asarray(depth.read(calm._engine)), shocked)
    stepped(calm, [a] * 1)                       # closes day 1, opens day 2
    stepped(env, [a] * 5)
    assert np.allclose(np.asarray(depth.read(calm._engine)), before)
    assert np.array_equal(np.asarray(depth.read(env._engine)), shocked)


def test_fork_needs_a_reset_and_a_count():
    env = make().unwrapped
    with pytest.raises(ValidationError):
        env.fork()
    env.reset(seed=1)
    with pytest.raises(ValidationError):
        env.fork(0)


def test_an_episode_scenario_changes_the_market_and_replays():
    actions = [np.array([0.3, 0.3, 0.3])] * 12
    plain = make()
    stressed = make(scenarios=[crisis()])
    first = rollout(stressed, 3, actions)
    assert first == rollout(stressed, 3, actions)
    assert first != rollout(plain, 3, actions)
    assert stressed.unwrapped.scenario_label == "liquidity_crisis"


def test_the_scenario_label_stays_out_of_info_and_the_observation():
    env = make(scenarios=["rate_shock"])
    obs, info = env.reset(seed=3)
    assert "scenario" not in info and obs.shape == (7,)
    _, *_, info = env.step(np.zeros(3))
    assert not any("scenario" in key for key in info)


def test_options_choose_the_scenario_and_a_pool_draws_repeatably():
    env = make(scenarios=[None, "rate_shock", "recession"], seed=1)
    labels = [env.reset()[1] and env.unwrapped.scenario_label for _ in range(9)]
    again = make(scenarios=[None, "rate_shock", "recession"], seed=1)
    assert labels == [again.reset()[1] and again.unwrapped.scenario_label
                      for _ in range(9)]
    assert {None, "rate_shock", "recession"} >= set(labels) and len(set(labels)) > 1
    env.reset(seed=2, options={"scenario": None})
    assert env.unwrapped.scenario_label is None


def test_a_bad_scenario_is_refused_when_the_env_is_built():
    with pytest.raises(ValidationError):
        make(scenarios=[42])
    with pytest.raises(ValidationError):
        make(scenarios=[])
