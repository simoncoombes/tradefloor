"""The `tradefloor-mcp-server` package on PyPI starts this project's server.

It is metadata and one script, kept in `shims/pypi-tradefloor-mcp-server`, so
that `uvx tradefloor-mcp-server` starts the server. Its script repeats the
target of tradefloor's own `tradefloor-mcp`, and a rename of that function
would leave the published package pointing at nothing.
"""
import pathlib
import re
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "shims" / "pypi-tradefloor-mcp-server"


def _project(folder: pathlib.Path) -> dict:
    return tomllib.loads(
        (folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_the_script_runs_what_tradefloor_declares():
    ours = _project(ROOT)["scripts"]["tradefloor-mcp"]
    package = _project(PACKAGE)
    assert package["scripts"] == {package["name"]: ours}


def test_it_installs_tradefloor_with_the_mcp_extra_and_no_ceiling():
    (dependency,) = _project(PACKAGE)["dependencies"]
    assert re.fullmatch(r"tradefloor\[mcp\]>=\d+\.\d+\.\d+", dependency)


def test_the_page_says_whose_it_is():
    """A company named TradeFloor has an MCP server too."""
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    assert "Simon Coombes" in _project(PACKAGE)["description"]
    assert "Simon Coombes" in readme and "tradefloor.co" in readme


def test_every_link_on_the_page_is_absolute():
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", readme)
    assert links and all(link.startswith("https://") for link in links), links
