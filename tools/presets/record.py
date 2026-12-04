"""Build the committed record for a preset, from a measured panel.

    python tools/presets/record.py --panel out/preset-panel.json
    python tools/presets/record.py --panel out/preset-panel.json --check

A preset's published figures were spread across `envelope.py`, prose in three
modules, a README, several test comments and the changelog, and every release
that moved the default re-typed them by hand. Two survived 0.6.0 unmeasured
because nobody could tell they were stale: `envelope.DECAY_252` and
`DECAY_SLOPE` described pt-v14 then. They were re-measured on 2026-09-14 and
again on 2026-09-24, and they are still typed rather than written from a
record.

A record is one JSON file per preset holding what was measured, what it was
measured with, and when. `python/tradefloor/presets/<name>.json`, generated
here, committed, and shipped in the wheel so the documentation site and
`tradefloor.preset_record` read the same bytes. `git log` on one of those
files is the audit trail for that preset.

The schema is versioned and additive. A reader that knows `schema: 1` keeps
working when a later release adds a field, so the docs build does not have to
move in lockstep with a measurement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "python" / "tradefloor" / "presets"

#: Bumped only when a reader that knows the previous number would be WRONG,
#: rather than merely incomplete. Adding a field does not bump it.
SCHEMA = 1

#: Which release made each preset the default. A record says what a preset
#: IS; this says what it was to the project, and it is the question a reader
#: holding an old result actually asks.
DEFAULT_SINCE = {
    "pt-v3": "0.1.0", "pt-v10": "0.2.0", "pt-v12": "0.3.0",
    "pt-v14": "0.4.0", "pt-v16": "0.6.0", "pt-v18": "0.7.0", "pt-v19": "0.8.0",
    "pt-v20": "0.8.5", "pt-v21": "0.10.0", "pt-v22": "0.11.0",
}

#: Grades published in this repository, by the box that ran them, and the
#: folder that holds each one (`validation/README.md`). `criteria.py` names
#: its inputs by paths that start `programme/`, the layout the grade ran in,
#: so a verdict from a box listed here has each of those paths rewritten under
#: the folder when it is written onto a record, and the record then names
#: files a reader can open. A verdict read from two boxes names both, joined
#: by "+" (pt-v21's certification and its supplement), and is rewritten only
#: when both are published to the same folder.
PUBLISHED_GRADES = {"ptv20g6": "validation/pt-v20",
                    "ptv21c1": "validation/pt-v21",
                    "ptv21c1s": "validation/pt-v21"}

_DESIGN_PATH = re.compile(r"(?<![\w./-])programme/")

#: The boxes that ran pt-v22's grade, for `PUBLISHED_GRADES`. A SLOT: empty
#: until the grade has run and its files are published under
#: `validation/pt-v22/`.
PT_V22_GRADE_BOXES: tuple[str, ...] = ("g23gen-e1a", "g23b1-e1a", "g23b2-e1a", "g23traded-e7a", "g23reads-e1a", "g23gate-e20a",)
PUBLISHED_GRADES.update({box: "validation/pt-v22" for box in PT_V22_GRADE_BOXES})

#: The blocks a grade measures, in a record's order, and the writer that
#: fills each. A record committed before its grade has run carries each one
#: as a slot, `{"slot": NAME, "filled_by": HOW}`, and
#: `tradefloor.preset_record` refuses it until every slot is filled
#: (`tradefloor.records`). `default_since` is not here: it is the release's
#: decision, not a measurement, and `--default-since` writes it.
GRADE_SLOTS = {
    **{field: "record.py --panel <the grade's preset_panel.py artefact>"
       for field in ("measured", "panel_252", "panel_504", "mechanism_252",
                     "mechanism_heldout_seeds")},
    **{field: "record.py --panel <the grade's preset_panel.py artefact>, or "
              "--structure-rows when the artefact keeps no per-seed rows"
       for field in ("structure_252", "structure_heldout_seeds",
                     "structure_rise")},
    **{field: "record.py --panel <the grade's preset_panel.py artefact>"
       for field in ("in_band", "misses", "unreadable", "absent", "dispersion",
                     "crisis_lever")},
    "level_protocol": "record.py --level-rows <the grade's level_rows.py artefact>",
    "long_run": "record.py --long-run <the grade's criteria.py verdict>",
}


#: Rows a registration READS AND REPORTS but does not gate, by preset: a row
#: here is written onto the record's `long_run` block with `gated: false` and
#: the reason, its `pass` still the plain fact of whether it sits inside its
#: mark. The block's `passed` and `of` count gated rows only, and `all_rows`
#: counts every row; the verdict is "pass" when every gated row passes. A row
#: not named here is gated, as every row of pt-v20's and pt-v21's grades was.
REPORTED_ROWS = {
    "pt-v22": {
        "OF4": "reported, not gated (draft item 21): six attempts to remove the oil "
               "forecast's 126-session bias failed; on the grade it is $0.36 a barrel, "
               "about 0.5% of the price",
        "R6": "reported, not gated (draft item 25(i))",
    },
    "pt-v23": {
        "OB1d": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB1r": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB1v": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB2d": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB2r": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB2v": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB3d": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB3r": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB3v": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB4d": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB4r": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB4v": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB5": "reported, not gated: the grade reads it and R1H does not gate it",
        "OB6": "reported, not gated: the grade reads it and R1H does not gate it",
        "OF4": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV1": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV2": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV3": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV4": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV5_1Y": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV5_6M": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV5_9D": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV6_median": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV6_sd": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV7": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV8": "reported, not gated: the grade reads it and R1H does not gate it",
        "SV9": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF1": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF2": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF3": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF4_F1": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF4_F2": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF4_F4": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF5": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF6_h126": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF6_h21": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF6_h63": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF7": "reported, not gated: the grade reads it and R1H does not gate it",
        "VF8": "reported, not gated: the grade reads it and R1H does not gate it",
        "XD4": "reported, not gated: the grade reads it and R1H does not gate it",
    }
}

#: The reason a row carries when the grade itself reports it without gating
#: it (`gated: false` in its own output, as ptv22grade's "reported, not
#: graded" rows are) and `REPORTED_ROWS` does not name it.
GRADE_REPORTED = "reported, not gated: the grade reads it and reports it without gating it"


def reported_rows(name: str, rows: list[dict]) -> dict[str, str]:
    """The rows `name`'s record reports without gating, with the reason:
    `REPORTED_ROWS`, and every row the grade itself marks `gated: false`."""
    out = {str(r.get("id")): r.get("reported_because") or GRADE_REPORTED
           for r in rows if r.get("gated") is False}
    out.update(REPORTED_ROWS.get(name, {}))
    return out

#: Rows a registration GATES but records an accepted exception for, by
#: preset: a rule the row breaks that the owner accepted for it alone. The
#: row stays gated (it must still pass its mark) and carries `exception`.
ROW_EXCEPTIONS = {
    "pt-v22": {
        "ON1": "worse than v21 on its corrected reader (0.345 against 0.325, real 0.330, both "
               "in band), an exception the owner accepts to the rule that no row is worse "
               "than v21 (draft item 25(h)): the measured pre-open news share",
        "E1": "worse than v21 on its corrected reader (-0.086 against -0.117, real -0.17), an "
              "exception the owner accepts to the rule that no row is worse than v21 (draft item "
              "25(j)): v21's earnings level drifts down by half its variance a year, which pt-v22's "
              "aggregate earnings-level fix removes; the tape has no such drift",
    },
}


#: Gated rows that FAILED as the grade read them and that a registration
#: passes on review, by preset: row id -> {"decision": what was decided,
#: "reference": where it is written down}. Applied only under R1H
#: (`attach_r1h`). The row stays gated and keeps the reading: `pass_as_read`
#: false, `pass` true, and `ruled` saying why. The block also records
#: `verdict_as_read`, so the record never hides that the grade failed it.
RULED_ROWS: dict[str, dict[str, dict[str, str]]] = {
    "pt-v23": {
        "AO5": {
            "decision": "passes as reviewed: the multi-agent module reads the order-shuffle switch outside the two "
                        "allowed readers, nothing graded reaches it, and the paired run is identical with the "
                        "switch on and off",
            "reference": "validation/pt-v23/README.md, the final check (reviewed 2026-12-03)",
        },
    },
}


def _shown(path: pathlib.Path) -> pathlib.Path:
    """A written file as the messages show it: from the repository's root,
    or whole when it is outside it (`fill_grade22.py --dry` writes a copy)."""
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def mark_rows(name: str, doc: dict) -> tuple[dict, list[str]]:
    """A verdict's rows marked for `name`'s record, and its counts redone.

    Returns the block and the problems that refuse it: a reported or excepted
    row the verdict does not hold. A GATED row outside its mark makes the
    block's verdict "fail", and `tradefloor.records` refuses to load a record
    that carries one; a reported row outside its mark is written, and says so.
    """
    excepted = ROW_EXCEPTIONS.get(name, {})
    rows = [dict(r) for r in doc.get("rows") or []]
    reported = reported_rows(name, rows)
    ids = {r.get("id") for r in rows}
    problems = [f"{name}'s registration names row {rid} ({what}), and the verdict has no such row"
                for what, table in (("reported", REPORTED_ROWS.get(name, {})), ("exception", excepted))
                for rid in sorted(set(table) - ids)]
    for r in rows:
        rid = r.get("id")
        r["gated"] = rid not in reported
        if rid in reported:
            r["reported_because"] = reported[rid]
        if rid in excepted:
            r["exception"] = excepted[rid]
    gated = [r for r in rows if r["gated"]]
    failing = [r.get("id") for r in gated if r.get("pass") is not True]
    block = dict(doc)
    block["rows"] = rows
    block["passed"] = sum(1 for r in gated if r.get("pass") is True)
    block["of"] = len(gated)
    block["all_rows"] = {"passed": sum(1 for r in rows if r.get("pass") is True), "of": len(rows)}
    block["verdict"] = "pass" if gated and not failing else "fail"
    return block, problems


def scaffold(name: str, identity: dict) -> dict:
    """A record before its grade: `identity` (the preset, its arm and its
    coefficients) and every `GRADE_SLOTS` block as an empty slot."""
    record = {"schema": SCHEMA, **identity, "default_since": DEFAULT_SINCE.get(name)}
    record.update({field: {"slot": field, "filled_by": how}
                   for field, how in GRADE_SLOTS.items()})
    return record


def _committed(path: pathlib.Path) -> dict:
    """A committed record with its empty slots left out, so a block carried
    forward is a measurement and never a slot."""
    from tradefloor.records import is_slot  # noqa: PLC0415

    record = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in record.items() if not is_slot(v)}


def carry_slots(record: dict, path: pathlib.Path) -> str:
    """Keep what a panel cannot rebuild on a record still waiting for its
    grade: the `arm` block `tools/presets/arm_preset.py` wrote, and each slot
    this write does not fill, so the record still refuses to load until the
    last one is."""
    from tradefloor.records import is_slot  # noqa: PLC0415

    if not path.exists():
        return ""
    was = json.loads(path.read_text(encoding="utf-8"))
    kept = []
    out = {}
    for key, value in record.items():
        out[key] = value
        if key == "fingerprint" and "arm" in was:
            out["arm"] = was["arm"]
    for key, value in was.items():
        if is_slot(value) and not out.get(key):
            out[key] = value
            kept.append(key)
    record.clear()
    record.update(out)
    return f"kept {len(kept)} empty slot(s): {', '.join(kept)}" if kept else ""


def _panel_version(panel: dict) -> str:
    """The version a preset_panel.py artefact names: `tradefloor_version` from
    0.10.0, `pretium_version` in the artefacts written before it."""
    return panel.get("tradefloor_version", panel.get("pretium_version"))


#: The R1H se rule's fixed public strings (the per-row se design, section 5):
#: every `pass_chance_basis` and `se_reason` the record can carry. Fixed here
#: so the public record says nothing a prose check hasn't read.
BASIS_WIDENED = "widened by z se"
BASIS_RAW = "raw band (no row-level se)"
BASIS_OUTSIDE = "no stage-B row: outside the joint"
REASON_ZERO = "zero tolerance: the registration reads it with no margin"
REASON_STOP = "registered stop, no margin (C4a)"
REASON_SPECIAL = "its own registered clause, judged as written"
RULED_BASIS = "failed as read; passes as reviewed"


def _distance(value, band, se):
    """(the reading minus the nearer band edge) / se, positive inside; a
    one-sided band uses its one edge. None where a number is missing."""
    if se in (None, 0) or value is None or not isinstance(band, list) or len(band) != 2:
        return None
    lo, hi = band
    gaps = [g for g in ((value - lo) if lo is not None else None,
                        (hi - value) if hi is not None else None) if g is not None]
    return min(gaps) / se if gaps else None


def public_se_path(path: str | None) -> str | None:
    """The SE table's path as the record names it: from `validation/` on, or
    its file name, never a desk path."""
    if not path:
        return None
    parts = pathlib.Path(path).parts
    return "/".join(parts[parts.index("validation"):]) if "validation" in parts else pathlib.Path(path).name


def attach_r1h(block: dict, r1h: dict, se: dict, alias: dict,
               se_table: str | None = None, ruled: dict | None = None) -> tuple[dict, list[str]]:
    """The long-run block gated by R1H, with each row's se, distance in se
    and pass chance (the per-row se design, sections 2 and 5).

    Every number comes from the grade's own outputs: the status and the
    readings R1H compared from `r1h.py verdict` (its `rows` and `detail`),
    and the se's and pass chances from its SE table. A row's `pass` becomes
    R1H's status; the reading's own in-band status stays as `in_band`.

    REFUSES (returned as problems):
    - an SE-table id that no record row carries (after `alias`);
    - a gated row R1H didn't judge, or judged "blocked" or "no reading";
    - a gated row left with neither an se nor a reason;
    - an R1H verdict without `detail`, or with another z than the SE table's;
    - a pass chance outside [0, 1], or a `joint_r1h` that isn't the product
      of the rows' pass chances in it (the non-null ones);
    - an R1H verdict that is "not decidable", or a block whose verdict and
      failing gated rows AS READ aren't R1H's own ("passes", or exactly the
      rows its "fails (...)" names);
    - a `ruled` row (RULED_ROWS) the record doesn't gate, that R1H doesn't
      fail, or that names no decision or reference.

    A `ruled` row R1H fails passes on review: `pass_as_read` false, `pass`
    true, `ruled` its basis, decision and reference. The block's `verdict`
    counts it as passing; `verdict_as_read` and `ruled` say that it did not.
    """
    problems: list[str] = []
    ruled = ruled or {}
    rows = [dict(r) for r in block["rows"]]
    detail = r1h.get("detail")
    if not isinstance(detail, dict):
        return block, ["the R1H verdict carries no `detail` (r1h.py verdict's per-row readings): "
                       "the record can't state what was compared"]
    if r1h.get("rule") != "R1H":
        problems.append(f"the verdict's rule is {r1h.get('rule')!r}, not R1H")
    z = se.get("z")
    if r1h.get("z") is None or z is None or abs(r1h["z"] - z) > 1e-12:
        problems.append(f"the R1H verdict's z {r1h.get('z')!r} is not the SE table's {z!r}")
    se_rows = se.get("rows") or {}
    # The SE table keys a row by its own id (the joined row: DV1); the R1H verdict, which reads the grade's readings, by the id it
    # was graded under (--alias: DV1c). A row is placed if either id is a record row's.
    back = {v: k for k, v in alias.items()}
    ids = ({r.get("id") for r in rows} | {alias.get(r.get("id"), r.get("id")) for r in rows}
           | {back.get(r.get("id"), r.get("id")) for r in rows})
    stray = sorted(k for k in se_rows if k not in ids)
    if stray:
        problems.append(f"SE-table rows that no record row carries: {stray[:8]}")
    for r in rows:
        rid = r.get("id")
        # An alias pairs a joined row's id with the id it was graded under (DV1=DV1c). Either side may carry either name, so each
        # lookup tries the row's id, then its pair, in both directions.
        names = [n for n in (rid, alias.get(rid), back.get(rid)) if n]
        key = next((n for n in names if n in (r1h.get("rows") or {})), rid)
        status = (r1h.get("rows") or {}).get(key)
        # The record may name the row either way (DV1, or the graded DV1c the stage's verdict files carry).
        ent = next((se_rows[n] for n in names if n in se_rows), None)
        det = detail.get(key) or {}
        if r.get("gated"):
            if status not in ("pass", "fail"):
                problems.append(f"{rid}: R1H's status is {status!r}")
        if status in ("pass", "fail"):
            r["in_band"] = r.get("pass")
            r["pass"] = status == "pass"
        kind = det.get("kind")
        if kind == "zero" or (ent or {}).get("form") == "zero-tolerance":
            r["se"] = None
            r["se_reason"] = REASON_STOP if rid == "C4a" else REASON_ZERO
        elif kind in ("natural", "usage"):
            r["se"] = {"value": det["se_G"], "at": se.get("grade"), "units": kind,
                       "source": (ent or {}).get("form", "")}
            r["distance_se"] = (_distance(det.get("value"), det.get("band"), det["se_G"]) if kind == "natural"
                                else (1.0 - det["value"]) / det["se_G"] if det.get("value") is not None and det["se_G"]
                                else None)
        elif kind == "subs":
            subs = []
            for sid, d in sorted((det.get("readings") or {}).items()):
                subs.append({"id": sid, "value": d.get("value"), "band": d.get("band"), "se": d.get("se_G"),
                             "distance_se": _distance(d.get("value"), d.get("band"), d.get("se_G"))})
            r["sub"] = subs
            r["se"] = {"value": None, "at": se.get("grade"), "units": "natural",
                       "source": (ent or {}).get("form", "")}
            dists = [x["distance_se"] for x in subs if x["distance_se"] is not None]
            r["distance_se"] = min(dists) if dists else None
        elif kind in ("R7a-pre", "PH5"):
            r["se"] = None
            r["se_reason"] = REASON_SPECIAL
        if ent is not None and "p_r1h" in ent:
            pc = ent.get("p_r1h")
            if pc is not None and not (0.0 <= pc <= 1.0):
                problems.append(f"{rid}: pass chance {pc!r} is outside [0, 1]")
            r["pass_chance"] = pc
            r["pass_chance_basis"] = (BASIS_OUTSIDE if ent.get("p_r1h") is None else
                                      BASIS_WIDENED if ent.get("band") is not None and ent.get("se_G") is not None
                                      else BASIS_RAW)
        if r.get("gated") and r.get("se") is None and "se_reason" not in r:
            problems.append(f"{rid}: a gated row with neither an se nor a reason")
        rule = next((ruled[n] for n in names if n in ruled), None)
        if rule is not None:
            if not r.get("gated"):
                problems.append(f"{rid}: ruled to pass on review, but the record doesn't gate it")
            elif status != "fail":
                problems.append(f"{rid}: ruled to pass on review, but R1H's status is {status!r}, not 'fail'")
            elif not (str(rule.get("decision") or "").strip() and str(rule.get("reference") or "").strip()):
                problems.append(f"{rid}: ruled to pass on review with no decision or no reference")
            else:
                r["pass_as_read"] = False
                r["pass"] = True
                r["ruled"] = {"basis": RULED_BASIS, "decision": rule["decision"], "reference": rule["reference"]}
    placed = {n for r in rows for n in (r.get("id"), alias.get(r.get("id")), back.get(r.get("id"))) if n}
    unplaced = sorted(k for k in ruled if k not in placed)
    if unplaced:
        problems.append(f"ruled rows that no record row carries: {unplaced}")
    # The joint is the product of the joint's own factors (r1h.py's se_table multiplies every joined row's p_r1h, in the table's
    # order; a gated reading with no joined row, p_r1h null, is outside it).
    product = 1.0
    for ent in se_rows.values():
        if ent.get("p_r1h") is not None:
            product *= ent["p_r1h"]
    joint = se.get("joint_r1h")
    if joint is None or not math.isclose(product, joint, rel_tol=1e-12, abs_tol=0.0):
        problems.append(f"the SE table's joint_r1h {joint!r} is not the product of its rows' pass chances ({product!r})")
    out = dict(block)
    out["rows"] = rows
    gated = [r for r in rows if r.get("gated")]
    out["passed"] = sum(1 for r in gated if r.get("pass") is True)
    out["of"] = len(gated)
    out["all_rows"] = {"passed": sum(1 for r in rows if r.get("pass") is True), "of": len(rows)}
    out["verdict"] = "pass" if gated and out["passed"] == len(gated) else "fail"
    as_read_failing = [r for r in gated if r.get("pass") is not True or r.get("pass_as_read") is False]
    out["verdict_as_read"] = "pass" if gated and not as_read_failing else "fail"
    if any("ruled" in r for r in rows):
        out["ruled"] = sorted(r.get("id") for r in rows if "ruled" in r)
    # The record and the grade it cites must agree, AS READ: R1H's own verdict, and the rows it fails, by name.
    said = str(r1h.get("verdict", ""))
    if "not decidable" in said:
        problems.append(f"R1H's verdict is {said!r}: a record isn't written from an undecided grade")
    else:
        want = said == "passes"
        if (out["verdict_as_read"] == "pass") != want:
            problems.append(f"the block's verdict as read {out['verdict_as_read']!r} isn't R1H's {said!r}")
        def graded(rid):
            return next((n for n in (rid, alias.get(rid), back.get(rid)) if n and n in (r1h.get("rows") or {})), rid)
        ours = sorted(graded(r.get("id")) for r in as_read_failing)
        if ours != sorted(r1h.get("failed") or []):
            problems.append(f"the record's failing gated rows {ours} aren't R1H's {sorted(r1h.get('failed') or [])}")
    out["rule"] = "R1H"
    out["se_rule"] = {"z": z, "family": se.get("m"), "alpha": 0.10, "grade_histories": se.get("grade"),
                      "se_table": se_table}
    out["pass_chance_joint"] = se.get("joint_r1h")
    return out, problems


def public_paths(block: dict) -> dict:
    """A copy of a `long_run` block whose grade paths point into `validation/`.

    Rewrites only a block whose `measured.box` is in `PUBLISHED_GRADES`; any
    other block comes back as it was, because its files are not published
    and a rewritten path would name a file that does not exist.
    """
    boxes = str((block.get("measured") or {}).get("box") or "").split("+")
    folders = {PUBLISHED_GRADES.get(box) for box in boxes}
    if len(folders) != 1 or None in folders:
        return block
    folder = folders.pop()

    def walk(value):
        if isinstance(value, str):
            return _DESIGN_PATH.sub(folder + "/programme/", value)
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        return value

    return walk(block)


def moved_values(was: dict[str, float], now: dict[str, float]) -> list[str]:
    """The names both vectors carry at DIFFERENT values.

    `restamp.py`'s rule, in one place: a name ADDED to `ModelParams` changes
    every record's digest and moves no trajectory, and a name whose VALUE
    moved is a different model wearing the same label. Only the second
    invalidates a measured panel.
    """
    return sorted(k for k in set(was) & set(now) if was[k] != now[k])


def recorded_values(values: dict[str, float]) -> dict[str, float]:
    """The vector a record carries: `to_dict()` less the silent switches.

    A switch in `ModelParams.digest_silent_at_zero()` is left out while it
    is 0.0, the rule the Rust digest follows, because at zero it is the
    model that existed before it was added. So adding one moves no
    record's `coefficients` or `coefficient_digest`. Off zero it is kept.
    A dial in `ModelParams.digest_silent_at_default()` is left out the same
    way while it holds its default.
    """
    import tradefloor  # noqa: PLC0415

    silent = set(tradefloor.ModelParams.digest_silent_at_zero())
    at_default = tradefloor.ModelParams.digest_silent_at_default()
    return {k: v for k, v in values.items()
            if not (k in silent and v == 0.0)
            and not (k in at_default and v == at_default[k])}


def coefficient_digest(values: dict[str, float]) -> str:
    """A citable identity for the coefficient vector itself.

    The fingerprint is a NAME and a preset could in principle be edited
    under it, which is the failure `the_three_presets_are_three_different_
    models` exists to catch on the Rust side. This is the same guard for a
    record: two files claiming one name and disagreeing here is a defect,
    not a matter of interpretation. Taken over `recorded_values`, so a
    silent switch at zero does not enter it.
    """
    values = recorded_values(values)
    body = "\n".join(f"{k}={values[k]!r}" for k in sorted(values))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def mechanism_set(values: dict[str, float]) -> dict[str, dict]:
    """The mechanism set with doses, beside the coefficient vector.

    Additive (schema 1 stays 1): a reader that knows the coefficient
    vector keeps working, and one that knows this field can say which
    mechanisms a preset runs, at which specification and which doses.
    The specification digest comes from `tools/mechanism`, the doses are
    the preset's own coefficients for the mechanism's dials. The preset's
    `fingerprint` is untouched.
    """
    for sub in ("mechanism", "mechanism/mechanisms"):
        path = str(ROOT / "tools" / sub)
        if path not in sys.path:
            sys.path.insert(0, path)
    from emit import shipped

    out = {}
    for mech in shipped():
        out[mech.name] = {
            "spec": mech.digest(),
            "stream": mech.stream,
            "doses": {d.name: values.get(d.name, d.default) for d in mech.dials},
        }
    return out


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8")
    return out.stdout.strip() if out.returncode == 0 else ""


def structure_measured(panel: dict) -> dict:
    """The provenance a structural block carries, in ONE spelling.

    `build` and `write_structure_rows` both produce this block, so both
    stamp it from here. Two spellings would make `record.py --check` report
    drift on every record against the very artefact the block was written
    from -- a field diff that fires on no change at all, which is the
    opposite of what the check is for.
    """
    return {
        "tradefloor_version": _panel_version(panel),
        # The PANEL's commit first, for `build`'s reason: `git rev-parse
        # HEAD` here names the checkout writing the file, which is the
        # measuring one only when the record is written on the box.
        "commit": panel.get("commit") or git("rev-parse", "HEAD") or None,
        "method": panel["method"],
    }


def structure_blocks(panel: dict, name: str) -> dict:
    """The two STRUCTURAL certificates, from the per-seed rows the panel kept.

    NOT A MEASUREMENT. `facts.measure` computes `vix_ar1_debiased` on every
    seed of every run and `preset_panel.py` has retained it per seed, under
    the row's own key beside the certified rows, since the retain repair.
    This reads what is already there and signs it against the tape; the
    engine is not called and no draw schedule is touched.

    EMPTY WHEN THE ARTEFACT DOES NOT CARRY THE ROWS, rather than a block
    built from nothing. Two artefacts cannot: one written before the retain
    repair, and a `--rescore` cell whose per-seed rows were nulled because
    its panel was not the one the committed record was built from. Both are
    honest absences and `carry_structure` keeps the committed block over
    them rather than letting a rebuild delete a measurement -- which is
    defect-26 and the reason `carry_level_protocol` exists one field up.
    """
    from tradefloor import envelope

    cell = panel["presets"][name]
    out = {}
    for field, source in zip(envelope.STRUCTURE_BAR_PANELS,
                             ("per_seed_252", "per_seed_heldout_seeds")):
        rows = cell.get(source)
        if not rows:
            return {}
        out[field] = dict(envelope.certify_structure(rows),
                          measured=structure_measured(panel))
    # The rise block, since 2026-09-21, when the artefact retains the 504
    # rows beside the 252 ones. An artefact written before `per_seed_504`
    # was retained produces no rise block, and `carry_structure` keeps a
    # committed one over that absence.
    rows504 = cell.get("per_seed_504")
    if rows504 and cell.get("per_seed_252"):
        out[envelope.STRUCTURE_RISE_FIELD] = dict(
            envelope.certify_structure_rise(cell["per_seed_252"], rows504),
            measured=structure_measured(panel))
    return out


def carry_structure(record: dict, path: pathlib.Path) -> str:
    """Keep a committed structural block the panel could not rebuild.

    `carry_level_protocol`'s rule on the fourth block. A record is the only
    place a preset's structural verdict is written down, and a rebuild from
    an artefact that does not retain the per-seed rows would delete it in
    silence -- the same shape as the `--panel` regenerations that emptied
    `envelope.CERTIFIED_LEVEL`.

    Carried UNCHECKED against the coefficients, deliberately, and the note
    says so. `level_protocol` can be checked because it stamps the vector it
    ran on; these blocks do not, so what is carried is a verdict measured on
    a build this run cannot identify. That is worth saying out loud and is
    still better than deleting it.
    """
    from tradefloor import envelope

    fields = envelope.STRUCTURE_BAR_PANELS + (envelope.STRUCTURE_RISE_FIELD,)
    if all(record.get(f) for f in fields):
        return ""
    if not path.exists():
        return ""
    was = _committed(path)
    carried = [f for f in fields if was.get(f) and not record.get(f)]
    if not carried:
        return ""
    for field in carried:
        record[field] = was[field]
    return ("carried %d structural block(s) forward UNCHECKED: this panel "
            "retains no per-seed rows to rebuild them from, and they name "
            "no vector, so nothing here can tell whether the preset has "
            "moved under them" % len(carried))


def build(name: str, panel: dict, values: dict[str, float]) -> dict:
    """One preset's record, from the panel that measured it."""
    p = panel["presets"][name]
    measured = {
        # The panel names the version and the box it ran on. A figure without
        # the build that produced it cannot be re-derived, which is the whole
        # reason `RunManifest` exists for runs.
        "tradefloor_version": _panel_version(panel),
        # The panel's own commit first. `git rev-parse HEAD` here names the
        # checkout writing the file, which is the measuring one only when the
        # record is written on the box that measured it.
        "commit": panel.get("commit") or git("rev-parse", "HEAD") or None,
        "workers": panel.get("workers"),
        "wall_seconds": round(panel.get("wall_s", 0.0), 1),
        "method": panel["method"],
    }
    return {
        "schema": SCHEMA,
        "preset": name,
        "fingerprint": name,
        "coefficient_digest": coefficient_digest(values),
        "coefficients": dict(sorted(recorded_values(values).items())),
        "mechanisms": mechanism_set(values),
        "default_since": DEFAULT_SINCE.get(name),
        "measured": measured,
        "panel_252": p["panel_252"],
        "panel_504": p["panel_504"],
        # The mechanism certificate beside the band panel, because "14 of 14
        # in band" answers fidelity alone: on five rows the band contains the
        # reading of a model WITHOUT the mechanism the row is named for. See
        # `envelope.certify`. Additive, so schema 1 stays 1 and a record
        # written before this field existed keeps working.
        "mechanism_252": p["mechanism_252"],
        "mechanism_heldout_seeds": p["mechanism_heldout_seeds"],
        # THE SECOND GATE, BESIDE THE FIRST AND MIXED INTO NONE OF IT.
        # `envelope.CERTIFIED_STRUCTURE`'s row has no band, is in no
        # `in_band` count and in no mechanism count, and is graded here
        # against the real tape's centre by an exact sign test. Simon's
        # ruling is that a structural row goes in a gate of its own rather
        # than into the panel, so it reaches the record under its own two
        # fields. Additive, so schema 1 stays 1, and `**` rather than two
        # literals because an artefact that does not retain the per-seed
        # rows produces NO block here and `carry_structure` keeps the
        # committed one instead of writing a hole.
        **structure_blocks(panel, name),
        "in_band": {
            "252": p["in_band_252"],
            "504": p["in_band_504"],
            "heldout_universe": p["in_band_heldout_universe"],
            "heldout_seeds": p["in_band_heldout_seeds"],
        },
        "misses": {
            "252": p["misses_252"],
            "504": p["misses_504"],
            "heldout_universe": p["misses_heldout_universe"],
            "heldout_seeds": p["misses_heldout_seeds"],
        },
        # THE DENOMINATOR, WHICH `in_band` ABOVE DOES NOT CARRY. A basis does
        # not band every row: until 2026-10-06 `facts.REAL_MARKETS_RULED_504`
        # held thirteen of the fourteen shape rows, because
        # `corr_persistence_acf1` was held out of the ruled band at 504. So
        # pt-v19 under that basis read 14 at 252 and 13 at 504 with NO miss
        # at either -- 13 of 13, not 13 of 14 -- and a bare 13 beside a bare
        # 14 in the same dict reads as one short.
        # `preset_panel._count_in_band` names the rows it could not read and
        # this is where they reach the record; without it the count cannot be
        # told from a failure. Additive, so schema 1 stays 1.
        "unreadable": {
            "252": p.get("unreadable_252"),
            "504": p.get("unreadable_504"),
            "heldout_universe": p.get("unreadable_heldout_universe"),
            "heldout_seeds": p.get("unreadable_heldout_seeds"),
        },
        # THE OTHER HALF OF THE DENOMINATOR, and the other reason a count is
        # not fifteen. `unreadable` is a row the BASIS carries no band for;
        # this is a row the RUN did not read. `crisis_sector_dispersion`
        # needs thirty sessions above the crisis threshold inside its
        # window and a 252-day run of a calm preset holds single figures, so
        # the row is absent on the 252 cells of most presets and reads at
        # 504. Absent is not a miss and not a pass: it is out of the
        # numerator AND out of the denominator, which is
        # `facts.aggregate_panels`'s rule for an empty `fear_gauge_dn3`
        # applied to a row that has a band. Additive, so schema 1 stays 1,
        # and `.get` so a record rebuilt from an artefact written before the
        # row carries null rather than failing.
        "absent": {
            "252": p.get("absent_252"),
            "504": p.get("absent_504"),
            "heldout_universe": p.get("absent_heldout_universe"),
            "heldout_seeds": p.get("absent_heldout_seeds"),
        },
        # AND WHY, PER CELL, because "absent" with no count is
        # indistinguishable from a run that stopped measuring the row. Per
        # absence-capable row: how many of the cell's thirty seeds read it,
        # how many there were, the aggregate over the ones that did (null
        # when none did), the estimator by name, and the library's own
        # sentences about the refusals. `preset_panel._absence` builds it
        # from the same per-seed panels the median comes from.
        "dispersion": p.get("dispersion"),
        "crisis_lever": {
            "ratio": p["crisis_lever"],
            "vol_at_vix_5": p["vol_at_vix_5"],
            "vol_at_vix_65": p["vol_at_vix_65"],
            "real": panel["method"].get("real_crisis_lever"),
        },
    }


