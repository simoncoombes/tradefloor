"""The example notebooks must still run.

A committed notebook carries its output, which makes it readable
without a kernel -- and also what lets it rot silently. The output says the
code worked on the day it was written; nothing says it works now. A reader
who trusts a stale notebook loses an afternoon to an API that moved.

`depth()` gaining a required `side` argument is the concrete case: the
notebook read correctly, the output looked right, and the code raised
`TypeError`. It was caught because the notebooks are executed rather than
written and hoped over.

Opt-in because executing every notebook takes several minutes and needs
`jupyter`, which the library does not depend on. Set `TRADEFLOOR_SLOW_TESTS=1`
to run it; the release check does.

What is checked is everything under `examples/`, both tiers of it: the
numbered curriculum and the per-study directories `CONTRIBUTING.md`
describes. It used to be `0*`, and the first unnumbered example
landed with nothing checking it at all.
"""

import os
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

#: Everything under `examples/`, rather than a glob. A glob has now missed
#: two examples in two different ways: `0*` left `10-forking-a-market.py`
#: unchecked because the tenth example is not `0`-prefixed, and widening it to
#: `[0-9]*` still leaves out every example that is not numbered at all. Both
#: are the same failure, which is that a glob matching nothing new fails
#: silently by design. `CONTRIBUTING.md` sets out the two tiers -- the
#: numbered curriculum and one directory per study -- and this walk covers
#: both, so adding to either is enough to be checked.
_IGNORED = ("__pycache__", ".ipynb_checkpoints", "artifacts", "data")


def _examples(suffix: str) -> list[Path]:
    return sorted(
        path for path in EXAMPLES.rglob(f"*{suffix}")
        if not any(part in _IGNORED for part in path.relative_to(
            EXAMPLES).parts)
    )


NOTEBOOKS = _examples(".ipynb")
SCRIPTS = _examples(".py")

#: Executing notebooks is slow and needs jupyter, so those tests are opt-in.
#: The syntax check on the scripts is not -- a rename that missed a
#: reference should fail on every run, not only when someone remembers the
#: flag.
#: Both spellings. The flag was named before the library was, and someone
#: typing the current name at the current project should not silently get the
#: skip -- which is the same "a guard that quietly stops guarding" shape the
#: rename left in four other places. The old name keeps working because it is
#: in CONTRIBUTING.md, in RELEASING.md, and in people's shell history.
SLOW = pytest.mark.skipif(
    not (os.environ.get("TRADEFLOOR_SLOW_TESTS")
         or os.environ.get("PRETIUM_SLOW_TESTS")),
    reason=("executing the examples is slow; set TRADEFLOOR_SLOW_TESTS=1 "
            "to run (PRETIUM_SLOW_TESTS is still honoured)"),
)


@SLOW
def test_there_are_notebooks_to_check():
    """Guards the guard. A glob that matched nothing would make every test
    below pass by vacuum, and the suite would report the notebooks healthy
    while checking none of them."""
    assert len(NOTEBOOKS) >= 4, f"found {[p.name for p in NOTEBOOKS]}"


#: Notebooks whose recorded agent runs were made under a harness this build
#: no longer runs, and which have not been re-recorded, with the reason. A
#: replay is keyed to the exact text the agent was sent, so from the first
#: trade on the prompts differ and the replay misses. Each entry is a
#: follow-up, not a pass: it names what has to be re-recorded to remove it.
#: Empty since the liquidity-crisis study was recorded again live on
#: pt-v21, the preset it pins.
STALE_RECORDINGS: dict = {}


def test_a_stale_study_says_so_where_it_says_how_to_re_execute():
    """A study skipped above must not tell its reader the rebuild works.

    At 0.8.5 the liquidity-crisis README carried a banner saying its
    recordings no longer replay, and further down, under "Reading it", the
    old instructions: run `build_notebook.py`, no model call, every decision
    replayed from the fixture. The same page also still named pt-v19 as the
    shipped default. A reader following the instructions got a traceback.
    """
    import re

    import tradefloor as tf
    default = tf.ModelParams.from_preset().fingerprint
    for notebook in STALE_RECORDINGS:
        readme = (notebook.parent / "README.md").read_text(encoding="utf-8")
        assert "## Reading it" in readme, notebook.parent
        section = readme.split("## Reading it", 1)[1].split("\n## ", 1)[0]
        assert "fails" in section, (
            f"{notebook.parent.name}/README.md tells the reader how to "
            f"re-execute a notebook this suite skips as stale, and does not "
            f"say that it fails")
        for preset in re.findall(r"shipped default from \S+ is\s+`(pt-v\d+)`",
                                 readme):
            assert preset == default, (
                f"{notebook.parent.name}/README.md names {preset} as the "
                f"shipped default; it is {default}")


