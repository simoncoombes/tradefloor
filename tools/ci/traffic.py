"""Merge one fetch of the repository's traffic into a kept history.

    python tools/ci/traffic.py RAW_DIR DATA_DIR

GitHub keeps repository traffic for 14 days and nothing older. The
`traffic` workflow fetches the four traffic endpoints once a day and this
script folds each fetch into files on the `traffic-data` branch, so the
history grows past that window.

RAW_DIR holds the four responses exactly as the API returned them:

    views.json      GET /repos/{owner}/{repo}/traffic/views?per=day
    clones.json     GET /repos/{owner}/{repo}/traffic/clones?per=day
    referrers.json  GET /repos/{owner}/{repo}/traffic/popular/referrers
    paths.json      GET /repos/{owner}/{repo}/traffic/popular/paths

DATA_DIR receives:

    traffic/views.json            one row per UTC day: date, count, uniques
    traffic/clones.json           the same, for clones
    traffic/popular/<date>.json   that day's top referrers and paths

The two day files only grow. A day inside the fetched window takes the
newly fetched values, because GitHub's newest day is still counting when it
is read and the next fetch carries its final figure. A day that has left the
window keeps the last values seen for it. Referrers and paths are 14-day
totals with no per-day breakdown, so each fetch is kept whole as a dated
snapshot, and a second fetch on the same day replaces the first.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

#: The per-day endpoints and the key each response lists its days under.
DAILY = {"views": "views", "clones": "clones"}


def _read(path: pathlib.Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _write(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


def merge_days(kept: list[dict], fetched: dict, key: str) -> list[dict]:
    """The kept rows with one API response folded in, sorted by date.

    `fetched` is a views or clones response; `key` names its list of days.
    Each entry's `timestamp` is midnight UTC of the day it counts.
    """
    rows = {row["date"]: row for row in kept}
    for entry in fetched.get(key, []):
        date = entry["timestamp"][:10]
        dt.date.fromisoformat(date)  # refuse a timestamp in another shape
        rows[date] = {"date": date, "count": int(entry["count"]),
                      "uniques": int(entry["uniques"])}
    return [rows[d] for d in sorted(rows)]


def archive(raw: pathlib.Path, data: pathlib.Path, now: dt.datetime) -> None:
    """Fold the four responses in RAW into the files under DATA."""
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    out = data / "traffic"
    for name, key in DAILY.items():
        target = out / f"{name}.json"
        kept = _read(target)["days"] if target.exists() else []
        days = merge_days(kept, _read(raw / f"{name}.json"), key)
        _write(target, {"updated_at": stamp, "days": days})
    _write(out / "popular" / f"{now:%Y-%m-%d}.json", {
        "fetched_at": stamp,
        "window_days": 14,
        "referrers": _read(raw / "referrers.json"),
        "paths": _read(raw / "paths.json"),
    })


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", type=pathlib.Path,
                    help="directory holding the four API responses")
    ap.add_argument("data", type=pathlib.Path,
                    help="checkout of the traffic-data branch")
    args = ap.parse_args(argv)
    missing = [f"{n}.json" for n in ("views", "clones", "referrers", "paths")
               if not (args.raw / f"{n}.json").is_file()]
    if missing:
        print(f"missing from {args.raw}: {', '.join(missing)}", file=sys.stderr)
        return 1
    archive(args.raw, args.data, dt.datetime.now(dt.timezone.utc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
