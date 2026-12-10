"""The static run report (tradefloor.report): built from a scored manifest alone, every figure the scorecard's own.

- the data block's figures equal the card's fields and read-only properties exactly, and the printed figures are those numbers;
- the drawdown curve's deepest point is max_drawdown_pct, and the equity curve's last point is final_net_worth;
- a hostile agent name renders as text;
- the same manifest gives the same bytes, and the page loads nothing from outside;
- a rank manifest is refused, saying so; the CLI writes the file.
"""
from __future__ import annotations

import json
import math
import re

import pytest

import tradefloor as tf
from tradefloor import report as R
from tradefloor.harness import Scorecard

UNIVERSE = tf.Universe.random(6, seed=11)


class Swing:
    """Buys the first name on day 2 and sells it on day 6, so the card has trades, a drawdown and a turnover."""

    def act(self, obs):
        if obs.day == 2 and obs.is_first_step_of_day:
            return {obs.tickers[0]: 2_000}
        if obs.day == 6 and obs.is_first_step_of_day:
            return {obs.tickers[0]: -2_000}
        return {}


HOSTILE = '<img src=x onerror="alert(1)">&co'


@pytest.fixture(scope="module")
def manifest(tmp_path_factory):
    path = tmp_path_factory.mktemp("rep") / "score.json"
    tf.evaluate({"buy_and_hold": tf.baselines.BuyAndHold(), "swing": Swing(), HOSTILE: tf.baselines.Momentum()},
                seed=5, universe=UNIVERSE, days=25, steps_per_day=2, ticks_per_step=65, record=str(path),
                commission_bps=5.0)
    return tf.ScoredManifest.load(path)


def data_of(page: str) -> dict:
    m = re.search(r'<script type="application/json" id="report-data">(.*?)</script>', page, re.S)
    assert m, "the page has no report-data block"
    return json.loads(m.group(1))


def same(x, y) -> bool:
    if isinstance(y, float) and not math.isfinite(y):
        return x == ("nan" if math.isnan(y) else ("inf" if y > 0 else "-inf"))
    return x == y


def test_every_figure_is_the_cards_own(manifest):
    page = manifest.report()
    data = data_of(page)
    assert data["schema"] == R.DATA_SCHEMA
    names = sorted(manifest.results)
    assert [a["name"] for a in data["agents"]] == names
    for a in data["agents"]:
        card = Scorecard(**manifest.results[a["name"]])
        for key, _, _ in R.FIGURES:
            assert same(a["figures"][key], getattr(card, key)), (a["name"], key, a["figures"][key], getattr(card, key))
        assert a["equity_curve"] == list(card.equity_curve)
        assert a["fees"] == dict(card.fees)


def test_the_curves_agree_with_the_card(manifest):
    data = data_of(manifest.report())
    cash = manifest._doc["arguments"]["cash"]
    for a in data["agents"]:
        card = Scorecard(**manifest.results[a["name"]])
        assert max(a["drawdown_curve"]) == card.max_drawdown_pct
        assert a["equity_curve"][-1] == card.final_net_worth
        assert a["drawdown_curve"] == R.drawdown_curve(cash, list(card.equity_curve))
    swing = next(a for a in data["agents"] if a["name"] == "swing")
    assert swing["figures"]["trades"] >= 2 and max(swing["drawdown_curve"]) > 0     # not a vacuous card


def test_the_printed_figures_are_the_data(manifest):
    page = manifest.report()
    data = data_of(page)
    for a in data["agents"]:
        for key, label, kind in R.FIGURES:
            cell = f'<tr><th scope="row">{R._esc(label)}</th><td class="n">{R._fmt(a["figures"][key], kind)}</td></tr>'
            assert cell in page, (a["name"], key)


def test_a_hostile_name_renders_as_text(manifest):
    page = manifest.report()
    assert HOSTILE not in page
    assert "<img" not in page and "onerror=\"" not in page
    assert R._esc(HOSTILE) in page
    island = re.search(r'id="report-data">(.*?)</script>', page, re.S).group(1)
    assert "<" not in island and ">" not in island
    assert HOSTILE in [a["name"] for a in data_of(page)["agents"]]      # and the data still carries the name exactly


def test_the_same_manifest_gives_the_same_bytes(manifest, tmp_path):
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    manifest.report(a)
    manifest.report(b)
    assert a.read_bytes() == b.read_bytes()
    assert a.read_text(encoding="utf-8") == manifest.report()


def test_the_page_loads_nothing_from_outside(manifest):
    page = manifest.report()
    assert "<script src" not in page and "<link" not in page and "@import" not in page
    assert not re.search(r'(src|href)\s*=\s*"https?://', page)
    assert page.count("<script") == 1 and 'type="application/json"' in page


def test_a_rank_manifest_is_refused(tmp_path):
    path = tmp_path / "rank.json"
    tf.rank(lambda: {"bh": tf.baselines.BuyAndHold()}, seeds=[1, 2], universe=UNIVERSE, days=2, record=str(path))
    with pytest.raises(tf.ValidationError, match="rank reports come in a later version"):
        tf.ScoredManifest.load(path).report()