@SLOW
@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_the_notebook_executes_without_error(path):
    if path in STALE_RECORDINGS:
        pytest.skip(STALE_RECORDINGS[path])
    nbformat = pytest.importorskip("nbformat")
    pytest.importorskip("nbclient")
    from nbclient import NotebookClient

    nb = nbformat.read(path, as_version=4)
    # Run in the notebook's own directory, as a reader would, and never write
    # back: a test that rewrote the committed output would hide the drift it
    # exists to find. `path.parent` rather than `EXAMPLES`, because a study
    # notebook lives one level down and its relative paths are written from
    # where it sits.
    client = NotebookClient(nb, timeout=900, kernel_name="python3",
                            resources={"metadata": {"path": str(path.parent)}})
    client.execute()


@SLOW
@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_the_committed_notebook_carries_its_output(path):
    """A notebook committed with empty cells is a listing, not an example.

    The point of shipping the output is that the page is readable on GitHub
    without a kernel, so an unexecuted commit defeats the reason these exist.
    """
    nbformat = pytest.importorskip("nbformat")
    nb = nbformat.read(path, as_version=4)
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert code, f"{path.name} has no code cells"

    empty = [i for i, c in enumerate(code) if not c.get("outputs")]
    assert not empty, (
        f"{path.name}: code cells {empty} carry no output. Regenerate with "
        f"`jupyter nbconvert --to notebook --execute --inplace "
        f"{path.relative_to(EXAMPLES.parent).as_posix()}`"
    )

    errors = [o for c in code for o in c.get("outputs", [])
              if o.get("output_type") == "error"]
    assert not errors, (
        f"{path.name}: committed output contains "
        f"{errors[0].get('ename')} -- the notebook was committed broken"
    )


# -- the scripts -----------------------------------------------------------


@pytest.mark.parametrize("path", SCRIPTS, ids=lambda p: p.name)
def test_the_script_at_least_compiles(path):
    """Cheap, and runs by default rather than behind the slow-test flag.

    A rename that missed a reference, or an API that moved under an example,
    shows up here in milliseconds. It is not a claim that the script works
    -- that is the test below -- only that it is still valid Python.
    """
    import ast
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


