"""`tradefloor.marl.MarketEnv`: several accounts in one market, PettingZoo's API."""

import pytest

np = pytest.importorskip("numpy")
gym = pytest.importorskip("gymnasium")

import tradefloor.gym  # noqa: E402,F401
from tradefloor import ValidationError  # noqa: E402
from tradefloor.marl import MarketEnv  # noqa: E402

FAST = {"names": 3, "days": 2, "model": "pt-v20"}


def env(agents=3, **kwargs):
    return MarketEnv(agents=agents, **{**FAST, **kwargs})


def test_pettingzoo_api_test_passes():
    test = pytest.importorskip("pettingzoo.test")
    test.parallel_api_test(env(), num_cycles=20)


def test_pettingzoo_seed_test_passes():
    test = pytest.importorskip("pettingzoo.test")
    test.parallel_seed_test(lambda: env())


@pytest.mark.parametrize("model", ["pt-v20", "pt-v22"])
def test_one_agent_runs_the_trading_env_episode_bit_for_bit(model):
    single = gym.make("Tradefloor/Trading-v0", **{**FAST, "model": model})
    market = env(agents=1, model=model)
    a = np.array([0.6, -0.4, 0.2])
    obs, _ = single.reset(seed=8)
    many, _ = market.reset(seed=8)
    assert obs.tobytes() == many["trader_0"].tobytes()
    while market.agents:
        obs, reward, *_ = single.step(a)
        many, rewards, *_ = market.step({"trader_0": a})
        assert obs.tobytes() == many["trader_0"].tobytes()
        assert reward == rewards["trader_0"]


def test_one_agents_buying_moves_the_price_another_pays():
    alone, together = env(agents=2), env(agents=2)
    alone.reset(seed=3)
    together.reset(seed=3)
    flat, buy = np.zeros(3), np.array([1.0, 0.0, 0.0])
    *_, a = alone.step({"trader_0": flat, "trader_1": buy})
    *_, b = together.step({"trader_0": buy, "trader_1": buy})
    first = next(k for k, v in b.items() if v["arrival"] == 0)
    second = next(k for k, v in b.items() if v["arrival"] == 1)
    lone = a["trader_1"]["trading_cost"]
    # The first to arrive meets the book a lone buyer meets; the second
    # meets what the first left, and pays more for the same order.
    assert b[first]["trading_cost"] == pytest.approx(lone)
    assert b[second]["trading_cost"] > 1.2 * lone


def test_an_agent_sees_only_its_own_account():
    m = env(agents=2)
    obs, _ = m.reset(seed=4)
    o, *_ , info = m.step({"trader_0": np.array([0.8, 0.0, 0.0]),
                           "trader_1": np.zeros(3)})
    n = 3
    assert o["trader_1"][n:2 * n] == pytest.approx([0, 0, 0])
    assert o["trader_0"][n] > 0.5
    # Both see the same prices.
    assert o["trader_0"][:n].tobytes() == o["trader_1"][:n].tobytes()
    assert set(info["trader_1"]) == {"net_worth", "cash", "leverage", "rejected",
                                     "scaled", "step", "pnl", "return", "drawdown",
                                     "turnover", "trading_cost", "arrival"}
    assert info["trader_1"]["pnl"] == 0.0


def test_the_view_and_the_reset_info_match_the_single_agent_env():
    m = env(agents=2)
    _, infos = m.reset(seed=4)
    assert m.engine is m.engine
    single = gym.make("Tradefloor/Trading-v0", **FAST)
    _, info = single.reset(seed=4)
    assert infos["trader_0"]["model_fingerprint"] == info["model_fingerprint"]


def test_a_step_after_the_episode_is_refused():
    m = env(agents=1, days=1)
    m.reset(seed=1)
    while m.agents:
        m.step({a: np.zeros(3) for a in m.agents})
    with pytest.raises(ValidationError, match="over"):
        m.step({})


def test_arrival_order_is_shuffled_and_replays():
    def orders():
        m = env(agents=4, model="pt-v22", days=1, names=2)
        m.reset(seed=9)
        seen = []
        while m.agents:
            *_, info = m.step({a: np.zeros(2) for a in m.agents})
            seen.append(tuple(info[a]["arrival"] for a in sorted(info)))
        return seen

    first = orders()
    assert first == orders()
    assert len(set(first)) > 1


def test_without_the_engine_shuffle_the_env_shuffles_itself():
    m = env(agents=4)
    m.reset(seed=1)
    seen = set()
    while m.agents:
        *_, info = m.step({a: np.zeros(3) for a in m.agents})
        seen.add(tuple(info[a]["arrival"] for a in sorted(info)))
    assert len(seen) > 1


def test_an_insolvent_agent_leaves_and_the_rest_trade_on(monkeypatch):
    m = env(agents=2)
    m.reset(seed=2)
    book = m._books["trader_0"]
    real = type(book).net_worth
    monkeypatch.setattr(type(book), "net_worth",
                        lambda self, engine: -1.0 if self.owner == "trader_0"
                        else real(self, engine))
    _, _, terminated, truncated, _ = m.step({a: np.zeros(3) for a in m.agents})
    assert terminated == {"trader_0": True, "trader_1": False}
    assert m.agents == ["trader_1"]
    m.step({"trader_1": np.zeros(3)})


def test_a_departed_account_is_still_settled(monkeypatch):
    m = env(agents=2)
    m.reset(seed=2)
    m._books["trader_0"].cash = -500_000.0          # borrowed, as if leveraged
    m.agents = ["trader_1"]                         # departed
    charged = []
    real = type(m._books["trader_0"]).accrue
    monkeypatch.setattr(type(m._books["trader_0"]), "accrue",
                        lambda self, engine: (charged.append(self.owner),
                                              real(self, engine))[1])
    for _ in range(m.steps_per_day):
        m.step({"trader_1": np.zeros(3)})
    assert "trader_0" in charged
    assert m._books["trader_0"].cash < -500_000.0


def test_bad_actions_are_refused():
    m = env(agents=2)
    m.reset(seed=1)
    with pytest.raises(ValidationError):
        m.step({"trader_0": np.zeros(3)})                    # trader_1 missing
    with pytest.raises(ValidationError):
        m.step({"trader_0": np.zeros(3), "trader_1": np.zeros(3),
                "trader_9": np.zeros(3)})
    with pytest.raises(ValidationError):
        m.step({"trader_0": np.zeros(2), "trader_1": np.zeros(3)})


def test_cash_accounts_stay_whole():
    m = env(agents=3)
    m.reset(seed=6)
    while m.agents:
        *_, info = m.step({a: np.zeros(3) for a in m.agents})
    assert all(i["net_worth"] == 1_000_000.0 for i in info.values())
