"""The traffic archive keeps days that GitHub has dropped.

`tools/ci/traffic.py` folds each daily fetch of the traffic endpoints into
the history on the `traffic-data` branch. These cases cover the two rules
that make the history worth keeping: a day that has left GitHub's 14-day
window survives, and a day still inside it takes the newest figure.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT / "tools" / "ci"))
import traffic  # noqa: E402

sys.path.pop(0)


def _day(date: str, count: int, uniques: int) -> dict:
    return {"timestamp": f"{date}T00:00:00Z", "count": count,
            "uniques": uniques}


def _raw(tmp: pathlib.Path, days: list[dict]) -> pathlib.Path:
    raw = tmp / "raw"
    raw.mkdir(exist_ok=True)
    total = sum(d["count"] for d in days)
    (raw / "views.json").write_text(json.dumps(
        {"count": total, "uniques": 1, "views": days}), encoding="utf-8")
    (raw / "clones.json").write_text(json.dumps(
        {"count": total, "uniques": 1, "clones": days}), encoding="utf-8")
    (raw / "referrers.json").write_text(json.dumps(
        [{"referrer": "pypi.org", "count": 3, "uniques": 2}]),
        encoding="utf-8")
    (raw / "paths.json").write_text(json.dumps(
        [{"path": "/simoncoombes/tradefloor", "title": "t", "count": 4,
          "uniques": 2}]), encoding="utf-8")
    return raw


def test_a_day_outside_the_window_is_kept():
    kept = [{"date": "2026-11-01", "count": 9, "uniques": 4}]
    fetched = {"views": [_day("2026-12-01", 2, 1)]}
    rows = traffic.merge_days(kept, fetched, "views")
    assert [r["date"] for r in rows] == ["2026-11-01", "2026-12-01"]
    assert rows[0]["count"] == 9


def test_a_day_inside_the_window_takes_the_newest_figure():
    kept = [{"date": "2026-12-01", "count": 2, "uniques": 1}]
    fetched = {"views": [_day("2026-12-01", 7, 3)]}
    assert traffic.merge_days(kept, fetched, "views") == [
        {"date": "2026-12-01", "count": 7, "uniques": 3}]


def test_two_runs_build_a_history_and_a_snapshot_per_day(tmp_path):
    data = tmp_path / "data"
    first = dt.datetime(2026, 12, 20, 5, 41, tzinfo=dt.timezone.utc)
    second = dt.datetime(2026, 12, 21, 5, 41, tzinfo=dt.timezone.utc)

    traffic.archive(_raw(tmp_path, [_day("2026-12-19", 5, 2),
                                     _day("2026-12-20", 1, 1)]), data, first)
    traffic.archive(_raw(tmp_path, [_day("2026-12-20", 4, 2),
                                     _day("2026-12-21", 1, 1)]), data, second)

    for name in ("views", "clones"):
        saved = json.loads((data / "traffic" / f"{name}.json").read_text(
            encoding="utf-8"))
        assert saved["updated_at"] == "2026-12-21T05:41:00Z"
        assert [(r["date"], r["count"]) for r in saved["days"]] == [
            ("2026-12-19", 5), ("2026-12-20", 4), ("2026-12-21", 1)]
    snapshots = sorted(p.name for p in (data / "traffic" / "popular").iterdir())
    assert snapshots == ["2026-12-20.json", "2026-12-21.json"]


def test_a_missing_response_is_refused(tmp_path, capsys):
    raw = _raw(tmp_path, [])
    (raw / "paths.json").unlink()
    assert traffic.main([str(raw), str(tmp_path / "data")]) == 1
    assert "paths.json" in capsys.readouterr().err
