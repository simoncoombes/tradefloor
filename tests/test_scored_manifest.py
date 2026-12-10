"""Scored manifests (tradefloor.scored; docs/SCORED-MANIFEST.md): a score that reproduces, and every way it must refuse not to."""
import json
import pathlib

import pytest

import tradefloor as tf
from tradefloor.baselines import BuyAndHold
from tradefloor.population import Population
from tradefloor.scored import _sha

U = list(tf.Universe.random(3, seed=5))
SPECS = {"hold": tf.StrategySpec.hold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}
KAT = pathlib.Path(__file__).parent / "fixtures" / "manifests" / "scored-evaluate-kat.json"


def _rewrite(path, edit):
    """The manifest with ``edit`` applied, its own digests refreshed: a file a hand edited carefully, so only reproduce() can tell."""
    d = json.loads(path.read_text())
    edit(d)
    if d["call"] == "evaluate":
        d["digests"]["cards"] = {n: _sha(r) for n, r in d["results"].items()}
    d["digests"]["all"] = _sha(d["results"])
    out = path.with_name("edited-" + path.name)
    out.write_text(json.dumps(d))
    return out


def test_evaluate_round_trip(tmp_path):
    p = tmp_path / "ev.json"
    cards = tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20", record=p)
    m = tf.ScoredManifest.load(p)
    assert m.call == "evaluate" and m.complete and m.gaps == []
    again = m.reproduce()
    assert {n: c.as_dict() for n, c in again.items()} == {n: c.as_dict() for n, c in cards.items()}


def test_evaluate_returns_the_same_with_or_without_record(tmp_path):
    a = tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20")
    b = tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20", record=tmp_path / "ev.json")
    assert {n: c.as_dict() for n, c in a.items()} == {n: c.as_dict() for n, c in b.items()}


def test_rank_round_trip(tmp_path):
    p = tmp_path / "rk.json"
    ranking = tf.rank(SPECS, seeds=[1, 2], universe=U, days=2, model="pt-v20", record=p)
    m = tf.ScoredManifest.load(p)
    assert m.call == "rank" and m.complete
    assert m.reproduce().as_dict() == ranking.as_dict()


def test_a_custom_model_is_carried(tmp_path):
    params = tf.ModelParams.from_preset("pt-v20")
    p = tmp_path / "ev.json"
    tf.evaluate(SPECS, seed=3, universe=U, days=1, model=params, record=p)
    assert "params" in json.loads(p.read_text())["components"]["model"]
    tf.ScoredManifest.load(p).reproduce()


def test_a_hand_written_agent_is_referenced_and_must_be_passed(tmp_path):
    """A hand-written agent is referenced by class. Its decisions are recorded too (tests/test_recorded_decisions.py), so a new
    manifest is complete; a manifest without them (every manifest written before decisions were recorded) still names the gap
    and needs the agent passed."""
    p = tmp_path / "ev.json"
    tf.evaluate({"bh": BuyAndHold(), **SPECS}, seed=11, universe=U, days=2, model="pt-v20", record=p)
    m = tf.ScoredManifest.load(p)
    assert m.complete and m.recorded == ["bh"] and m._doc["agents"]["bh"]["reference"].endswith("BuyAndHold")
    old = _rewrite(p, lambda d: (d.pop("decisions"), d["digests"].pop("decisions")))
    m = tf.ScoredManifest.load(old)
    assert not m.complete and "bh" in m.gaps[0] and "BuyAndHold" in m.gaps[0]
    with pytest.raises(tf.ValidationError, match="pass them as agents="):
        m.reproduce()
    m.reproduce(agents={"bh": BuyAndHold()})


