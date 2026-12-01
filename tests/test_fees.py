"""The fee schedule: a commission on every fill and a stock-borrow fee on shorts.

`Portfolio(commission_bps=, borrow_bps=)`, passed through by `evaluate` and
`TradingEnv`. Both default to 0, and at 0 nothing about a run changes: the
card's dict, and so every traded known answer, is what it was.

The identity the plan asks for: the commission paid equals the traded
notional times the rate, to 1e-9.
"""
from __future__ import annotations

import math

import pytest

import tradefloor as tf
from tradefloor._arith import ordered_sum
from tradefloor.baselines import BuyAndHold

UNIVERSE = tf.Universe.random(4, seed=111)


def _engine(model=None):
    engine = tf.Engine(seed=3, universe=UNIVERSE, model=model)
    engine.run_days(1, record=False)
    engine.open_market()
    return engine


def _traded_notional(portfolio):
    return ordered_sum(abs(f["notional"]) for f in portfolio.fills)


@pytest.mark.parametrize("model", [None, "pt-v19"])
def test_commission_is_traded_notional_times_the_rate(model):
    """Both execution paths: the shared book (the default model) and the snapshot sweep (pt-v19)."""
    engine = _engine(model)
    bps = 7.5
    portfolio = tf.Portfolio(cash=1_000_000.0, commission_bps=bps)
    start = portfolio.cash
    t0, t1 = engine.tickers[0], engine.tickers[1]
    for ticker, qty in ((t0, 300), (t1, 200), (t0, -120), (t1, -500)):
        portfolio.execute(engine, ticker, qty)
    portfolio.sync(engine)
    notional = _traded_notional(portfolio)
    assert notional > 0
    expected = notional * bps / 10_000.0
    assert math.isclose(portfolio.fees["commission"], expected, rel_tol=1e-9, abs_tol=0.0)
    # The cash identity: what the trades cost, and the commission on top.
    spent = ordered_sum(f["notional"] for f in portfolio.fills)
    assert math.isclose(portfolio.cash, start - spent - expected, rel_tol=1e-12)
    assert portfolio.fees["borrow"] == 0.0


def test_borrow_fee_is_one_day_of_the_yearly_rate_on_the_short_value():
    engine = _engine()
    portfolio = tf.Portfolio(cash=1_000_000.0, borrow_bps=50.0, margin_interest=False)
    t0, t1 = engine.tickers[0], engine.tickers[1]
    portfolio.execute(engine, t0, -400)
    portfolio.execute(engine, t1, 250)          # a long pays nothing
    portfolio.sync(engine)
    prices = portfolio.marks(engine)
    short_value = -portfolio.quantity_of(t0) * prices[t0]
    assert short_value > 0
    before = portfolio.cash
    interest = portfolio.accrue(engine)
    assert interest == 0.0                       # idle cash earns nothing, borrowing is free here
    expected = short_value * 50.0 / 10_000.0 / 252.0
    assert math.isclose(portfolio.fees["borrow"], expected, rel_tol=1e-9)
    assert math.isclose(portfolio.cash, before - expected, rel_tol=1e-12)


def test_the_default_schedule_charges_nothing_and_asks_nothing():
    engine = _engine()
    portfolio = tf.Portfolio(cash=1_000_000.0)
    portfolio.execute(engine, engine.tickers[0], -300)
    portfolio.sync(engine)
    assert portfolio.commission(1e6) == 0.0
    assert portfolio.borrow_fee(engine) == 0.0
    assert portfolio.fees == {"commission": 0.0, "borrow": 0.0}


@pytest.mark.parametrize("bad", [-1.0, math.inf, math.nan, True, "5", None])
def test_a_fee_rate_is_a_finite_number_zero_or_more(bad):
    with pytest.raises(tf.ValidationError):
        tf.Portfolio(commission_bps=bad)
    with pytest.raises(tf.ValidationError):
        tf.Portfolio(borrow_bps=bad)


class _Idle(tf.Agent):
    """Never trades."""

    def act(self, obs):
        return {}


def _cards(**fees):
    agents = {"bh": BuyAndHold(leverage=1.0, max_participation=1.0), "hold": _Idle()}
    return tf.evaluate(agents, seed=5, universe=UNIVERSE, days=2, **fees)


def test_a_run_without_fees_has_the_card_it_always_had():
    plain = _cards()
    zero = _cards(commission_bps=0.0, borrow_bps=0.0)
    for name, card in plain.items():
        assert "fees" not in card.as_dict() and "fee_schedule" not in card.as_dict()
        assert card.as_dict() == zero[name].as_dict()
        assert "fees=" not in repr(card)


def test_a_run_with_fees_pays_them_and_says_so():
    plain = _cards()
    paid = _cards(commission_bps=10.0)
    card, base = paid["bh"], plain["bh"]
    assert card.fee_schedule == {"commission_bps": 10.0, "borrow_bps": 0.0}
    assert card.fees["commission"] > 0 and card.fees["borrow"] == 0.0
    assert card.as_dict()["fees"] == card.fees
    assert "fees=10bp" in repr(card)
    # The commission comes out of pnl (the market is the same, the agent's trades very nearly so).
    assert card.pnl < base.pnl
    # An agent that never trades pays nothing, but its card still names the schedule it ran under.
    assert paid["hold"].fees == {"commission": 0.0, "borrow": 0.0}
    assert paid["hold"].pnl == plain["hold"].pnl


