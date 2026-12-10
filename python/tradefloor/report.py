"""A static HTML report of a scored manifest: one page, built from the file alone.

```python
cards = tf.evaluate(agents, seed=7, universe=u, record="score.json")
tf.ScoredManifest.load("score.json").report("score.html")     # or: tradefloor report score.json -o score.html
```

Every figure on the page comes off a scorecard rebuilt from the manifest (``Scorecard(**card.as_dict())``), so it is the card's own
field or read-only property, never a recomputation that could drift from it. The equity and drawdown curves come from the card's
``equity_curve``. The drawdown curve's deepest point is checked against ``max_drawdown_pct`` before anything is written, and its last
point against ``final_net_worth``.

This is the report's file tier. Exposure, fills and transaction costs, and price attribution are not in a scored manifest (a card's
``as_dict()`` leaves its exposure curve out, and no fill is recorded). They need the run replayed, and they come in a later version.

The page is one file:
- inline CSS, light and dark;
- charts as inline SVG, with each chart's numbers in a table beside it;
- every number embedded once as JSON in ``<script type="application/json" id="report-data">``, which is data and never runs;
- no external script, stylesheet or font.

Every string from the manifest is HTML-escaped. The same manifest on the same build gives the same bytes.
docs/SCORED-MANIFEST.md, "The report", is the reference.
"""
from __future__ import annotations

import html
import json
import math
import os
from typing import Any

#: The schema of the embedded data block.
DATA_SCHEMA = "tradefloor-report-data-1"

#: Each figure the report prints, in table order: (key, label, kind). A card field or read-only property of that name; ``kind`` picks
#: the format. Exposure-based properties (``time_in_market``, ``avg_gross_exposure``) need the exposure curve, which a manifest
#: doesn't carry, so they aren't here.
FIGURES = (
    ("pnl", "P&L", "money"),
    ("return_pct", "Return", "pct"),
    ("final_net_worth", "Final net worth", "money"),
    ("max_drawdown_pct", "Max drawdown", "mag"),
    ("volatility_pct", "Volatility (annualised)", "mag"),
    ("sharpe", "Sharpe", "ratio"),
    ("sortino", "Sortino", "ratio"),
    ("expected_shortfall_pct", "5% expected shortfall (daily)", "mag"),
    ("win_rate", "Winning days", "share"),
    ("profit_factor", "Profit factor (days)", "ratio"),
    ("trades", "Trades", "count"),
    ("turnover", "Turnover", "money"),
    ("impact_bps", "Impact", "bp"),
    ("max_leverage", "Max leverage", "x"),
    ("rejected", "Rejected orders", "count"),
    ("partial_fills", "Partial fills", "count"),
    ("leverage_refusals", "Leverage refusals", "count"),
    ("explanation_accuracy", "Explanation score", "share"),
    ("explanation_baseline", "Explanation baseline", "share"),
)

_CSS = """
:root { --fg: #1a1a1a; --muted: #5c5c5c; --bg: #ffffff; --rule: #d8d8d8; --line: #1f5fbf; --dd: #b3261e; --flag: #8a4b00; }
@media (prefers-color-scheme: dark) {
  :root { --fg: #e8e8e8; --muted: #a8a8a8; --bg: #141414; --rule: #3a3a3a; --line: #7fb0ff; --dd: #ff8a80; --flag: #ffb74d; }
}
body { margin: 0; padding: 24px 16px; background: var(--bg); color: var(--fg);
       font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
h1 { font-size: 1.5rem; margin: 0 0 8px; }
h2 { font-size: 1.2rem; margin: 32px 0 8px; border-top: 1px solid var(--rule); padding-top: 16px; }
h3 { font-size: 1rem; margin: 16px 0 4px; }
p, li { margin: 4px 0; }
.muted { color: var(--muted); }
.flag { color: var(--flag); font-weight: 600; }
table { border-collapse: collapse; margin: 8px 0; }
th, td { text-align: left; padding: 2px 16px 2px 0; border-bottom: 1px solid var(--rule); font-variant-numeric: tabular-nums; }
td.n { text-align: right; }
svg { width: 100%; height: auto; display: block; margin: 8px 0; }
svg .axis { stroke: var(--rule); stroke-width: 1; }
svg .label { fill: var(--muted); font-size: 12px; }
svg .equity { fill: none; stroke: var(--line); stroke-width: 2; }
svg .drawdown { fill: none; stroke: var(--dd); stroke-width: 2; }
details { margin: 4px 0 16px; }
"""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _plain_float(x: Any) -> Any:
    """A number as the data block holds it: finite floats as they are, non-finite ones as a string, so the block is valid JSON."""
    if isinstance(x, float) and not math.isfinite(x):
        return "nan" if math.isnan(x) else ("inf" if x > 0 else "-inf")
    return x


