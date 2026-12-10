"""The result-provenance label (P0-6): every export says what kind of result it
is, and the hashed forms are what they were.

`tradefloor.result_provenance` labels a result synthetic, with the version,
preset, fingerprints, mode and seeds, carries an envelope verdict a caller
passes in (its reasons verbatim), and attaches the execution caveat to any
result that prices trading. The scorecard's and execution report's
`as_dict()` are what known answers hash, so the label stays out of them: a
property beside them, and `to_record()` for export.
"""
from __future__ import annotations

import pytest

import tradefloor as tf
from tradefloor import mcp, result_provenance as rp

#: `Scorecard.as_dict()`'s keys for a plain one-day evaluation, as they were
#: before the label existed. A key added here moves every traded known answer.
SCORECARD_KEYS = sorted([
    "equity_curve", "errors", "explanation_accuracy", "explanation_baseline",
    "explanations", "final_net_worth", "impact_bps", "leverage_refusals",
    "margin_interest", "max_drawdown_pct", "max_leverage", "model_fingerprint",
    "name", "partial_fills", "pnl", "rejected", "return_pct", "ruined", "seed",
    "strategy_fingerprint", "tampered", "trades", "trusted", "turnover",
    "universe_fingerprint", "uses_hidden_state",
])


class BuyOnce(tf.Agent):
    def act(self, obs):
        return {obs.tickers[0]: 10} if obs.step == 0 else {}


class Hold(tf.Agent):
    def act(self, obs):
        return {}


@pytest.fixture(scope="module")
def cards():
    return tf.evaluate({"buy": BuyOnce(), "hold": Hold()}, seed=5,
                       universe=tf.Universe.random(8, seed=3), days=1)


def test_the_kinds_are_named_and_only_synthetic_is_emitted():
    assert rp.KINDS == ("synthetic", "backtest", "paper", "live")
    assert rp.label()["kind"] == "synthetic"


@pytest.mark.parametrize("name", tf.preset_names())
def test_every_registered_preset_resolves_to_a_preset_with_its_fingerprint(name):
    fp = tf.ModelParams.from_preset(name).fingerprint
    found = rp.preset_for(fp)
    assert found is not None
    assert tf.ModelParams.from_preset(found).fingerprint == fp


def test_a_custom_model_names_no_preset():
    assert rp.preset_for("not-a-fingerprint") is None
    assert rp.preset_for("") is None


def test_a_scorecard_carries_the_label_and_its_hashed_form_is_unchanged(cards):
    for card in cards.values():
        assert sorted(card.as_dict()) == SCORECARD_KEYS
        assert "provenance" not in card.as_dict()
        prov = card.provenance
        assert prov["kind"] == "synthetic"
        assert prov["version"] == tf.__version__
        assert prov["preset"] == tf.model_preset()["name"]
        assert prov["model_fingerprint"] == card.model_fingerprint
        assert prov["universe_fingerprint"] == card.universe_fingerprint
        assert prov["mode"] == "isolated"
        assert prov["seeds"] == [5]
        assert prov["envelope"] == {"checked": False}


def test_the_execution_caveat_is_present_exactly_when_the_card_traded(cards):
    assert cards["buy"].trades and cards["buy"].provenance["caveats"] == [rp.EXECUTION_CAVEAT]
    assert not cards["hold"].trades and cards["hold"].provenance["caveats"] == []


def test_to_record_is_as_dict_plus_provenance(cards):
    card = cards["buy"]
    record = card.to_record()
    assert {k: v for k, v in record.items() if k != "provenance"} == card.as_dict()
    assert record["provenance"] == card.provenance


def test_a_verdict_outside_the_envelope_is_carried_with_its_reasons_verbatim(cards):
    verdict = tf.envelope.check(horizon_days=252, macro_regime=True)
    assert not verdict.inside and verdict.reasons
    env = cards["buy"].to_record(verdict)["provenance"]["envelope"]
    assert env == {"checked": True, "inside": False, "reasons": [str(r) for r in verdict.reasons]}


def test_a_verdict_inside_says_so_and_unchecked_never_does(cards):
    verdict = tf.envelope.check(horizon_days=252)
    assert verdict.inside
    assert cards["hold"].to_record(verdict)["provenance"]["envelope"]["inside"] is True
    assert "inside" not in cards["hold"].to_record()["provenance"]["envelope"]


def test_an_execution_report_always_carries_the_caveat_and_its_hashed_form_is_unchanged():
    execution = tf.tca.analyse(BuyOnce(), seed=2, universe=tf.Universe.random(6, seed=1), days=1)
    assert "provenance" not in execution.as_dict()
    record = execution.to_record()
    assert {k: v for k, v in record.items() if k != "provenance"} == execution.as_dict()
    assert record["provenance"]["kind"] == "synthetic"
    assert record["provenance"]["caveats"] == [rp.EXECUTION_CAVEAT]
    assert record["provenance"]["seeds"] == [2]


def test_mcp_results_say_synthetic_and_evaluate_carries_the_execution_caveat():
    momentum = {"signal": {"kind": "momentum", "lookback_days": 1.0},
                "portfolio": {"top_k": 3}}
    r = mcp.evaluate_strategies({"m": momentum}, days=1, universe_size=8,
                                include_baselines=False)
    assert r["ok"], r.get("error")
    assert r["provenance"]["kind"] == "synthetic"
    traded = any(row["trades"] for row in r["scores"])
    assert (rp.EXECUTION_CAVEAT in r["caveats"]) is traded


def test_an_rl_comparison_names_the_env_s_model_and_seeds():
    gym = pytest.importorskip("gymnasium")
    pytest.importorskip("numpy")
    import tradefloor.gym  # noqa: F401  (registers the ids)
    from tradefloor import rl

    env = gym.make("Tradefloor/Trading-v0", model="pt-v20", days=1)
    try:
        _, info = env.reset(seed=11)
        result = rl.compare({"cash": rl.cash(env)}, env, [11])
    finally:
        env.close()
    prov = result.to_dict()["provenance"]
    assert prov["kind"] == "synthetic"
    assert prov["model_fingerprint"] == info["model_fingerprint"]
    assert prov["preset"] == "pt-v20"
    assert prov["seeds"] == [11]
    assert prov["caveats"] == [rp.EXECUTION_CAVEAT]


def test_an_env_built_without_a_model_names_the_fingerprint_its_engine_reports():
    """a1's check of #372: the default-model fallback must be the engine's own default, not a guess."""
    pytest.importorskip("gymnasium")
    pytest.importorskip("numpy")
    from tradefloor import gym as tgym
    from tradefloor import rl

    env = tgym.TradingEnv(days=1)
    try:
        _, info = env.reset(seed=3)
        assert rl._env_model_fingerprint(env) == info["model_fingerprint"]
    finally:
        env.close()
