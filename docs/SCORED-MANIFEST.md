# Scored manifests: a score anyone can re-run and check (design note)

**Status:** design, written before the code; amended once before the code (rank records `Ranking.as_dict()`; a factory is recorded as referenced, not refused) (the user-feedback plan's P0-4). The code follows in the same branch and must match this
note, or the note is amended first, in its own commit.

## The gap
- `RunManifest` reproduces a **market**: the roster, the macro, the scenario path and the order log, with a behavioural era check.
- A **score** is different. `tf.evaluate` and `tf.rank` turn agents into scorecards and a ranking, and nothing records that call. A
  published score has to be re-run by hand, from prose, to be checked.

## What it does
- `tf.evaluate(..., record="score.json")` and `tf.rank(..., record="score.json")` write a **scored manifest** beside their usual return
  value. The return value doesn't change.
- `tf.ScoredManifest.load("score.json").reproduce(agents=...)` re-runs the same call on this build and compares every scorecard. It
  returns the fresh result when they all match. On the **first mismatch it raises** `ReproductionError`, naming the seed, the agent,
  the field and both values.

## What the manifest carries (JSON, canonical as RunManifest's: sorted keys, compact separators, Python's shortest round-trip float text)
- **written_by:**
  - the package version;
  - `era_fingerprint()`, the same behavioural probe RunManifest uses (reproduce refuses on another era, naming both);
  - the Python version and platform, recorded and not checked.
- **call:** `"evaluate"` or `"rank"`, and every keyword the call took:
  - seed or seeds, days, steps_per_day, ticks_per_step, cash, max_leverage, start, cash_interest, trusted_agents, history_days,
    margin_interest, reinvest_dividends;
  - for rank: oracle, benchmark and workers. workers is recorded and not used to compare, since the result must not depend on it.
- **The completeness rule, as RunManifest's.** Anything user-supplied is **embedded**, not only fingerprinted:
  - the universe (the roster itself), the macro and the scenario, each with its fingerprint;
  - the model, as its preset name or as the full coefficient dictionary of a `ModelParams`, with `model_fingerprint`.
- **agents:** each agent's name, with one of two kinds:
  - **carried**: a `StrategySpec`, embedded in full with its fingerprint. reproduce rebuilds it, so no agent needs to be passed.
  - **referenced**: a hand-written agent. The manifest records its class's qualified name and nothing it can't serialise. Since
    12-01 its **decisions** are recorded beside it (below), and reproduce replays them with no agent code. A manifest without them
    (every one written before) needs the caller to pass the agent, and its `complete` is False, with `gaps` saying why.
- **result:**
  - every scorecard's `as_dict()` (what `tests/known_answer.py` already hashes), with a SHA-256 of each and of the whole set;
  - for rank, `Ranking.as_dict()` (each agent's per-seed P&L, captures, wins and conduct counts, the reference P&Ls, the seeds and the
    fingerprints), with its SHA-256.

## What it refuses (at record time, so a manifest that can't reproduce is never written)
- a `population`: its agents are part of the market, and carrying them is RunManifest's job, not yet joined to this one. The error says
  so;
- (not refused, recorded as referenced) a `make_agents` factory for rank: a factory can't be serialised, so its agents are recorded by
  name, `complete` is False with a gap saying so, and reproduce needs the factory passed. A mapping of `StrategySpec`s is carried;
- a `macro`, `scenario` or `model` that can't be serialised. The error names it.

## Reproducing
1. **Era:** check `era_fingerprint()` first, and refuse on a mismatch, naming both builds. A different build is not a mismatch of the
   agent's.
2. **Rebuild the call:** from the embedded components. A referenced agent comes from `agents=` (evaluate) or `make_agents=` (rank),
   and a missing one is refused before anything runs.
3. **Compare:** each scorecard field against the recorded one, exact, with no tolerance. Floats come from the same arithmetic on the
   same era, so equality is the claim. Python's float text round-trips exactly, so JSON costs no precision.

## Limits, stated
- **The order-log digest is not part of this first version.** `evaluate` builds its engines inside the call, and exposing each
  engine's order log means a hook in `harness.evaluate`. The scorecard already carries the trades, turnover, impact, the equity and
  exposure curves and the fills' shortfall, so a different order stream shows up as a different card. A follow-up can add the digest
  if a reviewer wants the stream itself.
- **A referenced agent passed as `agents=` is checked only by its result.** A different agent with the same scores would pass. A
  recorded one is checked at every step (below).
- **The file digest is an accident check, not a seal.** It covers `results` only and is unkeyed, so anyone editing the file can
  recompute it. An edit to the arguments, components or agents is caught by `reproduce()` re-running, not by `load()`.

## The report
`ScoredManifest.report(path)`, or `tradefloor report score.json -o score.html`, writes one static HTML page from an evaluate manifest
alone (`tradefloor.report`). Nothing is re-run.
- **Every figure is the scorecard's own.** The page rebuilds each card from the manifest (`Scorecard(**as_dict)`) and prints its fields
  and read-only properties: P&L, return, final net worth, max drawdown, volatility, Sharpe, Sortino, the 5% expected shortfall, winning
  days, profit factor, trades, turnover, impact, leverage, rejections, the explanation score and any fees.
- **The curves:** net worth after each close, and the drawdown from the running peak (the peak starting at the cash given). Before
  writing, the report checks that the drawdown's deepest point is `max_drawdown_pct` and the last net worth is `final_net_worth`, and
  refuses rather than contradict its own card.
- **The page:**
  - inline CSS (light and dark) and inline SVG charts, each with its numbers in a table;
  - every number once more as JSON in `<script type="application/json" id="report-data">`, which never runs;
  - nothing loaded from outside;
  - every string from the manifest HTML-escaped;
  - the same manifest on the same build gives the same bytes.
- **The replay tier** (the default; `replay=False` or `--no-replay` turns it off):
  - The report re-runs the manifest with a read-only harness observer (`harness._OBSERVER`, a private context variable that is unset
    in every other run). It adds each agent's figures only after `reproduce()` matched every recorded field.
  - **Exposure:** gross exposure after each step, time in market and average gross exposure, off the reproduced card.
  - **Transaction costs:** per traded name, notional, net shares, the final price against the untraded run's, and the impact in bp,
    signed worse-for-the-trader. The total is the harness's own impact arithmetic on the same fills and prices, so it is the card's
    `impact_bps`.
  - **What moved prices:** the absolute size of each of the twelve attribution factors over the run (`engine.attribution`), and the
    dominant driver after each close, the one `explain()` is scored against.
  - A manifest that can't replay (another build, a hand-written agent whose decisions weren't recorded, a tampered card, a
    divergence) gets the file tier, with the reason on the page.