def _fmt(value: Any, kind: str) -> str:
    """A figure as printed: fixed rules, so the page is the same bytes on every run."""
    if value is None:
        return "n/a"
    if isinstance(value, float) and not math.isfinite(value):
        return _esc(value)
    if kind == "money":
        return f"{value:,.0f}"
    if kind == "pct":
        return f"{value:+.2f}%" if value else "0.00%"
    if kind == "mag":                                   # a size, not a change: no sign
        return f"{value:.2f}%"
    if kind == "bp":
        return f"{value:+.2f} bp"
    if kind == "ratio":
        return f"{value:.2f}"
    if kind == "share":
        return f"{value:.3f}"
    if kind == "x":
        return f"{value:.2f}x"
    return f"{value:,}" if isinstance(value, int) else _esc(value)


def drawdown_curve(cash: float, equity: list[float]) -> list[float]:
    """The fall from the running peak after each close, in percent, the peak starting at ``cash``: the arithmetic
    ``Scorecard.max_drawdown_pct`` is the maximum of."""
    peak, out = cash, []
    for worth in equity:
        peak = max(peak, worth)
        out.append((peak - worth) / peak * 100.0 if peak > 0 else 0.0)
    return out


def _svg_line(values: list[float], css: str, title: str, unit: str, *, invert: bool = False, places: int = 0) -> str:
    """A line chart on a fixed 1000 x 300 viewBox, with the first and last day and the range labelled."""
    if not values:
        return ""
    w, h, left, bottom, top = 1000.0, 300.0, 70.0, 30.0, 10.0
    lo, hi = min(values), max(values)
    if invert:
        lo, hi = 0.0, max(hi, 0.0)
    span = (hi - lo) or 1.0
    n = len(values)

    def xy(i: int, v: float) -> str:
        x = left + (w - left - 10.0) * (i / (n - 1) if n > 1 else 0.0)
        frac = (v - lo) / span
        y = top + (h - top - bottom) * (frac if invert else 1.0 - frac)
        return f"{x:.2f},{y:.2f}"

    points = " ".join(xy(i, v) for i, v in enumerate(values))
    top_label = f"{-hi:.2f}{unit}" if invert else f"{hi:,.{places}f}{unit}"
    low_label = "0" + unit if invert else f"{lo:,.{places}f}{unit}"
    return (f'<svg viewBox="0 0 1000 300" role="img" aria-label="{_esc(title)}"><title>{_esc(title)}</title>'
            f'<line class="axis" x1="{left}" y1="{top}" x2="{left}" y2="{h - bottom}"/>'
            f'<line class="axis" x1="{left}" y1="{h - bottom}" x2="{w - 10}" y2="{h - bottom}"/>'
            f'<text class="label" x="{left - 6}" y="{(h - bottom) if invert else top + 10}" text-anchor="end">'
            f'{_esc(top_label)}</text>'
            f'<text class="label" x="{left - 6}" y="{top + 10 if invert else h - bottom}" text-anchor="end">'
            f'{_esc(low_label)}</text>'
            f'<text class="label" x="{left}" y="{h - 8}">day 1</text>'
            f'<text class="label" x="{w - 10}" y="{h - 8}" text-anchor="end">day {n}</text>'
            f'<polyline class="{css}" points="{points}"/></svg>')


def _card(result: dict[str, Any]):
    from .harness import Scorecard
    return Scorecard(**result)


