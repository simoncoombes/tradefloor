"""Compare a re-run grade's verdict file with the published one.

    python validation/compare_verdict.py PUBLISHED.json YOURS.json

A verdict file has three parts:
- the DECISION: what was graded (the model's fingerprint, the engine commit,
  the seeds and years), each row's id and pass or fail, the verdict, and the
  counts;
- the VALUES: each row's measured value, its real value and band;
- the rest of `measured`: the paths, box and date a run read.

Those paths and dates differ on every machine, so they are set aside. The decision
must match exactly: its digest (sha256 of the canonical JSON) is printed for
both files and must be equal. The values must match to a relative 1e-9.
Floating-point reductions can differ in the last digits between platforms'
numeric libraries, while the simulation itself is bit-for-bit across
targets. Anything else that differs is listed.

Standard library only. Exit status 0 means a match.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys

REL = 1e-9


def decision(v: dict) -> dict:
    """The verdict without its provenance or its values: what passed."""
    out = {k: v[k] for k in ("verdict", "passed", "of") if k in v}
    # The run's identity, from the provenance's path-free fields: which model
    # was graded, on which engine, over how many histories. Without these, two
    # grades that pass the same rows would share a digest.
    m = v.get("measured", {})
    out["graded"] = {k: m[k] for k in ("fingerprint", "engine_commit", "seeds", "years") if k in m}
    out["rows"] = [[r.get("id"), r.get("pass")] for r in v.get("rows", [])]
    if "all_rows" in v:
        out["all_rows"] = v["all_rows"]
    return out


def digest(obj) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def differences(a, b, where: str = "") -> list[str]:
    """Every place two JSON values differ, with floats compared to REL."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{where}/{k}: only in {'yours' if k in b else 'the published file'}")
            else:
                out += differences(a[k], b[k], f"{where}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{where}: {len(a)} items published, {len(b)} in yours"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in differences(x, y, f"{where}[{i}]")]
    if isinstance(a, bool) or isinstance(b, bool) or not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return [] if a == b else [f"{where}: published {a!r}, yours {b!r}"]
    if a == b or (math.isnan(a) and math.isnan(b)):
        return []
    if math.isclose(a, b, rel_tol=REL, abs_tol=0.0):
        return []
    return [f"{where}: published {a!r}, yours {b!r}"]


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    published, yours = (json.load(open(p, encoding="utf-8")) for p in argv[1:])
    dp, dy = digest(decision(published)), digest(decision(yours))
    print(f"decision digest, published: {dp}")
    print(f"decision digest, yours:     {dy}")
    def body(v):
        return {k: x for k, x in v.items() if k != "measured"}
    diffs = differences(body(published), body(yours))
    for d in diffs[:20]:
        print("  DIFFERS", d)
    ok = dp == dy and not diffs
    print("MATCH: the same decision, and every value within a relative 1e-9" if ok
          else f"NO MATCH: {'the decision differs; ' if dp != dy else ''}{len(diffs)} difference(s) outside provenance")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