def test_a_different_agent_for_a_referenced_name_is_a_mismatch(tmp_path):
    p = tmp_path / "ev.json"
    tf.evaluate({"bh": BuyAndHold(), **SPECS}, seed=11, universe=U, days=2, model="pt-v20", record=p)

    class Idle:
        def act(self, obs):
            return {}

    with pytest.raises(tf.ReproductionError, match="agent 'bh'"):
        tf.ScoredManifest.load(p).reproduce(agents={"bh": Idle()})


def test_a_rank_factory_is_referenced(tmp_path):
    p = tmp_path / "rk.json"
    tf.rank(lambda: {"bh": BuyAndHold(), **SPECS}, seeds=[1, 2], universe=U, days=2, model="pt-v20", record=p)
    m = tf.ScoredManifest.load(p)
    assert not m.complete
    with pytest.raises(tf.ValidationError, match="make_agents="):
        m.reproduce()
    m.reproduce(make_agents=lambda: {"bh": BuyAndHold(), **SPECS})


@pytest.mark.parametrize("edit,field", [
    (lambda d: d["results"]["hold"].__setitem__("pnl", d["results"]["hold"]["pnl"] + 1.0), "agent 'hold', pnl"),
    (lambda d: d["results"]["mom"]["equity_curve"].__setitem__(0, d["results"]["mom"]["equity_curve"][0] * 2), "agent 'mom', equity_curve"),
    (lambda d: d["arguments"].__setitem__("seed", 12), "agent"),
])
def test_an_edited_manifest_does_not_reproduce(tmp_path, edit, field):
    p = tmp_path / "ev.json"
    tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20", record=p)
    with pytest.raises(tf.ReproductionError, match=field):
        tf.ScoredManifest.load(_rewrite(p, edit)).reproduce()


def test_a_file_changed_after_writing_fails_its_digest(tmp_path):
    p = tmp_path / "ev.json"
    tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20", record=p)
    d = json.loads(p.read_text())
    d["results"]["hold"]["trades"] += 1
    p.write_text(json.dumps(d))
    with pytest.raises(tf.ReproductionError, match="changed after it was written"):
        tf.ScoredManifest.load(p)


def test_another_era_is_refused_as_a_build_mismatch(tmp_path):
    p = tmp_path / "ev.json"
    tf.evaluate(SPECS, seed=11, universe=U, days=2, model="pt-v20", record=p)
    q = _rewrite(p, lambda d: d["written_by"].__setitem__("era", "0" * 64))
    with pytest.raises(tf.ReproductionError, match="not the one that scored"):
        tf.ScoredManifest.load(q).reproduce()


def test_refusals_at_record_time(tmp_path):
    with pytest.raises(tf.ValidationError, match="populated"):
        tf.evaluate(SPECS, seed=4, universe=U, days=1, population=Population.standard(), record=tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def test_the_known_answer_manifest_reproduces_on_this_build():
    """tests/fixtures/manifests/scored-evaluate-kat.json: a small evaluate of reference StrategySpecs, committed. CI reproduces it on
    every target. A build that changes the market changes the era, and this test then says so: regenerate the file with
    `python tests/test_scored_manifest.py` in the same commit as the KAT_VERSION bump, as tests/known_answer.py asks."""
    m = tf.ScoredManifest.load(KAT)
    if m._doc["written_by"]["era"] != tf.manifest.era_fingerprint():
        pytest.fail("the era moved: regenerate tests/fixtures/manifests/scored-evaluate-kat.json with the KAT_VERSION bump")
    m.reproduce()


if __name__ == "__main__":          # regenerate the known-answer manifest
    KAT.parent.mkdir(parents=True, exist_ok=True)
    tf.evaluate({"hold": tf.StrategySpec.hold(), "momentum": tf.StrategySpec.momentum(lookback_days=1.0, top_k=2),
                 "mean_reversion": tf.StrategySpec.mean_reversion(lookback_days=1.0, top_k=2)},
                seed=20261201, universe=list(tf.Universe.random(6, seed=7)), days=3, model="pt-v20", record=KAT)
    print(f"wrote {KAT}")
