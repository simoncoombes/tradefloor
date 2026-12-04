"""A long-run block gated by R1H, with each row's se, distance in se and pass chance.

`tools/presets/record.py --long-run VERDICT --r1h R1H.json --se SE.json` writes the record's `long_run` block from the
grade's criteria verdict (the readings), the R1H verdict (each row's status, and the readings it compared, `detail`) and the
SE table (each row's se at the grade's size and its pass chance). The design: docs of the per-row se, as accepted. These
tests run on copies of a committed record in a temporary directory; no committed file is touched.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.presets import record as rec_tool  # noqa: E402

RECORDS = ROOT / "python" / "tradefloor" / "presets"
Z = 3.486057253746897


def criteria_verdict():
    """Six rows as criteria.py writes them: a natural row in its band, one just outside it, a usage row, a row of two
    sub-readings, C4a (zero tolerance) and DV1 (graded under the alias DV1c)."""
    rows = [
        {"id": "N1", "value": 1.0, "band": [0.0, 2.0], "pass": True},
        {"id": "N2", "value": 2.05, "band": [0.0, 2.0], "pass": False},
        {"id": "U1", "value": 0.5, "usage": 1.02, "pass": False},
        {"id": "S1", "value": [10.0, 20.0], "pass": True},
        {"id": "C4a", "value": -0.04, "band": [-0.05, 0.0], "pass": True},
        {"id": "DV1", "value": 3.0, "band": [1.0, 5.0], "pass": True},
    ]
    return {"criteria": "a registration", "verdict": "fail", "passed": 4, "of": 6, "rows": rows,
            "measured": {"engine_commit": "abc", "seeds": 1080, "years": 21, "box": "test", "date": "2026-12-01",
                         "fingerprint": "pt-v19"}}


def r1h_verdict(**over):
    v = {"rule": "R1H", "z": Z,
         "rows": {"N1": "pass", "N2": "pass", "U1": "pass", "S1": "pass", "C4a": "pass", "DV1c": "pass"},
         "detail": {
             "N1": {"kind": "natural", "value": 1.0, "band": [0.0, 2.0], "se_G": 0.1, "widen": Z * 0.1},
             "N2": {"kind": "natural", "value": 2.05, "band": [0.0, 2.0], "se_G": 0.1, "widen": Z * 0.1},
             "U1": {"kind": "usage", "value": 1.02, "band": None, "se_G": 0.05, "widen": Z * 0.05},
             "S1": {"kind": "subs", "readings": {"S1:a": {"value": 10.0, "band": [5.0, 15.0], "se_G": 1.0},
                                                 "S1:b": {"value": 20.0, "band": [None, 21.0], "se_G": 0.5}}},
             "C4a": {"kind": "zero", "value": -0.04, "band": [-0.05, 0.0]},
             "DV1c": {"kind": "natural", "value": 3.0, "band": [1.0, 5.0], "se_G": 0.4, "widen": Z * 0.4}},
         "verdict": "passes", "failed": []}
    v.update(over)
    return v


def se_table():
    t = {"z": Z, "grade": 1080, "m": 204, "rows": {
        "N1": {"form": "normal, stage B 270/3", "units": "natural", "se_G": 0.1, "band": [0.0, 2.0], "m": 1.0, "p_r1h": 0.9},
        "N2": {"form": "normal, stage B 270/3", "units": "natural", "se_G": 0.1, "band": [0.0, 2.0], "m": 2.0, "p_r1h": 0.7},
        "U1": {"form": "five-readings", "units": "usage", "se_G": 0.05, "band": [None, 1.0], "m": 0.9, "p_r1h": 0.95},
        "S1": {"form": "supplied (boot-ga.json), 2 sub-reading(s)", "units": "natural", "subs": {"S1:a": 1.0, "S1:b": 0.5},
               "m": None, "band": None, "p_r1h": 0.99},
        "C4a": {"form": "zero-tolerance", "p_r1h": 0.97},
        "DV1": {"form": "normal on 1080", "units": "natural", "se_G": 0.4, "band": [1.0, 5.0], "m": 3.0, "p_r1h": 0.98}}}
    t["joint_r1h"] = math.prod(e["p_r1h"] for e in t["rows"].values() if e.get("p_r1h") is not None)
    return t


@pytest.fixture
def out(tmp_path, monkeypatch):
    (tmp_path / "pt-v19.json").write_bytes((RECORDS / "pt-v19.json").read_bytes())
    monkeypatch.setattr(rec_tool, "OUT", tmp_path)
    return tmp_path


def _write(tmp_path, name, doc):
    (tmp_path / "in").mkdir(exist_ok=True)
    p = tmp_path / "in" / name
    p.write_text(json.dumps(doc))
    return str(p)


def write(out, r1h=None, se=None, alias=("DV1", "DV1c")):
    return rec_tool.write_long_run(_write(out, "verdict.json", criteria_verdict()),
                                   r1h_path=_write(out, "r1h.json", r1h or r1h_verdict()),
                                   se_path=_write(out, "se.json", se or se_table()),
                                   alias=dict([alias]) if alias else {})


def block(out):
    return json.loads((out / "pt-v19.json").read_text())["long_run"]


def test_r1h_gates_and_each_row_carries_its_se_distance_and_chance(out):
    assert write(out) == 0
    b = block(out)
    assert b["rule"] == "R1H" and b["verdict"] == "pass" and b["passed"] == b["of"] == 6
    assert b["se_rule"] == {"z": Z, "family": 204, "alpha": 0.10, "grade_histories": 1080, "se_table": "se.json"}
    assert b["pass_chance_joint"] == math.prod([0.9, 0.7, 0.95, 0.99, 0.97, 0.98])
    r = {x["id"]: x for x in b["rows"]}
    # Outside its band as read, inside the band widened by z se: R1H passes it, and the record says both.
    assert r["N2"]["pass"] is True and r["N2"]["in_band"] is False
    assert math.isclose(r["N2"]["distance_se"], (2.0 - 2.05) / 0.1, rel_tol=1e-12)
    assert math.isclose(r["N1"]["distance_se"], 1.0 / 0.1, rel_tol=1e-12)
    assert r["N1"]["se"] == {"value": 0.1, "at": 1080, "units": "natural", "source": "normal, stage B 270/3"}
    assert r["N1"]["pass_chance"] == 0.9 and r["N1"]["pass_chance_basis"] == rec_tool.BASIS_WIDENED
    # A usage row: (1 - usage) / se, in usage units.
    assert math.isclose(r["U1"]["distance_se"], (1.0 - 1.02) / 0.05, rel_tol=1e-12)
    assert r["U1"]["se"]["units"] == "usage"
    # Sub-readings: each its own distance; the row's is the smallest; a one-sided band uses its one edge.
    subs = {x["id"]: x for x in r["S1"]["sub"]}
    assert math.isclose(subs["S1:a"]["distance_se"], 5.0, rel_tol=1e-12)
    assert math.isclose(subs["S1:b"]["distance_se"], 2.0, rel_tol=1e-12)
    assert r["S1"]["distance_se"] == subs["S1:b"]["distance_se"]
    assert r["S1"]["pass_chance_basis"] == rec_tool.BASIS_RAW          # a supplied row has no row-level band
    # Zero tolerance: no se, a stated reason; C4a's is the registered stop. Its raw-band chance is still shown.
    assert r["C4a"]["se"] is None and r["C4a"]["se_reason"] == rec_tool.REASON_STOP
    assert r["C4a"]["pass_chance_basis"] == rec_tool.BASIS_RAW
    # The alias: the SE table keys the joined row (DV1), the R1H verdict the id it was graded under (DV1c), as the real chain does.
    assert r["DV1"]["se"]["value"] == 0.4 and r["DV1"]["pass"] is True and r["DV1"]["pass_chance"] == 0.98


def test_a_record_written_without_r1h_is_what_it_was(out):
    plain = rec_tool.write_long_run(_write(out, "verdict.json", criteria_verdict()))
    b = block(out)
    assert "se_rule" not in b and "rule" not in b
    assert all("se" not in r and "in_band" not in r for r in b["rows"])
    assert plain == 0 and b["verdict"] == "fail"       # R0: two rows outside their marks


@pytest.mark.parametrize("change, says", [
    (lambda v, s: v.pop("detail"), "no `detail`"),
    (lambda v, s: v["rows"].update(N1="blocked"), "N1: R1H's status is 'blocked'"),
    (lambda v, s: v["rows"].pop("U1"), "U1: R1H's status is None"),
    (lambda v, s: s["rows"].update(X9={"form": "normal", "p_r1h": 1.0}), "no record row carries: ['X9']"),
    (lambda v, s: v.update(z=3.0), "is not the SE table's"),
    (lambda v, s: v["detail"].update(N1={"kind": "unknown"}), "N1: a gated row with neither an se nor a reason"),
    (lambda v, s: s.update(joint_r1h=0.5), "is not the product of its rows' pass chances"),
    (lambda v, s: s["rows"]["N1"].update(p_r1h=1.2), "N1: pass chance 1.2 is outside [0, 1]"),
    (lambda v, s: v.update(verdict="not decidable: rows without a registered se"), "a record isn't written from an undecided grade"),
    (lambda v, s: v.update(verdict="fails (N2)", failed=["N2"]), "the block's verdict as read 'pass' isn't R1H's 'fails (N2)'"),
    (lambda v, s: (v["rows"].update(N2="fail"), v.update(verdict="fails (N1)", failed=["N1"])), "aren't R1H's ['N1']"),
])
def test_the_writer_refuses(out, capsys, change, says):
    v, s = r1h_verdict(), se_table()
    change(v, s)
    before = (out / "pt-v19.json").read_text()
    assert write(out, v, s) == 1
    assert says in capsys.readouterr().err
    assert (out / "pt-v19.json").read_text() == before          # nothing written


def test_a_failing_grade_writes_a_failing_block_naming_r1hs_rows(out):
    v = r1h_verdict(verdict="fails (N2)", failed=["N2"]); v["rows"]["N2"] = "fail"; v["detail"]["N2"]["status"] = "fail"
    assert write(out, v) == 0
    b = block(out)
    assert b["verdict"] == "fail" and [r["id"] for r in b["rows"] if r["gated"] and not r["pass"]] == ["N2"]


def test_a_record_naming_the_graded_id_finds_the_se_row_under_the_joined_id():
    """The stage's verdict files name the row as graded (DV1c); the SE table names the joined row (DV1)."""
    rows = [{"id": "DV1c", "value": 3.0, "band": [1.0, 5.0], "pass": True, "gated": True}]
    v = r1h_verdict(); v["rows"] = {"DV1c": "pass"}; v["detail"] = {"DV1c": v["detail"]["DV1c"]}
    s = se_table(); s["rows"] = {"DV1": s["rows"]["DV1"]}; s["joint_r1h"] = 0.98
    out, problems = rec_tool.attach_r1h({"rows": rows}, v, s, {"DV1": "DV1c"})
    assert problems == [] and out["rows"][0]["se"]["value"] == 0.4 and out["rows"][0]["pass_chance"] == 0.98


