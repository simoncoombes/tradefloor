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