@SLOW
def test_the_research_workflow_runs_end_to_end():
    """The example the README points at, run whole.

    It asserts its own structural gates as it goes -- the TCA fill
    saturation and the pinned-scenario ripple among them -- so a silent
    behavioural change fails here rather than in a reader's terminal.
    """
    import subprocess
    script = EXAMPLES / "07-research-workflow.py"
    if not script.exists():                     # renamed? say so clearly
        pytest.fail(f"{script.name} is missing; examples/ has "
                    f"{[p.name for p in SCRIPTS]}")
    done = subprocess.run([sys.executable, str(script)],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    assert "total" in done.stdout.lower()
    # On pt-v20 the evaluation and the ranking each carry the note that no
    # capture ratio is reported, and until 0.8.5 the script printed both,
    # so the same paragraph appeared twice six lines apart.
    assert done.stdout.count("No capture ratio on") <= 1, done.stdout


def test_the_forking_demo_runs_end_to_end():
    """The forking demo, run whole, and NOT behind the slow flag.

    It takes about two seconds, and what it checks -- that a fork starts where
    its source stood, carries its source's history, does not reach its source
    or its siblings, and replays from the checkpoint -- is the guarantee the
    library makes about experiments. Something that central should be checked
    on every run rather than when someone remembers a flag.

    It asserts its own gates and exits non-zero if any fails, so this reads
    the return code and then confirms the summary line, because a script that
    printed FAIL and exited zero would be the more dangerous failure.
    """
    import subprocess
    script = EXAMPLES / "10-forking-a-market.py"
    if not script.exists():
        pytest.fail(f"{script.name} is missing; examples/ has "
                    f"{[p.name for p in SCRIPTS]}")
    done = subprocess.run([sys.executable, str(script)],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    assert "fork test          PASS" in done.stdout, done.stdout[-2000:]
    assert "FAIL" not in done.stdout


def test_the_scenario_fork_runs_end_to_end():
    """Example 11, run whole, and NOT behind the slow flag.

    It takes about two seconds. At 0.8.5 it had stopped working with
    nothing noticing: `liquidity_crisis.yml` gained an earnings ramp that
    runs to day 175, the script took its reading days from the last day of
    ANY intervention, both fell past the end of its eighty-day loop, and
    it died on a TypeError after printing half its report. The only check
    on it was the syntax check above, which that passes.

    Same reading as the forking demo: the return code, then the summary
    line, then no FAIL anywhere.
    """
    import subprocess
    script = EXAMPLES / "11-scenario-fork.py"
    if not script.exists():
        pytest.fail(f"{script.name} is missing; examples/ has "
                    f"{[p.name for p in SCRIPTS]}")
    done = subprocess.run([sys.executable, str(script)],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    assert "scenario fork      PASS" in done.stdout, done.stdout[-2000:]
    assert "FAIL" not in done.stdout


#: Who runs each script under `examples/`, as `file::test`, or why nothing
#: does. The README says the test suite runs the examples, and until 0.8.5
#: the syntax check above was all that touched `11-scenario-fork.py`, which
#: is how it could crash on every run and still pass. Every script has an
#: entry here, and the test below fails on one that arrives without one.
RUN_BY: dict[str, str] = {
    "07-research-workflow.py":
        "test_examples.py::test_the_research_workflow_runs_end_to_end",
    "08-claude-agent.py":
        "test_examples.py::"
        "test_the_claude_example_refuses_when_every_decision_fails",
    "10-forking-a-market.py":
        "test_examples.py::test_the_forking_demo_runs_end_to_end",
    "11-scenario-fork.py":
        "test_examples.py::test_the_scenario_fork_runs_end_to_end",
    "ci-selftest/baseline.py":
        "test_ci.py::test_the_self_test_agents_hold_one_threshold_and_breach_the_other",
    "ci-selftest/candidate.py":
        "test_ci.py::test_the_self_test_agents_hold_one_threshold_and_breach_the_other",
    "experiments/liquidity-crisis/experiment.py":
        "test_examples.py::"
        "test_the_liquidity_crisis_study_replays_its_recording",
    "fork-futures/fork_futures.py":
        "test_fork_futures.py::test_the_study_reruns_to_the_same_bytes",
    "integrations/callable/five_days.py":
        "test_integration_examples.py::test_the_table_matches_a_real_run",
    "integrations/claude/five_days.py":
        "test_integration_examples.py::test_the_table_matches_a_real_run",
    "integrations/finrobot/rate_shock.py":
        "test_finrobot.py::test_the_recorded_run_replays_end_to_end",
    "integrations/langgraph/rate_shock.py":
        "test_integration_examples.py::test_the_table_matches_a_real_run",
    "integrations/openai_agents/five_days.py":
        "test_integration_examples.py::test_the_table_matches_a_real_run",
    "integrations/pydantic_ai/rate_shock.py":
        "test_integration_examples.py::test_the_table_matches_a_real_run",
    "mcp-client/client.py":
        "test_mcp_client_example.py::"
        "test_the_mcp_client_example_reads_two_branches_of_one_fork",
    "rate-shock/counterfactual.py":
        "test_rate_shock_demo.py::"
        "test_the_demo_runs_end_to_end_and_writes_readable_artifacts",
    "rl-ppo/ppo.py":
        "test_rl_ppo_study.py::"
        "test_the_ppo_study_trains_and_scores_on_held_out_seeds",
    "rl-gymnasium/quickstart.py":
        "test_rl.py::test_the_quickstart_trains_and_scores_on_held_out_seeds",
    "rl-gymnasium/throughput.py":
        "test_rl.py::test_the_throughput_script_measures_every_row",
    "rl-gymnasium/study.py":
        "test_rl.py::test_the_ppo_study_trains_saves_without_pickle_and_scores",
}

#: Scripts nothing executes on purpose, with the reason.
NOT_RUN: dict[str, str] = {
    "experiments/liquidity-crisis/build_notebook.py":
        "rewrites the committed notebook; the notebook test executes the "
        "same cells without writing",
    "experiments/liquidity-crisis/charts.py":
        "a module of figures the study notebook imports",
    "experiments/liquidity-crisis/record.py":
        "records the study live, and every command but `summarise` calls "
        "a paid model; the data it writes is checked by "
        "test_the_liquidity_crisis_data_agrees_with_itself",
    "rate-shock/agent.py":
        "the agent counterfactual.py imports and runs",
}


def test_every_example_script_is_run_by_a_named_test():
    """The guard on the claim that the suite runs the examples.

    A new script with no entry fails here, and so does an entry whose test
    has been renamed away or no longer mentions the script, because either
    would leave the claim true on paper and the script unchecked.
    """
    on_disk = {p.relative_to(EXAMPLES).as_posix() for p in SCRIPTS}
    assert on_disk == set(RUN_BY) | set(NOT_RUN), (
        f"no entry for {sorted(on_disk - set(RUN_BY) - set(NOT_RUN))}; "
        f"stale entries {sorted((set(RUN_BY) | set(NOT_RUN)) - on_disk)}. "
        "Name the test that runs the script in RUN_BY, or say in NOT_RUN "
        "why nothing does.")
    assert not set(RUN_BY) & set(NOT_RUN)
    tests = Path(__file__).resolve().parent
    for script, where in RUN_BY.items():
        module, name = where.split("::")
        source = (tests / module).read_text(encoding="utf-8")
        assert f"def {name}(" in source, f"{script}: no {where}"
        assert Path(script).name in source, (
            f"{script}: {module} never names {Path(script).name}")


def test_the_claude_example_refuses_when_every_decision_fails():
    """A run that never happened must not be presented as a result.

    When no model is reachable every decision fails, and the leaderboard
    would report claude at zero pnl and no explanation accuracy -- which a
    reader cannot tell apart from a genuinely flat agent. What is checked is
    that the example says so instead, in a sentence naming the fix rather
    than a traceback, and that it prints no table at all.

    The child environment is pinned so this can never reach a provider:
    both credential variables are removed AND the base URL points at a
    closed local port. Removing the variables alone is not enough -- the
    SDK also resolves a stored `ant auth login` profile, which on a
    developer machine would turn this test into twenty billed calls.

    The example replays its recording unless the live opt-in is set, so
    this sets it: the refusal under test is the live run's.
    """
    import os
    import subprocess
    script = EXAMPLES / "08-claude-agent.py"
    if not script.exists():
        pytest.skip(f"{script.name} not present")
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:1"
    env["TRADEFLOOR_LIVE_EXAMPLES"] = "1"
    done = subprocess.run([sys.executable, str(script)],
                          capture_output=True, text=True, timeout=300, env=env)
    combined = done.stdout + done.stderr
    tail = combined[-1500:]
    assert done.returncode != 0, f"expected a non-zero exit, got 0. Output: {tail}"
    assert "tradefloor[claude]" in combined or "ANTHROPIC_API_KEY" in combined, (
        f"expected a refusal naming the extra or the variable. Output: {tail}")
    assert "Traceback" not in combined, f"refused with a traceback. Output: {tail}"
    assert "why-right" not in combined, (
        f"printed the leaderboard for a run Claude was never reached in. Output: {tail}")


@pytest.mark.needs_live_model
def test_the_liquidity_crisis_study_replays_its_recording():
    """The study's first shared day, replayed from its fixture, NOT behind
    the slow flag.

    A replay is keyed to the exact text the agent was sent, so anything that
    moves a day-zero price makes every recorded decision miss. Under
    `on_refusal="skip"` a miss is counted and the run goes on, so the market
    runs, the agent never trades, and nothing fails until the notebook looks
    for a decision at the fork. That is how the study stopped replaying at
    0.7.0 without anyone seeing it: `edgar.to_instruments` began pricing
    under the shipped default rather than under the preset the study pins,
    and only the opt-in notebook run could notice.

    One day is one decision and a fraction of a second, and it is enough:
    a mispriced universe misses on the first one.
    """
    import importlib.util
    study = EXAMPLES / "experiments" / "liquidity-crisis"
    spec = importlib.util.spec_from_file_location(
        "liquidity_crisis_experiment", study / "experiment.py")
    ex = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ex)

    from tradefloor.counterfactual import World
    from tradefloor.integrations.finrobot import FinRobotAdapter, Transcript

    small = ex.subset(ex.load_snapshot())
    agent = FinRobotAdapter(
        mode="replay", transcript=Transcript.load(ex.FIXTURE),
        fundamentals=ex.fundamentals(small), objective=ex.OBJECTIVE,
        every=ex.DECISION_EVERY, arm="shared")
    world = World(seed=ex.SEED, universe=ex.universe(small), agent=agent,
                  pins=ex.BASE_PINS, cash=ex.CASH,
                  steps_per_day=ex.STEPS_PER_DAY,
                  ticks_per_step=ex.TICKS_PER_STEP,
                  model=ex.PRESET, label="shared", on_refusal="skip")
    world.run(days=1)

    missed = [row["unusable"] for row in world.trace if row.get("unusable")]
    assert not missed, missed[0][:300]
    assert [e["step"] for e in agent.record] == list(
        range(0, ex.STEPS_PER_DAY, ex.DECISION_EVERY))


# -- the Claude example, without a model ------------------------------------
#
# Every check above that touches `08-claude-agent.py` runs it with no model
# reachable. These load it as a module and drive `ClaudeTrader` with a stand-in
# client, so what it offers Claude and when it asks are checked on every run
# without a key or a bill.


def _load_claude_example(monkeypatch):
    pytest.importorskip("anthropic")
    pytest.importorskip("pydantic")
    import importlib.util
    script = EXAMPLES / "08-claude-agent.py"
    spec = importlib.util.spec_from_file_location("claude_example", script)
    module = importlib.util.module_from_spec(spec)
    # Registered first so pydantic can resolve the `Factor` annotation, which
    # `from __future__ import annotations` leaves as a string.
    monkeypatch.setitem(sys.modules, "claude_example", module)
    spec.loader.exec_module(module)
    return module


def test_the_claude_example_offers_every_factor_the_harness_scores(monkeypatch):
    """The answer Claude may give is the list `evaluate` scores against.

    It was a list typed out in the example, and it fell behind the harness
    three times. The schema Claude is handed and the prompt it reads must
    both carry every name the harness can score, and no other:
    `fair_value_shift` moves no price and is never the answer (decision 8),
    so offering it would only offer a wrong answer.
    """
    import typing
    from tradefloor.harness import DRIVER_NAMES

    ex = _load_claude_example(monkeypatch)
    assert typing.get_args(ex.Factor) == DRIVER_NAMES
    schema = ex.Decision.model_json_schema()["properties"]["driver"]
    assert schema["enum"] == list(DRIVER_NAMES)
    missing = [name for name in DRIVER_NAMES if name not in ex.SYSTEM]
    assert not missing, f"the system prompt never names {missing}"
    assert "fair_value_shift" not in ex.SYSTEM


class _StandInMessages:
    """`client.messages` for `ClaudeTrader`: one scripted answer per call.

    An answer of None raises, the way an unreachable provider does.
    """

    def __init__(self, ex, answers):
        self.ex, self.answers, self.calls = ex, answers, 0

    def parse(self, **kwargs):
        import types
        driver = self.answers[self.calls]
        self.calls += 1
        if driver is None:
            raise ConnectionError("provider unreachable")
        decision = self.ex.Decision(weights={}, driver=driver,
                                    reasoning="stand-in")
        return types.SimpleNamespace(stop_reason="end_turn",
                                     parsed_output=decision)


def test_the_claude_example_names_the_driver_of_the_day_it_is_scored_on(
        monkeypatch):
    """Asked on the day's last step, and scored on that day only.

    `evaluate` calls `explain(day)` after the day's close and checks the
    answer against that day's attribution. The example used to ask Claude at
    the open, when all it could see was yesterday's moves, so its answer was
    about one day and scored on the next. A day whose call failed also
    reported the previous day's answer, which scored a stale guess as a new
    one. Here every call must land on a last step, each scored answer must
    be the one given that day, and the failed day must go unscored.
    """
    import types
    import tradefloor as tf

    ex = _load_claude_example(monkeypatch)
    answers = ["jump", None, "random_noise"]
    messages = _StandInMessages(ex, answers)
    trader = ex.ClaudeTrader(client=types.SimpleNamespace(messages=messages))
    asked_at = []

    class Watched:
        def act(self, obs):
            before = messages.calls
            try:
                return trader.act(obs)
            finally:
                if messages.calls > before:
                    asked_at.append((obs.day, obs.step_of_day))

        def explain(self, day):
            return trader.explain(day)

    card = tf.evaluate({"claude": Watched()}, seed=2026,
                       universe=tf.Universe.random(4, seed=7),
                       days=len(answers))["claude"]

    last = 5                         # the harness default, six steps a day
    assert asked_at == [(day, last) for day in range(len(answers))], asked_at
    assert [claimed for claimed, _ in card.explanations] == [
        a for a in answers if a is not None], card.explanations
    assert len(card.errors) == 1 and "provider unreachable" in card.errors[0]


class _ScriptedMessages(_StandInMessages):
    """A stand-in that also takes a position, so a replay has P&L to match.

    An answer of "refuse" is a refused turn, which is recorded too.
    """

    def __init__(self, ex, answers, ticker):
        super().__init__(ex, answers)
        self.ticker = ticker

    def parse(self, **kwargs):
        import types
        driver = self.answers[self.calls % len(self.answers)]
        self.calls += 1
        if driver == "refuse":
            return types.SimpleNamespace(stop_reason="refusal",
                                         parsed_output=None)
        decision = self.ex.Decision(weights={self.ticker: 0.3},
                                    driver=driver, reasoning="stand-in")
        return types.SimpleNamespace(stop_reason="end_turn",
                                     parsed_output=decision)


def test_the_claude_example_replays_what_it_recorded(monkeypatch, tmp_path):
    """Record with a stand-in client, save, load, and replay with no client.

    The replay must give the same scorecard and the same answers, and a
    replay on another seed must stop at the first day it has no answer
    for, rather than play an answer to a different prompt. Nothing here
    calls a model, so it runs on every test run, and the committed
    recording's own replay below is the only part that waits for one.
    """
    import types
    import tradefloor as tf
    from tradefloor.integrations.common import ReplayMiss, Transcript

    ex = _load_claude_example(monkeypatch)
    universe = tf.Universe.random(4, seed=7)
    messages = _ScriptedMessages(ex, ["jump", "refuse", "random_noise"],
                                 ticker=list(universe)[0].ticker)
    recorder = Transcript()
    live = ex.ClaudeTrader(client=types.SimpleNamespace(messages=messages),
                           recorder=recorder)
    first = tf.evaluate({"claude": live}, seed=ex.SEED, universe=universe,
                        days=4)["claude"]
    assert messages.calls == 4 and len(recorder) == 4
    meta = recorder.meta
    assert meta["model"] == "claude-opus-5-5"
    assert meta["model_preset"] == tf.ModelParams.from_preset().fingerprint
    assert meta["instructions_digest"] and meta["decision_schema_digest"]
    assert meta["tradefloor_version"] == tf.__version__

    path = tmp_path / "example-08.json"
    recorder.save(path)
    replayer = ex.ClaudeTrader(transcript=Transcript.load(path))
    assert replayer.client is None
    again = tf.evaluate({"claude": replayer}, seed=ex.SEED, universe=universe,
                        days=4)["claude"]
    assert again.pnl == first.pnl and first.trades > 0
    assert again.explanations == first.explanations
    assert replayer._log == live._log

    with pytest.raises(ReplayMiss, match="day 0"):
        tf.evaluate({"claude": ex.ClaudeTrader(
            transcript=Transcript.load(path))},
            seed=ex.SEED + 1, universe=universe, days=1)

    moved = Transcript.load(path)
    moved.meta["instructions_digest"] = "0" * 16
    with pytest.raises(ReplayMiss, match="instructions_digest"):
        ex.ClaudeTrader(transcript=moved)


def test_the_claude_example_says_how_to_get_a_recording_it_cannot_find(
        tmp_path):
    """A copy outside the repository finds no recording and says so.

    It must name the file and the opt-in, with no traceback and no table,
    and `--record` without the opt-in must refuse before any call.
    """
    import os
    import shutil
    import subprocess
    copy = tmp_path / "08-claude-agent.py"
    shutil.copy(EXAMPLES / "08-claude-agent.py", copy)
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                        "TRADEFLOOR_LIVE_EXAMPLES")}
    env["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:1"
    for args in ([], ["--record"]):
        done = subprocess.run([sys.executable, str(copy), *args],
                              capture_output=True, text=True, timeout=120,
                              env=env)
        combined = done.stdout + done.stderr
        assert done.returncode != 0, combined[-1500:]
        assert "example-08.json" in combined, combined[-1500:]
        assert "TRADEFLOOR_LIVE_EXAMPLES=1" in combined, combined[-1500:]
        assert "Traceback" not in combined, combined[-1500:]
        assert "why-right" not in combined, combined[-1500:]


#: The command that makes the committed recording, and the reason a test
#: that needs it skips while it is missing.
_RECORD_08 = ("TRADEFLOOR_LIVE_EXAMPLES=1 ANTHROPIC_API_KEY=... "
              "python examples/08-claude-agent.py --record")


def _committed_08_recording() -> Path:
    path = (Path(__file__).resolve().parent / "fixtures" / "claude"
            / "example-08.json")
    if not path.is_file():
        pytest.skip(f"example 08 has no recording yet at "
                    f"tests/fixtures/claude/{path.name}; make it with "
                    f"{_RECORD_08}")
    return path


@pytest.mark.needs_live_model
def test_the_claude_example_replays_its_committed_recording():
    """The default run replays the committed recording end to end.

    No key, no opt-in, and the provider pointed at a closed port, so a
    single live call would fail the run. Every one of the twenty days must
    come from the recording and the leaderboard must print.
    """
    import os
    import subprocess
    _committed_08_recording()
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                        "TRADEFLOOR_LIVE_EXAMPLES")}
    env["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:1"
    done = subprocess.run([sys.executable,
                           str(EXAMPLES / "08-claude-agent.py")],
                          capture_output=True, text=True, timeout=300,
                          env=env)
    combined = done.stdout + done.stderr
    assert done.returncode == 0, combined[-3000:]
    assert "Replaying 20 answers" in done.stdout, done.stdout[:500]
    assert "why-right" in done.stdout
    assert "Traceback" not in combined


@pytest.mark.needs_live_model
def test_the_claude_example_recording_says_what_made_it(monkeypatch):
    """The recording names its model, prompt, schema and market.

    Twenty entries, one per day on the day's last step, carrying only the
    conventional fields and no credential, with meta that matches this
    build: the default preset, this file's system prompt and answer schema.
    """
    import tradefloor as tf
    from tradefloor.integrations.common import Transcript, digest

    path = _committed_08_recording()
    ex = _load_claude_example(monkeypatch)
    recording = Transcript.load(path)
    meta = recording.meta
    for field in ("model", "recorded_utc", "tradefloor_version"):
        assert meta.get(field), f"meta is missing {field}"
    assert meta["model_preset"] == tf.ModelParams.from_preset().fingerprint
    assert meta["instructions_digest"] == digest(ex.SYSTEM)
    assert meta["decision_schema_digest"] == digest(
        ex.Decision.model_json_schema())
    assert (meta["seed"], meta["days"]) == (ex.SEED, ex.DAYS)
    assert sorted(e["day"] for e in recording.entries) == list(range(ex.DAYS))
    allowed = {"arm", "step", "day", "digest", "prompt", "response"}
    for entry in recording.entries:
        assert set(entry) == allowed, set(entry) ^ allowed
        assert entry["step"] % meta["decision_every_steps"] == (
            meta["decision_every_steps"] - 1)
    text = path.read_text(encoding="utf-8")
    for secret in ("sk-ant-", "Bearer ", "Authorization", "api_key"):
        assert secret not in text, secret


# -- what the pages say about the runs ---------------------------------------


def _flat(page: str) -> str:
    return " ".join((EXAMPLES.parent / page).read_text(encoding="utf-8").split())


def test_the_liquidity_crisis_study_names_the_preset_it_was_recorded_on():
    """The study names one preset, and it is the one its recording was made
    in and the one `experiment.py` pins.

    Through 0.10.0 the study pinned pt-v16 while the pages named the shipped
    default it was not on. It was recorded again on pt-v21, and a page that
    went on naming an earlier preset would send a reader comparing numbers
    to the wrong market.
    """
    import importlib.util
    import re

    from tradefloor.integrations.finrobot import Transcript

    study = EXAMPLES / "experiments" / "liquidity-crisis"
    spec = importlib.util.spec_from_file_location(
        "liquidity_crisis_pin", study / "experiment.py")
    ex = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ex)

    assert Transcript.load(ex.FIXTURE).meta["model_preset"] == ex.PRESET
    for page in ("README.md", "build_notebook.py", "notebook.ipynb"):
        named = set(re.findall(r"`(pt-v\d+)`", _flat(
            f"examples/experiments/liquidity-crisis/{page}")))
        assert named == {ex.PRESET}, (
            f"{page} names {sorted(named)}; the study is on {ex.PRESET}")