def _agent_data(name: str, result: dict[str, Any], cash: float) -> dict[str, Any]:
    card = _card(result)
    figures = {key: getattr(card, key) for key, _, _ in FIGURES}
    equity = list(card.equity_curve)
    dd = drawdown_curve(cash, equity)
    if equity:
        if max(dd) != card.max_drawdown_pct:
            raise ValueError(f"agent {name!r}: the drawdown curve's deepest point {max(dd)!r} is not the card's "
                             f"max_drawdown_pct {card.max_drawdown_pct!r}; the report would contradict its own card")
        if equity[-1] != card.final_net_worth:
            raise ValueError(f"agent {name!r}: the equity curve ends at {equity[-1]!r}, not the card's final_net_worth "
                             f"{card.final_net_worth!r}")
    flags = [label for on, label in ((card.tampered, "tampered: agent code changed the market"),
                                     (card.ruined, "ruined: net worth reached zero at a close"),
                                     (card.uses_hidden_state, "read hidden state"),
                                     (card.trusted, "trusted: had the live engine"),
                                     (not card.margin_interest, "free borrowing")) if on]
    return {"name": name, "figures": figures, "equity_curve": equity, "drawdown_curve": dd,
            "fees": dict(getattr(card, "fees", {}) or {}), "fee_schedule": getattr(card, "fee_schedule", None),
            "dividends": card.dividends, "errors": list(card.errors), "flags": flags,
            "strategy_fingerprint": card.strategy_fingerprint, "seed": card.seed}