def carry_pooled(record: dict, was: dict | None) -> str:
    """Carry `level_protocol["pooled"]` onto a level block `--level-rows` rewrote.

    THE SAME DEFECT AS `carry_level_protocol`, ONE FIELD DOWN. `pooled` is the
    360-seed read of `facts.LEVEL_POOL` that the one-year table publishes for
    `index_tail_dn3_pct` and `index_drift_pct`, written by
    `tools/presets/level_pool.py` and not by the thirty-seed level run this
    mode writes from. Rebuilding the block from that run alone would delete
    it, and `envelope_tables.py` would then publish the thirty-seed readings
    under the same names.

    So it is carried while the preset has not moved: the block stamps the
    record's coefficient digest it was measured against, and a block whose
    digest is the record's is still a measurement of this preset. One whose
    digest differs describes a different vector and is DROPPED, loudly, with
    the tool that replaces it named. A block written before the stamp is
    carried and said to be unchecked.
    """
    if not was:
        return ""
    stamped = was.get("coefficient_digest")
    if stamped is not None and stamped != record["coefficient_digest"]:
        return ("DROPPED level_protocol.pooled: it was measured on "
                "coefficient digest %s and %s's record is now %s. Re-measure "
                "with tools/presets/level_pool.py measure, then record."
                % (stamped[:12], record["preset"],
                   record["coefficient_digest"][:12]))
    lp = record["level_protocol"]
    out = {}
    for k, v in lp.items():
        out[k] = v
        if k == "certified_crisis":
            out["pooled"] = was
    out.setdefault("pooled", was)
    record["level_protocol"] = out
    return ("carried level_protocol.pooled forward"
            + ("" if stamped is not None else
               " UNCHECKED: it was written before the block stamped the "
               "coefficient digest it was measured on"))


