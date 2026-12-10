"""`python -m tradefloor` reads a scenario file without running a market.

Configuration that can only be checked by running a hundred-day simulation
does not get checked, so these commands parse, validate, resolve and
fingerprint a scenario file in milliseconds:

    tradefloor scenario validate liquidity_crisis ./my-scenario.yml
    tradefloor scenario show     oil_price_spike
    tradefloor scenario diff     rate_shock recession
    tradefloor scenario targets

A name from `tradefloor scenario list` reads the file that ships with the
library, and anything else is a path. `show --start DAY` prints the scenario
moved so its first firing is on DAY, with the file's own fingerprint beside
the moved one:

    tradefloor scenario show liquidity_crisis --start 0

`python -m tradefloor ...` is the same thing without the console script, for
a checkout or an environment where scripts are not on PATH.

Exit status is 0 for a valid document and 1 for an invalid one, so this is
usable as a pre-commit or CI check over a directory of scenarios.
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__, yaml_subset
from ._core import ValidationError
from .interventions import SCENARIO_SCHEMA, TARGETS, UNSUPPORTED
from .scenario import Scenario, _wrap


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tradefloor",
        description="Inspect tradefloor scenario files, compare two versions of an "
                    "agent, or run the MCP server.",
    )
    parser.add_argument("--version", action="version",
                        version=f"tradefloor {__version__}")
    top = parser.add_subparsers(dest="group", required=True)

    scenario = top.add_parser(
        "scenario", help="validate, show and compare scenario files")
    sub = scenario.add_subparsers(dest="command", required=True)

    validate = sub.add_parser(
        "validate", help="parse and resolve a scenario, reporting its fingerprint")
    validate.add_argument("files", nargs="+",
                          help="paths, or names from `scenario list`")

    show = sub.add_parser(
        "show", help="print the resolved scenario, shocks above assumptions")
    show.add_argument("file")
    show.add_argument(
        "--start", type=int, default=None, metavar="DAY",
        help="show it moved so its first firing is on DAY, as "
             "Scenario.starting_at(DAY) and World.apply(..., at=DAY) move it")

    diff = sub.add_parser(
        "diff", help="what two scenarios say differently about each target")
    diff.add_argument("left")
    diff.add_argument("right")

    sub.add_parser(
        "list", help="the scenarios that ship with the library")

    sub.add_parser(
        "targets", help="every intervention target, and what it actually reaches")

    # The same server as `tradefloor-mcp`. The registry launches it as
    # `uvx --with "tradefloor[mcp]==X" tradefloor mcp`, because uvx runs a
    # package's own command, and this is the one that carries the extra.
    top.add_parser(
        "mcp", help="run the MCP server over stdio (needs tradefloor[mcp])")

    # Two versions of an agent on the same seeds, for a pull request. The
    # module is imported here and not at the top so that `scenario` commands,
    # which promise milliseconds, do not pay for the harness.
    from . import ci as _ci
    _ci.add_parser(top)

    rep = top.add_parser(
        "report", help="a static HTML report of a scored manifest (tf.evaluate(..., record=))")
    rep.add_argument("manifest", help="the scored manifest's path")
    rep.add_argument("-o", "--output", default=None, metavar="PATH",
                     help="where to write the HTML (default: the manifest's path with .html)")
    rep.add_argument("--no-replay", action="store_true",
                     help="the file tier alone: don't re-run the manifest for exposure, costs and attribution")

    args = parser.parse_args(argv)
    if args.group == "ci":
        return _ci.run(args)
    if args.group == "mcp":
        mcp_main()
        return 0
    if args.group == "report":
        return _report(args.manifest, args.output, not args.no_replay)
    if args.command == "validate":
        return _validate(args.files)
    if args.command == "show":
        return _show(args.file, args.start)
    if args.command == "diff":
        return _diff(args.left, args.right)
    if args.command == "list":
        return _list()
    return _targets()


def _report(manifest: str, output: str | None, replay: bool = True) -> int:
    from .report import report
    out = output or (manifest[:-5] if manifest.endswith(".json") else manifest) + ".html"
    try:
        report(manifest, out, replay=replay)
    except (ValidationError, OSError, ValueError) as exc:
        print(f"{manifest}: no report: {exc}", file=sys.stderr)
        return 1
    print(out)
    return 0


#: What a bad scenario file raises. A file that is not UTF-8 raises
#: UnicodeDecodeError, a ValueError, which is neither of the other two, so
#: `validate a.yml b.yml` used to stop at it with a traceback instead of
#: reporting it and reading the next file.
_UNREADABLE = (ValidationError, OSError, UnicodeDecodeError)


def _load(target: str) -> Scenario:
    """A path to a file, or the name of one that ships with the library.

    `tradefloor scenario show liquidity_crisis` and `... show
    ./my-scenario.yml` both work, and neither is ambiguous: a name that
    resolves to a shipped scenario is one, and everything else is a path.

    Reading the file rather than handing the string to
    `Scenario.from_yaml` -- which takes a path OR a document -- keeps "no
    such file" as "no such file". Passed a document, `from_yaml` would parse
    a mistyped filename as YAML and report a schema error.
    """
    if target in Scenario.available():
        return Scenario.load(target)
    with open(target, "r", encoding="utf-8") as handle:
        text = handle.read()
    return Scenario.from_document(yaml_subset.read(text), source=target)


def _validate(paths: Sequence[str]) -> int:
    failed = 0
    for index, path in enumerate(paths):
        if index:
            print()
        try:
            scenario = _load(path)
        except _UNREADABLE as exc:
            failed += 1
            print(f"{path}\nScenario invalid.\n\n{exc}")
            continue
        print(
            f"{path}\n"
            f"Scenario valid.\n\n"
            f"Name:          {scenario.name}\n"
            f"Schema:        v{SCENARIO_SCHEMA}\n"
            f"Shocks:        {len(scenario.shocks)}\n"
            f"Transmission:  {len(scenario.transmission)}\n"
            f"Fingerprint:   {scenario.fingerprint}"
        )
    return 1 if failed else 0


def _show(path: str, start: int | None = None) -> int:
    try:
        scenario = _load(path)
        if start is not None:
            scenario = scenario.starting_at(start)
        print(scenario.describe())
    except _UNREADABLE as exc:
        print(f"Scenario invalid.\n\n{exc}")
        return 1
    return 0


def _diff(left_path: str, right_path: str) -> int:
    try:
        left, right = _load(left_path), _load(right_path)
    except _UNREADABLE as exc:
        print(f"Scenario invalid.\n\n{exc}")
        return 1

    print("SCENARIO DIFF")
    print(f"  A  {left.name}   {left.fingerprint}")
    print(f"  B  {right.name}   {right.fingerprint}")
    if left.fingerprint == right.fingerprint:
        print("\nThe two resolve to the same scenario.")
        return 0
    if not (left.interventions or right.interventions):
        print("\nNeither declares any interventions, so there is nothing to "
              "line up target by target. They differ in name, description or "
              "macro path; `show` prints both in full.")
        return 0

    def by_target(scenario: Scenario) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for item in scenario.interventions:
            out.setdefault(item.target, []).append(
                f"{item.describe()}  [{item.role}]")
        return out

    a, b = by_target(left), by_target(right)
    for target in sorted(set(a) | set(b)):
        print()
        print(target)
        for label, side in (("A", a), ("B", b)):
            lines = side.get(target)
            if not lines:
                print(f"  {label}: unchanged")
                continue
            for line in lines:
                print(f"  {label}: {line.strip()}")
    return 0


def _list() -> int:
    """The pack, with each scenario's own one-line description."""
    names = Scenario.available()
    if not names:
        print("No scenarios ship with this build.")
        return 1
    print("SCENARIOS SHIPPED WITH TRADEFLOOR\n")
    for name in names:
        scenario = Scenario.load(name)
        shocks = len(scenario.shocks)
        assumed = len(scenario.transmission)
        print(f"{name}")
        print(f"    {shocks} shock(s), {assumed} assumption(s)   "
              f"{scenario.fingerprint}")
        for line in _wrap(scenario.description or "(no description)"):
            print(f"    {line}")
        print()
    print("Load one with `tf.Scenario.load(\"<name>\")`, or read it with")
    print("`tradefloor scenario show <name>`.")
    return 0