def test_the_liquidity_crisis_data_agrees_with_itself():
    """`data/` is written by `record.py summarise` from transcripts that are
    not committed, so what can be checked offline is checked: each summary
    against its own rows, the resample against its recorded orders and the
    canonical recording's fork-step prompts, and every file against the
    preset the study pins.
    """
    import importlib.util
    import json
    import statistics

    study = EXAMPLES / "experiments" / "liquidity-crisis"
    data = study / "data"
    reps = json.loads((data / "replications.json").read_text("utf-8"))
    decomp = json.loads((data / "decomposition.json").read_text("utf-8"))
    for summary, names in ((reps, ["control", "crisis"]),
                           (decomp, list(decomp["arms"]))):
        assert summary["replications"] == len(summary["rows"]) == 4
        for name in names:
            values = [r["mean_exposure"][name] for r in summary["rows"]]
            row = summary["per_arm"][name]
            assert row["mean_of_means"] == pytest.approx(
                statistics.mean(values))
            assert row["stdev_of_means"] == pytest.approx(
                statistics.stdev(values))
    gap = reps["gaps"]["control - crisis"]
    assert gap["positive_in"] == sum(
        r["mean_exposure"]["control"] > r["mean_exposure"]["crisis"]
        for r in reps["rows"])
    # The decomposition's control arm is the replications' control arm.
    assert [r["mean_exposure"]["control"] for r in decomp["rows"]] == [
        r["mean_exposure"]["control"] for r in reps["rows"]]

    resample = json.loads((data / "resample-fork.json").read_text("utf-8"))
    for name, rows in resample["runs"].items():
        stats = resample["stats"][name]
        nets = [r["net"] for r in rows]
        assert stats["calls"] == resample["n"] == len(rows) + stats["refusals"]
        assert stats["distinct"] == len(
            {json.dumps(r["orders"], sort_keys=True) for r in rows})
        assert stats["mean_net"] == pytest.approx(statistics.mean(nets))
        assert stats["stdev_net"] == pytest.approx(statistics.stdev(nets))
        assert all(r["net"] == sum((q > 0) - (q < 0)
                                   for q in r["orders"].values())
                   for r in rows)

    spec = importlib.util.spec_from_file_location(
        "liquidity_crisis_record", study / "record.py")
    record = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(record)
    from tradefloor.integrations.finrobot import Transcript
    entries = {e["arm"]: e for e in Transcript.load(record.ex.FIXTURE).entries
               if e["step"] == resample["step"]}
    base = entries["control"]["prompt"].splitlines()
    for name, stats in resample["stats"].items():
        lines = entries[name]["prompt"].splitlines()
        assert stats["prompt_lines"] == len(lines)
        assert stats["differing_lines"] == sum(
            a != b for a, b in zip(base, lines))
    assert record.ex.PRESET == reps["preset"] == decomp["preset"]