- **Not yet in it:** rank manifests, which are refused for now.
- Tested in tests/test_run_report.py.

## Tests (in tests/test_scored_manifest.py)
- **Round trip:** evaluate and rank, each recorded and then reproduced, on pt-v20 with two names and a few steps. Every card is equal.
- **A known-answer manifest:** a small evaluate of reference StrategySpecs is committed at
  `tests/fixtures/manifests/scored-evaluate-kat.json`. determinism.yml's reproducibility step reproduces it against the installed
  wheel on every target, all five on a pull request or push, which is the plan's "five platforms".
- **Mismatches:** an edited card field, a changed seed, a different agent passed for a referenced name, and a wrong era each raise,
  naming the field.
- **Refusals:** a population; an unserialisable model; reproducing a referenced manifest without its agents or factory.

## Amended 12-01: recorded decisions (backlog 112; the run-record note's first PR, ~P2-1)
- `tf.evaluate(..., record=path)` runs every hand-written agent inside a recording wrapper (`tradefloor.recorded`). The wrapper passes
  every call through unchanged: `privileged`, `spec` and any other attribute; `refusals()` and `explain()` only when the agent's are
  callable; exceptions as they are. So a run with `record=` gives the cards it gives without it (tested, the traded known answer
  included).
- **What it writes,** in a `decisions` block of the manifest (schema `tradefloor-decisions-1`), only when a hand-written agent ran,
  so a manifest of StrategySpecs alone is the document it always was:
  - per agent, a header: privileged, has_explain, has_refusals, and the agent's spec when it carries one;
  - per `act()`: the step, the day, the observation's digest and what came back (or the exception's type and message), with the
    refusal lines it reported;
  - per `explain()`: the day and the answer (or the exception).
  - Values are tagged losslessly: floats as their bits, so NaN and the infinities survive; lists, tuples and mappings by kind; the
    order types by their fields; anything else by its type name, repr, float and dtype, which is all the harness reads. So the
    harness's own validation, and the error lines it writes on the card, replay word for word.
  - The observation digest is SHA-256 of its values: step, day, steps per day, the roster, the prices, the depth (ADV) the
    participation cap is sized from, and the agent's cash and holdings.
  - The block has its own accident digest, checked by `load()`.
- **reproduce()** replays each recorded agent through a `RecordedAgent` (no model, no agent code) unless the caller passes it.
  - At every step the observation must hash to the recorded one. If not, `ReproductionError` names the agent and the step where
    the market diverged. A trusted run's message says the agent may have acted outside `act()`'s return.
  - A replay that makes fewer calls than the record holds is refused, and so is a card marked `tampered`: tampering happens in
    agent code a record can't hold.
- **Not yet:** rank's decisions, per-step fills, the JSON Lines run-record form and the bench exporter. They are the note's next PRs.