def carry_level_protocol(record: dict, path: pathlib.Path) -> str:
    """Carry an existing `level_protocol` block onto a rebuilt record.

    THE BLOCK CANNOT BE REBUILT HERE AND MUST NOT BE DROPPED HERE. `build`
    assembles a record from a panel measured with the roster HELD at
    `Universe.random(40, seed=111)`, and `level_protocol` is measured on
    `facts.LEVEL_PROTOCOL`, where the roster varies with the seed -- a
    different run on a different protocol. A fresh `--panel` therefore
    returns a dict with no such key, and writing it over the committed file
    silently deletes a thirty-seed measurement that cost a box.

    That is not hypothetical. pt-v18's block went at d4cfe22 and pt-v19's at
    31ef261, both of them `--panel` regenerations by somebody fixing
    something else, and the result was defect-26: `envelope.CERTIFIED_LEVEL`
    and `CERTIFIED_CRISIS` left with nothing measured behind them,
    `envelope_tables.py` refusing to run, and the published level rows
    frozen on a preset that no longer existed.

    So the block is carried, and carrying it is only honest while the
    preset's coefficient VALUES have not moved. If they have, the block
    describes a different model and is dropped -- LOUDLY, naming the tool
    that replaces it, which is the difference between this and what
    happened.
    """
    if not path.exists():
        return ""
    was = _committed(path).get("level_protocol")
    if not was:
        return ""
    stamped = was.get("coefficients")
    if stamped is None:
        record["level_protocol"] = was
        return ("carried level_protocol forward UNCHECKED: it was written "
                "before the block stamped the vector it ran on, so nothing "
                "here can tell whether the preset has moved under it")
    changed = moved_values(stamped, record["coefficients"])
    if changed:
        return ("DROPPED level_protocol: %d coefficient(s) moved since it was "
                "measured (%s), so it describes a different %s. Re-measure "
                "with tools/presets/level_panel.py and level_rows.py, then "
                "record.py --level-rows."
                % (len(changed), ", ".join(changed[:6]), record["preset"]))
    record["level_protocol"] = was
    added = sorted(set(record["coefficients"]) - set(stamped))
    return ("carried level_protocol forward"
            + ("; +%d dial(s) added inert since (%s)" % (len(added), ", ".join(added))
               if added else ""))