#: What each page says a run costs: CPU time, user plus system, measured with
#: /usr/bin/time on the release venv at 0.8.5 and rounded up. Measured first
#: on a loaded 10-core Mac at 7 to 9 s for the rate-shock demo (reviewers saw
#: 6 to 8), 85 to 114 s for 07, and about 4.5 s for the FinRobot replay, when
#: every pt-v20 engine cost about 0.7 s to build. qa085/performance took that
#: to about 0.02 s, and on the merged candidate the same runs took 4.3 s,
#: 37.6 s and 0.6 s, and 10 and 11 under a second each. Before the first
#: measurement the pages gave the rate-shock demo "about a second" in one
#: place and "two seconds" in another, and 07 "ten to twenty seconds".
#: Re-measured at 0.11.0 on a 10-core Mac (4 performance cores) at 1-minute
#: load under 10: the rate-shock demo 2.9 and 3.0 s; 07 206 s user and 1 s
#: system over 47.6 s wall, since its sweep runs eight workers, so the
#: "about forty seconds of CPU" it carried was its wall time; fork-futures
#: 7.0, 7.5 and 11.7 s user in three runs.
CPU_CLAIMS = {
    "examples/README.md": ("under five seconds of CPU",
                           "07-research-workflow.py` takes about 200 seconds of CPU",
                           "rate_shock.py` takes about a second"),
    "examples/rate-shock/README.md": ("under five seconds of CPU",),
    "examples/rate-shock/counterfactual.py": ("under five seconds of CPU",),
    "examples/07-research-workflow.py": ("about 200 seconds of CPU",),
    "examples/fork-futures/README.md": ("seven to twelve seconds of CPU",),
    "examples/fork-futures/fork_futures.py": ("seven to twelve seconds of CPU",),
    "examples/integrations/finrobot/README.md": ("about a second of CPU",),
}

#: The figures those pages carried before, each of which is now wrong: the
#: early ones understated the run, and the 0.7 s engine build is gone.
STALE_TIMINGS = ("in about a second", "runs in about a second",
                 "Two seconds, no keys", "ten to twenty seconds",
                 "each run in about a second", "0.7 seconds",
                 "about two minutes", "under ten seconds",
                 "about forty seconds", "about five seconds of CPU")


@pytest.mark.parametrize("page", sorted(CPU_CLAIMS))
def test_the_pages_agree_on_what_a_run_costs(page):
    """One figure per run, in CPU time, on every page that states one.

    A wall-clock figure depends on the machine and on what else it is
    doing, and the reviewers who found these ran on a machine shared with
    dozens of other jobs. CPU time is the figure a reader can check with
    /usr/bin/time wherever they are.
    """
    text = _flat(page)
    missing = [claim for claim in CPU_CLAIMS[page] if claim not in text]
    assert not missing, f"{page} no longer says {missing}"
    stale = [claim for claim in STALE_TIMINGS if claim in text]
    assert not stale, f"{page} still says {stale}"