def test_a_scored_manifest_carries_a_fee_schedule_only_when_set(tmp_path):
    specs = {"hold": tf.StrategySpec.hold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}
    plain, paid = tmp_path / "plain.json", tmp_path / "paid.json"
    tf.evaluate(specs, seed=11, universe=UNIVERSE, days=2, record=plain)
    cards = tf.evaluate(specs, seed=11, universe=UNIVERSE, days=2, commission_bps=4.0, borrow_bps=25.0, record=paid)
    import json
    assert not {"commission_bps", "borrow_bps"} & set(json.loads(plain.read_text())["arguments"])
    args = json.loads(paid.read_text())["arguments"]
    assert args["commission_bps"] == 4.0 and args["borrow_bps"] == 25.0
    again = tf.ScoredManifest.load(paid).reproduce()
    assert {n: c.as_dict() for n, c in again.items()} == {n: c.as_dict() for n, c in cards.items()}


def test_gym_env_passes_the_schedule_to_its_portfolio():
    pytest.importorskip("gymnasium")
    pytest.importorskip("numpy")
    from tradefloor.gym import TradingEnv

    env = TradingEnv(days=1, commission_bps=5.0, borrow_bps=30.0)
    try:
        env.reset(seed=3)
        assert env._portfolio.commission_bps == 5.0 and env._portfolio.borrow_bps == 30.0
    finally:
        env.close()
    with pytest.raises(tf.ValidationError):
        TradingEnv(days=1, commission_bps=-1.0)


# -- the passthroughs: rank, World, MarketEnv and the MCP tools -------------

def test_rank_passes_the_schedule_to_every_evaluation_and_reports_it():
    specs = {"hold": tf.StrategySpec.hold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}
    plain = tf.rank(specs, seeds=[1, 2], universe=UNIVERSE, days=2)
    paid = tf.rank(specs, seeds=[1, 2], universe=UNIVERSE, days=2, commission_bps=10.0)
    assert "fee_schedule" not in plain.as_dict()
    assert plain.as_dict() == tf.rank(specs, seeds=[1, 2], universe=UNIVERSE, days=2,
                                      commission_bps=0.0, borrow_bps=0.0).as_dict()
    assert paid.as_dict()["fee_schedule"] == {"commission_bps": 10.0, "borrow_bps": 0.0}
    # The traders pay; hold buys once, so it pays too, and every P&L can only fall.
    for name in specs:
        assert all(p <= q for p, q in zip(paid.records[name].pnls, plain.records[name].pnls))
    with pytest.raises(tf.ValidationError):
        tf.rank(specs, seeds=[1], universe=UNIVERSE, days=1, borrow_bps=-1.0)


def test_a_ranking_manifest_carries_the_schedule_and_reproduces(tmp_path):
    import json
    specs = {"hold": tf.StrategySpec.hold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}
    p = tmp_path / "rank.json"
    ranking = tf.rank(specs, seeds=[1, 2], universe=UNIVERSE, days=2, commission_bps=3.0, record=p)
    assert json.loads(p.read_text())["arguments"]["commission_bps"] == 3.0
    assert tf.ScoredManifest.load(p).reproduce().as_dict() == ranking.as_dict()


def test_a_world_builds_its_portfolios_with_the_schedule():
    agent = BuyAndHold(leverage=1.0, max_participation=1.0)
    world = tf.World(seed=3, universe=UNIVERSE, agent=agent, steps_per_day=2, commission_bps=8.0)
    world.run(2)
    assert world.portfolio.commission_bps == 8.0 and world.portfolio.fees["commission"] > 0
    summary = world.summary()
    assert summary["fee_schedule"] == {"commission_bps": 8.0, "borrow_bps": 0.0}
    assert summary["fees"] == world.portfolio.fees
    plain = tf.World(seed=3, universe=UNIVERSE, agent=BuyAndHold(leverage=1.0, max_participation=1.0),
                     steps_per_day=2)
    plain.run(2)
    assert "fee_schedule" not in plain.summary() and "fees" not in plain.summary()


def test_a_market_env_gives_every_account_the_schedule():
    pytest.importorskip("gymnasium")
    pytest.importorskip("numpy")
    from tradefloor.marl import MarketEnv

    env = MarketEnv(agents=2, names=3, days=1, model="pt-v20", commission_bps=4.0, borrow_bps=20.0)
    try:
        env.reset(seed=1)
        for book in env._books.values():
            assert book.commission_bps == 4.0 and book.borrow_bps == 20.0
    finally:
        env.close()
    with pytest.raises(tf.ValidationError):
        MarketEnv(agents=2, names=3, days=1, model="pt-v20", commission_bps=math.inf)


def test_the_mcp_tools_take_the_schedule_and_say_what_each_row_paid():
    pytest.importorskip("mcp")
    from tradefloor import mcp

    momentum = {"signal": {"kind": "momentum", "lookback_days": 1.0}, "portfolio": {"top_k": 3}}
    plain = mcp.evaluate_strategies({"m": momentum}, days=1, universe_size=8, include_baselines=False)
    paid = mcp.evaluate_strategies({"m": momentum}, days=1, universe_size=8, include_baselines=False,
                                   commission_bps=10.0)
    assert plain["ok"] and paid["ok"]
    assert "fee_schedule" not in plain and all("fees" not in r for r in plain["scores"])
    assert paid["fee_schedule"] == {"commission_bps": 10.0, "borrow_bps": 0.0}
    assert all("fees" in r for r in paid["scores"])
    ranked = mcp.rank_strategies({"m": momentum}, seeds=[1, 2], days=1, universe_size=8, borrow_bps=50.0)
    assert ranked["ok"] and ranked["fee_schedule"] == {"commission_bps": 0.0, "borrow_bps": 50.0}