def test_the_cli_writes_the_report(manifest, tmp_path, capsys):
    from tradefloor.__main__ import main
    src = tmp_path / "s.json"
    manifest.write(src)
    assert main(["report", str(src)]) == 0
    out = tmp_path / "s.html"
    assert out.read_text(encoding="utf-8") == manifest.report()
    assert capsys.readouterr().out.strip() == str(out)
    assert main(["report", str(tmp_path / "missing.json")]) == 1


# -- the replay tier ---------------------------------------------------------------------------------------------------------

SPECS = {"hold": tf.StrategySpec.hold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}
CALL = dict(seed=9, universe=UNIVERSE, days=20, steps_per_day=2, ticks_per_step=65)


@pytest.fixture(scope="module")
def replayable(tmp_path_factory):
    """A manifest of StrategySpecs only, which reproduce() rebuilds and re-runs."""
    path = tmp_path_factory.mktemp("rep") / "specs.json"
    cards = tf.evaluate(SPECS, record=str(path), commission_bps=2.0, **CALL)
    return tf.ScoredManifest.load(path), cards


def test_the_replay_tier_is_the_scored_run(replayable):
    manifest, cards = replayable
    data = data_of(manifest.report())
    assert data["replay"]["status"] == "replayed", data["replay"]
    for name, r in data["replay"]["agents"].items():
        card = cards[name]
        assert r["tca"]["total_bps"] == card.impact_bps == manifest.results[name]["impact_bps"]
        assert r["exposure_curve"] == list(card.exposure_curve)
        assert same(r["time_in_market"], card.time_in_market) and same(r["avg_gross_exposure"], card.avg_gross_exposure)
        days = r["attribution"]["days"]
        assert [d["day"] for d in days] == list(range(CALL["days"]))
        assert set(r["attribution"]["factor_totals"]) == set(tf.harness.FACTOR_NAMES)
    mom = data["replay"]["agents"]["mom"]
    assert mom["tca"]["rows"] and abs(sum(row["weight"] for row in mom["tca"]["rows"]) - 1.0) < 1e-12    # not vacuous


def test_the_replay_tier_is_on_the_page(replayable):
    manifest, _ = replayable
    page = manifest.report()
    assert "Gross exposure after each step" in page and "Transaction costs" in page and "What moved prices" in page
    assert page == manifest.report()                                    # the same bytes twice, replay included


def test_replay_false_is_the_file_tier(replayable, manifest):
    spec_manifest, _ = replayable
    for m in (spec_manifest, manifest):
        page = m.report(replay=False)
        assert "replay" not in data_of(page)
        assert "Gross exposure after each step" not in page
        assert "need the run replayed, and aren't in this report." in page


def test_a_manifest_that_does_not_replay_falls_back_with_its_reason(replayable, tmp_path):
    manifest, _ = replayable
    doc = json.loads(manifest.to_json())
    doc["components"]["universe"]["instruments"][0]["initial_price"] *= 1.5          # the market it would rebuild is another one
    edited = tmp_path / "edited.json"
    edited.write_text(json.dumps(doc), encoding="utf-8")
    m = tf.ScoredManifest.load(edited)
    page = m.report()
    data = data_of(page)
    assert data["replay"]["status"] == "not replayed" and data["replay"]["reason"].startswith("ReproductionError")
    assert "could not be replayed" in page and "Transaction costs" not in page
    for a in data["agents"]:                                            # the file tier still stands, from the file
        card = Scorecard(**m.results[a["name"]])
        assert same(a["figures"]["pnl"], card.pnl)


def test_the_dominant_driver_each_day_is_the_one_explain_was_scored_against(tmp_path):
    """Needs a hand-written agent's decisions in the manifest, so it replays (the recorded-decisions change)."""
    if not hasattr(tf.ScoredManifest, "recorded"):
        pytest.skip("this build's scored manifests don't record a hand-written agent's decisions, so it can't replay")

    class Explainer:
        def act(self, obs):
            return {}

        def explain(self, day):
            return "momentum"

    path = tmp_path / "explain.json"
    cards = tf.evaluate({"x": Explainer()}, record=str(path), **CALL)
    data = data_of(tf.ScoredManifest.load(path).report())
    assert data["replay"]["status"] == "replayed", data["replay"]
    dominants = [d["dominant"] for d in data["replay"]["agents"]["x"]["attribution"]["days"]]
    assert [actual for _, actual in cards["x"].explanations] == [d for d in dominants if d is not None]
    agree = sum(1 for d in dominants if d == "momentum") / len([d for d in dominants if d is not None])
    assert agree == cards["x"].explanation_accuracy
    att = data["replay"]["agents"]["x"]["attribution"]
    assert att["agreement"] == cards["x"].explanation_accuracy                 # the report's own, by the harness's rule
    assert all(d["answer"] == "momentum" for d in att["days"])


def test_the_observer_is_off_unless_set():
    from tradefloor import harness
    assert harness._OBSERVER.get() is None
    a = tf.evaluate(SPECS, **CALL)
    seen = []
    token = harness._OBSERVER.set(lambda *e: seen.append(e[0]))
    try:
        b = tf.evaluate(SPECS, **CALL)
    finally:
        harness._OBSERVER.reset(token)
    assert {n: c.as_dict() for n, c in a.items()} == {n: c.as_dict() for n, c in b.items()}
    assert seen.count("end") == len(SPECS) and seen.count("close") == len(SPECS) * CALL["days"]
