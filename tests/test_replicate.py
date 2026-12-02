"""validation/REPLICATE.md and validation/compare_verdict.py: the outside-replication kit.

The decision digests the page publishes are the ones the script computes from the committed verdicts; the comparison sets
aside only `measured`'s paths and date, matches values to a relative 1e-9, and catches a changed pass or a moved value."""
import copy
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
V = ROOT / "validation"
sys.path.insert(0, str(V))
import compare_verdict as cv  # noqa: E402

VERDICTS = {"pt-v20": ROOT / "validation/pt-v20/programme/results/ptv20/verdict-pt-v20-g6.json",
            "pt-v21": ROOT / "validation/pt-v21/programme/results/ptv21/verdict-pt-v21-c1.json"}


@pytest.mark.parametrize("name", sorted(VERDICTS))
def test_the_page_publishes_the_digest_the_script_computes(name):
    page = (V / "REPLICATE.md").read_text(encoding="utf-8")
    published = re.search(rf"^\s*{name}  ([0-9a-f]{{64}})$", page, re.M).group(1)
    assert cv.digest(cv.decision(json.loads(VERDICTS[name].read_text()))) == published


def test_the_digests_tell_the_grades_apart():
    digests = {cv.digest(cv.decision(json.loads(p.read_text()))) for p in VERDICTS.values()}
    digests.add(cv.digest(cv.decision(json.loads((V / "pt-v22/verdict-pt-v22.json").read_text()))))
    assert len(digests) == 3


def _run(a, b, tmp_path):
    pa, pb = tmp_path / "a.json", tmp_path / "b.json"
    pa.write_text(json.dumps(a)); pb.write_text(json.dumps(b))
    return subprocess.run([sys.executable, str(V / "compare_verdict.py"), str(pa), str(pb)], capture_output=True, text=True)


def test_paths_and_date_are_set_aside_and_tiny_float_noise_matches(tmp_path):
    a = json.loads(VERDICTS["pt-v21"].read_text())
    b = copy.deepcopy(a)
    b["measured"]["date"] = "2027-01-01"
    b["measured"]["longrun_report"] = "/somewhere/else/longrun-report.json"
    b["rows"][0]["value"][0] *= 1 + 3e-12
    r = _run(a, b, tmp_path)
    assert r.returncode == 0 and "MATCH:" in r.stdout


def test_a_changed_pass_or_a_moved_value_does_not_match(tmp_path):
    a = json.loads(VERDICTS["pt-v21"].read_text())
    flipped = copy.deepcopy(a); flipped["rows"][3]["pass"] = not flipped["rows"][3]["pass"]
    r = _run(a, flipped, tmp_path)
    assert r.returncode == 1 and "the decision differs" in r.stdout
    moved = copy.deepcopy(a); moved["rows"][0]["value"][0] *= 1 + 1e-6
    r = _run(a, moved, tmp_path)
    assert r.returncode == 1 and "/rows[0]/value[0]" in r.stdout
    engine = copy.deepcopy(a); engine["measured"]["engine_commit"] = "0" * 40
    assert _run(a, engine, tmp_path).returncode == 1