def carry_long_run(record: dict, path: pathlib.Path) -> str:
    """Carry an existing `long_run` block onto a rebuilt record.

    `carry_level_protocol`'s rule on the long-run verdict, which `--panel`
    cannot rebuild either: it comes from thirty 21-year histories, the 2008
    and 2020 replays and the headline edge, graded by `criteria.py` (pt-v20's
    grade is published under `validation/pt-v20/`), and it reaches a record
    through `--long-run` or not at all. Carried while the preset's
    coefficient VALUES have not moved since the verdict was written (a name
    added inert does not invalidate it); dropped loudly when they have.
    """
    if not path.exists():
        return ""
    was = _committed(path).get("long_run")
    if not was:
        return ""
    changed = moved_values(was.get("coefficients") or {}, record["coefficients"])
    if changed:
        return ("; DROPPED long_run: %d coefficient(s) moved since the verdict "
                "(%s). Re-run the long-run instrument and criteria.py, then "
                "record.py --long-run." % (len(changed), ", ".join(changed[:6])))
    record["long_run"] = was
    return "; carried long_run forward"


def mechanism_bar(fresh: dict, committed: dict | None) -> dict:
    """`envelope.record_bar`, with the FIRST LAY-DOWN named as its own case.

    The bar is a SUBSET rule -- no mechanism a record shows may go unshown --
    and a preset with no committed record has laid down no set to be a subset
    of. `envelope.mechanism_bar` refuses that, correctly, because a ship bar
    that passed an absence would be reporting one as a result. The tool that
    WRITES the first record is the one place where it is not a refusal, and
    it is separated here rather than inside the library so that the exception
    sits where it applies and cannot be inherited by a reader of the rule.
    """
    from tradefloor import envelope

    # A record committed before its grade carries no certificate either: its
    # blocks are slots, which `_committed` leaves out.
    if committed is None or not any(
            committed.get(f) for f in ("mechanism_252", "mechanism_heldout_seeds")):
        return {"passed": True, "first": True, "lost": [], "absent": [],
                "reason": "no committed record: this run LAYS ONE DOWN, and "
                          "a first measurement cannot regress against itself"}
    return dict(envelope.record_bar(fresh, committed), first=False)


def structure_bar(fresh: dict, committed: dict | None) -> dict:
    """`envelope.structure_record_bar`, with the FIRST LAY-DOWN named.

    `mechanism_bar`'s exception, on the fourth block and for the same
    reason. The bar is a SUBSET rule -- no structural row a record passes
    may go refused -- and a preset with no committed structural certificate
    has laid down no set to be a subset of. `envelope.structure_bar` refuses
    that, correctly. The tool that WRITES the first record is the one place
    where it is not a refusal, and it is separated here rather than inside
    the library so the exception sits where it applies.

    THIS EXCEPTION IS DOING REAL WORK TODAY AND WILL NOT BE AGAIN. No
    preset has ever carried a structural certificate, so the first
    `--structure-rows` run takes this branch on all eighteen -- including
    pt-v19, which lays down REFUSED on both panels and ships. Every run
    after that is read against what was laid down.
    """
    from tradefloor import envelope

    if committed is None or not any(
            committed.get(f) for f in envelope.STRUCTURE_BAR_PANELS):
        return {"passed": True, "first": True, "lost": [], "absent": [],
                "reason": "no committed structural certificate: this run "
                          "LAYS ONE DOWN, and a first measurement cannot "
                          "regress against itself"}
    return dict(envelope.structure_record_bar(fresh, committed), first=False)


