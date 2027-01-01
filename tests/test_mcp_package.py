"""The `tradefloor-mcp` package on PyPI starts this project's server.

It is metadata and one script, kept in `shims/pypi-tradefloor-mcp`, so that
`uvx tradefloor-mcp` finds a package of that name. Its script repeats the
target of tradefloor's own `tradefloor-mcp`, and a rename of that function
would leave the published package pointing at nothing.
"""
import pathlib
import re
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "shims" / "pypi-tradefloor-mcp"


def _project(folder: pathlib.Path) -> dict:
    return tomllib.loads(
        (folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_the_script_is_the_one_tradefloor_declares():
    ours = _project(ROOT)["scripts"]["tradefloor-mcp"]
    assert _project(PACKAGE)["scripts"] == {"tradefloor-mcp": ours}


def test_it_installs_tradefloor_with_the_mcp_extra_and_no_ceiling():
    (dependency,) = _project(PACKAGE)["dependencies"]
    assert re.fullmatch(r"tradefloor\[mcp\]>=\d+\.\d+\.\d+", dependency)


def test_the_page_says_whose_it_is():
    """Another project tells its users to run `uvx tradefloor-mcp`, so some
    who land here want that one."""
    project = _project(PACKAGE)
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    for text in (project["description"], readme):
        assert "Simon Coombes" in text and "tradefloor.co" in text
    assert "https://github.com/cheetah-trade/tradefloor-mcp" in readme


def test_every_link_on_the_page_is_absolute():
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", readme)
    assert links and all(link.startswith("https://") for link in links), links