def _json_island(data: Any) -> str:
    """JSON safe inside a script element: no ``<``, ``>`` or ``&`` survives to close it early."""
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _scrub(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _scrub(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_scrub(v) for v in x]
    return _plain_float(x)


class _Collector:
    """The harness observer the replay runs with (harness._OBSERVER): each close's dominant driver and the absolute size of every
    attribution factor, read off the engine after the close, and each agent's fills, baseline and final prices at the end."""

    def __init__(self) -> None:
        self.closes: dict[str, list[dict[str, Any]]] = {}
        self.ends: dict[str, dict[str, Any]] = {}

    def __call__(self, event: str, name: str, *rest: Any) -> None:
        from ._arith import ordered_sum
        from .harness import FACTOR_NAMES, _dominant_factor, _f64
        if event == "close":
            day, engine = rest
            sizes = {f: ordered_sum(abs(x) for x in _f64(engine.attribution(f))) for f in FACTOR_NAMES}
            self.closes.setdefault(name, []).append({"day": int(day), "dominant": _dominant_factor(engine), "sizes": sizes})
        elif event == "end":
            self.ends[name] = rest[0]


def _tca(name: str, end: dict[str, Any], impact_bps: float) -> dict[str, Any]:
    """Per traded name: notional, net quantity, final price against the untraded run's, and the bp, signed worse-for-the-trader as
    harness._impact_bps signs it. The total is _impact_bps itself on the same fills and prices, and must equal the card's."""
    from types import SimpleNamespace
    from ._arith import ordered_sum
    from .harness import _impact_bps
    tickers, base, actual = end["tickers"], end["baseline"], end["actual"]
    traded: dict[str, float] = {}
    net: dict[str, float] = {}
    for fill in end["fills"]:
        if fill["ticker"] not in tickers:
            continue
        traded[fill["ticker"]] = traded.get(fill["ticker"], 0.0) + abs(fill["notional"])
        net[fill["ticker"]] = net.get(fill["ticker"], 0.0) + fill["quantity"]
    total_notional = ordered_sum(traded.values()) if traded else 0.0
    rows = []
    for t in sorted(traded):
        i = tickers.index(t)
        bps = None if base[i] == 0 else (actual[i] - base[i]) / base[i] * 10_000 * (-1.0 if net[t] < 0 else 1.0)
        rows.append({"ticker": t, "notional": traded[t], "net_quantity": net[t], "price": actual[i], "untraded_price": base[i],
                     "bps": bps, "weight": traded[t] / total_notional if total_notional else None})
    total = _impact_bps(SimpleNamespace(fills=end["fills"]), tickers, base, actual)
    if total != impact_bps or end["impact_bps"] != impact_bps:
        raise ValueError(f"agent {name!r}: the replay's impact {total!r} is not the card's impact_bps {impact_bps!r}")
    return {"rows": rows, "total_bps": total, "notional": total_notional}


def _recorded_answers(manifest: Any, name: str) -> dict[int, Any] | None:
    """A recorded agent's explain() answers by day (None for a day it raised), from the manifest's recorded decisions; None for an
    agent whose decisions the manifest doesn't carry (a StrategySpec, or a build that doesn't record them)."""
    events = manifest._doc.get("decisions", {}).get("agents", {}).get(name, {}).get("events")
    if events is None:
        return None
    from .recorded import untag
    return {e["day"]: (untag(e["answer"]) if "answer" in e else None) for e in events if e.get("t") == "explain"}


def _agreement(name: str, days: list[dict[str, Any]], answers: dict[int, Any], accuracy: Any) -> float | None:
    """The explanation score again, by the harness's rule: a day counts when the agent gave an answer and a dominant factor exists,
    and it agrees when they're equal. It must equal the card's explanation_accuracy."""
    pairs = [(answers.get(d["day"]), d["dominant"]) for d in days]
    pairs = [(c, a) for c, a in pairs if c is not None and a is not None]
    score = sum(1 for c, a in pairs if c == a) / len(pairs) if pairs else None
    if score != accuracy:
        raise ValueError(f"agent {name!r}: the replay's explanation agreement {score!r} is not the card's {accuracy!r}")
    return score


def _replay(manifest: Any) -> dict[str, Any]:
    """Re-run the manifest with the observer attached. reproduce() checks every recorded field first, so what comes back belongs
    to the run that scored. Any failure is returned as the reason the page falls back to the file tier."""
    from . import harness
    from ._arith import ordered_sum
    collector = _Collector()
    token = harness._OBSERVER.set(collector)
    try:
        fresh = manifest.reproduce()
    except Exception as exc:                            # noqa: BLE001 (any failure falls back to the file tier, with its reason)
        return {"status": "not replayed", "reason": f"{type(exc).__name__}: {exc}"}
    finally:
        harness._OBSERVER.reset(token)
    agents = {}
    try:
        for name in sorted(fresh):
            card = fresh[name]
            closes = collector.closes.get(name, [])
            totals = {f: ordered_sum(c["sizes"][f] for c in closes) for f in (closes[0]["sizes"] if closes else {})}
            days = [{"day": c["day"], "dominant": c["dominant"]} for c in closes]
            answers = _recorded_answers(manifest, name)
            agreement = None
            if answers is not None and answers:
                for d in days:
                    d["answer"] = answers.get(d["day"])
                agreement = _agreement(name, days, answers, card.explanation_accuracy)
            agents[name] = {
                "exposure_curve": list(card.exposure_curve), "time_in_market": card.time_in_market,
                "avg_gross_exposure": card.avg_gross_exposure,
                "tca": _tca(name, collector.ends[name], card.impact_bps),
                "attribution": {"days": days, "factor_totals": totals, "agreement": agreement},
            }
    except Exception as exc:                            # noqa: BLE001
        return {"status": "not replayed", "reason": f"{type(exc).__name__}: {exc}"}
    return {"status": "replayed", "reason": None, "agents": agents}


def _replay_html(name: str, r: dict[str, Any]) -> list[str]:
    out = ["<h3>Gross exposure after each step</h3>",
           f'<p>Time in market {_fmt(r["time_in_market"], "share")}; average gross exposure '
           f'{_fmt(r["avg_gross_exposure"], "x")}.</p>',
           _svg_line(r["exposure_curve"], "equity", f"{name}: gross exposure after each step", "x", places=2)]
    tca = r["tca"]
    out.append("<h3>Transaction costs: final price against the untraded run</h3>")
    if not tca["rows"]:
        out.append("<p>No trades.</p>")
    else:
        out.append("<table><thead><tr><th>name</th><th>notional</th><th>net shares</th><th>price</th><th>untraded</th>"
                   "<th>impact</th><th>weight</th></tr></thead><tbody>")
        for row in tca["rows"]:
            out.append(f'<tr><td>{_esc(row["ticker"])}</td><td class="n">{_fmt(row["notional"], "money")}</td>'
                       f'<td class="n">{row["net_quantity"]:,.0f}</td><td class="n">{row["price"]:,.2f}</td>'
                       f'<td class="n">{row["untraded_price"]:,.2f}</td><td class="n">{_fmt(row["bps"], "bp")}</td>'
                       f'<td class="n">{_fmt(row["weight"], "share")}</td></tr>')
        out.append(f'<tr><th>total</th><td class="n">{_fmt(tca["notional"], "money")}</td><td></td><td></td><td></td>'
                   f'<td class="n">{_fmt(tca["total_bps"], "bp")}</td><td></td></tr></tbody></table>')
        out.append('<p class="muted">Positive is worse for the trader. The total is the card\'s impact.</p>')
    att = r["attribution"]
    out.append("<h3>What moved prices</h3>")
    totals = att["factor_totals"]
    if totals:
        out.append("<table><thead><tr><th>factor</th><th>absolute size over the run</th></tr></thead><tbody>")
        for f in sorted(totals, key=lambda k: (-totals[k], k)):
            out.append(f'<tr><td>{_esc(f)}</td><td class="n">{totals[f]:.6g}</td></tr>')
        out.append("</tbody></table>")
    answered = any("answer" in d for d in att["days"])
    if att.get("agreement") is not None:
        out.append(f'<p>The agent\'s explain() answer agreed with the dominant driver on {_fmt(att["agreement"], "share")} of the '
                   "days it answered, which is the card's explanation score.</p>")
    out.append("<details><summary>The dominant driver after each close</summary><table><thead><tr><th>day</th>"
               "<th>dominant driver</th>" + ("<th>the agent's answer</th>" if answered else "") + "</tr></thead><tbody>")
    for d in att["days"]:
        cell = f'<td>{_esc(d.get("answer") if d.get("answer") is not None else "none")}</td>' if answered else ""
        out.append(f'<tr><td>{d["day"] + 1}</td><td>{_esc(d["dominant"] or "none")}</td>{cell}</tr>')
    out.append("</tbody></table></details>")
    return out


def report(manifest: Any, path: str | os.PathLike | None = None, *, replay: bool = True) -> str:
    """The HTML report of a scored manifest (a :class:`tradefloor.ScoredManifest` or a path to one), written to ``path`` if given.

    With ``replay`` (the default) the manifest is re-run with a read-only harness observer, and the page adds each agent's
    exposure, transaction costs and price attribution, but only after the re-run reproduced every recorded figure. A manifest that
    can't replay (another build, a hand-written agent with no recorded decisions, a tampered card, a divergence) gets the file
    tier, with the reason on the page. ``replay=False`` gives the file tier alone.

    Evaluate manifests only for now: a rank manifest is refused, saying so."""
    import tradefloor as tf
    from ._core import ValidationError
    from .scored import ScoredManifest
    if not isinstance(manifest, ScoredManifest):
        manifest = ScoredManifest.load(manifest)
    doc = manifest._doc
    if manifest.call != "evaluate":
        raise ValidationError("rank reports come in a later version: this report reads evaluate manifests only")
    args, comp = doc["arguments"], doc["components"]
    cash = float(args["cash"])
    agents = [_agent_data(name, doc["results"][name], cash) for name in sorted(doc["results"])]
    scenario = comp.get("scenario")
    model = comp.get("model") or {}
    preset = model.get("preset") or ("custom ModelParams" if "params" in model else "the default")
    fees = {k: args[k] for k in ("commission_bps", "borrow_bps") if args.get(k)}
    header = {"call": "evaluate", "seed": args["seed"], "days": args["days"], "steps_per_day": args["steps_per_day"],
              "cash": cash, "preset": preset, "scenario": (scenario or {}).get("name") if isinstance(scenario, dict) else None,
              "fees": fees, "trusted_agents": args.get("trusted_agents", False),
              "universe_fingerprint": comp.get("universe_fingerprint"), "written_by": doc["written_by"],
              "rendered_by": tf.__version__, "digest": doc["digests"]["all"]}
    data = {"schema": DATA_SCHEMA, "header": header, "agents": agents}
    replayed = _replay(manifest) if replay else None
    if replayed is not None:
        data["replay"] = replayed

    out = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           f"<title>Run report: {_esc(', '.join(a['name'] for a in agents))}</title>", f"<style>{_CSS}</style></head><body>",
           f"<h1>Run report: {len(agents)} agent{'s' if len(agents) != 1 else ''}, seed {_esc(args['seed'])}</h1>",
           f'<p class="muted">Simulated markets. Scored by tradefloor {_esc(doc["written_by"]["version"])} '
           f'(era {_esc(doc["written_by"]["era"][:12])}); rendered by tradefloor {_esc(tf.__version__)}. '
           f'Results digest {_esc(doc["digests"]["all"][:16])}.</p>',
           "<ul>",
           f"<li>{_esc(args['days'])} days, {_esc(args['steps_per_day'])} steps a day, starting cash {cash:,.0f}.</li>",
           f"<li>Preset: {_esc(preset)}. Scenario: {_esc(header['scenario'] or 'none')}.</li>",
           f"<li>Fees: {_esc(', '.join(f'{k} {v:g}' for k, v in fees.items()) or 'none')}."
           f"{' Agents ran trusted, with the live engine.' if header['trusted_agents'] else ''}</li>",
           "</ul>",
           ('<p class="muted">Every figure below is the scorecard\'s own. Exposure, transaction costs and price attribution need the '
            "run replayed, and aren't in this report.</p>") if replayed is None else
           ('<p class="muted">Every figure below is the scorecard\'s own. The run was replayed and reproduced every recorded figure, '
            "so each agent's exposure, transaction costs and price attribution are shown too.</p>"
            if replayed["status"] == "replayed" else
            '<p class="muted">Every figure below is the scorecard\'s own. The run could not be replayed, so exposure, transaction '
            f'costs and price attribution aren\'t shown: {_esc(replayed["reason"])}</p>')]
    for a in agents:
        f = a["figures"]
        out.append(f"<h2>{_esc(a['name'])}</h2>")
        if a["flags"]:
            out.append('<p class="flag">' + "; ".join(_esc(x) for x in a["flags"]) + "</p>")
        out.append("<table><tbody>")
        for key, label, kind in FIGURES:
            out.append(f'<tr><th scope="row">{_esc(label)}</th><td class="n">{_fmt(f[key], kind)}</td></tr>')
        if a["fees"]:
            for k in sorted(a["fees"]):
                out.append(f'<tr><th scope="row">Fees: {_esc(k)}</th><td class="n">{_fmt(a["fees"][k], "money")}</td></tr>')
        out.append("</tbody></table>")
        if a["strategy_fingerprint"]:
            out.append(f'<p class="muted">Strategy {_esc(a["strategy_fingerprint"][:16])}.</p>')
        out.append("<h3>Net worth after each close</h3>")
        out.append(_svg_line(a["equity_curve"], "equity", f"{a['name']}: net worth after each close", ""))
        out.append("<h3>Drawdown from the running peak</h3>")
        out.append(_svg_line(a["drawdown_curve"], "drawdown", f"{a['name']}: drawdown from the running peak", "%", invert=True))
        out.append("<details><summary>The numbers behind the charts</summary><table><thead><tr><th>day</th>"
                   "<th>net worth</th><th>drawdown</th></tr></thead><tbody>")
        for i, (v, d) in enumerate(zip(a["equity_curve"], a["drawdown_curve"]), 1):
            out.append(f'<tr><td>{i}</td><td class="n">{v:,.2f}</td><td class="n">{d:.2f}%</td></tr>')
        out.append("</tbody></table></details>")
        if replayed is not None and replayed["status"] == "replayed":
            out.extend(_replay_html(a["name"], replayed["agents"][a["name"]]))
        if a["errors"]:
            shown = a["errors"][:5]
            more = len(a["errors"]) - len(shown)
            out.append(f"<h3>Errors ({len(a['errors'])})</h3><ul>" + "".join(f"<li>{_esc(e)}</li>" for e in shown)
                       + (f'<li class="muted">and {more} more</li>' if more else "") + "</ul>")
    out.append(f'<script type="application/json" id="report-data">{_json_island(_scrub(data))}</script>')
    out.append("</body></html>")
    text = "\n".join(out) + "\n"
    if path is not None:
        with open(path, "wb") as fh:
            fh.write(text.encode("utf-8"))
    return text