#: WHAT THE TWO BARS ABOVE MAY DO AT A WRITE, since the owner's ruling of
#: 2026-09-23 (`validation/pt-v20/programme/longrun/CRITERIA.md`): the pass
#: bar for a preset is the fifteen long-run criteria and every ruled band,
#: and "the certification's VIX persistence rows, the mechanism certificate
#: ... are reported and investigated but do not gate ... These stay on the record and a regression in them is investigated;
#: they do not by themselves stop a preset."
#:
#: Until that ruling the write paths REFUSED a certificate that showed less
#: than the one on disk, and the way past it was to retire the committed
#: record on purpose -- which the record boxes of the third, fourth and fifth
#: compositions all did. That refusal gated a preset on exactly what the
#: ruling says does not gate, and the retirement it forced erased the
#: comparison the refusal existed to keep. So a write now GOES THROUGH, says
#: so loudly on stderr, and carries the regression on the record it writes,
#: under `REGRESSION_FIELD`: per certificate, the rows lost or gone absent,
#: the bar's reason, and the record it was read against. The bars themselves
#: are unchanged, `--check` still lists a loss as a difference, and the
#: other refusals at a write (moved coefficients, an unnamed band count)
#: are about the record's integrity rather than the preset's quality and
#: stand.
PASS_BAR_RULING = ("ruling-the-pass-bar-is-what-a-user-would-notice-"
                   "programme-longrun-criteria")
REGRESSION_FIELD = "reported_regression"


def note_regression(record: dict, have: dict | None, **bars: dict) -> list[str]:
    """Stamp `record` with the certificates that regressed against `have`.

    `bars` maps a certificate name ("mechanism", "structure") to the bar's
    verdict on this write. A certificate whose bar FAILED gets an entry
    naming what went and the record it was read against; one whose bar
    passed has any earlier entry removed, because the entry describes the
    certificate against the one it replaced and that is no longer the
    comparison. Returns the stderr lines, empty when nothing regressed.
    """
    block = dict(record.get(REGRESSION_FIELD) or {})
    block.pop("ruling", None)
    lines: list[str] = []
    against = {
        "commit": ((have or {}).get("measured") or {}).get("commit"),
        "coefficient_digest": (have or {}).get("coefficient_digest"),
    }
    for name, bar in bars.items():
        if bar is None or bar.get("passed", True):
            block.pop(name, None)
            continue
        block[name] = {"lost": list(bar.get("lost") or []),
                       "absent": list(bar.get("absent") or []),
                       "reason": bar["reason"], "against": against}
        lines.append(f"REGRESSION, REPORTED AND NOT GATED ({PASS_BAR_RULING}): "
                     f"the {name} certificate shows less than the record it "
                     f"replaces. {bar['reason']}. Written, with the loss "
                     f"carried under `{REGRESSION_FIELD}`; investigate it")
    if block:
        record[REGRESSION_FIELD] = dict(block, ruling=PASS_BAR_RULING)
    else:
        record.pop(REGRESSION_FIELD, None)
    return lines


def count_block_gradings(block: dict) -> dict[str, dict]:
    """One count block's published count, recomputed at every basis.

    MEASURED, NOT ASSERTED, and that distinction is the whole of this
    function. The block retains in `centre` the median it graded for each of
    the fourteen shape rows, so the count it published can be recomputed
    against each band table the library knows and compared with what the
    block says. A basis that reproduces the published count is a candidate
    for the ruler this block was read against; one that does not is ruled
    out. Nothing is stamped here that does not re-derive from the block's own
    retained numbers.

    Desk cost: fourteen band lookups per basis, no panel, no box. The level
    block was thought to need a re-measurement to be re-scored because the
    per-seed panels behind it were never retained -- they were not, and they
    are not needed, because the aggregate it graded is the thing `centre`
    keeps.
    """
    from tradefloor import envelope

    centre = block.get("centre") or {}
    published = (block.get("counts") or {}).get("in_band")
    days = block.get("horizon_days")
    panel = {row: c["median"] for row, c in centre.items()
             if c.get("median") is not None}
    if not panel or published is None or not days:
        return {}
    out = {}
    for basis in sorted(envelope.RULERS_BY_BASIS):
        try:
            s = envelope.score(panel, horizon_days=days, basis=basis)
        except Exception:                      # a basis this horizon has no table for
            continue
        out[basis] = {
            "in_band": s["shape_in_band"], "of": s["shape_of"],
            "ruler": s["ruler"], "basis_detail": s["basis_detail"],
            "reproduces": s["shape_in_band"] == published,
        }
    return out


def stamp_band_ruler(block: dict, label: str) -> str:
    """Name the ruler one count block was graded by, and add the bar's.

    THE DEFECT THIS CLOSES. `level_protocol.certification` publishes its own
    `in_band`, its own `at_centre`, eleven mechanism row verdicts and a tail
    verdict, and it names no band anywhere -- not a basis, not even a symbol.
    The top-level `in_band` beside it is regraded on every `--panel` run at
    whatever `--band-basis` the panel was measured at. Regenerate pt-v19 at
    the basis the ship bar is ruled against and the file publishes
    `in_band["252"] = 14` from one path and `level_protocol...in_band = 13`
    from the other, in the same file, with nothing saying they are counts of
    different things. They are: a different roster, thirty different seeds,
    and now a different ruler.

    So the block is made to say which. `counts.protocol` names the roster
    protocol, `counts.band_basis` and `counts.basis` name the ruler the
    published count re-derives at, and `counts.in_band_ruled` carries the
    same panel against the band the bar is scored at, stamped
    `counts.basis_ruled`. Two counts that no longer collide: at the bar's own
    basis they agree with the top-level count, and where they differ the
    field names say why.

    REFUSES rather than guessing. If the published count reproduces at no
    basis the library knows, the block was graded by something not on the
    shelf and this says so instead of stamping a ruler onto it. If it
    reproduces at several -- which is the ordinary case for a preset in band
    everywhere -- no single ruler is claimed; the candidates are listed, and
    that the count does not move between them is a stronger statement than
    picking one.
    """
    from tradefloor import envelope

    counts = block.get("counts")
    if not isinstance(counts, dict) or counts.get("in_band") is None:
        return ""
    if counts.get("basis") and counts.get("basis_ruled"):
        return ""                # written by a certify that already stamps
    graded = count_block_gradings(block)
    if not graded:
        return ("; %s counts NOT STAMPED: the block retains no graded "
                "medians, so the ruler behind its count cannot be re-derived "
                "and must not be guessed" % label)
    repro = sorted(b for b, v in graded.items() if v["reproduces"])
    if not repro:
        return ("; %s counts NOT STAMPED: in_band %s of %s reproduces at none "
                "of %s (%s), so it was graded by a table this build does not "
                "carry"
                % (label, counts["in_band"], counts.get("in_band_of"),
                   ", ".join(sorted(graded)),
                   "; ".join("%s gives %d" % (b, graded[b]["in_band"])
                             for b in sorted(graded))))
    counts["protocol"] = _PROTOCOL_OF.get(label, label)
    if len(repro) == 1:
        counts["band_basis"] = repro[0]
        counts["basis"] = graded[repro[0]]["basis_detail"]
    else:
        counts["band_basis"] = None
        counts["band_basis_candidates"] = repro
        counts["basis"] = {
            "note": "this count is %d of %s at every basis this build carries "
                    "(%s), so no one ruler is claimed for it"
                    % (counts["in_band"], counts.get("in_band_of"),
                       ", ".join(repro)),
        }
    bar = envelope.BAR_BAND_BASIS
    if bar in graded:
        counts["in_band_ruled"] = graded[bar]["in_band"]
        counts["in_band_ruled_of"] = graded[bar]["of"]
        counts["basis_ruled"] = graded[bar]["basis_detail"]
    return ("; %s counts stamped %s, and the bar's basis %r reads %s of %s on "
            "the same medians"
            % (label, "/".join(repro), bar,
               counts.get("in_band_ruled"), counts.get("in_band_ruled_of")))


#: Every place a committed record publishes a band-derived `in_band` count,
#: and what a reader has to be able to tell them apart by. Three blocks, three
#: rosters or seed sets, and until 2026-09-15 none of them named a ruler.
_COUNT_BLOCKS = (
    ("mechanism_252", ("mechanism_252",)),
    ("mechanism_heldout_seeds", ("mechanism_heldout_seeds",)),
    ("level_protocol.certification", ("level_protocol", "certification")),
)

#: The run behind each count, in one line, because the ruler is only half of
#: what tells two of these counts apart. `mechanism_252` and
#: `level_protocol.certification` are both 252-day thirty-seed counts and they
#: are of different rosters; naming only the band would leave a reader
#: thinking a difference between them was a disagreement.
_PROTOCOL_OF = {
    "mechanism_252": "the certified roster held at Universe.random(40, "
                     "seed=111), training seeds",
    "mechanism_heldout_seeds": "the certified roster held at Universe.random("
                               "40, seed=111), held-out seeds",
    "level_protocol.certification": "facts.LEVEL_PROTOCOL, roster varying "
                                    "with the seed",
}


def stamp_band_rulers(record: dict) -> str:
    """Every band-derived count block in the record, made to name its ruler."""
    note = ""
    for label, path in _COUNT_BLOCKS:
        block = record
        for key in path:
            block = (block or {}).get(key) or {}
        if isinstance(block, dict) and block:
            note += stamp_band_ruler(block, label)
    return note