def _targets() -> int:
    print("INTERVENTION TARGETS\n")
    for name in sorted(TARGETS):
        target = TARGETS[name]
        print(f"{name}  ({target.units})")
        for line in _wrap(target.note):
            print(f"    {line}")
        print()
    print("NOT SUPPORTED, and why\n")
    for name in sorted(UNSUPPORTED):
        print(f"{name}")
        for line in _wrap(UNSUPPORTED[name] + "."):
            print(f"    {line}")
        print()
    return 0


def mcp_main() -> None:
    """Entry point for `tradefloor-mcp`: the MCP server, or one line on why not.

    The script used to point at `tradefloor.mcp:main` directly, so without
    the extra the module-level import failed and the user saw about fifteen
    lines of chained ModuleNotFoundError and ImportError tracebacks before
    the one line that mattered. Users start it through a client
    (`claude mcp add tradefloor -- tradefloor-mcp`), so that noise lands in
    a client log where the last line is easy to miss.

    Only the `mcp` import is caught. Any other ImportError from
    `tradefloor.mcp` is a defect in tradefloor and keeps its traceback.
    """
    try:
        from mcp.server import MCPServer  # noqa: F401
    except ImportError as exc:
        print("tradefloor-mcp needs the mcp package, 2.0 or later, which "
              f"tradefloor does not install by default ({exc}). Install it "
              "with: pip install \"tradefloor[mcp]\"", file=sys.stderr)
        raise SystemExit(1) from None
    from .mcp import main as serve

    serve()


if __name__ == "__main__":
    sys.exit(main())