def test_an_unplaced_alias_is_refused(out, capsys):
    assert write(out, alias=None) == 1
    err = capsys.readouterr().err
    assert "DV1: R1H's status is None" in err


def test_the_public_strings_are_fixed():
    for s in (rec_tool.BASIS_WIDENED, rec_tool.BASIS_RAW, rec_tool.BASIS_OUTSIDE, rec_tool.REASON_ZERO,
              rec_tool.REASON_STOP, rec_tool.REASON_SPECIAL):
        assert s and "owner" not in s and "ruling" not in s and "/" not in s


RULE = {"decision": "passes as reviewed (a test decision)", "reference": "decision log, test entry"}


def failing_n2():
    v = r1h_verdict(verdict="fails (N2)", failed=["N2"]); v["rows"]["N2"] = "fail"; v["detail"]["N2"]["status"] = "fail"
    return v


def test_a_ruled_row_passes_on_review_and_the_record_says_it_failed_as_read(out, monkeypatch):
    monkeypatch.setitem(rec_tool.RULED_ROWS, "pt-v19", {"N2": RULE})
    assert write(out, failing_n2()) == 0
    b = block(out)
    assert b["verdict"] == "pass" and b["verdict_as_read"] == "fail" and b["ruled"] == ["N2"]
    assert b["passed"] == b["of"] == 6
    n2 = {x["id"]: x for x in b["rows"]}["N2"]
    assert n2["pass"] is True and n2["pass_as_read"] is False and n2["gated"] is True
    assert n2["ruled"] == {"basis": rec_tool.RULED_BASIS, **RULE}
    # The other rows carry no ruling.
    assert all("ruled" not in x and "pass_as_read" not in x for x in b["rows"] if x["id"] != "N2")