def unnamed_band_counts(record: dict) -> list[str]:
    """Band-derived counts in this record that name no ruler.

    A record publishes four of them and they are counts of different things:
    `in_band` on the held roster at two horizons and two seed sets, and
    `level_protocol.certification.counts.in_band` on the varying-roster
    protocol. Two of those can disagree honestly. What they may not do is
    disagree in silence, which is what happens when the ruler is a symbol in
    one place and absent in the other.
    """
    bad = []
    method = (record.get("measured") or {}).get("method") or {}
    if not method.get("band_basis"):
        bad.append("measured.method names no band_basis, so the top-level "
                   "in_band and misses say nothing about which table graded "
                   "them")
    for label, path in _COUNT_BLOCKS:
        block = record
        for key in path:
            block = (block or {}).get(key) or {}
        counts = block.get("counts") or {}
        if counts.get("in_band") is None:
            continue
        if counts.get("basis") or counts.get("band_basis_candidates"):
            continue
        bad.append("%s publishes in_band %s of %s and names no basis, so a "
                   "reader cannot tell it from the top-level count beside it"
                   % (label, counts.get("in_band"), counts.get("in_band_of")))
    return bad


def place_level_protocol(record: dict) -> dict:
    """`level_protocol` after the mechanism blocks, wherever it was set.

    One spelling of the field order, so a record written by `--panel` and one
    written by `--level-rows` cannot end up with the same fields in two
    different orders and a diff that reads as a change.
    """
    if "level_protocol" not in record:
        return record
    ordered = {}
    for key, value in record.items():
        if key == "level_protocol":
            continue
        ordered[key] = value
        if key == "mechanism_heldout_seeds":
            ordered["level_protocol"] = record["level_protocol"]
    if "level_protocol" not in ordered:      # a record written before that field
        ordered["level_protocol"] = record["level_protocol"]
    return ordered


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--panel", required=False,
                    help="a preset_panel.py artefact")
    ap.add_argument("--check", action="store_true",
                    help="compare against the committed records and report "
                         "every difference, writing nothing")
    ap.add_argument("--mechanisms", action="store_true",
                    help="rewrite only the mechanism set of every committed "
                         "record from the build's coefficients; no panel needed")
    ap.add_argument("--mechanism-gate", metavar="PANEL",
                    help="write ONLY the mechanism certificate onto the "
                         "committed records the given panel names, leaving "
                         "every other field byte for byte as it is. For the "
                         "case this field was added in: the certificate is a "
                         "new measurement on a protocol whose per-seed panels "
                         "nobody kept before, and re-deriving `panel_252` "
                         "from a fresh run at the same time would silently "
                         "fold in every model and roster change since the "
                         "record was written")
    ap.add_argument("--structure-rows", metavar="PANEL",
                    help="write ONLY the two CERTIFIED_STRUCTURE blocks onto "
                         "the committed records the given preset_panel.py "
                         "artefact names, leaving every other field -- "
                         "panel_252 included -- byte for byte as it is. The "
                         "structural row has no band and is graded against "
                         "the real tape's centre by an exact sign test, so "
                         "it reaches a record through here or not at all. "
                         "Nothing is measured: the per-seed readings are "
                         "already retained in the artefact")
    ap.add_argument("--level-rows", metavar="ROWS",
                    help="write ONLY the LEVEL_PROTOCOL block onto the record "
                         "the given level_rows.py artefact names. "
                         "envelope.CERTIFIED_LEVEL and CERTIFIED_CRISIS are "
                         "certified on a protocol no panel measures, so they "
                         "reach a record through here or not at all")
    ap.add_argument("--long-run", metavar="VERDICT",
                    help="write ONLY the long_run block onto the record the "
                         "verdict names: the adopted long-run pass bar "
                         "(validation/pt-v20/programme/longrun/CRITERIA.md) "
                         "as graded by criteria.py --verdict "
                         "on thirty 21-year histories, the 2008 and 2020 "
                         "replays, the headline edge and the one-year "
                         "table. Refused unless the long run measured the "
                         "preset BY NAME. A verdict from a box in "
                         "PUBLISHED_GRADES has its paths rewritten under "
                         "validation/")
    ap.add_argument("--r1h", metavar="R1H_VERDICT",
                    help="with --long-run: the grade's R1H verdict (r1h.py "
                         "verdict, with its `detail`), whose status gates each "
                         "row; needs --se")
    ap.add_argument("--se", metavar="SE_TABLE",
                    help="with --long-run and --r1h: the grade's SE table "
                         "(r1h.py se). Each row gets its se, distance in se "
                         "and pass chance (docs: the record's `se_rule`)")
    ap.add_argument("--alias", metavar="ROW=ID", action="append", default=[],
                    help="with --r1h: a row the grade read under another id, "
                         "as grade_r1h.sh's --alias (DV1=DV1c)")
    ap.add_argument("--default-since", action="store_true",
                    help="rewrite only `default_since` on every committed "
                         "record from the DEFAULT_SINCE table; no panel "
                         "needed. For the release that moves the default")
    ap.add_argument("--coefficients", action="store_true",
                    help="rewrite only the coefficient vector and its digest "
                         "on every committed record, from the build; no panel "
                         "needed. For an era that ADDS a dial, where every "
                         "preset gains the new name at its inert default and "
                         "no measurement has changed")
    args = ap.parse_args()
    if args.mechanism_gate:
        return write_mechanism_gate(args.mechanism_gate)
    if args.structure_rows:
        return write_structure_rows(args.structure_rows)
    if args.level_rows:
        return write_level_protocol(args.level_rows)
    if args.long_run:
        if bool(args.r1h) != bool(args.se):
            print("REFUSED: --r1h and --se go together", file=sys.stderr)
            return 1
        return write_long_run(args.long_run, r1h_path=args.r1h, se_path=args.se,
                              alias=dict(a.split("=", 1) for a in args.alias))
    if args.default_since:
        return write_default_since()
    if args.mechanisms:
        return write_mechanisms()
    if args.coefficients:
        return write_coefficients()

    import tradefloor

    if args.panel is None:
        ap.error("--panel is required unless --mechanisms is given")
    panel = json.loads(pathlib.Path(args.panel).read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)

    drift = []
    for name in sorted(panel["presets"]):
        values = tradefloor.ModelParams.from_preset(name).to_dict()
        record = build(name, panel, values)
        path = OUT / f"{name}.json"
        note = carry_level_protocol(record, path)
        note += carry_structure(record, path)
        note += carry_long_run(record, path)
        note += carry_slots(record, path)
        # After the carry, whichever way the carry went: a block carried
        # UNCHECKED needs the ruler named just as much as a checked one, and
        # more, since nothing else about it has been verified.
        note += stamp_band_rulers(record)
        record = place_level_protocol(record)
        if args.check:
            if not path.exists():
                drift.append(f"{path.name} is missing")
            else:
                have = _committed(path)
                # THE SUBSET BAR, BEFORE THE FIELD DIFF AND NOT INSTEAD OF
                # IT. A `differs` line says the block moved and says nothing
                # about WHICH WAY: a preset that gained a mechanism and one
                # that lost `leverage_effect` read the same there, and at an
                # unchanged count of nine of ten the field diff is the only
                # thing that fires at all. `envelope.record_bar` names the
                # rows and the panel, so a loss cannot be read as drift.
                bar = mechanism_bar(record, have)
                if not bar["passed"]:
                    drift.append(f"{path.name}: MECHANISM LOST -- "
                                 + bar["reason"])
                # AND THE SECOND GATE, read the same way and reported
                # apart. A structural row is not in the mechanism count and
                # its loss is not a mechanism loss, so it gets its own line
                # naming the row and the panel it went on.
                sbar = structure_bar(record, have)
                if not sbar["passed"]:
                    drift.append(f"{path.name}: STRUCTURAL ROW LOST -- "
                                 + sbar["reason"])
                # The measurement block carries a commit and a wall time, so
                # comparing it would report drift on every re-run. What has
                # to agree is the SCIENCE.
                for field in ("coefficient_digest", "mechanisms", "panel_252",
                              "panel_504", "in_band", "misses", "crisis_lever",
                              # The denominator is science, not bookkeeping: a
                              # count of 13 means one thing beside an empty
                              # `unreadable` and another beside a named row.
                              "unreadable",
                              # Both new fields are science by the same
                              # argument: a 14 beside an empty `absent` and
                              # a 14 beside a named one are different
                              # claims, and a `dispersion` block that moved
                              # from "read on 6 of 30 seeds" to "read on 0"
                              # is the row going quiet. A field absent from
                              # this list is a field `--check` reports
                              # nothing about.
                              "absent", "dispersion",
                              "mechanism_252", "mechanism_heldout_seeds",
                              # THE FOURTH BLOCK, NAMED HERE OR UNAUDITED.
                              # A field absent from this list is a field
                              # `--check` reports nothing about: it could
                              # move, or go, on every record and the tool
                              # would print "0 differences". The mechanism
                              # blocks were named here the day they landed
                              # and these are named here the day they land.
                              "structure_252", "structure_heldout_seeds",
                              "structure_rise",
                              # A block this run would DROP is drift and the
                              # loudest kind: it is a measurement about to be
                              # deleted by a tool that cannot remake it.
                              "level_protocol",
                              # The long-run verdict: carried, never rebuilt
                              # here, so a run that would drop it is drift.
                              "long_run"):
                    if have.get(field) != record.get(field):
                        drift.append(f"{path.name}: {field} differs")
        else:
            # THE SAME BARS ON THE WRITE SIDE, because `--check` is advisory
            # and this is the path that overwrites a measurement. A record
            # is the only place a preset's mechanism set is written down, so
            # a run that loses `leverage_effect` and writes it without a
            # trace destroys the evidence that it did. Since the owner's
            # ruling of 2026-09-23 the loss is REPORTED rather than refused
            # (see `PASS_BAR_RULING`): the record is written and carries it.
            have = _committed(path) if path.exists() else None
            # THE SECOND GATE beside it. `--panel` rebuilds both blocks from
            # the artefact's per-seed rows, so this path is the one that can
            # overwrite a PASS with a REFUSED.
            for line in note_regression(
                    record, have, mechanism=mechanism_bar(record, have),
                    structure=structure_bar(record, have)):
                print(f"{path.name}: {line}", file=sys.stderr)
            # THE LAST GATE BEFORE TWO COUNTS GO INTO ONE FILE. A record's
            # top-level `in_band` is regraded here at the panel's basis while
            # `level_protocol` is carried forward from a run at whichever
            # basis was live when it was measured. Writing both without
            # naming either is how pt-v19 would have shipped a 14 and a 13 of
            # the same-looking quantity, and the sweep that found it refused
            # to write the eighteen records rather than do that. The refusal
            # belongs here, at the write, where it can be answered.
            unnamed = unnamed_band_counts(record)
            if unnamed:
                print(f"REFUSED: {path.name} would publish "
                      f"{len(unnamed)} band-derived count(s) with no ruler "
                      f"named: " + "; ".join(unnamed)
                      + ". Re-measure or re-stamp the block rather than "
                        "writing a count nobody can attribute",
                      file=sys.stderr)
                drift.append(f"{path.name}: {len(unnamed)} unnamed band count(s)")
                continue
            text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"  wrote {_shown(path)}"
                  + (f"  ({note})" if note else ""))

    if args.check:
        for d in drift:
            print(f"  {d}")
        print(f"{len(drift)} differences")
        return 1 if drift else 0
    # A refusal in the write path leaves `drift` non-empty, and a run that
    # refused to write a record must not exit 0. The other records are still
    # written: the fault is per record and stopping at the first one leaves
    # the rest stale for a reason that has nothing to do with them, which is
    # the lesson `write_coefficients` already learned.
    return 1 if drift else 0


def write_coefficients() -> int:
    """Rewrite the coefficient vector and its digest, and nothing else.

    Adding a settable parameter changes the SHAPE of every preset's
    coefficient vector, because the digest is taken over the whole of
    `settable_names()`. Every record therefore goes stale at once, on a
    field that has nothing to do with what the preset was measured to do,
    and `--panel` would demand a fresh measurement to fix a bookkeeping
    change.

    So this touches two fields and leaves the measured blocks byte for
    byte as they are. What it must NOT be used for is a preset whose
    coefficients actually moved: that is a new preset, and a new preset
    needs the panel.

    A REFUSAL SKIPS ONE RECORD AND DOES NOT ABORT THE RUN, which it used to.
    The refusal is per record and the bookkeeping change is global, so
    stopping at the first one left the records after it in the sort order
    stale for a reason that had nothing to do with them -- half a rewrite,
    which is worse than either end of it. The run still fails (this returns
    1) and the refused record is still not written; what changed is that the
    other seventeen are not collateral. This bit on 2026-09-11, when
    `crash_amplifier_conditional_sigma` was added while `pt-v19.json` was
    deliberately un-regenerated for `vix_target_shock_cap`.
    """
    import tradefloor

    refused = []
    for path in sorted(OUT.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        # `to_dict()` whole, exactly as `build` passes it, `name` included:
        # the committed digest was taken over that dict and filtering any
        # key here would move the digest for a second, invisible reason.
        values = tradefloor.ModelParams.from_preset(record["preset"]).to_dict()
        before = record["coefficients"]
        moved = sorted(k for k in set(before) & set(values)
                       if before[k] != values[k])
        if moved:
            print(f"  REFUSED {path.name}: {len(moved)} existing coefficient(s) "
                  f"moved, which is a new preset and needs --panel: {moved}")
            refused.append(path.name)
            continue
        record["coefficient_digest"] = coefficient_digest(values)
        record["coefficients"] = dict(sorted(recorded_values(values).items()))
        text = json.dumps(record, indent=2, ensure_ascii=False) + chr(10)
        path.write_text(text, encoding="utf-8", newline=chr(10))
        added = sorted(set(values) - set(before))
        print(f"  wrote {_shown(path)}"
              + (f"  (+{', '.join(added)})" if added else ""))
    if refused:
        print(f"{len(refused)} record(s) not written: {', '.join(refused)}")
        return 1
    return 0


def write_mechanism_gate(panel_path: str) -> int:
    """Set the mechanism certificate on every record the panel names.

    Two fields and nothing else. A preset's `panel_252` was measured on the
    build and the roster generator of its own day, and the certificate is
    measured today: writing both from one run would move the published band
    figures for a reason that has nothing to do with the mechanism question,
    which is the drift this whole file exists to stop. So the certificate
    carries its OWN provenance -- the commit, the version and the method that
    produced it -- and a reader can see that the two blocks were measured on
    different builds because each says which.
    """
    panel = json.loads(pathlib.Path(panel_path).read_text(encoding="utf-8"))
    measured = {
        "tradefloor_version": _panel_version(panel),
        "commit": git("rev-parse", "HEAD") or None,
        "method": panel["method"],
    }
    written = 0
    regressed = 0
    for name in sorted(panel["presets"]):
        path = OUT / f"{name}.json"
        if not path.exists():
            print(f"  skipped {name}: no committed record to write onto")
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        p = panel["presets"][name]
        # THE BAR, READ BEFORE THE BLOCKS ARE REPLACED. This mode's whole job
        # is to write a fresh certificate over a committed one, so it is the
        # shortest path in the tool from a lost mechanism to a record that
        # says the mechanism was never there. Refused per preset until the
        # owner's ruling of 2026-09-23; REPORTED since (`PASS_BAR_RULING`):
        # the certificate is written and the record carries the loss.
        bar = mechanism_bar(p, _committed(path))
        for line in note_regression(record, _committed(path), mechanism=bar):
            print(f"  {name}: {line}", file=sys.stderr)
            regressed += 1
        for field in ("mechanism_252", "mechanism_heldout_seeds"):
            block = dict(p[field])
            block["measured"] = measured
            record[field] = block
        ordered = {}
        for key, value in record.items():
            if key in ("mechanism_252", "mechanism_heldout_seeds"):
                continue
            ordered[key] = value
            if key == "panel_504":
                ordered["mechanism_252"] = record["mechanism_252"]
                ordered["mechanism_heldout_seeds"] = \
                    record["mechanism_heldout_seeds"]
        ordered = place_level_protocol(ordered)
        path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
        counts = record["mechanism_252"]["counts"]
        print(f"  wrote {_shown(path)}  mechanism shown "
              f"{counts['mechanism_shown']} of {counts['mechanism_of']}"
              + (f", REVERSED {record['mechanism_252']['reversed']}"
                 if record["mechanism_252"]["reversed"] else ""))
        # The bar's own verdict beside the count it is taken on, so a run
        # that PASSED says so in the same place a run that refused says why.
        # A gate that is only visible when it fires is a gate a reader has
        # no reason to believe is running.
        from tradefloor import envelope
        print("  " + envelope.mechanism_bar_line(bar).strip())
        written += 1
    # Reported, not refused, since the owner's ruling of 2026-09-23: the
    # count is printed so a run that wrote a regression cannot read as a
    # clean one, and the exit is the write's.
    if regressed:
        print(f"  {regressed} preset(s) REGRESSED and were written with the "
              f"loss on the record: a committed certificate showed a "
              f"mechanism this panel does not", file=sys.stderr)
    return 0 if written else 1


def write_structure_rows(panel_path: str) -> int:
    """Set the two structural certificates on every record the panel names.

    Two fields and nothing else, for `write_mechanism_gate`'s reason word
    for word: a preset's `panel_252` was measured on the build and the
    roster generator of its own day, and this certificate is measured today.
    Writing both from one run would move the published band figures for a
    reason that has nothing to do with the structural question. So the
    blocks carry their OWN provenance and a reader can see the two were
    taken on different builds because each says which.

    THE ROW IS NOT MEASURED HERE AND NOT MEASURED ANYWHERE FOR THIS.
    `vix_ar1_debiased` is computed on every seed of every run and retained
    per seed in the artefact; `structure_blocks` reads those readings and
    signs them against `facts.REAL_VIX_AR1`. The engine is not called.

    THE BAR, READ BEFORE THE BLOCKS ARE REPLACED, per preset rather than per
    run. It refused a regression until the owner's ruling of 2026-09-23 and
    reports it since (`PASS_BAR_RULING`): the record is written and carries
    the loss under `REGRESSION_FIELD`. On the first run
    of this mode every preset takes the first-lay-down branch, because none
    has ever carried the block.
    """
    panel = json.loads(pathlib.Path(panel_path).read_text(encoding="utf-8"))
    from tradefloor import envelope

    written = 0
    regressed = 0
    skipped = 0
    for name in sorted(panel["presets"]):
        path = OUT / f"{name}.json"
        if not path.exists():
            print(f"  skipped {name}: no committed record to write onto")
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        blocks = structure_blocks(panel, name)
        if not blocks:
            # Stated, never guessed, and never written as an empty block: an
            # artefact that does not retain the per-seed rows cannot produce
            # this certificate, and a record left without one is refused by
            # the bar rather than passed by it.
            print(f"  skipped {name}: this artefact retains no per-seed rows "
                  f"for {', '.join(envelope.CERTIFIED_STRUCTURE)}, so there "
                  f"is nothing to sign against the tape")
            skipped += 1
            continue
        # Refused per preset until the owner's ruling of 2026-09-23;
        # REPORTED since (`PASS_BAR_RULING`): written, with the loss carried.
        bar = structure_bar(blocks, record)
        for line in note_regression(record, dict(record), structure=bar):
            print(f"  {name}: {line}", file=sys.stderr)
            regressed += 1
        record.update(blocks)
        ordered = {}
        for key, value in record.items():
            if key in envelope.STRUCTURE_BAR_PANELS:
                continue
            ordered[key] = value
            if key == "mechanism_heldout_seeds":
                for field in envelope.STRUCTURE_BAR_PANELS:
                    ordered[field] = record[field]
        ordered = place_level_protocol(ordered)
        path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
        for field in envelope.STRUCTURE_BAR_PANELS:
            b = record[field]
            for row, v in b["rows"].items():
                print(f"  wrote {_shown(path)}  {field}  {row}  "
                      f"{v['verdict'].upper()}"
                      + (f" ({v['side']} the tape centre)" if v["side"] else "")
                      + f"  k {v['k']} of {v['n']}, cut {v['cut']}, median "
                        f"{v['median']:.6f}, offset {v['offset']:+.4f}"
                      + ("  AT THE CUT" if v["at_the_cut"] else ""))
        # The bar's own verdict beside the verdicts it is taken on, so a run
        # that PASSED says so where a run that refused says why.
        print("  " + envelope.structure_bar_line(bar).strip()
              if not bar.get("first") else
              "  structure bar    FIRST     " + bar["reason"])
        written += 1
    if regressed:
        print(f"  {regressed} preset(s) REGRESSED and were written with the "
              f"loss on the record: a committed certificate passed a "
              f"structural row this panel refuses", file=sys.stderr)
    if skipped:
        print(f"  {skipped} preset(s) skipped: no per-seed rows retained")
    return 0 if written else 1


def write_level_protocol(rows_path: str) -> int:
    """Set the LEVEL_PROTOCOL block on the record the measurement names.

    The panel this file is otherwise built from holds `Universe.random(40,
    seed=111)` and measures the fourteen SHAPE rows. `envelope.CERTIFIED_LEVEL`
    and `CERTIFIED_CRISIS` are certified on `facts.LEVEL_PROTOCOL`, where the
    roster varies with the seed, so no panel can produce them and nothing
    bound them to a record. That is how `envelope.DECAY_252` came to describe
    pt-v14 under a pt-v16 default while its neighbours moved: a published
    constant with nothing to compare it against goes stale in silence, and
    the module's own docstring promises it describes the shipped preset.

    Its own provenance, like the mechanism certificate's, because it is a
    different run on a different protocol and a reader must be able to see
    that rather than infer it.

    REFUSES on a measurement whose control did not reproduce. The control arm
    exists to separate a moved model from a moved instrument, and a block
    written over a failed control is a published number nobody can compare.
    The refusal belongs here, at the write, rather than at the measurement:
    the readings are worth keeping either way, and it is publishing them that
    the verdict has to gate.

    REFUSES, the same way, a measurement of a preset whose coefficient VALUES
    have moved since -- `restamp.py`'s rule, which it applies to the panel
    blocks and this now applies to the level block. A name ADDED to
    `ModelParams` is inert and carries; a value that moved is a different
    model wearing the same name, and the readings were taken on the old one.
    The vector is stamped INTO the block so `--panel` can make the same
    judgement later instead of deleting what it cannot rebuild.
    """
    doc = json.loads(pathlib.Path(rows_path).read_text(encoding="utf-8"))
    name = doc["target"]
    path = OUT / f"{name}.json"
    if not path.exists():
        print(f"REFUSED: no committed record at {path} to write the "
              f"level block onto; write the panel record first",
              file=sys.stderr)
        return 1
    if not doc.get("control_reproduced"):
        print(f"REFUSED: the control {doc['control']} did not reproduce "
              f"the constants this build publishes for it "
              f"({', '.join(doc.get('control_moved_rows') or [])}), so "
              f"{name}'s readings are not on the ruler they replace",
              file=sys.stderr)
        return 1

    record = json.loads(path.read_text(encoding="utf-8"))
    ran = doc.get("target_coefficients")
    if ran is None:
        print(f"  NOTE: {pathlib.Path(rows_path).name} does not carry the "
              f"vector it ran, so the block is written UNCHECKED against "
              f"{name}'s coefficients. level_rows.py has stamped it since "
              f"2026-09-14.")
    else:
        changed = moved_values(ran, record["coefficients"])
        if changed:
            print(f"REFUSED: {len(changed)} of {name}'s coefficients have "
                  f"moved since this measurement ({', '.join(changed[:6])}), "
                  f"so it describes a different model under the same name. "
                  f"Re-measure with tools/presets/level_panel.py.",
                  file=sys.stderr)
            return 1

    pooled_was = (record.get("level_protocol") or {}).get("pooled")
    record["level_protocol"] = {
        "certified_level": doc["certified_level"],
        "certified_crisis": doc["certified_crisis"],
        "certification": doc["certification_record"],
        # The vector the readings were taken on, so a later `--panel` can tell
        # a block that still describes this preset from one that does not.
        "coefficients": (dict(sorted(ran.items())) if ran is not None else None),
        "control": {
            "preset": doc["control"],
            "reproduced": True,
            "values": doc["control_values"],
            "published": doc["published_values"],
        },
        "measured": {
            "tradefloor_version": doc.get("package_version"),
            "commit": doc.get("commit"),
            "protocol": doc.get("protocol"),
            "seeds": doc.get("seeds"),
            "days": doc.get("days"),
        },
    }
    # The same stamp the carried path gets, so a block written here and one
    # carried forward by `--panel` cannot end up saying different amounts
    # about the ruler behind the same count. A block from a `certify` that
    # already stamps its basis is left alone.
    #
    # THE LEVEL BLOCK ONLY, because this mode promises to write the level
    # block and leave the rest of the record where it is. The two mechanism
    # blocks need the same stamp and they get it from `--panel`, which is the
    # mode that owns them.
    stamped_note = stamp_band_ruler(record["level_protocol"]["certification"],
                                    "level_protocol.certification")
    pooled_note = carry_pooled(record, pooled_was)
    ordered = place_level_protocol(record)
    path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")
    if stamped_note:
        print(f" {stamped_note.lstrip(';')}")
    if pooled_note:
        print(f"  {pooled_note}")
    rows = dict(doc["certified_level"])
    rows.update(doc["certified_crisis"])
    print(f"  wrote {_shown(path)}  level_protocol: "
          + ", ".join(f"{k}={v:.4f}" for k, v in rows.items()))
    return 0


def write_long_run(verdict_path: str, r1h_path: str | None = None,
                   se_path: str | None = None, alias: dict | None = None) -> int:
    """Set the `long_run` block on the record the verdict names.

    The owner's adopted pass bar for a preset is
    `validation/pt-v20/programme/longrun/CRITERIA.md`: what a user would
    notice over thirty 21-year histories, the 2008 and 2020 replays with the
    real VIX imposed, the edge a headline read five ticks late is worth, and
    the one-year table. `criteria.py --verdict`, published beside it, grades
    it by code; this writes that verdict under `long_run`, where the trading
    server reads whether the preset passes. The verdict is written as it is,
    except that a box in `PUBLISHED_GRADES` has its `programme/` paths
    pointed at the published copies (`public_paths`).

    REFUSES a verdict whose long run did not measure the preset BY NAME: its
    `measured.fingerprint` must be the record's preset, the rule
    `level_panel.py` applies for the same reason (a measurement relabelled
    onto a record by hand is the failure this path exists to stop). REFUSES
    a verdict whose own counts do not add up. Stamps the record's coefficient
    vector into the block, so `--panel` can carry it while the values stand
    and drop it when they move; that stamp assumes the named preset had these
    values on the measuring build, which is true when the verdict and the
    record come from the same box, and the note names both commits otherwise.
    """
    doc = json.loads(pathlib.Path(verdict_path).read_text(encoding="utf-8"))
    measured = doc.get("measured") or {}
    name = measured.get("fingerprint")
    rows = doc.get("rows") or []
    passed = sum(1 for r in rows if r.get("pass") is True)
    problems = []
    if not name or name.startswith("custom-"):
        problems.append(f"the long run ran fingerprint {name!r}, not a named "
                        "preset, so there is no record it describes")
    # criteria.py counts every row it grades. A registration that reports some
    # rows without gating them (`REPORTED_ROWS`) gates the rest, so its
    # verdict may count either way; `mark_rows` redoes the counts below.
    reported = reported_rows(name, rows)
    gated_n = sum(1 for r in rows if r.get("id") not in reported)
    gated_p = sum(1 for r in rows if r.get("pass") is True and r.get("id") not in reported)
    if not rows or (doc.get("of"), doc.get("passed")) not in ((len(rows), passed), (gated_n, gated_p)):
        problems.append(f"the counts do not add up: of {doc.get('of')!r} and "
                        f"passed {doc.get('passed')!r} against {len(rows)} rows "
                        f"of which {passed} pass")
    # A reported row the grade did not read keeps `pass` null; a gated row must have one.
    if any(r.get("pass") not in (True, False) for r in rows if r.get("id") not in reported):
        problems.append("a row carries no verdict")
    marked, refused = mark_rows(name or "", doc)
    problems += refused
    if r1h_path:
        r1h = json.loads(pathlib.Path(r1h_path).read_text(encoding="utf-8"))
        se = json.loads(pathlib.Path(se_path).read_text(encoding="utf-8"))
        marked, refused = attach_r1h(marked, r1h, se, alias or {},
                                     se_table=public_se_path(se_path),
                                     ruled=RULED_ROWS.get(name or "", {}))
        problems += refused
    elif RULED_ROWS.get(name or ""):
        problems.append(f"{name}'s registration rules rows {sorted(RULED_ROWS[name])} on review, "
                        "which only an R1H grade (--r1h) applies")
    every = "pass" if rows and passed == len(rows) else "fail"
    if r1h_path:
        pass   # the gate is R1H's; attach_r1h set the block's verdict from its statuses
    elif doc.get("verdict") not in (every, marked["verdict"]):
        problems.append(f"verdict {doc.get('verdict')!r} where the rows say {every!r} "
                        f"and the gated rows {marked['verdict']!r}")
    path = OUT / f"{name}.json"
    if not problems and not path.exists():
        problems.append(f"no committed record at {path} to write the block onto")
    if problems:
        for p in problems:
            print(f"REFUSED: {p}", file=sys.stderr)
        return 1
    record = json.loads(path.read_text(encoding="utf-8"))
    block = public_paths(marked)
    block["coefficients"] = dict(sorted(record["coefficients"].items()))
    record["long_run"] = block
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")
    rec_commit = (record.get("measured") or {}).get("commit")
    note = ("" if rec_commit == measured.get("engine_commit") else
            f"  (NOTE: the long run was measured on {measured.get('engine_commit')}, "
            f"the record's panel on {rec_commit})")
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    print(f"  wrote {shown}  long_run: {block['verdict']} {block['passed']} of "
          f"{block['of']} gated ({block['all_rows']['passed']} of "
          f"{block['all_rows']['of']} rows)" + note)
    return 0


def write_default_since() -> int:
    """Set `default_since` on every committed record, from the table above.

    Not a measurement: it says which release made a preset the default, which
    is a fact about the project and lives in `DEFAULT_SINCE`. It gets its own
    mode because the alternative at an era boundary is re-running a 96-core
    panel to change one string, or editing seventeen JSON files by hand --
    and hand-editing a generated record is how `envelope.DECAY_252` came to
    describe a preset nobody was running.
    """
    written = 0
    for path in sorted(OUT.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        was = record.get("default_since")
        record["default_since"] = DEFAULT_SINCE.get(record["preset"])
        if was != record["default_since"]:
            print(f"  {path.name}: default_since {was!r} -> "
                  f"{record['default_since']!r}")
            written += 1
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    print(f"  {written} record(s) changed")
    return 0


def write_mechanisms() -> int:
    """Set the mechanism field on every committed record, from the build."""
    import tradefloor

    for path in sorted(OUT.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        values = tradefloor.ModelParams.from_preset(record["preset"]).to_dict()
        record["mechanisms"] = mechanism_set(values)
        ordered = {}
        for key, value in record.items():
            ordered[key] = value
            if key == "coefficients":
                ordered["mechanisms"] = record["mechanisms"]
        path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
        print(f"  {path.name}: mechanisms {sorted(record['mechanisms'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