def test_without_a_ruling_the_same_grade_writes_a_failing_block(out):
    assert write(out, failing_n2()) == 0
    b = block(out)
    assert b["verdict"] == b["verdict_as_read"] == "fail" and "ruled" not in b


@pytest.mark.parametrize("ruled, v, says", [
    ({"N1": RULE}, None, "N1: ruled to pass on review, but R1H's status is 'pass', not 'fail'"),
    ({"N2": {"decision": "passes", "reference": " "}}, "fail", "N2: ruled to pass on review with no decision or no reference"),
    ({"N2": RULE, "X9": RULE}, "fail", "ruled rows that no record row carries: ['X9']"),
])
def test_a_ruling_is_refused(out, capsys, monkeypatch, ruled, v, says):
    monkeypatch.setitem(rec_tool.RULED_ROWS, "pt-v19", ruled)
    before = (out / "pt-v19.json").read_text()
    assert write(out, failing_n2() if v else r1h_verdict()) == 1
    assert says in capsys.readouterr().err
    assert (out / "pt-v19.json").read_text() == before


def test_a_ruling_needs_r1h(out, capsys, monkeypatch):
    monkeypatch.setitem(rec_tool.RULED_ROWS, "pt-v19", {"N2": RULE})
    assert rec_tool.write_long_run(_write(out, "verdict.json", criteria_verdict())) == 1
    assert "which only an R1H grade (--r1h) applies" in capsys.readouterr().err


def test_the_ruled_basis_is_a_fixed_public_string():
    s = rec_tool.RULED_BASIS
    assert s and "owner" not in s and "ruling" not in s and "/" not in s


def test_a_ruling_on_a_row_the_record_does_not_gate_is_refused(out, capsys, monkeypatch):
    monkeypatch.setitem(rec_tool.REPORTED_ROWS, "pt-v19", {"N1": "reported, not gated (a test)"})
    monkeypatch.setitem(rec_tool.RULED_ROWS, "pt-v19", {"N1": RULE})
    before = (out / "pt-v19.json").read_text()
    assert write(out) == 1
    assert "N1: ruled to pass on review, but the record doesn't gate it" in capsys.readouterr().err
    assert (out / "pt-v19.json").read_text() == before
