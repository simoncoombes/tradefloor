## 0.13.3

This release updates the crate page, the MCP setup and the package metadata,
and changes no code path. No preset or known-answer digest moves, and a run
on 0.13.2 replays here bit for bit.

The MCP server has a one-line setup. With uv installed,
`claude mcp add tradefloor -- uvx tradefloor-mcp-server` adds it to Claude
Code, and other MCP clients take the same command. `tradefloor-mcp-server` is
a small PyPI package that installs `tradefloor[mcp]` and starts its server.
The `tradefloor-mcp` command from `pip install "tradefloor[mcp]"` works as
before.

The crate page on crates.io is brought up to date. Its dependency line read
`tradefloor = "0.10"`, which Cargo resolves to 0.10.x and nothing newer, and
it now names 0.13. The page describes pt-v22's opening, futures and options,
and its example numbers the trading days, which the earnings and dividend
calendars read.

On PyPI the package gains the keywords gymnasium, mcp and synthetic-data. The
MCP Registry entry has an icon.

<!-- release-note-ends -->

- `shims/pypi-tradefloor-mcp-server` holds the new package. It has its own version and no upper limit on tradefloor, so a tradefloor release reaches it without a new one. The suite starts the server from it three ways, and the `release` workflow publishes it on request.
- `rust/README.md`'s "Upgrading to 0.10.0" is now "Building structs and matching enums" and "Saving the random streams". The constructor table and the word order are unchanged. `tools/release/metadata.py` checks the page's dependency line against the release line.
- `README.md` and `docs/MCP.md` name the Cursor editor as Grok Build (formerly Cursor), its name since 2026-11-30. Its configuration files keep their `.cursor` paths.

## 0.13.2

This release updates the README and the MCP Registry entry, and changes no
code path. No preset or known-answer digest moves, and a run on 0.13.1
replays here bit for bit.

The README has a section on the hosted app at app.tradefloor.dev, which needs
no install. It gives the address that Claude, Cursor and other MCP clients
connect to, and links the hosted docs for the HTTP API and the limits. The
README also asks readers who find the package useful to star the repository,
and to say in GitHub Discussions what they are testing with it.

The MCP Registry entry now lists the hosted server beside the PyPI package,
so a client that reads the registry can connect to either one.

<!-- release-note-ends -->

- `server.json` has a `remotes` entry for `https://app.tradefloor.dev/mcp`, and `tests/test_mcp_registry.py` checks it. The registry has carried the same address since 2026-12-29, in an entry numbered 0.13.2-1 that installs the 0.13.1 package. A version with a suffix sorts below the plain one, so 0.13.2 replaces it as the latest.
- The suite's nightly job installs `safetensors` by name. The PPO study test in `tests/test_rl.py` saves its weights with it, and stable-baselines3 does not install it.

## 0.13.1

This release changes documentation, docstrings and package metadata, and
no code path. No preset or known-answer digest moves, and a run on 0.13.0
replays here bit for bit.

The package now describes itself as an open-source market simulator for
testing AI trading agents, on PyPI, crates.io, the MCP Registry, the MCP
bundle and the citation files. The PyPI and crates.io keywords add trading
and backtesting terms. The README opens with what the simulator does for an
AI trading agent, states the result of Tradefloor Bench release 0005, and
links notebook 01 in Google Colab. Notebooks 00 to 06 install the package in
their first cell when it is missing, so they run in Colab.

Text that still called pt-v21 the default now names pt-v22, and
CITATION.cff carries the Zenodo concept DOI. Three links in the Rust docs are
written so that older and newer rustdoc both accept them.

<!-- release-note-ends -->

- The one-line summary in `pyproject.toml` and `rust/Cargo.toml` reads "An open-source market simulator for testing AI trading agents." `CITATION.cff`, `.zenodo.json`, `rust/README.md`, `server.json` and `mcpb/manifest.json` carry the same phrase, which `tools/release/metadata.py` checks. The earlier phrase, "reproducible evaluation environment for financial AI agents", stays in the longer descriptions as a second clause. crates.io allows five keywords, so `market` and `deterministic` gave way to `trading` and `backtesting` there.
- The Colab guard in notebooks 00 to 06 runs `%pip install -q tradefloor` only when `import tradefloor` fails. Where the package is importable, as in CI and any local install, it prints nothing, so each cell's committed output is unchanged. Notebooks 09 and 12 read files from the repository and have no guard.
- `envelope.py`, `facts.py`, twelve other modules and `docs/SUPPORT.md` named pt-v21 as the default, which it has not been since 0.11.0. Each sentence names pt-v22 now, or dates pt-v21 as the default from 0.10.0 to 0.10.2. Figures quoted for the default are pt-v22's record values.
- Rust 1.101's rustdoc reports three explicit link targets as redundant (`PT_V1` and `settable_names` in `params.rs`, `LiveCurve` in `rates.rs`). Dropping the targets breaks the links on older versions, so the full path is the link text now.

## 0.13.0

Trading costs: `Portfolio(commission_bps=, borrow_bps=)` charges a
commission on fills and a borrow fee on shorts. The same arguments work on
`tf.evaluate`, `tf.rank`, `World`, the gym env, `MarketEnv` and the MCP
scoring tools, and both default to 0.

Results you can check: `record=` on `tf.evaluate` and `tf.rank` writes a
scored manifest, and `ScoredManifest.reproduce()` re-runs it and stops at
the first field that differs. A hand-written agent's decisions are
recorded and replay without its code. `tradefloor report MANIFEST` writes
a static HTML report. Every exported result carries a provenance label.

Also new: `Engine.fork(count, reseed=k)` for different random futures from
one state, four tail figures on `Scorecard`, and a kit for re-running a
grade in `validation/REPLICATE.md`. The Claude adapter now works with
anthropic below 1.0.

No preset or known-answer digest moves. A run on 0.12.0 replays here bit
for bit.

<!-- release-note-ends -->

- The Claude adapter's live request now gives the decision schema's string enums (`side`, `order_type`) `"type": "string"`. anthropic before 1.0 refused an enum with no type, and the `finrobot` extra pins `anthropic<1.0`, so with the `claude` and `finrobot` extras installed together every live Claude decision failed. The shared decision schema, the replay keys and the instructions digest are unchanged: only the request's copy is typed. The suite now runs `tests/test_claude_adapter.py` on anthropic below 1.0 as well.
- `fed_liftoff_gap` is a new switch, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves. The lift-off rule raises the policy rate from the zero bound once unemployment is not more than 1.0 point over target. While the rate is at or under the bound, a nonzero `fed_liftoff_gap` (settable in [-3, 3]) replaces that 1.0; above the bound it changes nothing.
- The run report's replay tier: `ScoredManifest.report()` re-runs the manifest with a read-only harness observer and, once `reproduce()` has matched every recorded field, adds each agent's exposure, transaction costs (per name, totalling the card's `impact_bps`) and price attribution (the twelve factors and each close's dominant driver). A manifest that can't replay gets the file tier with the reason; `replay=False` / `--no-replay` give the file tier alone. The observer is a private context variable, unset in every other run, so no known-answer digest moves.
- `tf.evaluate(..., record=path)` now records each hand-written agent's decisions: every step's observation digest and what `act()` returned or raised, its refusal lines and its `explain()` answers, losslessly tagged (`tradefloor.recorded`). `ScoredManifest.reproduce()` replays them with no agent code, refusing at the step where the market diverges, so the manifest is `complete`. The recording wrapper passes every call through, so a run with `record=` gives the cards it gives without it, and no known-answer digest moves. A manifest of StrategySpecs alone is unchanged. See docs/SCORED-MANIFEST.md, "Amended 12-01".
- `validation/REPLICATE.md` is a guide for a first outside re-run of a grade (pt-v21's): a one-second check with no install, the full re-run with `run-box.sh`, measured times and disk on a laptop, and how to report the result. `validation/compare_verdict.py` (standard library) compares a re-run's verdict with the published one. A verdict file records the paths and date of its run, so it can't match byte for byte. The script hashes the decision instead (what was graded, and each row's pass or fail), which must match exactly, and matches the values to a relative 1e-9. The page publishes pt-v20's and pt-v21's decision digests, and a test holds them to the committed verdicts.
- `ScoredManifest.report(path)` and `tradefloor report MANIFEST` write a static HTML report of an evaluate manifest from the file alone: each agent's figures (every one the scorecard's own field or property, the card rebuilt from the manifest), its net worth and drawdown curves, its flags and fees, and every number again as an embedded JSON block. Inline CSS and SVG, nothing loaded from outside, every manifest string escaped, the same bytes on every render. Exposure, costs and attribution need a replay and come later; rank manifests are refused for now. No preset or digest moves.
- `curve_shock` and `rate_shock` give the same stock prices on pt-v22, bit for bit: a stock's discount rate is the corporate yield (or the policy rate), and curve_shock's extra 2-year and 10-year legs reach only the Treasury indices. The scenario's comment, docs/MODEL.md and a new docs/REALISM.md limits row ("Treasury curve and stocks") say so. `tests/test_curve_shock_equity.py` pins it, so an equity channel for the Treasury curve in a future preset shows up as a deliberate change. No preset, digest or scenario fingerprint moves.
- `Scorecard` reports the tail of the daily returns: `sortino` (as `sharpe`, over the downside deviation, the form `tf.rl` scores with), `expected_shortfall_pct` (the mean loss on the worst 5% of days, at least one), `win_rate` (the share of days that gained, among those that moved) and `profit_factor` (the days' gains over their losses, in money). Win rate and profit factor are by day, not by trade, and are secondary figures. All four are read-only properties, like `sharpe`, and not in `as_dict()`, so no known-answer digest moves. Each is checked against a hand-worked value to 1e-12 (`tests/test_scorecard_tail.py`).
- `Engine.fork(count, reseed=k)` draws different random futures from one state: copy `i` takes reseed `k + i`, or a list names one per copy. Every generator moves to a reseeded stream, and every keyed draw not yet read moves through a reseed mark: report surprises, the guidance signal, the oil and rates noise, the oil forecast's paths and the arrival order. Prices, books, the economy, the earnings dates and the forecasts' long runs stay the parent's, and so does any draw already priced (the meeting in progress, a report under way). The same state and reseed give the same branch, and a reseeded branch snapshots and restores. Over 200 reseeded branches of one pt-v22 state, the 21-session index return matches 200 branches given fresh engines' generators (KS D 0.055, p 0.92; `TF_SLOW=1` runs it). `reseed=None` is the plain fork, and no preset, state hash of an unreseeded engine or known-answer digest moves. See docs/API.md, "Reseeded forks".
- `examples/rl-gymnasium/README.md` adds a follow-up to the PPO study, a negative result. Two changes were tried, each as five runs scored on 200 new held-out markets under a rule fixed before any run: a turnover penalty (0.0005 or 0.002), and five times the training steps. No run beat equal weight: every run won fewer of the 200 markets than it lost against it, 14 of the 15 significantly at the rule's threshold. The 0.002 penalty cut trading from 41-54 to 7-16 times net worth an episode, and those runs beat cash, but not equal weight. `docs/RL.md` points to both results.
- A fee schedule: `Portfolio(commission_bps=, borrow_bps=)`, also on `tf.evaluate`, `tf.rank`, `World`, the gym `TradingEnv`, `marl.MarketEnv` and the MCP tools `evaluate_strategies` and `rank_strategies`. The commission is charged on every fill, in basis points of its traded notional (a future's full contract value, an option's premium); the borrow fee in basis points a year on the short stock positions' value at the mark, one trading day at a time before the close. Both come out of cash and are totalled in `Portfolio.fees`. Both default to 0, and at 0 a run and its card are what they always were, so no known-answer digest moves. A card from a run with fees carries `fee_schedule` and `fees`, its repr names the schedule, and a scored manifest records the schedule and reproduces it. A ranking, a World's summary and manifest, and the MCP results carry the schedule only when it is set. MCP trading sessions don't take one yet. See docs/MODEL.md, "Cash and borrowing".
- `tf.evaluate(..., record=path)` and `tf.rank(..., record=path)` write a `tf.ScoredManifest`: the call, the roster, macro, scenario and model it read (embedded), and every scorecard (or `Ranking.as_dict()`). `ScoredManifest.load(path).reproduce()` checks the build's era, re-runs the call and compares every field exactly, raising `tf.ReproductionError` at the first that differs. `StrategySpec` agents travel in the file; a hand-written agent is recorded by class, the manifest says `complete: False`, and `reproduce(agents=...)` needs it. A population is refused for now. A small known-answer manifest under `tests/fixtures/manifests/` is reproduced on every CI target. Design: docs/SCORED-MANIFEST.md. No preset or known-answer digest moves.
- `tradefloor.result_provenance` labels a result: `kind` (always `"synthetic"`; `KINDS` also names backtest, paper and live), the version, preset, fingerprints, mode and seeds, an `envelope.check` verdict when the caller passes one (its reasons verbatim, never "inside" by default), and `EXECUTION_CAVEAT` when the result prices trading. `Scorecard.to_record()` and `tca.Execution.to_record()` add it to `as_dict()`, `rl.compare(...).to_dict()` carries it, MCP results name their kind, and `evaluate_strategies` adds the execution caveat when an entrant traded. `as_dict()` is unchanged, so no digest moves. See docs/REPRODUCIBILITY.md, "Result provenance".
- `tradefloor.rl` accepted only an env without a `seeds` pool for scoring, because a seed outside the pool runs a pool market. It now accepts a pool that is exactly the scored seeds, and still refuses any other, a training pool that happens to contain them included. A pool of exactly the scored seeds runs each seed's own market, bit for bit as a fresh build (tested on pt-v20 and pt-v22), and builds each market once however many policies are scored on it: 8 policies on 100 pt-v22 markets took 12 minutes.
- `examples/rl-gymnasium/throughput.py` times all three registered ids by default (`Trading-v0`, `Portfolio-v0`, `SingleName-v0`), sync and async vector envs at 1, 2, 4, 8 and 16 workers, each row timed three times with its range, and `--json` writes every number with the machine, the CPU and where `tradefloor` was installed from. A market already built in a process is reused for the same seed and market arguments (`Trading-v0` and `Portfolio-v0` share them), so each id times its new-market resets on held-out seeds no other id met; on a shared seed the second id would time a reuse, not a build.
- `examples/rl-gymnasium/study.py` trains PPO from five policy seeds on `Portfolio-v0` (200,704 steps each over a pool of 256 markets, behind `VecNormalize`) and scores every run on the first 100 held-out markets beside cash, equal weight and random actions. Each run is saved as safetensors weights and JSON statistics, so loading one reads no pickle. All five lost to equal weight on 79 to 88 of the 100 markets: each trades 40 to 54 times its net worth an episode, against 1.35 for equal weight. The example README has the table.

## 0.12.0

Reinforcement learning. `import tradefloor.gym` registers
`Tradefloor/Trading-v0`, `Portfolio-v0` and `SingleName-v0`, each pinned to
pt-v22 and passing Gymnasium's checker; `PortfolioMO-v0` gives
MO-Gymnasium a vector reward. `tradefloor.marl.MarketEnv` puts several
learning accounts in one market as a PettingZoo ParallelEnv.
`tradefloor.rl` scores any policy, a Stable-Baselines3 model included, on
held-out markets, and adds stress tests over forked scenarios, local
Minari datasets and a validation callback for training. `docs/RL.md`
documents every space, reward and ending. All of it is optional:
`pip install "tradefloor[rl]"`.

Also new: `tradefloor ci compare` for agent checks in CI, a Claude adapter
on the shared adapter layer, and `Sim.fork()` in the browser build.

Four switches for the next preset are 0.0 on every preset. No preset or
known-answer digest moves, so a run on 0.11.0 replays here bit for bit.

<!-- release-note-ends -->

- `import tradefloor.gym` registers three Gymnasium environments: `Tradefloor/Trading-v0` (a target weight per name, long and short, under the 2x cap), `Tradefloor/Portfolio-v0` (a long-only allocation whose last entry is cash) and `Tradefloor/SingleName-v0` (`Discrete(3)`: short, flat or long one name). Each pins `pt-v22`, 8 names (`Universe.random(8, seed=7)`, one for SingleName), 20 days of 6 steps and a `log_return` reward, and passes `gymnasium.utils.env_checker.check_env` with only the two warnings about the observation's infinite bounds. `gym.make_vec` (sync and async) and Stable-Baselines3's `make_vec_env` work. `docs/RL.md` documents every space, reward and ending.
- `TradingEnv` takes `action_mode`, `reward` (`pnl`, `return`, `log_return`), `turnover_penalty`, `drawdown_penalty`, `seeds`, `render_mode` (`ansi`), `margin_interest` (borrowed cash pays the policy rate before each close, as `tf.evaluate` charges it; a bare `TradingEnv` never did, so it stays off there and is on for every registered id), and `names`/`roster_seed` when no `universe` is given. Every default is the behaviour it had, so an existing env runs the same episodes and pays the same rewards. `info` gains `pnl`, `return`, `turnover`, `trading_cost` and `drawdown`; the step's trading cost is reported, not charged again. A pool of `seeds` builds each market once and forks it at every reset, which skips the 504-session prehistory pt-v22 plays at construction and runs the episode a new build runs, bit for bit.
- `tradefloor.gym.HELD_OUT_SEEDS` holds 10,000 evaluation seeds at and above 2**32, where no reset's drawn seed can land.
- `tradefloor.rl` scores a policy on chosen seeds from the account: total return, drawdown, Sharpe, Sortino, gross, turnover, trading cost and refusals, with `compare` pairing policies by seed under an exact sign test. A policy is anything with `act(observation)`; `rl.from_sb3` wraps a loaded Stable-Baselines3 model, carrying recurrent state and a frozen `VecNormalize`, and never opens a file. `rl.cash`, `rl.equal_weight` and `rl.random_actions` are the reference policies.
- `TradingEnv(scenarios=...)` gives each episode a stress path, a `tf.Scenario`, a packaged scenario's name or None, drawn per reset from the env's generator or chosen with `reset(options={"scenario": ...})`. The label is `env.scenario_label`, kept out of `info` and the observation. `env.fork(count, scenario=...)` copies an env mid-episode, engine, account and counters, so a copy stepped with the same actions runs the original's episode bit for bit, and `scenario` replaces the path from the next open. Without `scenarios` nothing changes, including the sequence of drawn seeds.
- `tradefloor.rl.stress_test` runs a policy to a step, forks the env into named branches and finishes each with a copy of the policy, recurrent memory included, then pairs every branch with the first by seed.
- `tradefloor.marl.MarketEnv` is a PettingZoo `ParallelEnv` of several trading accounts on one engine, passing PettingZoo's `parallel_api_test` and `parallel_seed_test`. Each agent has its own account and sees only its own holdings; all choose before any executes, execution follows the engine's seeded arrival shuffle (or the env's own seeded shuffle on a preset without one), and the step's combined flow reaches the session as one footprint. With one agent it runs `Trading-v0`'s episode bit for bit. PettingZoo is optional and no extra installs it.
- `TradingEnv(reward="vector")` returns three objectives a step, log return, minus turnover and minus the drawdown's growth, with `reward_space` as MO-Gymnasium expects; turnover measures trading, whose cost is already in the log return, so nothing is counted twice. `Tradefloor/PortfolioMO-v0` registers `Portfolio-v0` with it, its checker off as `mo_gymnasium.make` turns it off, and `mo_gymnasium.wrappers.LinearReward` weighs it back to one number.
- `tradefloor.rl.collect_dataset` writes a policy's episodes on chosen seeds as a local Minari dataset, with the env id, preset, version, seeds and policy in its description and no author unless given. It refuses `HELD_OUT_SEEDS` unless asked, and `record_infos=True` stores the account's figures through `tradefloor.gym.AccountInfo`, which gives a reset the keys of a step.
- `tradefloor.rl.validation_callback` is a Stable-Baselines3 callback that scores the policy being trained on validation seeds every so many steps and logs the account's figures under `tradefloor/`. `rl.VALIDATION_SEEDS` start at 2**33, apart from training draws and from `HELD_OUT_SEEDS`, which the callback refuses.
- `examples/rl-gymnasium/quickstart.py` trains PPO on `Portfolio-v0` over 32 training markets and scores it beside cash, equal weight and random actions on 10 held-out seeds.
- `tradefloor ci compare` runs a baseline and a candidate agent on the same seeds, each on its own copy of each seed's market, and reports median return, worst drawdown, impact, refused orders, errors, the seeds each one won and the two-sided sign test. `--max-drawdown`, `--max-drawdown-increase`, `--min-median-return`, `--min-median-return-delta` and `--max-errors` set thresholds; the command exits 0 when all hold, 1 when one fails and 2 on arguments it cannot read. `--json` writes the report (`report_version` 1) and `--markdown` appends a summary to a file such as `$GITHUB_STEP_SUMMARY`. `tradefloor.ci.compare` is the same thing from Python. The module calls no network and no preset or known-answer digest moves.
- `.github/workflows/evaluate.yml` is a reusable workflow over that command. It compares a pull request's agent file with the same file at the base commit, writes the summary on the run, uploads the JSON, and runs with a read-only token and no secrets. A pull request comment is a second, optional workflow, `.github/workflows/evaluate-comment.yml`, that the caller grants `pull-requests: write` and skips for a fork's pull request. `.github/workflows/evaluate-selftest.yml` runs `evaluate.yml` on this repository on every pull request that touches it.
- `cycle_hazard_compound` and `phase_entry_shock_once` are two new switches, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves. `cycle_hazard_compound` (refused unless `cycle_hazard_per_month` is 1.0) reads the cycle's daily transition probability as `1 - (1 - h)^(1/m)` instead of `h/m`, in the roll, the stationary opening and the forecast alike. `phase_entry_shock_once` fires the growth shock on entering a phase (its uniform, and the target redraw under `phase_target_range_draw`) on the phase's first session instead of its first two.
- `book_settle_every_order` is a new switch, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves. Each tick's settlement book keeps 32 orders a side and trims the worst-priced, so past 32 agent orders at or inside the ladder's prices the rest, and the maker's deeper levels, were left out of that tick's settlement: on pt-v22 forty one-share bids a cent inside the spread filled 32 in one tick and 8 in the next. On, each settlement keeps every resting order. It takes no draw and carries no state.
- `oil_forecast_path_law` is a new switch, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves. At 1.0 oil's block reads growth's mean over paths the forecast simulates by the law itself, in place of the believed phase held or `oil_forecast_cycle_growth`'s cohorts: at a close, 20 paths start from the close's public state (a phase drawn from the belief, an age from that phase's stationary law under the full law, growth at the published figure plus a difference drawn from the law's own spread of growth about it at that phase and age, the close's central bank, the market's belief and index), and each takes the law's close at every session with draws from a generator of its own (tag "OILP", per close): the nowcast's report and the belief's update; the session's index, whose return is the move in its fair value on the path's own economy (each name's target P/E and volatility discount, and the earnings' restatement) plus a normal at the forecast's variance of the index; the market's P/E on that index; the economy's step; the cycle's transition at the law's probability on the path's own state; the earnings cycle's pull, the volatility feedback's exposure, the meeting and the earnings anticipation. The transition is read on an exponential clock, the daily roll in distribution, and the start and the first clock are stratified across the paths. The paths are held for the four closes after the one that simulates them and are carried in the snapshot and the state hash (`oil_path_hold`, tag 85, only with the switch on), so a restored engine reads the same paths; the start's law the next simulation draws on is worked out once per process, so a restore in another process can leave the original's forecast at that simulation. No free parameter; the number of paths and the hold are cost (a traded history at most 10% slower; Monte Carlo error 0.068 $ a forecast at 126 sessions). It changes what the forecast publishes and nothing in the law.
- `oil_path_law_zero_return` is a new switch for the path law's start, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves; it is refused without `oil_forecast_path_law`. The start law's long run plays a copy of the engine taken at the first forecast close, whose companies keep that close's day return, so every close of the long run read that one market return. At 1.0 the copy's companies stand at their close and the long run reads a return of zero. On 20 desk seeds (v23 step 4c, R2-COMB) it took the share-weighted root mean square of the oil forecast's by-phase bias at 126 sessions from 0.62 $ to 0.49 $; contraction's overshoot went from +1.77 (0.58) to +1.49 (0.53), peak's error from -1.33 (0.49) to -0.76 (0.44), and expansion's from -0.15 (0.09) to +0.17 (0.11). It changes what the forecast publishes and nothing in the law.
- `oil_path_law_belief_start` is a new switch for the path law's start, 0.0 on every preset and left out of the model's digest, so no preset or known-answer digest moves; it is refused without `oil_forecast_path_law`. The standing start takes a path's phase from the belief and its age and growth from that phase's own law, which is the law by TRUE phase. At 1.0 each path's start (its true phase, its age and its growth less the published figure) is drawn jointly from the start law's long run's closes whose believed phase is the close's own. Read on 20 desk seeds (v23 step 4c, R2-COMB) only together with `oil_path_law_zero_return`: against that switch alone, the share-weighted root mean square of the by-phase bias at 126 sessions went from 0.49 $ to 0.42 $, peak from -0.76 (0.44) to -0.15 (0.44) and contraction from +1.49 (0.53) to +1.22 (0.59), but trough got WORSE, from +0.17 (0.36) to -0.51 (0.50), a paired change of -0.69 (0.36) $. It changes what the forecast publishes and nothing in the law.
- `pinned_vix_variance_map` and `pinned_vix_variance_map_exponent` are a new dial and its exponent, 0.0 and 2.327 on every preset and left out of the model's digest at those values, so no preset or known-answer digest moves. On, a forced close (a pin with `vix_sets_variance`) sets the market variance at which the index identity's total is the tape's map, rho x (VIX / 20)^(exponent - 2) x (VIX / 100)^2 / 252, in place of the law's fixed point. The tape's next-session squared return less the VIX move's part reads rho 0.263 (se 0.015) at a VIX of 20 and an exponent of 2.327 (se 0.190) on ^GSPC and the Cboe VIX close over 1990-2025. A free run and an unforced pin are the runs that stood, bit for bit (`tests/test_pinned_vix_variance_map.py`).
- MODEL.md's known gaps are re-measured on pt-v22. A pinned change of phase takes the entry growth shock on pt-v21 and pt-v22 (`macro_pins_hold`); only pt-v20 and earlier lack it. The buyback factor's price-reading and mid-run-listing credit are closed on pt-v21 and pt-v22 (`buyback_accrual`), but no preset retires shares. The frozen permanent corporate yield and the closing tick's fills at book prices still hold on pt-v22, with measurements.
- MODEL.md's known gaps said `h/21` runs high against the compound form. It runs low: by about 5% at a monthly hazard of 0.1 and 15% at 0.3.
- The browser binding gains `Sim.fork()`, a clone of the core engine as `Engine.fork` is in Python, and `tools/wasm/build.sh` now writes a `--target web` build beside the nodejs one. `tools/wasm/check_web.mjs` loads the web build in node, checks both fixed-simulation pins and checks that a sim forked on day 3 matches a straight run on day 7 to the bit. No trajectory, preset or digest moves.
- `examples/mcp-client/` is a Python MCP client for the MCP server over stdio. It opens a seeded session, forks it, sends one order in one branch and prints the difference, with no key. `examples/README.md` gains a "Starter projects" table that points each of five starting points at an existing example.
- `examples/12-ai-vs-traditional.ipynb` runs `08-claude-agent.py` as a notebook: the recorded Claude agent beside buy-and-hold, momentum, mean reversion, random and the Oracle on one market. It loads the script and calls its `main`, so the script stays the source of truth. Offline it replays `tests/fixtures/claude/example-08.json`; with `TRADEFLOOR_LIVE_EXAMPLES=1` and a key it makes 20 calls.
- `examples/rl-ppo/` is a study that trains a Stable-Baselines3 PPO agent on `TradingEnv` for 8,192 steps and scores it on 20 held-out seeds beside cash, equal weight and the untrained network. Trained PPO beat cash on 4 of the 20 and equal weight on 5. It needs `stable-baselines3`, which no extra installs, and the nightly suite runs its test.
- `tradefloor.integrations.claude.ClaudeAdapter` runs a Claude model through the Anthropic Python SDK on the shared adapter layer: the observation allowlist, two-stage validation, record and replay, and fork. It sends the decision schema as `output_config.format`, not as a forced tool call. It installs with the existing `claude` extra, and live mode needs `model=` because it names no default. The tests drive the real SDK client over a local HTTP transport, and the committed recording was written by a stand-in client, so no request has been sent to the Anthropic API.
- `examples/integrations/claude/five_days.py` runs the five-day mean-reversion rule through `ClaudeAdapter` and a real `anthropic.Anthropic` client whose HTTP transport answers locally. Offline it prints the same scorecard as `callable/five_days.py`: 20 days, 13 trades, -2.03%, +0.07 bps. With `TRADEFLOOR_LIVE_EXAMPLES=1` and a key it calls `claude-opus-5-5` instead.
- The package's stated purpose is one sentence everywhere it is described: `CITATION.cff`, `.zenodo.json`, the crate page, `server.json` and the MCP bundle's manifest now carry pyproject.toml's "reproducible evaluation environment for financial AI agents". The README and MODEL.md count eight packaged scenarios, where they said seven after `recession_2008` shipped in 0.11.0. SECURITY.md names 0.11.x as the latest supported line, where it said 0.9.x.
- `tools/release/metadata.py` reads the description, the scenario files, the engine's preset list and the MCP server's tool registrations, and `tests/test_metadata_consistency.py` checks each sentence that states one of them, together with SECURITY.md's latest release line.
- New community files: `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1, with reports through the private advisory form), `ROADMAP.md`, a feature request template and a benchmark submission template. CONTRIBUTING.md gains a section on scientific and benchmark changes and drops its reference test counts. The suite and determinism workflows run with a read-only token.
- `examples/fork-futures/` is a new study. `fork_futures.py` runs one seeded market for 40 days with a buy-and-hold portfolio in it, forks the world into a control and the packaged `rate_shock`, `recession` and `liquidity_crisis` scenarios, runs each branch for 80 more days, prints the levels it plots and writes the four equity curves as two SVG files, one for a light page and one for a dark one, with the standard library alone. The caption carries the version, preset and seed the library reports. `tests/test_fork_futures.py` runs it twice and requires the same bytes, and `examples/fork-futures/figure/` holds the committed copy drawn on 0.11.0 and pt-v22.
- The README is reordered: the stated purpose and the fork figure first, then why the project exists, install, the first run, forking with `tf.World`, agent evaluation with `tf.evaluate` and `tf.rank`, Tradefloor Bench, integrations and documentation. Reproducibility, realism and the checks before a result is published move under one heading, Method and limitations, with every measurement kept. The fork example now uses `World.fork`, `World.apply` and `tf.compare` and prints a real comparison, in place of the `tf.branch` loop it showed before. The figure at the top is the one `examples/fork-futures/` draws, and the animation from tradefloor.dev moves under Forking a market.
- The README is cut from 605 lines to 172. It keeps the purpose, the install line, the first run, the fork block, a table of further reading, three limits, and the contributing, citation and license sections. The sections it gave up moved whole: the contents table, price attribution, the fork output, the rate-shock demo, the fork figure's animation and the scenario section to the new `docs/API.md`; the MCP install lines and the Claude Desktop, Cursor and VS Code entries to the new `docs/MCP.md`; the `tf.rank` example and its output to `docs/AGENTS.md`; pt-v22's long-run count to `docs/REALISM.md`; and the note on pt-v22's contracts to `docs/REPRODUCIBILITY.md`. The checks that read those sentences in the README read them where they are now, and `tools/release/metadata.py` counts the scenarios and the MCP tools in `docs/API.md`. `examples/README.md` said the factors of notebook 03 sum to every move, and they sum to the mispricing's move.

## 0.11.0

pt-v22 is the default preset. It lists contracts beside the stocks: index
futures with a night session, policy-rate, term-rate and oil futures, and
American options on every name. An agent trades them by symbol in whole
contracts and exercises an option at a close with `tf.Exercise`. pt-v22
passes all 190 rows that count toward its grade over 21 years, and reports
41 more, five outside their marks (`validation/pt-v22/`).

Margin is set at every close. A future is margined from a risk scan and pays
its move to the day's settlement mark in cash. A name's options and stock
are margined together: the worst loss
over ten moves of the name up to 15% either way, and at least $.375 a share
for each option. An order that would leave equity under the initial margin
is refused with `MarginError`. A close under the maintenance level makes a
call due by the next open. If equity isn't back at the initial margin then,
or the close left the account below zero, the account's contracts and its
options' stock are sold at the market.

`Scenario.load("recession_2008")` adds the 2007-09 recession, with the VIX
on its 2008-09 path. `tradefloor.contracts.explain_move` says why a
contract's price moved, and a strategy spec can hedge with the front index
future.

**What breaks.** A run that leaves `model` out gives pt-v22's market;
`model="pt-v21"` keeps 0.10.2's, and every preset replays as it did. On the
default an agent's observation carries the contracts (payload version 3).
The Rust crate's API only grows.

<!-- release-note-ends -->

### pt-v22 as the default

From 0.11.0 the library's default preset is pt-v22 (`DEFAULT_PRESET_NAME`,
`Engine::default_model`); pt-v21 stays selectable by name and replays
exactly. Every seeded default trajectory changes: `KAT_VERSION` goes to 30
and `tests/known_answer.json` is re-based. The default market lists
futures, options and margin, so an agent's observation on it carries
`index`, `futures`, `margin` and `options`: payload version 3, which
adds those keys only on a model that lists contracts. On pt-v21 the
payload is version 2's, and a recording made on the old default replays
with `model="pt-v21"`.

### pt-v22: the contracts

**pt-v22** lists contracts beside the stocks, and an agent trades them by
symbol in whole contracts, as it trades a ticker:

- **Index futures** on a price index of the roster: the front two
  quarterly contracts, each named by its expiry session (`IDX.F0056`) and
  priced at its carry fair value plus a basis, with its own book and a
  night session from the close to the next open. Each settles in cash on
  the index of its expiry session's opening prints.
- **Rate futures**: monthly policy-rate futures (`FF`) and quarterly
  term-rate futures (`TR3`), priced on the policy rate the market expects
  plus a premium, settling in cash at 100 less the period's rate.
- **Oil futures**, monthly, priced on the oil price the market expects and
  settling in cash on the oil price at expiry.
- **Single-name options** on every name: American calls and puts, 100
  shares a contract, quoted by a dealer from each name's volatility
  surface. A holder exercises at a close with `tf.Exercise`; exercise and
  assignment move the shares and the strike at the close.

Margin works as a clearing house's does. Each future asks an initial
margin set at each close from its recent volatility, and a maintenance
margin of the initial over 1.1. A name's options are margined with the
stock held in it as FINRA's portfolio margin is: the largest loss over ten
equidistant moves of the name from 15% down to 15% up, netted within the
name and summed across names, so a covered call asks less than a naked one,
and at least $.375 a share for each option. Stock an exercise or an
assignment delivered into an account that no longer holds the name's
options asks 15% of its value from the close it arrives. A future pays its
move to the day's settlement mark in cash at each close. A close that leaves equity under the
maintenance margin makes a margin call, and if equity is still under the
initial margin at the next open, every contract held is closed at the
market, and so is the stock in each name whose options the account held or
took delivery in. Each sale is sent again for what is left while the market
still buys, as a broker works the order; a long option nobody bids stays
held. An order that would leave equity under the initial margin
it then asks is refused with `MarginError`. `Portfolio.margin(engine)` reads
the account's requirement and any open call.

The MCP server's `list_contracts`, `quote_contracts` and `option_chain`
read a session's contracts, and `session_step` trades and exercises them.
The framework payload, the Arrow tables and the WASM build show them too.
Listing the contracts moves no stock price.

### The 2008 recession scenario

`Scenario.load("recession_2008")` is a new packaged scenario: the 2007-09
recession on the NBER's months, with every company's earnings cut to 70% by
the trough, the credit spread over the 10-year widened 150 basis points, and
the VIX on its real 2008-09 path from Lehman, as a multiple of the model's
own VIX on that day. pt-v22's recession rows are read on it. The older
`recession` scenario and the fingerprint batteries are unchanged.

### The causes of a contract's price change

`tradefloor.contracts.explain_move(before, after, quantity)` says why a
contract's price moved between two of its quotes: a future's move as the
index carried to expiry, the rest of its carry and the change in its basis;
a rate future's as the expected policy rate, its premium and the basis; an
option's as its delta and gamma on the underlying's move, its vega on the
change in implied volatility, its theta over the sessions passed, and the
rest. The parts sum to the move, and in dollars they are a position's P&L
by cause. It reads the two quotes only.

### Specs that hold the index future

A strategy spec can hold the front index future beside its stock book: a
`contracts` section, `{"index_future": {"hedge_ratio": 1.0}}` to offset the
book's dollars or `{"index_future": {"weight": 0.5}}` for a share of net
worth, sized in whole contracts at each decision and rolled to the next
contract (`StrategySpec.with_index_future`). A spec without the section
serializes and fingerprints exactly as before, and on a model that lists no
index futures the section trades nothing. Neither change moves a price:
every known-answer digest is where it was.

### Dividends in MCP sessions

An MCP market session now pays dividends. On pt-v21 a holder in a session
took the ex-date price drop and was never paid, so its net worth and P&L
read low; the session now collects them at each open, reinvested in the
paying name as `evaluate` does, and a portfolio shows `dividends` once any
are paid. A holder through an ex-date is paid what `evaluate` pays it on
the same market, and a fork, a rewind or a replay of the session's orders
pays each ex-date once, with every known-answer digest where it was.

### The index options' forward from the listed future

`options_index_forward_from_future`, 0.0 on every preset: the index
options' dealer takes an expiry's forward from the book mid of the listed
index future of the same expiry, so the chain meets put-call parity against
the future the market trades, not against a carry the future's basis
departs from. Expiries without a future keep the carry, and every
known-answer digest is where it was.

### A held future settles from its own expiry's rows

`Portfolio` settled an expired future by reading every settlement of the
history at each open and close. With the index options listed every
expiry adds some 700 rows, so a long traded run slowed in proportion to
its length at every step. It now reads each held contract's expiry session
and the sessions after it until the contract's row appears. The rows found
are the same, and a traded history's net worth, settlements and margin
records are identical (`tests/test_futures_accounts.py`).

### Company news released through the session

- `news_session_release_share` is a new dial, 0.0 on every preset and left
  out of the digest there: the share of the session's endogenous company news
  released during the session on the measured profile, rather than at its
  first tick. An event's release minute comes from its occurrence uniform, so
  no draw is added; from its release it is absorbed on the `news_absorption_*`
  profile over what is left of the session. The sandbox's `news()` holds an
  event back until `session_tick` reaches its release. On the certified
  forty's 8-Ks without item 2.02 (2014-2025, 1,372 in-session filings), 0.6%
  land in the first minute and 4.7% in the first half hour; the model's first
  tick prices about 0.6 of the session's news.

### A pinned VIX's same-day return

- `pinned_vix_return` is a new dial, 0.0 on every preset and left out of
  the digest there: the index's same-day return on a pinned VIX's change, a
  share per VIX point. A replay that pins the real VIX overwrites the VIX the
  day's return would have moved, so the index fell with no regard to the
  VIX's moves (2008: a slope of -0.047 on the log VIX change, R^2 0.02,
  against the S&P 500's -0.217, R^2 0.61). Off zero, each pin sets the
  session's mean market move to `-b` times the VIX's change, less what the
  `pinned_vix_feedback` discount already priced, spread over the session's
  ticks at each name's beta; the variance trim reads the whole move. The
  S&P 500 measures -0.5375% a point (se 0.0249, 1990-2025), flat across the
  VIX's level. No draw; free sessions are untouched.

### The 2-year as the expected path plus a term premium

- `treasury_2y_expected_path` is a new dial, 0.0 on every preset and left
  out of the digest there: the share of the 2-year's daily target taken
  from the expected policy path plus a term premium. At 0.0 the target is
  the blend `0.85 (ff + priced) + 0.15 x 10y`. The path is the mean, over the next 504
  closes, of the policy rate the standing forecast expects, the rate the
  term-rate strip prices before its premium. The premium is ACM TP02's
  mean, 43.3 bp (NY Fed monthly, 1961-2026), plus 0.452 of the 10-year's
  own term-premium state (TP02's slope on TP10). No draw. The pull, the
  noise and the meetings are unchanged.

### The close's growth priced at the open

- `remark_growth_open_share` is a new dial, 0.0 on every preset and left out
  of the digest there: the share of the growth in the close's macro re-mark
  (the change in fair value with only nominal output brought forward, and the
  aggregate level's close step) that waits for the next opening print
  instead of entering at the re-mark. The re-mark's news (rates, the VIX, the cycle) stays at
  the close. The mispricing is unchanged, so the open takes the rest on the
  night; no draw and no state. Read only with `macro_publication_repricing`;
  refused without a night split. On the forty names 2015-2025 the night
  carries 0.707 of the mean daily log return; the model's, with the whole
  re-mark at the close, about 0.15.


### A fast return memory on the market's variance

- `market_vol_leverage_fast` and `market_vol_leverage_fast_half_life` are new,
  0.0 on every preset and left out of the digest there: a second return memory
  on the market factor's variance beside `market_vol_leverage`'s, at its own
  half-life. The VIX's read-back and the forecast take it at its mean over the
  VIX's 21-session window. Its state is carried by the snapshot and the state
  hash only while it is set. On the S&P 500, 1990-2025, a day's return moves
  the next week's realised volatility by its sign: a two-sd fall raises it by
  0.24 in logs and a two-sd rise lowers it by 0.13, and most of that is gone
  within twenty sessions.
- `market_vol_leverage_fast_up` is new, 0.0 on every preset and left out of
  the digest there: the share of a fall the fast memory ignores, re-centred,
  so at 1.0 it counts rises only and a rally calms the next sessions. On the
  S&P 500 a two-sd rise lowers the next week's realised vol by 0.13 in logs.

### The market's next-session reversal

- `market_factor_reversal` is a new dial, 0.0 on every preset and left out of
  the digest there: the share of yesterday's whole market factor each name
  gives back over today's session, moved into the fair-value level so it does
  not revert. No draw and no state of its own. The S&P 500's daily return has
  a lag-1 autocorrelation of -0.079 over 1990-2025 and its variance ratios
  fall to 0.76 by 21 sessions; the E-mini future reads the same.
- `market_factor_reversal_vix_power` is new, 0.0 on every preset and left out
  of the digest there: the reversal's share follows the VIX as `k (X/20)^q`.
  The S&P 500's next-day reversal is near zero under a VIX of 30 and -0.17
  above it; `(X/20)^2` fits best.
- `market_factor_reversal_transient` is new, 0.0 on every preset and left out
  of the digest there: the share of the reversal that stays in the name's
  mispricing instead of moving to the fair-value level. At 1.0 a move is
  still partly undone the next session, but the level keeps every move whole,
  so a crash is not taken back. No draw and no state. The S&P 500's variance
  ratios fall to 0.78 by 10 sessions and stay there out to 252 (0.79), which
  the model already reads at 252 without the reversal.

### The index smile's term scaling

- `surface_index_tenor_exponent` is new, 0.0 on every preset and left out of
  the digest there. Off zero the index's SSVI power law is read at the
  21-session fit's total variance and falls from there as `theta^-x`, in
  place of `surface_curvature_exponent`: the 21-session smile, its VIX and
  its SKEW are unchanged, and the at-the-money skew scales with the tenor as
  `T^-x` (about `T^-0.4` on the S&P). Index only; read only with
  `surface_ssvi` set.
- `surface_index_tenor_strip` is new, 0.0 on every preset and left out of
  the digest there. At 1.0 the term scaling holds each tenor's strip (the
  VIX formula's variance) where SSVI's own power law puts it, in place of its
  at-the-money variance: the VIX9D, VIX3M, VIX6M and VIX1Y strips are
  unchanged and the scaling moves variance between the money and the wings.

### The forecast's nowcast of the VIX's slow level

- `forecast_vix_level_nowcast`, `forecast_vix_level_nowcast_half_life` and
  `forecast_vix_level_nowcast_centre` are new, 0.0 on every preset and left
  out of the digest there; the first is refused without
  `forecast_horizon_sessions` and `vix_level_sigma`. Off zero the engine keeps
  the published VIX's log average (snapshotted and hashed only then) and the
  forecast takes the VIX's slow level, which it cannot see, as the gain times
  the average's gap to the centre, decaying at `vix_level_persistence`. A
  projection fitted on held-out histories. It changes only what the forecast
  publishes.

### The VIX futures premium's response

- `futures_vix_premium_response` is a new dial, 0.0 on every preset and left
  out of the digest there; refused without `futures_vix_listed`. It moves the
  VIX futures premium's slope on the VIX from the frozen level slope `b(n)`
  (+0.02 to +0.19 a VIX point) toward its time-series response measured on
  CFE VX, 2004-2026: a contract's daily change less the tape's own expected
  change of its settlement, per point of the day's VIX move, -0.072 (se 0.053)
  and flat in tenor. At 1.0 a VIX jump compresses the premium, as on CFE,
  with no draw and no state of its own.

### Margin on the shares an assignment delivers

Stock held in a name an exercise or an assignment delivered shares in,
while the account holds none of that name's options, is margined on its own
scan, `Engine.stock_margin`: 15% of the shares' value, the loss at the end
of the portfolio-margin range.
The close the shares arrive at calls any shortfall, even when the
assignment settled the account's last option. Stock in a name the account
took no delivery in asks nothing, and every known answer is where it was.

### A liquidation takes the stock with the contracts

An unmet margin call closes the account's futures and options at the open,
and the stock in each name whose options it held or that an exercise or an
assignment delivered shares in. An assignment can hand an account several
times its equity in shares, and a liquidation takes them. Each sale is sent
again for what is left while the market still buys: a dealer shows a few
levels and bids nothing under a cent, so one order could leave much of a
position unsold. Stock in other names is kept. Accounts without single-name
options are unaffected; known answers are unchanged.

### A single name's premium shaped in tenor

`surface_name_term_slope` is a new dial, 0.0 on every preset and left out
of the digest there. Off zero each name's implied variance at `t` sessions
takes a further log premium of the slope times `ln(t / 63)`, on top of
`surface_name_premium` and the index's term premia, so a name's 63-session
point is where it was and, with a positive slope, its shorter tenors fall.
The earnings reports' variance is not scaled. It prices options only:
stock prices and every known answer are where they were.

### A name's reports priced on the variance they draw

`surface_name_earnings_premium` is a new dial, 0.0 on every preset and left
out of the digest there. Off zero a name's surface prices each report at
that premium on the variance the engine draws for it: the surprise and the
reaction session's own part at the reaction session, the follow-through at
the session after, each in the name's non-market daily variance. At 0.0 a
report is `surface_earnings_weight` times the surprise's sigma squared
times the name's whole one-session variance, the market's part included,
as before. It prices options only: stock prices and every known answer are
where they were.

### The single-name options' trading cost

Five dials, 0.0 on every preset, set what a single-name option costs to
trade: how far a trade moves the dealer's price and how fast that fades, and
how its spread changes away from the money and with time to expiry.
`option_name_inventory_slope` is the price move per contract, a share of
the at-the-money volatility, and `option_name_inventory_half_life` the
sessions it takes to halve; at 0.0 the move is half a half-spread per 20
contracts and halves in 15 open ticks. `option_name_spread_otm` and
`option_name_spread_itm` quote the spread as a share of the price by delta,
and `option_name_spread_tenor_exponent` scales it by time to expiry. They
price options only: stock prices and every known answer are where they
were.

### Company news released before the open

- `policy_guidance_signal_sd` is a new dial, 0.0 on every preset and left
  out of the digest there: the forecast's policy path, which the policy-rate
  and term-rate futures read, sees the Fed's own reading of the next meeting
  (the share `policy_anticipation_guidance` gives it) through a signal with
  noise of this sd (bp, one keyed draw a meeting), and prices its posterior
  mean over the 25 bp grid around the published shadow, under the model's
  own prior over the gap between the two; on the eve the reading is the
  decision the eve holds (`fed_eve_decision`) and the meeting is priced at
  that whole. Before, the path showed the decision itself: a rule trading
  the front fed funds future on the eve's step won 35 of 36 meetings, and a
  surprise added to the eve's price was undone by rounding it to the grid.
  At 6.48 bp the decision less the eve's price has the sd of the
  Kuttner-scaled ZQ=F surprise on scheduled FOMC days net of an ordinary
  session, 2015 and 2021-2026, 2.55 bp (se 0.69). No stock price moves.
- `rate_premium_per_fixing` is a new switch, 0.0 on every preset and left out
  of the digest there: each close of a rate future's period takes the
  premium at its own distance, inside the mean (FF) or the compounding
  (TR3), so a quarter and its three months carry one premium. At its last
  close a TR3 took the whole quarter's premium, 4.5 bp under its strip at 63
  sessions and 8.2 at 126. The per-fixing premium is refitted to the same
  excess returns (k 3.1679, p 1.3235; every point within 0.39 se).
- `news_preopen_share` is a new dial, 0.0 on every preset and left out of the
  digest there: the share of the day's endogenous company news released
  before the open, priced by the opening print on the night rather than
  through the session. An event is pre-open when its occurrence uniform is
  below the share times the intensity, so no draw is added. It reaches each
  name as the session composes news, lands with the night's own draw and
  moves fair value at `fair_value_news_share`. Refused without a night split.
  On the forty names 2015-2025 the night carries 0.259 of the idiosyncratic
  variance on large non-event days; the model's, with every event in the
  session, 0.167.

### The 10-year's lagged equity term

- `treasury_equity_lag` and `treasury_equity_lag_gain` are new dials, 0.0 on
  every preset and left out of the digest there. The first is the half-life
  at which a gap the 10-year prices follows credit's leverage gap; the second
  is the points that gap takes off the 10-year's anchor, in the daily anchor
  and in the meeting's target, so the 10-year keeps moving with the index
  for weeks after a fall instead of giving the move back. The gain is refused
  without the lag; both are read only with the leverage gap carried. No draw;
  the priced gap is snapshotted and hashed only with both set. FRED DGS10 on
  the S&P 500, 1990-2025, moves +0.88 bp per 1% on the day and +2.70 by 62
  sessions; the flight to quality's increment fades within the month.

### Credit's lagged leverage term

- `corporate_spread_equity_lag_gain` is a new dial, 0.0 on every preset and
  left out of the digest there: points of the corporate spread's base per
  unit of the gap credit has priced (`corporate_spread_equity_lag`), beside
  the leverage term on the gap itself, so the spread widens on the day of an
  index fall and keeps widening for about two weeks. Refused without the lag;
  read only with `corporate_spread_equity_gain` set. No draw and no state of
  its own. The IG closing-price spread (LQD less IEF on SPY, 2015-2025) moves
  -2.25 bp per 1% on the day and -3.2 by nine sessions; with the gap alone
  the model's moves -2.46 and then eases.

### The night's first step

- With `night_session_steps` on, the index futures' night starts on the
  close's marks and takes the close's macro re-mark of the index whole at
  its first step; an order on an index future before that step walks it
  first. The after-close quote stood on the close's print while the
  re-marked level was already public, so buying or selling the front future
  after the close on the re-mark's sign earned about 21 bp a night. Nothing
  moves with the switch off, and no stock price.

### The option scan's tail

- `margin_option_minimum` is a new dial, 0.0 on every preset and left out of
  the digest there: an option book's margin is at least that many dollars a
  unit of every option it holds, long or short, a long's not more than its
  value. The scan is a risk-based theoretical loss, so the account it
  margins is a portfolio-margin account, and FINRA Rule 4210(g)(7) asks the
  greater of the scan's largest loss and (B) $.375 a listed option times
  its multiplier: 0.375 a unit.
- `margin_pretrade_check` is a new switch, 0.0 on every preset and left out
  of the digest there: a `Portfolio` refuses an order that would leave its
  equity under the initial margin it then asks (`MarginError`, a subclass of
  `OrderError`; FINRA Rule 4210(b), Regulation T 12 CFR 220.4(c)). An order
  that takes risk off, and a liquidation, always go.
- `margin_option_scan_range` is a new dial, 0.0 on every preset and left
  out of the digest there. Off zero a name's options are margined at ten
  equidistant moves of the name over plus and minus that share of its price,
  and stock held without the name's options at that share of its value.
  FINRA Rule 4210(g)(2)(F) sets plus or minus 15% for an equity, so the
  rule's value is 0.15. No price moves.
- `margin_liquidation_worked` is a new switch, 0.0 on every preset and left
  out of the digest there. With it on, a margin call's liquidation sends
  each contract's sale again for what is left while its book still takes
  some, as a broker works a market order. Sent once, a sale fills only the
  ladder the dealer shows then; a long option no book bids stays held.
- `margin_deficit_liquidates` is a new switch, 0.0 on every preset and left
  out of the digest there. With it on, a margin call made by a close that
  leaves the account below zero is unmet whatever the next open shows, and
  the open liquidates as for any unmet call. A broker carries a customer's
  deficit with its own money from that close (17 CFR 1.22(c)) and
  liquidates rather than wait for the market to restore it. No price moves
  by itself.
- `margin_scan_option_tail` is new, 0.0 on every preset and left out of the
  digest there. Off zero it is the option scan's own tail allowance, in
  place of `margin_scan_tail` on the scan's price move and volatility
  shift. The futures' margin is unchanged, and no price moves.

### The earnings look-through

- `earnings_lookthrough_half_life`, `earnings_lookthrough_gain` and
  `earnings_lookthrough_discount_half_life` are new, all 0.0 on every preset
  and left out of the digest there. A `market.earnings` write was valued at
  once and in full. Off zero, the scenario target passes the write's common
  factor to the engine (`Engine.note_market_earnings`), which holds its log
  `m` and an anchor `a`, and the valuation reads `a + c (m - a)` of it:
  `c = rho / (rho + kappa)`, the deviation's expected path discounted, as
  the cycle's anticipation is derived. The anchor takes the gain's share of
  each write at once and of the reversion the valuation expected and did not
  see at each close, so a permanent write is valued in full in the end. A
  direct `set_fundamentals` is a name's own news and is valued in full. A
  run that never writes `market.earnings` is the same with the dials on as
  off. It draws nothing; `m` and `a` are snapshotted and hashed (tag 65)
  only while the half-life is set.

### The aggregate earnings level

- `fair_value_aggregate_jensen` is a new switch and
  `fair_value_aggregate_half_life` a new half-life in sessions, both 0.0 on
  every preset and left out of the digest there. A name's fair-value level
  is a level martingale, so the roster's total earnings over the nominal
  scale are one too and their log falls by half their variance a year, a
  profit share that drifts down for ever where the tape's ln(CP/GDP) does
  not. At 1.0 the switch adds half the square of that aggregate's change
  since the last close to every name's level at each close, so its log
  innovations have mean zero; the half-life pulls it back toward the
  roster's base earnings. Each is one shift to every name's level after the
  relative knee, it draws nothing, and the aggregate after the step is
  snapshotted and hashed (tag 62) only while either is set.
- `fair_value_aggregate_expected` is a new switch, 0.0 on every preset and
  left out of the digest there. At 1.0 the aggregate's step is half the
  session's expected variance of its move, computed at the open from the
  coefficients the session's draws are made at, in place of half its
  realised square. Both remove the log drift in expectation; the realised
  square is the noisier of the two and also counts the aggregate's
  predictable moves. It draws nothing, and the variance is snapshotted and
  hashed (tag 61) only while it and `fair_value_aggregate_jensen` are set.

### Oil's forecast

- `oil_forecast_opec_spread` is a new switch, 0.0 on every preset and left
  out of the digest there. At 1.0 the forecast's expected OPEC decision reads
  the oil price's whole spread (the short factor's and the level carriers',
  as the clamp does), lognormal, in place of the short factor's alone. With
  the long factor carrying most of the spread, the short factor's undercounts
  the rule's cuts, which are worth more than its raises, and the forecast
  sits low. It changes what the forecast publishes and nothing in the law.
- `oil_forecast_cycle_growth` is a new switch, 0.0 on every preset and left
  out of the digest there. At 0.0 the forecast steps the economy in the
  believed phase, held for the whole horizon, so oil's target follows that
  phase's growth; the law changes phase, with shocks on a phase's first
  session that sum to -2 points a cycle, and the forecast runs high
  at long horizons. At 1.0 oil's block reads growth's expectation over the
  cycle's phases on the law's own transitions: each cohort of the belief's
  mass (the start's at the phase's stationary age under the full law, read
  from the economy's own long run; the entrants fresh) leaves at the
  probability the law's transition check reads at its age. Each phase
  carries its own economy, stepped by the law in that phase with its own
  central bank's meetings and the market's gap over its spread, so the
  ladder's state-dependent hazards read that phase's state; each cohort's
  growth steps by the law in its phase with the law's mean shock on entry.
  No free parameter. It changes what the forecast publishes and nothing in
  the law.
### The skew noise

- `surface_skew_noise_sd` and `surface_skew_noise_half_life` are new dials,
  0.0 on every preset and left out of the digest there. Off zero the
  skewness the index surface's 21-session strip is fitted to carries an
  AR(1) of its own: it opens at a draw from its stationary distribution and
  steps at each close, with the sd and half-life asked. The Cboe SKEW the
  strip prices then moves apart from the VIX, as it does on the tape, and
  the names' skew, a share of the index's, moves with it. Its draws are
  keyed on the root seed and take nothing from any stream; stock prices are
  the same with it on as off.
- `Engine.skew_noise` reads the noise (None off). A snapshot carries
  `skew_noise` (the level and its key) while the dial is set, hashed behind
  tag 82, as `manifest.state_hash` does. Every known-answer digest is where
  it was.
### The index surface's own curvature

- `surface_index_curvature` is a new dial, 0.0 on every preset (the shared
  `surface_curvature`) and left out of the digest there. Off zero the index
  surface is fitted at its own curvature and the names keep theirs: a
  name's correlation is its share of the one the index's VIX and skewness
  give at the shared curvature, so the names' smiles are the ones they have
  without it. A lower index curvature puts less of the strip's variance in
  the wings, so at-the-money volatility sits nearer the VIX, and reaches
  less skew. No state, nothing in the snapshot; stock prices are the same
  with it set, and every known-answer digest is where it was.

### Single-name options

- `options_names_listed` is a new switch, with `surface_name_premium` and
  `surface_name_skew` beside it, all 0.0 on every preset and left out of the
  digest there; `option_dealer_spread` now reads it too. It needs
  `surface_ssvi` and `forecast_horizon_sessions`. None is fitted.
- From the first close every public name lists American calls and puts,
  100 shares a contract: the next three monthly expiries and the three
  quarterlies after them, on the index options' sessions, each settling at
  its expiry session's close. Strikes sit on the name's price tier, in
  dollars 0.50 apart under 5, 1 under 50, 2.50 under 100, 5 under 200 and
  10 above, ten either side of the price, widened at each open and close.
- A name's surface is the forecast's expected variance of the name to
  each tenor times `(1 + surface_name_premium)^2`, with the index's term
  premia and the variance of the name's own reports, `surface_name_skew`
  times the index's correlation and the index's curvature. The dealer
  quotes a Leisen-Reimer tree on the escrowed price with the declared and
  projected dividends to expiry, priced when asked and kept for the
  session, so an untraded run prices none; its ladder steps by the
  European vega, and its inventory moves its volatility as the index
  dealer's does.
- At each close an agent's exercise instructions are exercised, up to the
  long position held; the dealer exercises its net longs where its own tree
  says exercising beats holding (a call only on the eve of an ex-date);
  every option a cent or more in the money on the closing print of its
  expiry is exercised; and the contracts exercised are assigned to the
  short positions, agents' and the dealer's, pro rata in whole contracts.
  Each side is a `settlements()` row, the dealer's beside the agents', so a
  close's rows sum to no shares and no cash. A delivery moves no price and
  takes no draw: stock prices are the same with the switch on as off,
  traded or not.
- `Portfolio.settle_close` delivers an exercise or assignment: the option
  closes at no premium, the shares join or leave the name's position at the
  strike and the cash moves, recorded in `Portfolio.deliveries`, not in
  `fills`. An assignment can leave an account short. Such stock is a
  holding like any other, valued at the price and traded by the next order
  (the gym's next target weights included); it is never a trade, so it adds
  nothing to a scorecard's trades, turnover or impact.
- `Portfolio.exercise` and `tf.Exercise(quantity)` instruct an exercise for
  the close; `evaluate`, `World` and the MCP session take it and
  `tca.analyse` refuses it. The scan margin nets a name's options against
  the stock held in it, so a covered call asks nothing a naked one does.
- `option_position_limit`, 0.0 on every preset and left out of the digest
  there, caps each agent's position in each listed option at the dial times
  the dealer's displayed depth on one side (500 contracts of an index
  option, 200 of a name's), waiting orders counted as filled; an order back
  toward zero always passes. `Engine.position_limit(symbol)` reads it, and
  an option's quote carries `position_limit` while it is set.
- `Engine.exercise_violations()` reads rows AX1 (the dealer exercises only
  where its tree says, calls only on an ex-date's eve, every option held is
  worth at least the European on the same tree) and AX2 (each delivery
  moves 100 shares a contract and the strike times the shares, and a
  close's rows sum to nothing).
- A snapshot carries `name_options` under the switch, `name_options_book`
  once an agent has traded one and `name_options_exercise` once there is an
  instruction or an exercise, hashed behind tags 70 to 72 only then, as
  `manifest.state_hash` does. Exercises join the order log and `replay`
  runs them. Every known-answer digest is where it was.

### The single-name options' public API

- Rust: `Engine::exercise`, `cancel_exercise`, `exercise_instructions`,
  `exercise_violations`, `lists_name_options`, `name_option_roots`,
  `name_surface` and `name_carry`; `chain`, `option_quote`,
  `option_expiries`, `surface`, `option_margin`, `contracts`, `settlements`
  and the order calls take a name's options. `ContractKind::NameOption`,
  `SettlementRule::PhysicalAtClose`, `SettlementEvent`, and
  `Settlement`'s new `event`, `agent`, `quantity`, `shares` and `cash`;
  `NameOptionSpec`, `NAME_OPTION`, `name_option_symbol`,
  `NAME_OPTION_DEALER`, `dealer::american_ladder`,
  `ThetaCurve::from_shape` and `calendar::name_option_expiries`.
- Python: `Engine.exercise`, `cancel_exercise`, `exercise_instructions`,
  `exercise_violations`, `lists_name_options` and `name_option_roots`;
  `chain`, `quote`, `option_expiries`, `surface` and `option_margin` take a
  name, and a settlement row gains `event`, `agent`, `quantity`, `shares`
  and `cash`, as `settlements_table` does. `MarketView.lists_name_options`
  and `name_option_roots`, `PortfolioView.deliveries`,
  `tf.contracts.NAME_OPTIONS` and `portfolio.is_name_option`.
- MCP: `option_chain` takes `root`, a ticker, to read that name's options;
  `session_step` takes `{"exercise": q}` on a name's option held; a session
  view adds `name_options_listed` and each agent's `deliveries`;
  `describe_simulator` names the family.
- Payloads: on a model that lists name options the observation's
  `options` gains `names` (the expiries and each name's at-the-money
  volatility 21 sessions out) and lists the name options held. A decision's
  action may name one, and the side `EXERCISE` exercises contracts held;
  FinRobot's version-2 mandate does not offer it. `TextRenderer` renders a
  `Single-name options` block.
- Arrow: `chain_table(root)` reads a name's chains, each row a tree's
  quote.
- WASM: `Sim.nameOptionRoots` lists the names with options and
  `Sim.nameOptionExpiries(ticker)` reads each of a name's expiries as an
  `OptionExpiry`, both empty on a model that lists no name options.

### The options' public API

- MCP: `option_chain(session_id, expiry, strikes)` reads the index options
  a session's market lists: each listed expiry's strike grid, forward,
  at-the-money implied volatility and 25-delta skew, and one expiry's chain
  (the nearest when none is named), `strikes` strikes either side of the
  forward (10 by default), each option's symbol, the dealer's bid, ask and
  sizes, mid, implied volatility, Greeks and open interest. It is
  read-only, so the server has 22 tools, 16 of them read-only.
  `quote_contracts` quotes an option by symbol, with the surface's
  volatility, the carry and the scan margin on one short contract.
  `session_step` places, rests and cancels option orders by symbol, counted
  in contracts, as it does futures. On a market that lists options
  `session_state` (and every session result) adds the price index, the
  number of options listed, and each agent's `options` (quantity, average
  premium, the dealer's mid, realised premium) and `margin`.
  `list_contracts` lists the futures only and, on a market with options,
  adds `option_expiries`, the same summary, where it returned every option
  as a row; a refused symbol names the futures and points to
  `option_chain` rather than spelling out every option.
  `describe_simulator`'s `instruments` gains `options`.
- Payloads: on a model that lists index options the observation (version
  3) gains `options`, beside `index` and `margin`: `expiries`, each listed
  expiry's summary, and `positions`, the options held with the dealer's
  quote. A decision's action may name a listed option, counted in
  contracts. An option has no daily volume, so the 2% participation cap
  does not apply to it: the dealer's ladder bounds a fill (ten levels of 50
  contracts a side) and the leverage limit applies. `TextRenderer` renders
  an `Index options` block (English and French) when the payload has the
  key.
- Arrow: `Engine.chain_table(root="IDX", expiry=None)`, the
  `option_quotes` table: every listed option's quote now, one row each,
  with `day` the engine's day count, so tables read at successive closes
  stack into a history. It is read when asked, not recorded, because a
  model's chains are some 650 options a day. Its schema carries
  `schema_version` "1".
- WASM: `Sim.optionExpiries`, each listed expiry as an `OptionExpiry`
  (`expiry`, `sessionsToExpiry`, `forward`, `strikeLow`, `strikeHigh`,
  `strikeStep`, `atmIv`, `put25dIv`, `call25dIv`, `skew25d`). Empty on every
  shipped preset.
- Python: `Engine.lists_options` and `MarketView.lists_options`, a property
  of the model; `Engine.option_expiries(root="IDX")` and
  `MarketView.option_expiries`; `PortfolioView.options`, as copies; and
  `tf.contracts.OPTION_ROOTS`.
- Rust: `Engine::lists_options`, `Engine::option_expiries`,
  `derivatives::ExpirySummary` and `derivatives::dealer::read_smile`, which
  reads the at-the-money volatility at the forward (linear in
  log-moneyness) and each 25-delta volatility (linear in delta) off a
  chain; and `wasm::OptionExpiry`.
- On a model that lists futures and options both, `futures_bars`, the
  payload's `futures` and a decision's volume cap read the futures only.
  Each read every listed contract, and an option's quote has none of a
  future's keys.
- Every known-answer digest is where it was.

### The futures' public API

- MCP: `list_contracts(session_id)` lists the futures a session's market
  lists now, with the price index; `quote_contracts(session_id, symbols)`
  quotes them (the front of each family when no symbol is named), with the
  book's touch, fair value, basis, settlement mark, carry, daily volume and
  margins. Both are read-only, so the server has 21 tools, 15 of them
  read-only. `session_step` takes a listed contract's symbol in `orders`,
  counted in contracts, in the three order forms a ticker takes, and a
  contract symbol on a preset that lists none is refused with the reason.
  On a market that lists futures `session_state` (and every session
  result) adds the price index and the number of contracts listed to
  `market`, and each agent's `futures` (quantity, mark, multiplier,
  variation paid) and `margin` (initial, maintenance, excess, the open call
  and the count of calls). `describe_simulator` gains `instruments`:
  equities, the rate indices, and the futures families with the switch that
  lists each and the shipped presets that set one (none).
- Payloads: `OBSERVATION_SCHEMA_VERSION` and `DECISION_SCHEMA_VERSION` go
  to "3", and `REPLAYABLE_SCHEMA_VERSIONS` gains "3". On a model that lists
  futures the observation gains top-level `index` (`level`, `close`),
  `futures` (one entry per listed contract, read off its quote, with
  `position` and `max_order_contracts`) and `margin` (`initial`,
  `maintenance`, `excess`, `call`), built by the new
  `integrations.common.derivatives_payload`, which the FinRobot serializer
  shares; on every other model the payload is version 2's to the byte, and
  every committed recording replays. A decision's action may name a listed
  future, its quantity in contracts and capped at 2% of the contract's
  daily volume; the schema's shape is version 2's and only its
  descriptions say so. `TextRenderer` renders a `Futures` block (English
  and French) when the payload has the keys.
- Arrow: `Engine.futures_bars(day=None)`, one row per listed contract per
  recorded day, read at `record` (price, fair value, basis, touch, mark,
  underlying, sessions to expiry, initial margin), and
  `Engine.settlements_table(day=None)`, the settlements as a table. Each
  schema carries a `schema_version` metadata key, "1". Recording them is a
  read: a recorded run's prices and state hash are the unrecorded run's.
- WASM: `Sim.indexLevel` (undefined with `index_level_listed` off) and
  `Sim.frontFutures`, the front contract of each listed family as a
  `FutureQuote` (`symbol`, `root`, `expiry`, `price`, `fair`, `bid`, `ask`,
  `mark`, `basisBp`, `sessionsToExpiry`, `multiplier`). A page reaches the
  switches only through a shipped preset, so both read nothing today.
- Python: `tradefloor.contracts` with `parse`, `format`, `is_contract` and
  `FUTURE_ROOTS`, calling the engine's own symbol reader;
  `Engine.lists_futures` and `MarketView.lists_futures`, a property of the
  model; `Portfolio.margin(engine)` (`initial`, `maintenance`, `equity`,
  `excess`, `call`); and `PortfolioView.futures`, `margin()`,
  `margin_requirement()` and `margin_calls`, as copies.
- Rust: `Engine::lists_futures`, and `wasm::FutureQuote`.
- RELEASING.md's traded known-answer line names the preset from the script
  and its JSON: pt-v21 from 0.10.0, pt-v20 only in 0.8.5 to 0.9.1.
- Every known-answer digest is where it was.

### Index options

- `surface_ssvi`, `options_index_listed` and `option_dealer_spread` are new
  switches, with `surface_skew_physical`, `surface_skew_physical_slope`,
  `surface_skew_premium`, `surface_skew_premium_slope`, `surface_curvature`, `surface_curvature_exponent`,
  `surface_term_premium_short`, `surface_term_premium_long` and
  `surface_earnings_weight` beside them, all 0.0 on every preset and left out
  of the digest there.
- The surface is SSVI (Gatheral and Jacquier 2014) with the paper's
  no-arbitrage conditions checked at every knot. Its 21-session strip,
  priced by the Cboe VIX formula, returns the VIX (row SV1, by
  construction); its correlation is solved so the strip's Cboe SKEW
  skewness is the physical skew at the VIX plus a premium; its term
  structure follows the forecast's expected index variance, two log premia
  and the earnings reports before each tenor.
- Options are European, cash-settled at $100 a point on the index of the
  expiry session's opening prints: the next six monthly expiries and the
  quarterlies after them, forty-odd strikes each on a grid fixed at listing.
  One dealer quotes every option: Black's price at the surface's volatility
  moved by a decaying, vega-weighted inventory, a half-spread in volatility
  that grows with moneyness and the VIX, ten levels of 50 contracts on
  Cboe's SPX grid. Quoted chains carry no static arbitrage (row SV2).
- Margin extends to options through a scan: the worst loss over seven index
  moves and three volatility shifts sized to `margin_scan_coverage`.
  `Portfolio` holds options (`Portfolio.options`, `OptionPosition`): the
  premium moves cash, positions are marked at the dealer's mid, settle at
  expiry, count at delta-notional against the leverage limit and add the
  scan to `margin_requirement`; an unmet margin call closes them too.
- New API in Rust: `Engine::surface`, `Engine::surface_carry`,
  `Engine::chain`, `Engine::option_quote`, `Engine::option_margin` and
  `Engine::option_arbitrage`; `derivatives::pricing` (`black_price`,
  `black_greeks`, `implied_vol`, `Greeks`), `derivatives::surface` (`Ssvi`,
  `Surface`, `ThetaCurve`, `StripMoments`, `fit_smile`, `strip_moments`,
  `term_shape`), `derivatives::dealer` (`OptionQuote`, `OptionDealerSpec`,
  `INDEX_OPTION_DEALER`, `ladder`, `chain_violations`),
  `derivatives::calendar::index_option_expiries`, `IndexOptionSpec`,
  `INDEX_OPTION`, `index_option_symbol` and `ContractKind::IndexOption`;
  `ContractSpec` gains `right` and `strike`. `submit_order`, `cancel_order`,
  `open_orders`, `take_fills`, `contracts`, `settlements` and `contract_book`
  take options. In Python: `Engine.chain(root, expiry)`,
  `Engine.surface(root)` (a `VolSurface`), `Engine.option_margin(positions)`
  and `Engine.option_arbitrage(root)`; `quote`, `submit`, `cancel` and `book`
  take an option symbol, and `contracts()` gives an option's `right` and
  `strike`. An agent's market view serves `chain`, `surface` and
  `option_margin`.
- A snapshot carries `options` under `surface_ssvi` and `options_book` once
  an agent has traded an option, hashed behind tags 80 and 81 only then, as
  `manifest.state_hash` does. Every known-answer digest is where it was.

### Index futures

- `futures_index_listed` and `night_session_steps` are new dials, with
  `basis_sd` and `basis_persistence` beside them, all 0.0 on every preset and
  left out of the digest there. The basis dials are fitted by the new
  `tools/calibration/basis_dials.py`: 3.753 bp and 0.429 on 24 held-out
  pt-v21 histories.
- New API in Rust: `Engine::contracts`, `Engine::quote`,
  `Engine::settlements`, `Engine::night_tick`, `Engine::contract_book` and
  `Engine::is_listed_contract`; `submit_order`, `cancel_order`,
  `open_orders`, `take_fills` and `book_for` take listed contracts; the
  `derivatives` module gains `calendar`, `ContractSpec`, `ContractKind`,
  `ContractSymbol`, `Quote`, `Settlement`, `SettlementRule`,
  `IndexFutureSpec`, `INDEX_FUTURE`, `Right` and `SymbolKind`; and
  `rng::stream::DERIVATIVES` with two `Site`s. In Python:
  `Engine.contracts()`, `Engine.quote(symbol)`, `Engine.settlements(day)`
  and `Engine.run_night(steps)`, with `submit`, `cancel` and `book` taking a
  contract symbol, and the order log's `run_night`, which `replay` runs.
- A snapshot carries `futures`, `derivatives_rng`, `futures_book` and
  `night_bridge` only under their dials, and the state hash and
  `manifest.state_hash` cover them only then. A day ledger's JSON form now
  carries them, and the `forecast` buffer, which it could not encode
  before. Every known-answer digest is where it was.

### Margin

- `margin_scan_coverage` and `margin_scan_tail` are new dials, 0.0 on every
  preset and left out of the digest there. Off zero each listed contract's
  initial margin, set at each close, is its multiplier times the normal
  quantile for the coverage times the tail allowance times its one-session
  sd, an exponentially weighted mean of its squared mark changes at a
  seven-session half-life; maintenance is initial over 1.1. A quote's
  `initial_margin` carries it, and the new `maintenance_margin` its
  maintenance level.
- `tools/calibration/margin_dials.py derive` fits the tail allowance on
  held-out histories (1.762 with every futures family listed), and
  `measure` reads row MG1: 1.05 per cent on 16 fresh histories.
- A snapshot carries `margin` only under the coverage, hashed behind tag 54
  only then. Every known-answer digest is where it was.
- `Portfolio` holds futures (`Portfolio.futures`, `FuturesPosition`): a trade
  pays only its distance from the position's mark, each close pays
  variation margin (`settle_close`), and expiry pays the last move to the
  settlement price (`Portfolio.settled`). Net worth counts futures, and the
  leverage limit counts them at notional. `margin_requirement` reads the
  contracts' margins; a close under maintenance makes a margin call
  (`margin_calls`), and at the next open (`settle_open`) it is met or the
  futures are closed through their books (`liquidations`). Every harness
  calls the two hooks; a portfolio without futures asks the engine nothing
  new.
- An agent's read-only market view serves `contracts()`, `quote(symbol)`,
  `settlements(day)`, `index_level`, `live_vix` and `forecast()`, and `act`
  trades a contract by its symbol. The scorecard's impact leaves contracts
  out: it reads the names' prices, which no contract moves.

### The oil law

- `oil_mean_reversion`, `oil_noise_sd` and `oil_inventory_level_gain` are
  new dials, 0.0 on every preset and left out of the digest there, each a
  branch to the standing oil step at 0.0. Off zero the oil price closes the
  dial's share of its gap to the target a session in place of 0.03, draws
  its noise at the dial's sd in place of 2.0, and takes inventory's pressure
  on its level (the gain times the pressure's change) in place of a daily
  push. The forecast steps the same law. Every known-answer digest is where
  it was.
- `oil_convenience_yield` is a new dial, 0.0 on every preset and left out of
  the digest there. Off zero the oil price carries a premium of
  `(I/50)^-k` on its level, inventory read at no lower than 25, so low
  stocks raise the price at once, the premium unwinds as inventory refills
  and the curve is in backwardation. It needs `oil_inventory_reversion`.
  The forecast takes the premium's expectation over inventory's spread.
- `oil_target_drift_sd` and `oil_target_drift_reversion` are new dials, 0.0
  on every preset and left out of the digest there. Off zero the oil price
  carries a long factor, a random walk on the log of its level drawn on a
  key of its own (Schwartz and Smith 2000), which moves spot and the whole
  curve alike; the pull returns it toward 0. A snapshot carries
  `oil_target_drift` only under the dial, hashed behind tag 55 only then.
- `oil_pushes_in_target` and `oil_noise_log_sd` are new dials, 0.0 on every
  preset and left out of the digest there. The switch splits the oil price
  into a part that reverts at `oil_mean_reversion` and a part the daily
  pushes make, which decays at the shipped 0.03, so a slower reversion no
  longer multiplies each push's long-run effect; the economy carries
  `oil_push_level` only under it. `oil_noise_log_sd` draws the noise as a
  share of the price.
- `oil_dollar_elasticity` is a new dial, 0.0 on every preset and left out of
  the digest there. Off zero the dollar's daily drag on oil is dropped and
  the oil price carries `(usd/100)^-e` on its level, so a stronger dollar
  lowers spot and every contract at once, as EIA's contracts do against
  FRED's trade-weighted dollar.
- `oil_inventory_noise_sd` and `oil_forecast_clamp` are new dials, 0.0 on
  every preset and left out of the digest there: the sd of oil inventory's
  daily noise (0.0 the standing 0.5), and a switch that has the forecast
  publish oil's expectation truncated at its clamps.
- `usd_mean_reversion` and `usd_noise_sd` are new dials, 0.0 on every
  preset and left out of the digest there: the dollar index's daily
  reversion share (0.0 the standing 0.02) and its daily noise sd (0.0 the
  standing 0.3), measured on FRED's trade-weighted dollar. Under the
  reversion the dollar's safe-haven bid decays at the shipped 0.02 on its
  own; the economy carries `usd_haven_level` only then.
- `usd_safe_haven_gain` is a new dial, 0.0 on every preset and left out of
  the digest there: the dollar's daily drift per VIX point above
  `usd_crisis_vix_threshold` (0.0 the standing 0.05), read by the dollar's
  step and by the forecast's expected bid. FRED DTWEXM against CBOE's VIX
  measures 0.001.
- `pinned_vix_sets_variance` is a new switch, 0.0 on every preset and left
  out of the digest there: under it every VIX a caller pins sets the market
  factor's variance to the law's level at that VIX, as a scenario's
  `vix_sets_variance` already could, instead of stepping one session toward
  it. Free sessions are unchanged. Stepped, a pinned path's variance lagged
  the VIX it stated by weeks: replaying the real 2020-21 VIX, realized
  volatility ran about twice the S&P 500's once the VIX was back at 20-40,
  and short of it at the March peak.
- `market_vol_cycle_hold_onset`, `market_vol_cycle_hold_fade`,
  `market_vol_cycle_hold_half_life` and `market_vol_vix_hold_half_life` are
  new dials, 0.0 on every preset and left out of the digest there: off zero
  a contraction or trough held past its onset (a quantile of the phase's own
  sojourn) fades. The cycle multiplier's excess gives up a share at a
  half-life, and the VIX coupling's denominator follows a slow average of
  the held VIX, so a long-held regime reads as normal rather than as fresh
  panic. The phase's age is counted at each close from the phase the
  session closes in, so a host that writes the phase through
  `economy_mut()` is counted too. A host that held a trough for 454
  sessions saw realised index volatility at 1.15 to 1.32 times the VIX
  after 126 to 252 sessions, against about 0.9 on the tape's long stressed
  stretches (issue #303).
- `treasury_term_premium_sd` and `treasury_term_premium_half_life` are new
  dials, 0.0 on every preset and left out of the digest there: off zero the
  10-year carries its own term premium, an AR(1) stepped every session on its
  own keyed draws (no stream moves) and opened from its stationary
  distribution, added to the 10-year's daily anchor and to the meeting's
  10-year target. Without it the 10-year's only noise is iid against a 5 per
  cent pull, so it mean-reverts within the month: its variance ratio over 21
  and 63 sessions is about 0.70 and 0.55 where DGS10's (1990-2025) is 0.974
  and 0.950.
- `corporate_spread_noise_sd` and `corporate_spread_noise_half_life` are new
  dials, 0.0 on every preset and left out of the digest there: off zero
  credit carries its own state, an AR(1) stepped every session on its own
  keyed draws (no stream moves) and opened from its stationary distribution,
  added to the spread formula's base beside the leverage term in the close's
  corporate move, the meeting's re-anchor and the prehistory carry. Without
  it the spread is nearly an equity echo: the part of its change the index
  does not explain is half the IG closing-price spread's (LQD less IEF on
  SPY, 2015-2025) from a session to a quarter.
- `corporate_spread_equity_lag` is a new dial, 0.0 on every preset and left
  out of the digest there: a half-life in sessions at which the gap the
  corporate spread prices follows credit's leverage gap, so the spread
  reprices an equity move over weeks rather than on the day. Read only with
  `corporate_spread_equity_gain` set; the cycle's equity hazard keeps the
  gap itself. The tape's spread beta on the index builds from -0.47 bp per 1%
  over a session to -2.3 over a month (FRED BAA10Y, 1990-2025); with the gap
  read whole the model's is -2.2 at every horizon.
- `fed_eve_decision` is a new switch, 0.0 on every preset and left out of the
  digest there: at 1 a scheduled meeting delivers the decision the Fed's own
  reading implied at the eve's close (the decision the market priced), after
  the ladder's and the put's draws; emergency meetings are untouched. The
  model's scheduled-decision surprise falls from 9-12 bp to about 5 (tape
  4.8, Bauer and Swanson 2022).
- `treasury_path_owed_excluded` is a new switch, 0.0 on every preset and
  left out of the digest there: under `treasury_path_anticipated` the
  meeting's path step leaves out the put's owed step, which in the legacy
  `dff + owed` offsets the put's extra cut and under the anticipated path
  priced the give-back on the day of the cut.
- `cycle_inflation_hazard` and `cycle_rate_hazard` are new dials, 0.0 on
  every preset and left out of the digest there: the monthly peak hazard an
  expansion adds with inflation above 4 and with the funds rate above 5
  (0.0 the legacy 0.1 each). NBER peaks 1962-2025 on the two conditions and
  the ladder's inversion term measure +0.022 and +0.001.
- `core_trend_sd` and `core_trend_persistence` are new dials, 0.0 on every
  preset and left out of the digest there: off zero headline inflation's
  month-start step reverts to 2.0 plus a slow AR(1) trend (monthly
  persistence and innovation sd, stepped at the month start on its own keyed
  draws so no stream moves, opened from its stationary distribution), so
  core carries the tape's persistent regimes. Fitted to FRED CPILFESL
  year-on-year 1990-2025 about 2.0: 0.993 and 0.170.
- `policy_anticipation_guidance` is a new dial, 0.0 on every preset and left
  out of the digest there: the share of the anticipated meeting's priced
  change taken from the decision the Fed's own reading implies; the rest
  comes from the published economy's. The tape's policy surprise at scheduled FOMC
  announcements has an sd of 4.8 bp (Bauer and Swanson 2022).
- `treasury_path_anticipated` is a new switch, 0.0 on every preset and left
  out of the digest there: at 1 a meeting moves the priced policy path by
  the further move the anticipated meeting priced, not by the rate's change,
  so a rate surprise reaches the curve once.
- `policy_anticipation_half_life` is a new dial, 0.0 on every preset and left
  out of the digest there: between meetings the anticipated meeting's priced
  change moves toward the shadow meeting's at this half-life, in sessions,
  rather than jumping to it each close. DGS2 off the zero bound: FOMC days
  carry 0.046 of the variance, the other days' sd is 6.16 bp.
- `treasury_2y_meeting_carry` is a new dial, 0.0 on every preset and left
  out of the digest there: the share of the 2-year's standing gap to the
  meeting's formula (`0.85 (ff + path) + 0.15 x 10y`) that a meeting keeps.
  At 1.0 the meeting moves the 2-year by 0.85 of the decision's news and
  0.15 of the 10-year's move instead of resetting it. FOMC days carry 0.046
  of DGS2's daily variance off the zero bound (1994-2025).
- `fed_neutral_real_rate` is a new dial, 0.0 on every preset and left out of
  the digest there: points added to the neutral rate of the central bank's
  Taylor rule, whose neutral at target is a nominal 2.0 (a real rate of 0).
  The Holston-Laubach-Williams US natural rate averaged 2.0 over 1990-2025.
- `treasury_zlb_path` and `treasury_zlb_haven_gain` are new dials, 0.0 on
  every preset and left out of the digest there. At the zero bound the curve
  prices the part of the Fed put's ask the rate cannot deliver (tonight's and
  each meeting's, decaying at the priced path's half-life, carried as
  `zlb_unmet` only with the dial on), and the term premium falls a further
  amount per VIX point above 20. Kim and Wright's decomposition of the
  10-year in the 2008-2015 falls that began at the zero bound: expected path
  -0.35, term premium -0.36, with the funds rate unchanged.
- `fed_core_inflation` and `treasury_core_inflation` are new switches, 0.0
  on every preset and left out of the digest there: the central bank, and the
  Treasury curve (the 10-year's term premium, the haven's gate, the flight to
  quality's sign), read core inflation in place of headline. Core is headline
  less the oil pass-through's accumulated part, which the economy carries as
  `oil_inflation_level` only with either switch on. FRED CPILFESL against
  CPIAUCSL, 1990 to 2025: the funds rate loads on core and not on the gap,
  and in index falls with headline at 3 or more and core under 3 the Fed cut
  and the 10-year rallied as below 3.
- `oil_price_floor` and `oil_price_ceiling` are new dials, 0.0 on every
  preset and left out of the digest there: oil's bounds, the standing 35
  and 150 at 0.0, read by the step and by the forecast's clamp.

### Oil futures

- `futures_oil_listed` is a new dial, 0.0 on every preset and left out of
  the digest there. Off zero the engine lists the next twelve monthly oil
  futures from the first close, each expiring at session `21m + 14` and
  settling at its expiry's open on the oil price then, priced at the
  forecast's expected oil price at settlement with no premium. Each quotes
  a maker's ladder, in the session only.
- New API: `ContractKind::OilFuture`, `SettlementRule::OilPriceAtOpen`,
  `derivatives::OIL_FUTURE`, `OilFutureSpec`, `oil_future_symbol` and
  `calendar::OIL_FUTURES_LISTED` in Rust; `contracts()`, `quote()`,
  `settlements()`, `book`, `submit`, `cancel`, `open_orders` and
  `take_fills` take oil futures.
- A snapshot carries `oil_futures` and `oil_futures_book` only under the
  switch, hashed behind tags 52 and 53 only then. Every known-answer digest
  is where it was.

### Rate futures

- `futures_rates_listed` is a new dial, 0.0 on every preset and left out of
  the digest there. Off zero the engine lists, from the first close,
  thirteen monthly policy-rate futures (`FF`) and eight quarterly term-rate
  futures (`TR3`), each settling at the close of its period's last session
  at 100 less the period's rate: the mean of the policy rate the period's
  closes set, or those rates compounded. A contract is priced at 100 less
  the period's realised and expected rate and the premium frozen in
  `derivatives::RATE_PREMIUM`, fitted once to the fed funds futures' excess
  returns. Each quotes a maker's ladder, in the session only.
- `Engine.forecast()` carries `next_meeting`, the session whose close holds
  the next scheduled policy meeting (`Engine::next_meeting_session` in
  Rust).
- New API: `ContractKind::PolicyRateFuture` and `TermRateFuture`,
  `SettlementRule::AveragePolicyRateAtClose` and
  `CompoundedPolicyRateAtClose`, `derivatives::RATE_PREMIUM`,
  `POLICY_RATE_FUTURE`, `TERM_RATE_FUTURE`, `RateFutureSpec`, `RatePremium`,
  `rate_future_symbol` and `calendar::month_end`, `quarter_end` and
  `period_ends` in Rust. `contracts()`, `quote()`, `settlements()`, `book`,
  `submit`, `cancel`, `open_orders` and `take_fills` take rate futures.
- A snapshot carries `rate_futures` and `rate_futures_book` only under the
  switch, hashed behind tags 50 and 51 only then. Every known-answer digest
  is where it was.

### VIX futures

- `futures_vix_listed` is a new dial, with three companions
  (`futures_vix_live_fast_share`, `futures_vix_live_fast_half_life` and
  `futures_vix_live_slow_half_life`), all 0.0 on every preset and left out
  of the digest there. Off zero the engine lists the next six monthly VIX
  futures from the first close, each expiring at session `21m + 14` and
  settling at its expiry's open on the published VIX. A contract is marked
  at the forecast's expected published VIX at its expiry plus the premium
  fitted once to the CFE VX settlements and frozen in
  `derivatives::VIX_FUTURE`. Within a session it moves by the fitted loading
  times the live VIX's surprise, and its premium rolls. The front three have
  agent-facing books and the rest a maker's ladder, in the session only.
  The switch requires `forecast_horizon_sessions` of at least 126.
- `tools/calibration/vix_futures_dials.py derive` fits the loading's three
  dials on held-out histories, with `--law` for a candidate law.
- New API: `ContractKind::VixFuture`, `SettlementRule::PublishedVixAtOpen`,
  `derivatives::VIX_FUTURE`, `VixFutureSpec`, `VixPremium`,
  `vix_future_symbol` and `calendar::monthly_expiry` and
  `vix_future_expiries` in Rust. `Engine.contracts()`, `quote(symbol)` and
  `settlements(day)` list VIX futures beside the index futures, a VIX
  future's quote carries `expected`, `premium` and `loading`, and `submit`,
  `cancel`, `book`, `open_orders` and `take_fills` take them.
- A snapshot carries `vix_futures` and `vix_futures_book` only under the
  switch, and the state hash and `manifest.state_hash` cover them behind tags
  48 and 49 only then. Every known-answer digest is where it was.

### The published VIX's stress memory at its own rate

- `vix_stress_premium_memory` is a new dial, 0.0 on every preset and left
  out of the digest there. At 0.0 the published VIX's stress memory steps at
  `vix_anchor_memory`'s rate, as it always has. Off zero it steps at this
  rate at the close, in the projection of tonight's close and in the
  forecast; the anchor's memory, the VIX state and every price are
  untouched, so only the published quote moves. Every known-answer digest is
  where it was.
- `vix_stress_premium_undo` is a new switch, 0.0 on every preset and left
  out of the digest there. On, the published VIX's premium is the anchor's
  pull undone above the knee, `vix_anchor_weight * max(0, m - knee)`, in
  place of the capped hinge; the gain and the cap are then unread, and only
  the quote moves.

### The VIX's fear memory

- `vix_fear_uptake` and `vix_fear_half_life` are new dials, 0.0 on every
  preset and left out of the digest there. Off zero, the VIX's target
  carries a memory of the VIX's own excursions over it, taken up at the
  uptake each session and decaying at the half-life, so a move the VIX holds
  lasts longer than the step's 0.27 a session. The forecast and the live VIX
  advance it as the close does.
- A snapshot carries `vix_fear` only under the uptake, and the state hash
  and `manifest.state_hash` cover it only then. Every known-answer digest is
  where it was.

### Inputs for derivatives

- `index_level_listed`, `vix_intraday_live` and `forecast_horizon_sessions`
  are new dials, 0.0 on every preset and left out of the digest there. The
  forecast has seven derived dials beside them (three
  `forecast_vix_dispersion*` and four `forecast_policy_*`), fitted by the
  new `tools/calibration/forecast_dials.py`, which takes `--law` to fit them
  on a law no preset ships.
- The forecast's published VIX is the quote's expectation over the VIX's
  spread, not the quote at the expected state: the stress premium is a
  hinge, and at the state the VIX read 0.18 to 0.50 points low at 21 to 126
  sessions. A seventh derived dial, `forecast_vix_dispersion_skew`, gives
  the spread the right tail the VIX's errors have, and the variances and
  the dollar's drift that oil reads take their expectations over it.
- `forecast_dials.py derive` fits the policy path's four dials on 240
  histories (`--policy-seeds`, default 3001 to 3240) after their first
  year, as RF5 reads them. A history's rate level lasts its whole run, and
  the 40 the VIX's dials are fitted on put the neutral rate at 1.4, which
  read the rate 2.6 standard errors low on 96 other histories; 240 put it
  at 1.48.
- New API: `Engine::index_level`, `Engine::live_vix` and
  `Engine::forecast` in Rust, with `market::IndexLevel`,
  `market::INDEX_BASE` and `derivatives::Forecast`; `Engine.index_level`,
  `Engine.live_vix` and `Engine.forecast()` in Python.
- A snapshot carries `index_divisor`, `vix_live` and `forecast` only under
  their dials, and the state hash and `manifest.state_hash` cover them only
  then. Every known-answer digest is where it was.

### The flow check's cycle channel

- `ExternalFlow::record_cycle_phase(phase)` counts, once a session, the
  sessions in each cycle phase and the longest unbroken run of each, and of
  a contraction and trough together (#303). The tally is outside once a run
  passes `CYCLE_RUN_QUANTILE` (0.99) of the preset's own sojourn in that
  phase on the cycle's hazard: on pt-v21, 246 sessions for a contraction,
  170 for a trough and 338 for the two together. The share of sessions in
  each phase is reported beside the preset's own share and not judged.
- `CalibratedFlow` gains `phase_shares`, `phase_mean_sessions`,
  `phase_sd_sessions`, `phase_run_limit`, `downturn_share`,
  `downturn_mean_sessions` and `downturn_run_limit`; `ExternalFlow` gains
  `phase_sessions`, `phase_longest`, `downturn_longest`, the runs under way
  and `cycle_sessions()`; `FlowAssessment` gains `phase_shares`,
  `downturn_share`, `phase_longest` and `downturn_longest`. The per-phase
  arrays follow the new `flow::CYCLE_PHASES`. A tally with no phase recorded
  assesses as before.
- `economy::cycle` gains `sojourn_quantile_days_for`, `sojourn_sd_days_for`
  and `downturn_quantile_days_for`, on the walk `mean_sojourn_days_for`
  sums. No engine reads them, so no draw and no known-answer digest moves.
- In Python, `envelope.external_flow` takes `cycle_phases`, one phase name a
  session, and `assess_external_flow` reads it from the tally;
  `CALIBRATED_FLOW` gains `<phase>_share`, `<phase>_mean_sessions`,
  `<phase>_sd_sessions`, `<phase>_run_limit` and the `downturn_` figures.

### Dividends in sessions

- MCP sessions never called `Portfolio.collect_dividends` (#260). Every
  other host that keeps a portfolio (`evaluate`, a `World`, the Gym
  environment and the TCA run) already did.
- RELEASING.md said the traded known answer runs on pt-v20 (#261). From
  0.10.0 it runs on the default preset, pt-v21.

### The 0.10.2 host inputs and the derivatives

- `Engine::set_shares_outstanding` (#274, released in 0.10.2) keeps the
  listed index's level across the write (`index_level_listed`): the
  divisor is reset, as it is across a listing.
- A write of `set_vix_target_premium` or `set_vix_target_floor` (#275,
  released in 0.10.2) reads the forecast (`forecast_horizon_sessions`) and
  the live VIX again at once, as a pin does, and the forecast reads the
  premium fading and the floor held.

### An American options pricer

- New module `derivatives::american`, the pricer the single-name options
  quote from. It takes no draw, and every known-answer digest is where it
  was. It provides a Leisen-Reimer binomial tree
  (`price`, `steps_for`, `OptionSpec`, `Style`, `Lattice`, `TreeValue`),
  with cash dividends on the escrowed price (`CashDividend`,
  `CashDividend::from_ex_day`), the early-exercise boundary at each step
  (`BoundaryPoint`), and the dealer's exercise decision (`early_exercise`,
  `ExerciseDecision`). That decision exercises a call only on the session
  before an ex-date, and a put whenever the tree says to. It also holds
  the OCC's exercise-by-exception rule at expiry (`exercised_at_expiry`,
  `EXERCISE_BY_EXCEPTION`).
- `market::dividends::lookahead` lists a name's ex-dates up to a session,
  with their amounts: the declared amount inside the 21-session
  declaration lead, and beyond it the declaration rule applied again on
  today's EMA of closes. It reads only past closes and the public target
  yield. The index futures' carry (`futures_index_listed`) now reads its
  dividends through it, with the same arithmetic in the same order, so
  every futures price is the same to the bit.
- Checked against Hull's worked examples: the five-step American put
  4.49, the put with a known dividend 4.44, the converged put 4.28, and
  the dividend call's 3.67. A European tree is within 1e-4 of
  Black-Scholes at 401 steps.

## 0.10.2

A patch release with three changes for programs that host the engine. No
coefficient, preset or default moves, and every known-answer digest is
0.10.1's.

A restore onto an engine rebuilt on a later day's companies now continues
bit for bit (#268). From pt-v19 the VIX's anchor is derived from the roster
the engine is built on, and a snapshot did not carry it, so the rebuilt
engine's VIX parted from the original's at its next day. Snapshots now
carry `vix_anchor`, and ones written before still restore.

A host can now write each company's share count, for buybacks and share
issues (#274). `set_shares_outstanding` resets each market cap at the price
standing, and everything the engine weights by capitalisation reads the new
counts.

A host can now raise the VIX's target without writing the VIX (#275).
`set_vix_target_premium` adds a premium in VIX points that fades on a
half-life the host chooses, and `set_vix_target_floor` holds the target at
or above a level until it is cleared. The engine's own reversion carries
the VIX to the raised target; a one-off write of the VIX reverts within
days.

The snapshot and the state hash carry each new input only once a host has
used it, so saves and hashes from a host that never calls them are
unchanged.

<!-- release-note-ends -->

### A restore onto a rebuilt engine

- Under `vix_level_identity` (pt-v19 and later) `Engine::derive_vix_anchor`
  reads the index's unconditional variance off the roster's market caps
  when the engine is built. A host that rebuilt its engine on the day's
  companies before `restore` derived another anchor, and the VIX step in
  the next `advance_day` read it: the VIX parted at the sixth significant
  figure and prices followed. Every column, the economy and the central
  bank restored exactly. A host loop that calls `close_market` and
  `advance_day` itself needs no `DayLoop` for this.
- `Engine::snapshot` carries `vix_anchor` under the identity and `restore`
  writes it back; a value at or under 0 is refused, and a snapshot carrying
  it on a model without the identity is refused by name. A snapshot written
  before 0.10.2 has none and restores onto the anchor the engine derived,
  as every restore did before.
- The state hash and `manifest.state_hash` do not cover `vix_anchor`, as
  they do not cover `session_tick`, so no leaf or digest moves.
- `rust/tests/host_day_restore.rs` runs a host's day loop (`open_market`,
  390 `tick`s, `close_market`, a snapshot, `advance_day`) onto an engine
  rebuilt from the save-time companies, on pt-v21 and pt-v20.

### Share counts from the host

- `Engine::set_shares_outstanding(&[f64])` and
  `Engine::shares_outstanding()` are new, and in Python
  `Engine.set_shares_outstanding(shares)` and
  `Engine.shares_outstanding()`. One count per company in roster order,
  each finite and above 0; a refused write changes nothing. It draws no
  random numbers.
- Each market cap is reset to the current price times the new count, and
  every later tick prices off it, so the market factor's loadings, the
  roster beta normalisation and the cap-weighted market P/E read the
  host's counts. The float is the host's to keep in step, with
  `set_column` on `PriceField::FloatShares` in Rust and on `float_shares`
  in Python.
- A snapshot carries `shares_outstanding`, and the state hash covers it,
  once a count differs from the one the company was built with. A restore
  writes the counts back as carried, puts back the built counts when the
  snapshot has none, and refuses a length other than the roster's. The
  order log records the write, and `replay` and `explain` make it again.

### A host's input to the VIX target

- `Engine::set_vix_target_premium(points, half_life_sessions)`,
  `Engine::vix_target_premium()`, `Engine::set_vix_target_floor(Option<f64>)`
  and `Engine::vix_target_floor()` are new, with the same four in Python.
- The premium joins the target beside the inflation and shock terms,
  inside `vix_target_shock_cap`, so a crash day whose return spike fills
  the cap takes nothing from it that session. Each close reads the premium
  and fades it by `0.5^(1 / half_life)`; a half-life of 0 holds it, and one
  under a millionth of a point is cleared. A write replaces the premium
  standing, so a host adding an event reads the premium and writes the
  sum.
- The floor applies once the target is complete, before the reversion
  picks its rate, and holds until it is cleared with `None`. Neither input
  moves GDP or writes the VIX, and both draw no random numbers.
- The snapshot carries `vix_target_premium` (its points and half-life,
  mid-fade included) and `vix_target_floor` only while each stands, and
  the state hash covers each only then. `ExternalFlow` counts premium
  writes and floored sessions apart from VIX writes. docs/EMBEDDING.md
  points a host to these in place of VIX writes.

## 0.10.1

A library and documentation release with no coefficient or default
changes. The browser `Sim` now numbers its days, so a `Sim` on pt-v18 or
later runs a different market, and one fixed-simulation probe case moves.
Every other known-answer digest is 0.10.0's.

A repeated pt-v21 build is a copy of the first. `Engine` keeps the last 16
engines whose build played the market prehistory and serves a later build
from the same seed, universe and model in about 0.2 milliseconds, the same
engine to the bit.

docs/EMBEDDING.md is a new guide for a program that drives the Rust engine
itself: how to open a market, the day loop the certification ran, how much
news and how many shocks of its own the model takes, and which statistics
stay calibrated where. A browser game's loop, rebuilt from its source, read
index volatility of 19.5% a year and a 19.9% fall over two years on
pt-v21, and 14.2% and a 21.3% rise once fixed.

Through 0.10.0 every day of a `Sim` was day 0, so on pt-v21 its earnings
and dividend calendars never moved. A `Sim` now runs the days `run_days`
runs. A negative `crisis_epicentre_extra` is now refused.

Two realism readings change. The two-year panel grades all 15 of its
statistics, with a new band for how long high correlation lasts. The
one-year table reads the index's return and its 3% falls over 360 seeds,
as the long-run criteria do, and pt-v21 reads 19 of 19.

<!-- release-note-ends -->

### Faster builds

- Building a pt-v21 engine plays 504 sessions of market prehistory, about
  1.5 seconds over 20 names. A build served from the opening cache plays
  none. The library's own suite runs in 16 minutes on an Apple M5, against
  87 before. Of the 71 minutes it no longer takes, one test file that no
  longer plays the prehistory saves 21 and the cache most of the rest.
- The opening cache is one per process and shared by every thread, and
  holds at most 2,000 names across its engines.
  `Engine.set_opening_cache_capacity(0)` turns it off and
  `Engine.opening_cache_info()` reports what it holds. Its key is every
  argument of the build, to the bit, so a different engine is never
  served; a build whose arguments hold a NaN is never kept. The Rust
  `Engine` has the same two calls, and `Engine::with_params_from_opening`
  is the one that keeps.
- The tick reuses its company views and the settlement's fills buffer, so
  a session allocates about a third as often and a cold 20-name pt-v21
  build is about 7 per cent faster. No arithmetic moved.
- Building an `Engine` or an `EngineBatch` releases the GIL, as a
  session already did. A threaded sweep (`run_many` and `sweep` with
  `workers`) builds its engines side by side, and a host's other threads
  keep running through a prehistory.
- The MCP server's `session_rewind` and `session_fork` restore into an
  engine that plays no opening, as the restore replaces the whole state.
- `tests/test_stationary_opening.py` holds the prehistory off, since it
  reads only the opening's phase, age and draws.

### A close that takes shocks

`Engine::close_day_with_shocks(game_day, shocks)` is `close_day` with
economic shocks active in its macro step, and
`Engine::advance_macro_day_with_shocks` is the step alone. A host that
passed shocks had to call `close_market` and `advance_day` itself, which
skips the market P/E, the re-mark of prices to the published macro data
and the rate indices' close that `close_day` runs. With no shocks both are
the existing calls, draw for draw.

### The flow check

- `tradefloor::flow::ExternalFlow::record_tick(&request)` records a tick's
  news and counts the ticks outside 09:30 to 16:00. The tally is outside
  above one per cent of a session's 390.
- The tally keeps the signed sums of news and earnings revisions beside
  their squares. It is outside once either moves fair value by more than
  one per cent a year on average, beyond three standard errors of the
  estimate, as a stock split written as an earnings cut does.
- `FlowAssessment` gains `off_session_ticks_per_session`, `news_drift` and
  `fundamental_drift`, and `CalibratedFlow` gains
  `off_session_ticks_per_session` and `news_drift`, both zero.
- In Python, `envelope.external_flow` takes `off_session_ticks` and reads
  the drift from the signed moves it is already given. A list of
  same-signed sizes passed in place of signed moves now reads as drift, so
  pass each move with its sign.

### Day numbering

`Engine::set_current_day`, `open_market` and `close_day` now say that a
host numbers its days before each open. Nothing else advances the engine's
day, and on pt-v21 a host that never calls it runs with its earnings and
dividend calendars stopped at day zero.

### RNG states saved in field order

`EngineRngState::to_words` and `from_words`, new in 0.10.0, lay out the ten
streams by stream id, not in the struct's field order. The fields declare
`volume_idio` before `news`; the words put `news` (stream 5, words 25 to
29) before `volume_idio` (stream 6, words 30 to 34). A host that packed the
fields in declaration order before switching to `to_words` has those two
streams in each other's slots in every state it saved, and `from_words`
restores them swapped without an error. Swap the two five-word blocks once
when loading such a state. The order is now stated on the struct, on each
field, in `widths.rs` and in rust/README.md, and
`EngineRngState::STREAM_NAMES`, `to_named_words` and `from_named_words`
save and read the streams by name.

### The browser `Sim` numbers its days

- `Sim::run_day` runs a day loop in the core that calls
  `Engine::set_current_day` before the open, then the session and
  `close_day`, as `run_days` does. Through 0.10.0 it opened the market
  without numbering the day, so the valuation's clock stayed at 0. On a
  `Sim` on pt-v21 no name reported earnings unless its report fell on day
  0, in which case it reported at every session, and the same held for
  ex-dividend dates. On pt-v18 to pt-v20 the buyback yield now accrues.
  Presets before pt-v18 read no day and are unchanged.
- The fixed-simulation probe (`priceDigest` in the browser build,
  `_core.fixed_simulation_digest`) runs the same day. Its pt-v3 case
  (`1c5acabf...`) is unchanged, and its pt-v19 case on 64-bit seeds moved
  from `415ebce7...` to `cd73cf3a...`, measured identical on macos-arm64
  native and on wasm32 through node. `tests/test_wasm_parity.py` records
  them under `FIXED_SIMULATION_KAT_VERSION` 2 with a note, and
  `tools/wasm/check.mjs` pins the same values. `tests/known_answer.json`
  and the other known-answer files run through the Python package, which
  always numbered its days, and none of them moved.

### The two-year panel grades 15 of 15

- `corr_persistence_acf1` has a two-year band, -0.38 to 0.88, and the
  two-year panel grades all 15 of its statistics. The band uses the same 16
  real two-year windows and the same rule as the other shape rows, and
  each window is read with `facts.panel_statistics`, the function that
  reads a simulated run. `tools/calibration/corr_persistence_504_band.py`
  rebuilds the windows from the tape and reproduces the recorded readings.
- `facts.REAL_MARKETS_RULED_504` now carries the row, and
  `facts.RULED_UNREADABLE[504]` holds only `vix_ar1_debiased`.
- Every preset reads inside the band, from 0.13 (pt-v2) to 0.41 (pt-v19);
  pt-v21 reads 0.341 and pt-v20 0.278. The committed records' 504 counts
  are re-graded from their own panels and each gains one: pt-v21, pt-v20
  and pt-v19 read 15 of 15. Nothing was re-measured, and no trajectory or
  digest moves.

### The index's return and 3% falls over 360 seeds

- The one-year table reads `index_tail_dn3_pct` and `index_drift_pct` over
  the 360 seeds of `facts.LEVEL_POOL` (101 to 300 and 331 to 490), on the
  same varying-roster run as before: the tail row as the 3% falls on every
  seed over the sessions of every seed, the drift row as the mean across
  seeds. The long-run criteria's D1 reads them the same way on the same
  seeds. The fear rows stay on seeds 101 to 130.
- pt-v21 reads 0.983 on the tail row (888 falls in 90,360 sessions,
  standard error 0.108) and 7.00 on the drift row, and the one-year table
  reads 19 of 19. On seeds 101 to 130 alone the tail row reads 0.598, under
  the band's floor of 0.64.
- pt-v20 reads 1.168 and 6.24, pt-v19 1.533 and 6.23, pt-v18 1.263 and
  5.03, all in band, as they were on 30 seeds.
- Each record from pt-v18 on carries the read as `level_protocol["pooled"]`
  with its seeds, estimator and source, `envelope.CERTIFIED_LEVEL` and
  `CERTIFIED_CRISIS` publish it, and `tools/presets/level_pool.py` measures
  it and writes it to the record.

### Corrections

- REALISM.md said ticks outside the regular session moved index
  volatility by less than half a point. Called one minute at a time from
  07:00 to 20:00, they raised it from 12.7% to 14.7% a year on pt-v21 and
  from 15.7% to 19.2% on pt-v20.
- rust/README.md said `previous_close` is reset to the day's open. On
  pt-v21 it is the price the night starts from.
- On pt-v21, twelve dials' refusals stated a range the validator does not
  keep (#248). `impact_memory_coefficient` said [0, 10] and refused
  anything above `book_depth_coefficient`, 0.75; `market_day_tail_df`,
  `overnight_idio_df`, `earnings_surprise_df` and `cycle_nowcast_accuracy`
  accept 0.0 for off in words the parameter reference did not read;
  `rate_close_remark` said 0 or 1 and refused 0 while `rate_intraday_live`
  is on. Each refusal now states the set it accepts beside the other dials,
  and `tests/test_dial_ranges.py` checks every dial's stated range at its
  edges. `crisis_epicentre_extra` accepted a negative value, which the
  solve squares; it is now refused, as the message always said. No
  preset's values and no digest moved.
- The 0.10.0 notes gave the one-day reversal's frictionless return as 5.7%
  isolated and 1.8% populated without a record behind it (#249).
  Re-measured on the same 30 seeds, it reads 5.69% (standard error 1.34)
  and 1.82% (1.19), a paired decline of 3.87 points (0.24), and
  `tf.population.MEASURED["edge_decay_signal"]` carries it, which the MCP
  server's populated caveat quotes.
- `tools/remeasure/remeasure.py` stops before measuring when a register
  row's anchor is on no line of its page, as three rows were at 0.10.0
  (#250).

## 0.10.0

pt-v21 is the default model. It is pt-v20 with 104 dials moved. pt-v20
and every older preset keep their values and replay exactly. Every default trajectory moves, and the
known-answer digests are re-based (`KAT_VERSION` 29).

Populated mode is new: `tf.Population` puts background traders in the
book beside your strategy. Isolated mode stays the default and is
unchanged.

The MCP server runs any shipped preset, keeps markets open between calls
as sessions, and runs a population on request.

The Rust crate follows semver from 0.10.0 and gains a full snapshot and
restore, a kept opening for host-driven markets, its state widths as
constants, and a check on the shock flow a host adds.

This is a minor release with breaking changes. Python loses the ten
engine internals deprecated in 0.9.0 and the `pretium_version` keys. Rust
structs and enums a host builds or matches are `#[non_exhaustive]`.
Building a pt-v21 engine takes about 1.5 seconds for 20 names, because the
market lives two years of prehistory first. Each break is listed under
"Breaking changes" below.

<!-- release-note-ends -->

### pt-v21

The new default adds, on top of pt-v20:

- The business cycle feels the stock market: a fall below the index's
  slow average adds to the hazard of a downturn, and the opening economy
  is drawn with that hazard's average.
- The Fed's rules for stress and growth, a "Fed put" that cuts into a
  falling market and holds rises while the index stays down, and a
  Treasury curve that prices the expected policy path.
- Credit spreads that follow the cycle, the VIX and a leverage term.
- Dividends and buybacks paid out of accrued earnings, with the
  ex-dividend drop at the open.
- A market variance that follows the cycle, with a leverage effect, a
  slower GARCH component and a VIX that carries a stress premium.
- Two years of market prehistory before day 0, so a run opens with the
  volatility and valuation a market would have, not a calm start.
- Each name's own variance clusters (an idiosyncratic GARCH), and market
  jumps are rarer, larger and skewed down.
- Overnight gaps: part of each day's market and company move happens
  between the close and the open.
- An earnings calendar with surprises, the earnings-day move, its
  follow-through and the drift before the report.
- Traded impact that remembers recent volume and decays on its own
  clock, so slicing a programme saves some of its cost, not all of it.
- Unemployment on Okun's law, and oil that reverts to its inventory
  level and passes through to inflation.
- Order-flow impact divides by a name's depth once and is linear in a
  tick's participation (see "Injected order flow" below).

Each dial's own documentation says what it does at the value pt-v21 sets.
`ModelParams.from_preset("pt-v20")` is unchanged and still runs.

pt-v21 meets all 40 long-run criteria, read on 270 histories of 21 years.
The certification, its scripts and its outputs are in `validation/pt-v21/`,
and `tf.preset_record("pt-v21")` carries the verdict. On the one-year table
it reads 18 of 19. The row out is a gap: the share of days the index
falls 3% or more is 0.60% on the 30 certification seeds, under the floor
of 0.64%, and 0.98% over 360 seeds. Volatility clustering reads 0.095 at
lag 1 against a real 0.107 and fades faster than real after the first few
days. The VIX is more persistent from day to day than the real one (0.956
against 0.930). docs/REALISM.md lists what pt-v21 gets right and wrong.

### Injected order flow

On pt-v21, the impact of order flow a caller injects grows with the
programme's size measured in the day's volume and is scaled by the day's
gross volume. A session-long programme moves its name 1.3 bp at 1% of the
day's volume and 127 bp at the whole day's, linear in size: Y of 0.06 to
0.63, against the 0.5 to 1 published for real markets. docs/MODEL.md
gives the table.

### Populated mode

`population=` on `tf.evaluate`, `tf.World` and `tf.Engine` runs a
fingerprinted set of background traders in the same book:
`Population.standard()` (a trend follower, a mean reverter, a liquidity
provider and a flow detector) or `Population.crowded()`, which adds crowds
trading the ranked rules' own signals and five competing flow detectors.
Results are reproducible, but strategies no longer face identical
markets, so `tf.rank` stays isolated. Scorecards, manifests, checkpoints
and replays carry the population and its fingerprint; isolated results
are byte-identical to before.

What it was measured to do on pt-v21, with the crowded population
(`tf.population.MEASURED`):

- An edge decays as other traders trade its signal. Over 30 seeds the
  one-day reversal's frictionless return falls from 5.7% to 1.8% over 60
  sessions, and each extra copy of a rule in the same market lowers every
  copy's return.
- When the momentum crowd hits its loss limit and sells out, holders of
  the five-day momentum signal lose 0.06 of a daily standard deviation
  that day, and the loss comes back over the following week.
- A predictable programme pays about 2.4% more than it does in isolated
  mode. Real markets show far more: van Kervel and Menkveld (2019) report
  169%. Impact here is mostly transient, so there is less to trade ahead
  of. Treat front-running costs from populated mode as a floor.
- A run takes about 1.5 times as long as an isolated one.

### MCP server

- The run tools take `preset`, any shipped preset's name. A result on a
  preset other than the default names it with its fingerprint and says
  the run is outside the certified envelope.
- Six session tools keep one market open between calls: `open_session`,
  `session_step` (steps or days, placing orders in the harness's `act()`
  grammar), `session_state`, `session_fork`, `session_rewind` and
  `close_session`. Session and job ids are unguessable.
- `evaluate_strategies`, `run_stress_scenario`, `open_session` and
  `start_job` take `population`, "standard" or "crowded"; `rank_strategies`
  refuses it, because its paired test needs one market draw.

### Agent payload version 2

On a model that pays dividends or runs the earnings calendar, each asset
in the observation payload also carries `dividend` and
`next_earnings_in_sessions`. pt-v21 does both, so its payload is version
2. Recordings made on version 1 still replay. docs/SUPPORT.md lists the
keys.

### For Rust embedders

- `Engine::snapshot` and `Engine::restore` save and restore the whole
  engine, the same fields under the same `state_schema` as the Python
  `state_snapshot` and `restore_state`, with one binary form (#240).
- `Engine::with_params_keeping_opening` keeps a host's starting economy
  instead of running the preset's macro burn-in over it, and
  `opening_settled` says which one ran (#241).
- Every width a host sizes a state buffer by is a constant at the crate
  root (#241).
- `prior_closes`, `last_closes` and `restore_closes` give close-to-close
  changes, since `previous_close` is the open; `crisis_vix_threshold` and
  `vix_above_crisis_threshold` expose the crisis VIX level (#243).
- `tradefloor::flow` states the shock flow each preset was fitted at and
  checks a host's own: `CalibratedFlow`, `ExternalFlow` and `assess()`. In
  Python, `tf.envelope.CALIBRATED_FLOW` and `check(external_flow=...)`.
  REALISM.md gives the table and a measured host flow (#238, #239).
- `Engine::innovation_day`, in Python `Engine.garch_innovation()`, gives
  each name's GARCH innovation for the day, night included, since
  attribution books the night under `overnight` alone.
- The crate follows semver from 0.10.0, and the release refuses a patch
  release that breaks its API (#242).

### Breaking changes

Python:

- The ten engine internals deprecated in 0.9.0 (`MispricingState`,
  `apply_mispricing`, `characteristic_root_moduli`, `check_rate`,
  `crisis_epicentre_solve`, `crowd_adjusted_root_moduli`,
  `impulse_response`, `sector_daily_sigma`, `stationary_sigma`,
  `step_mispricing_daily`) are gone from the top level. Import them from
  `tradefloor._core`; reading one through the package raises an
  AttributeError that says so.
- MCP results no longer carry `pretium_version`, the package's name
  before 0.5.0. `tradefloor_version` holds the same value (#237).
- A `RunManifest` names its writer `written_by.tradefloor_version`
  instead of `pretium_version`. Manifests from 0.9.1 and earlier still
  load, verify and reproduce; the key is in no fingerprint (#237).
- A checkpoint written by 0.9.x does not resume on 0.10.0. The resume
  refuses it and names both versions, because its engine check runs under
  pt-v21. Resume it with the release that wrote it.
- The default is pt-v21, so every run on the default moves. Name
  `pt-v20` to keep a 0.9 result.
- Constructing a pt-v21 engine takes about 1.5 seconds for 20 names,
  against about a millisecond on pt-v20: the market plays 504 sessions of
  prehistory before day 0. Each session after that costs the same.
- The observation payload is version 2 on pt-v21 (above).

Rust:

- 77 public structs with public fields and 15 public enums are
  `#[non_exhaustive]`. Fields stay public. A host builds the structs
  through the new constructors (`TickRequest::new`, `GameTime::new`,
  `InstrumentInit::new` and the rest) or `Default`, and matches the enums
  with a wildcard arm. rust/README.md's "Upgrading to 0.10.0" has the
  list (#242).
- `ModelParams` gains the pt-v21 dials, each inert at its default.
- A snapshot of a pt-v21 engine carries the keys its dials switch on,
  among them `innovation_day`; a snapshot of an older preset is unchanged.

## 0.9.1

A patch release for the MCP server. No coefficient, default or trajectory
changes, every known-answer digest is 0.9.0's, and `pt-v20` stays the
default.

The MCP server's tools describe themselves better. Each of the thirteen now
has a title and annotations saying it only reads, is deterministic and
reaches nothing outside the server, except `start_job`, which adds a job to
the server's memory. Each description says what the tool does, when to use
it instead of its nearest sibling, what it costs and what it returns.
`explain` opened with a question and did not say how it differs from
`explain_price_move`; it now does. The MCP bundle's manifest lists each tool
by the first sentence of the server's own description, and a test keeps the
two in step.

`run_stress_scenario` takes `fork_day`: both markets run together to that
day, then split, and the scenario starts on it with its events' spacing
kept. Every day before the split is identical in both arms, so the
difference is the scenario applied to one shared history, the experiment
the README's demo runs in Python. A constructor or a macro path pins the
macro from day 0 and is refused. No model, trajectory or digest changes.

<!-- release-note-ends -->

## 0.9.0

A library release, not a model change. No coefficient, default or
trajectory changes: every known-answer digest is 0.8.8's, and `pt-v20`
stays the default. It adds API and refuses input 0.8.8 accepted, which the
0.8 LTS rules do not allow in a patch, so it is a minor release, and the 0.8
LTS line carries on beside it.

`Engine.restore_state` now refuses a snapshot that lacks a field, carries an
unknown one or holds a malformed value, and names the field. It used to keep
the engine's own value for a missing field (#184). Snapshots carry
`state_schema`; those written by 0.8.5 to 0.8.8 restore unchanged, and
earlier ones are refused.

`tradefloor.fair_value(..., model=)` equals the engine's valuation to the
bit, and without a model it returns what it always has (#176). The new
`Engine.fair_values()` returns each name's fair value as the next tick
starts from it.

`order_flow_depth_law`, a new switch that is 0 on every preset, divides
order-flow impact by a name's depth once instead of twice (#182).

`Scenario.starting_at(day)` and `World.apply(scenario, at=day)` start a
packaged scenario on a chosen day (#132).

Ten engine internals warn when read from the top level, so import them from
`tradefloor._core`. They stay until 0.10.0 at the earliest, and a star
import still binds them without a warning.

<!-- release-note-ends -->

### Restored state

A refused restore now leaves the engine as it was; before, the fields read
before the bad one stayed written. `economy.qe_assets_ratio` is carried under
`qe_pe_stock_gain`, which a restored engine used to price off 1.0.
`DayLedger.to_json` no longer raises on a snapshot with `garch_cascade` or
`fundamentals`, and `World.checkpoint()` records the version and era it was
written under. No state hash moves: `state_schema` is outside both hashes.

### Fair value

`fair_value` takes each value in which an engine's valuation can differ from
the reference (`qe_pe_gain`, `qe_pe_stock_gain`, `rate_pe_sensitivity`,
`fair_value_book_floor`, `qe_assets_ratio`), or all of them through `model=`;
passing both is refused. `edgar.to_instruments` now prices under the whole
model. On pt-v19 under a QE boost it priced names 6% above the engine.

### Order-flow impact

Order-flow impact divided by a name's depth twice, so at equal participation
a thin name paid far more than a liquid one: 1,500 times across minute
volumes of 154 and 230,769 shares. At 1 the new switch divides once,
restated so a name trading a million shares a day pays the same under either
setting. The switch is left out of `ModelParams.digest()` and the preset
records while it is 0, so adding it renames no model and moves no record. `order_flow_impact_law` no longer returns NaN for
flow too large to sum. Untraded runs on any preset, and traded runs on
pt-v20, are bit-identical with the switch on; traded runs on pt-v19 and
earlier are not, because agents' fills reach this channel there.

### Scenarios

`Scenario.origins` records the packaged file's fingerprint, the shift and the
effective days, and the run manifest carries it without counting it in any
fingerprint. A `World` advanced over several `run()` calls now keeps a hold
or ramp running across them and releases quoted depth when a window ends on a
call boundary; before, the first raised and the second left depth at 40%.
`World.apply` refuses a scenario with pins, which it used to drop.

### The smaller issues

After a delisting, the recorded `jump`, `overnight` and `fair_value_shift`
columns put each waiting move on the next name's row, and `delist` now drops
the delisted name's entry (#154). `FinRobotAdapter.fork()` builds the twin
from `fork_kwargs()`, so a subclass's added argument reaches both arms (#151). The known-answer scripts print `tradefloor`, not
`pretium` (#160). Two tests that could not fail now can (#134, #159), and two
that failed on Python 3.12 and 3.13 compare against the left-to-right sum.

### Release metadata and CI

`tools/release/bump.py` writes the version, release date and cited preset
into every file that carries them, and a test fails when any copy disagrees.
Documentation links point at docs.tradefloor.dev. CI now runs the test
batches on 3.13 as well as 3.11, executes every example notebook, installs
the wheel into an empty environment, and fails a known-answer digest that
moved without a version bump and a note. `tradefloor._api` lists every
top-level name with its tier, and a test fails on an unclassified one.

### README

The README is now an entry point. The realism tables, the agent sandbox's
measurements, the framework adapters and the citation machinery moved to
`docs/REALISM.md`, `docs/AGENTS.md` and `docs/REPRODUCIBILITY.md`.

## 0.8.8

A patch release on the 0.8 long-term support line. No coefficient, default
or trajectory changes, every known-answer digest is 0.8.7's, and `pt-v20`
stays the default.

tradefloor is listed in the MCP Registry as
`io.github.simoncoombes/tradefloor`, so an MCP client can find it and start
it with `uvx --with "tradefloor[mcp]==0.8.8" tradefloor mcp`. The new
`tradefloor mcp` command runs the same server as `tradefloor-mcp`. The
release workflow now publishes `server.json` to the registry after each
PyPI upload.

<!-- release-note-ends -->

## 0.8.7

A patch release on the 0.8 long-term support line that changes text only.
No coefficient, default or trajectory changes, every known-answer digest is
0.8.6's, and `pt-v20` stays the default.

The doc comments on `ModelParams` now say what each coefficient does, its
units, and which presets carry which value, in place of the notes on how each
value was chosen. The same goes for the envelope's gap descriptions, the
reasons `score` returns for an unreadable row, and the docstrings in
`facts`, `fingerprint`, `loss` and `render`. Several stale claims were
corrected on the way: for example, the comments said pt-v19 ships
`market_vol_level_sigma` at 0.085, where every preset ships 0.0. A test
checks every value a doc comment claims against the preset table.

<!-- release-note-ends -->

## 0.8.6

A patch release on the 0.8 long-term support line. No coefficient, default
or trajectory changes. Every known-answer digest is 0.8.5's, and `pt-v20`
stays the default.

`envelope.check` still refuses a sector-concentrated roster on pt-v20, and
now says why. The run behind the pt-v19 grant was repeated on pt-v20 with
`tools/calibration/roster_shapes.py`: the same four mixes, seeds 101 to 130,
252 and 504 days. At 252 days every mix held every shape row the bands can
grade. At 504 days the S&P-like and technology-heavy mixes read
`volume_abs_return_corr` at 0.6367 and 0.6332 against a ceiling of 0.63,
where the balanced roster reads 0.6266. The run is committed as
`measurements/roster-shapes-pt-v20.json`, and the `roster-concentration` gap
and the refusal quote it. A question that passes `preset="pt-v19"` keeps the
pt-v19 grant.

<!-- release-note-ends -->

### The dev branch

`dev` carried six commits that `main` never took by merge: the roster mixes
in `envelope.check`, the claim register read from `tradefloor-docs`, the
register procedure in `RELEASING.md`, `decay-curve-504.json` under
`measurements/`, the `forced_flow_threshold` summary, and a 2026-09-08
re-record of the openai-agents notebook. The first five reached 0.8.5 under
other commits, and 0.8.5's live re-record replaced the sixth. `dev` is now
merged into `main` with 0.8.5's files kept, so the merge changes nothing a
user installs.

## 0.8.5

0.8.5 is the first long-term support release. The 0.8 line gets fixes that
leave every known-answer digest unchanged for 24 months from this tag
(`docs/SUPPORT.md`). `pt-v20` is the default. Its tape follows the model
price, a stock's own news and the market's plain shocks move fair value for
good, fear discounts fair value while the VIX is high, and agents trade in a
book with depth. It passes all 40 rows registered for it.
`model="pt-v19"` keeps 0.8.1's market; every preset replays as it did.

On pt-v20 macro data is published late, as the agencies publish it. Agents
see a read-only `MarketView` (`trusted_agents=True` gives the live engine),
and tampering is flagged. pt-v20 reports no capture ratio; use
`versus_buy_and_hold`. Seeds take any 64-bit integer.
`Universe.random(n, bonds=True)` adds three rate indices.

**What breaks.** Orders reach the market once, not every tick, so traded
results move; `run_session(order_flow=...)` raises (pass `fills=` or
`flow_per_tick=`). Borrowing pays the policy rate, and a bar's volume is
what traded inside it. Older LLM recordings do not replay. The Rust crate
breaks 0.8.1 code; pin `=0.8.1`.

**Nearest the edge.** The two-year volume-return correlation at 0.627
against a ceiling of 0.63; a macro timing rule at 92 per cent of its
tolerance; the price trough leading the earnings trough by 10 sessions
against a real 68; the two-year yield's daily move at 3.87 bp against 5.23;
a recession winning back 49 per cent of its fall in a year against 2009's
62. The crisis lever is 5.1x against a real 6.2x.

<!-- release-note-ends -->

### pt-v20

pt-v20 is pt-v19 with the market-behaviour faults found by the
mean-reversion investigation fixed. The investigation is in the project's
unpublished design notes; the registered rows and the grade are published
in `validation/pt-v20/`. `ModelParams.pt_v20` in
`rust/src/params.rs` documents every dial, and `python/tradefloor/provenance.py`
gives each value's derivation or measurement.

- The tape. The maker quoted around the last print, so 65-minute returns
  carried a lag-one autocorrelation of -0.135 and a one-step reversal rule
  beat buy-and-hold after costs. `quote_model_weight` 1.0 centres the book on
  the model price, and `closing_auction` 1.0 prints the session's last tick
  at the model price.
- The cross-section. `fair_value_news_share` 1.0 moves the stock- and
  sector-specific part of every shock into fair value, so a value screen on
  published fundamentals no longer ranks the next 20 days at an IC of +0.38
  against a real +0.01. `opening_mispricing_sigma` and `opening_market_sigma`
  open the market at its stationary spread.
- The curve. `treasury_2y_noise`, `flight_to_quality_day` and `_gain`,
  `corporate_yield_daily` and `treasury_10y_noise`.
- The market's years. An aggregate earnings cycle (`earnings_cycle_depth`
  0.2, `_upside` 0.09) with `market_factor_sigma` and
  `jump_intensity_market` lowered by as much, and `volume_move_response` 0.6.
- The market's long horizon and looking ahead, below: the market's plain
  shocks permanent up to a volatility ceiling, volatility feedback, the
  earnings cycle's expected path in fair value, the rate sensitivity and the
  buyback share.
- The book. The seven book dials at depth 0.75, exponent 0.5, reach 1,
  shared, resting, refill 27 ticks and fill impact 0.314, so an agent's
  orders execute in the engine's own book on the default.
- `cascade_gain` scales the stop and squeeze ladders to the certified
  forty's daily Lo-MacKinlay reading.

Measured on the final grade box (ptv20g6, 90 pooled 21-year histories) and
recorded in `python/tradefloor/presets/pt-v20.json`: 15 of 15 on the
fixed-roster panel at 252 days, 14 of 14 at 504, 15 of 15 on held-out seeds
and on a held-out roster, 10 of 10 mechanisms on the panel (9 of 10 on
held-out seeds, where `corr_asymmetry_lagged` is not shown), and all 40
long-run rows registered for it: the 17 of `CRITERIA.md` and 23 more (the
rate indices against FRED and SPY, IEF and LQD, the earnings cycle against
Shiller, value and momentum signals, the one-day reversal book, the cost of
size, the driven 2020-21 and 2022 markets, the packaged recession, timing
rules on published macro data, the rate-news agent and the long-horizon
variance ratio). The level and crisis block comes from a paired
level-protocol run on one build, pt-v20 against pt-v19 on seeds 101 to 130,
whose control reproduced every row pt-v19 publishes to four places
(`tools/presets/results/level-rows-pt-v20-2026-09-26.json`). On it the index
drift is +7.70 per cent a year (pt-v19 +7.65), inside the ruled band of 1.1
to 10.3, and the three crisis rows are inside their bands.

`KAT_VERSION` is 28. `simulationSha256` moves from `1e683b96` to `72485a9f`,
`sha256` from `c22d4a02` to `ac004fea` and `bondsSha256` from `522aeb76` to
`cac3ff44`. `metadataSha256` does not move, because pt-v20 carries pt-v19's
mispricing and crowd coefficients. No per-preset digest moves, and pt-v20's
row is `07ab6e0c`.

### Macro data as the agencies publish it

An independent audit of pt-v20 found that timing rules on the reported macro
data beat buy-and-hold. Holding the roster and going to cash while
`macro_fields["cycle"]` read contraction or trough gained 4.39 points a year
over holding, in 30 of 30 21-year histories. The owner decided that macro
data is published the way the real agencies publish it. The true state
drives prices, and observers read the published state. Five dials do this,
each 0 on every preset before pt-v20, and `docs/MODEL.md` gives their rules
under "True and published state". The snapshot and the state hash carry the
state a dial adds (`cycle_history`, `gdp_publication`,
`unemployment_impulse`) only while that dial is set, so every preset before
pt-v20 replays and hashes as it did.

`cycle_publication_lag` publishes the business-cycle phase that many
sessions late, as the NBER dates a turn about a year after it happens.
`macro_fields["cycle"]`, `macro_state.cycle`, a World's trace rows and the
LLM adapters' observations report the phase of that many sessions before,
and the opening phase until the lag has passed. Prices, the earnings cycle,
the cycle's hazards and the central bank read the true phase. A scenario
that sets the phase sets the true one at once, so `recession.yml`'s
contraction on day 50 acts on the model that day and is published that many
sessions later. pt-v20 sets 252 sessions.

`gdp_publication_lag` reports GDP growth as the BEA does, as the mean of the
true daily growth over each quarter of the macro calendar (63 sessions on
pt-v20), released that many sessions after the quarter's last day.
`macro_fields["gdp_growth"]` and `macro_table()`, and so a dataset export's
`macro.arrow`, carry that figure, and the opening growth before the first
release. Output, earnings, unemployment and the central bank read the true
daily growth, and a `macro.growth` intervention and the Oracle's drift now
read it from `state_snapshot()`. pt-v20 sets 21 sessions.

`unemployment_adjustment_half_life` makes unemployment respond to a turn
over months. The monthly step moved the rate by the whole of what the
phase's trend and Okun's law asked for, so the first step after a
contraction began rose about 1.2 points, four times the spread of a monthly
change otherwise, and announced the turn. Off zero, an impulse closes
`1 - 0.5^(month / half_life)` of its gap to that drive at each monthly step,
with a month of 21 sessions on pt-v20. At 84 sessions the first rise is
about 0.16 points. It moves the true rate, and so inflation, the central
bank and the cycle's hazards. pt-v20 sets 84 sessions.

`fear_greed_published_inputs` makes the fear and greed index read the
published phase and growth. Its target carried a phase bonus (+15 in an
expansion, -25 in a contraction) and three times the true daily growth, so
it fell about 35 points in the five sessions after a contraction began. With
the switch on it moves when the turn is published. Nothing on the price path
reads the index, so the switch moves no price. pt-v20 sets 1.

`macro_publication_repricing` prices the close's macro step at the moment it
is published. The policy rate, the corporate yield and the cycle could be
read after the close, but prices took them only at the next session's first
tick, so an agent that read a hike sold at the price from before it. With
the switch on, each traded name is re-marked as the step ends to the price
its mispricing implies on the new state, and `pin_macro` re-marks the same
way. The mispricing itself is unchanged and no draw is taken. pt-v20 sets
1.

The re-mark moves a price between the day's last print and the next
session, and the tools that read prices now account for it. `prints()` has a
column, `repriced`: what was written to the price between the last print and
the tick. `repriced + shock + absorbed` is the print's move from the last
print. The column is zero through pt-v19, and NaN on the first print after
`restore_state` on a model that can write a price between prints, since the
snapshot does not carry it. `Engine.explain` has a fourteenth contribution,
`repricing`: the change over the day in the gap from the last print to the
price the close left. `book` is now measured to the last print, and
`check()` compares last prints. `externalities` prices each fill against the
prices its step opened on, which a World now records. It used the previous
step's row, which on pt-v20 is the print before the re-mark, so a fill on a
day's first step was priced against the wrong baseline (-24.48 against
tca's 8.77 on one measured trade). `boundary.macro_field_of` compares true
values, so it finds a field for `macro.cycle` and `macro.growth` under the
publication lags. None of this moves a price, and every digest is unchanged.

A one-day counterfactual on pt-v20 (`flow_impact`, `tca.analyse`,
`externalities`) moves untraded names at the first close. The flow moves the
index return, the close's macro step reads it, and the re-mark prices every
name at the result. The sessions are identical on those names to the bit,
and the moves are small (3.4e-5 bps against 0.80 on the traded name in one
measured analysis). To compare on the same macro path, pin the VIX and the
corporate yield in both worlds (`tca.analyse(scenario=...)`,
`World(pins=...)`). `flow_impact` cannot pin; a model with
`macro_publication_repricing` at 0 writes no price at the close. A World's
last trace row marks the portfolio before the last close, while `summary()`
and `evaluate` mark it after. A forked arm's `summary()["pnl_since"]` and
`value_at_start` start from the net worth marked at the fork, after the last
shared close. They started from the last trace row, so on pt-v20 each arm's
P&L carried the shared re-mark: +267.51 on a buy-and-hold arm that had not
run a step (`tests/test_counterfactual.py`). A difference between two arms
is unchanged, since both carried it.

For users, the change is in what an observer reads. On pt-v20,
`macro_fields["cycle"]` and `macro_fields["gdp_growth"]` report published
values, and a turn of the cycle reaches `macro_fields`, `macro_state`, trace
rows and a hosted market log's cycle events that many sessions after it
happens. A phase or a growth rate written with `pin_macro` reads back from
`macro_fields` only once it is published. `state_snapshot()["economy"]`
still holds the true phase and growth. Sandboxed agents cannot read it. Code
that needs the true state, such as an oracle or a regime label, reads it
there. Nothing changes on pt-v19 or any earlier preset.

### The market's long horizon

The same audit found the index mean-reverting far faster than the S&P 500.
Every market-wide shock sat in the mispricing, which reverts, so the ratio
of the index's five-year variance to five times its one-year variance read
0.42 against the S&P 500's 0.87 over 1871-2023. Three dials, 0 on every
preset before pt-v20, change what is permanent.

`fair_value_market_share` moves that share of each market-wide shock into
the company's fair-value level, beside the stock-level share
`fair_value_news_share` already moves. `fair_value_market_linear` makes only
the plain loading on the market draw permanent, which has zero mean in every
regime; the down-tick tilt, the lagged wire, the crisis injection and the
crash amplifier stay in the mispricing and revert. `fair_value_market_vol_cap`
cuts the share above a ceiling on the market's daily sigma, in multiples of
`market_factor_sigma`, so the excess a fear regime adds reverts, as mean
reversion in real index returns concentrates in turbulent periods. pt-v20
sets 1, 1 and 1.5. The earnings cycle then carries less of the index's
yearly spread, and `earnings_cycle_depth` goes from 0.35 to 0.2, where the
aggregate fall in a contraction matches Shiller's median of 17 per cent.
`opening_market_sigma` goes from 0.10 to 0.001.

`fair_value_vix_discount` is a volatility-feedback discount: while the VIX
is above `fair_value_vix_knee`, every company's fair value is scaled by
`exp(-gain * beta * ln(vix / knee))`, read from a VIX exposure smoothed over
`fair_value_vix_half_life` sessions. It has no permanent part, so it
deepens a crash while fear is high and gives it back as the VIX falls. pt-v20
sets 0.35, 40 and 5. The snapshot and the state hash carry the smoothed
exposure only while the gain and the half-life are both set.

`buyback_yield_cap` caps the buyback yield the fair-value term compounds.
The term reads the yield at today's price, so a company near the 0.01 floor
read a yield in the hundreds, and on one held-out history the index rose
86-fold in one close. pt-v20 sets 0.15.

Fair value also looks ahead. `earnings_anticipation_half_life` makes it read
the earnings cycle's expected path from the cycle's own hazards, so a turn
of phase moves prices at once and a price trough leads the earnings trough;
pt-v20 sets 126 sessions. `rate_pe_sensitivity`, the constant 1.5 until
now, is the P/E compression per unit of yield; pt-v20 sets 3. Both cost the
index about 1.5 points a year of drift, and pt-v20's `buyback_payout_share`
goes from a third to 0.75 to restore it. That value is calibrated to the
drift, not measured: it is a buyback yield of about 4.2 per cent against a
real 1.5 to 2.0. `treasury_10y_noise` goes from 0.025 to 0.038.

pt-v20's values are the twelfth registration's graded arm
(`validation/pt-v20/programme/ptv20-registration.md`), chosen on held-out seeds,
where it passes all 40 registered rows. `python/tradefloor/provenance.py`
gives each value's kind and source. Every preset before pt-v20 replays and
hashes as it did.

### No capture ratio on pt-v20

On pt-v20 market moves mostly stick: each shock moves fair value for good,
so even perfect knowledge of the model's fair value leaves little edge. The
Oracle made money in 10 of 14 test markets over 30 days (rosters
`Universe.random(20, seed=s)` for s in 3, 42 and 11), and its P&L follows
the market's month. A capture ratio there would measure the month. The
Oracle stays in `reference_agents` as a reference agent, and the library
reports no capture ratio on pt-v20. Scores are read against buy-and-hold
instead.

`baselines.ORACLE_NOT_A_CEILING` names the presets without a ceiling, each
with the reason a result gives, and holds pt-v20 alone. The check reads a
scorecard's `model_fingerprint`, so a custom model keeps the ratio whatever
preset it was built from. On pt-v20:
- `capture_ratio` returns an empty mapping, whatever the Oracle earned.
  `capture_withheld` returns the reason, and the new `versus_buy_and_hold`
  gives each agent's P&L less buy-and-hold's.
- `rank` sets `Ranking.capture_withheld`, lists no seed as unmeasurable and
  leaves the capture keys out of `as_dict()`. The table sorts on
  `AgentRecord.mean_excess_pnl`, the mean P&L over buy-and-hold's, with
  `seeds_ahead` beside it, and `report()` prints both and the reason.
- The MCP tools `evaluate_strategies` and `rank_strategies` send no capture
  field. They send the buy-and-hold comparison and the reason
  (`capture_ratio_withheld`, `capture_withheld`), and the Oracle caveat
  calls it a reference agent.

On pt-v19 and every earlier preset each of these reports the capture ratio
as before. `oracle_is_ceiling(model)` answers for a preset name, a
`ModelParams` or the default.

### The flow fix and its measurement

Every harness passed an agent's fills to `run_session` as `order_flow`,
which the session held on every tick. At six steps a day one order was
counted 65 times, after the agent had filled at the price before it, so
agents were marked to their own impact. The spec mean-reversion rule beat
buy-and-hold on all 20 markets of the published suite by a median 42 points
in 60 days. With fills applied once it reads +0.5 points, ahead in 10 of 20.

`run_session(order_flow=...)` now raises. Pass an agent's trades as
`fills=`, applied once on the session's first tick, or a standing rate as
`flow_per_tick=`, the old meaning of `order_flow=`. `tick(order_flow=)` is
unchanged. `evaluate`, the gym environment, `tca.analyse` and `World` use
`fills`, and logs written by 0.8.x replay as they were recorded.

Untraded runs are identical, and under pt-v19 the known-answer digest stays
at `1e683b96`. Every traded result changes: scorecards, rankings, TCA and
the recorded agent fixtures. No price-only reference agent now beats the
Oracle on the reference grids, and a round trip no longer recoups its own
impact.

`Engine.run_session` takes `fills`, carried to the core as
`SessionRequest.fills` and summed with any standing flow on the session's
first tick only. A session with fills is the same market, to the bit, as one
`tick(order_flow=...)` followed by the rest of the session without it. The
fill is still priced against the book standing at the step boundary, so the
agent pays the spread and the depth its order walks, and the order's
permanent impact reaches the market on the next minute. On every shipped
preset, both sides, at 0.1% to 5% of daily volume, a fill's premium over the
mid is at least the permanent impact its own flow leaves behind
(`tests/test_agent_flow.py`). No round trip of one share, 1% or 2% of daily
volume on 60 names profits from its own impact; with the flow held for the
step, as before, a quarter of them did.

The run log names a session's flows `fills` and `flow_per_tick`. A log that
names one `order_flow` is read as `flow_per_tick`, so checkpoints and
manifests from 0.8.x replay into the market they recorded.

Re-measured on the fix: the reference grids in `baselines`, `ranking` and
`tca` and their docstrings, the notebooks that trade, and the tests that
pinned a traded number. Tests that asserted the old behaviour as a finding,
that a round trip recoups its impact and that price-only agents beat the
Oracle, now assert its absence. C4 is defined in
`validation/pt-v20/programme/longrun/CRITERIA.md`, measured by
`validation/pt-v20/programme/longrun/c4.py`, and carried on the pt-v19
record's `long_run` block, 17 rows. The ship-bar tests
gate on the fifteen criteria pt-v19 was adopted under and pin C4a and C4b as
failing.

The long-run check gains C4a and C4b, no price-only edge. pt-v19 fails both
and reads 15 of 17. Its 65-minute returns reverse too much (autocorrelation
-0.187), so a mean-reversion rule that trades every 65 minutes still beats
buy-and-hold in 18 of 20 suite markets, and five-day momentum in 17.

`World.fork` copied an agent with no `fork()` by `copy.deepcopy`, which
raised on the random baseline's generator, on the engine the Oracle keeps,
and on any spec-built agent inside a daily-cadence wrapper. `RandomTrader`
and `Oracle` now have `fork()`, `GameRng` copies at its position, and a
`StrategySpec`, being immutable, copies to itself.

The five LLM agent recordings behind the integration examples were
re-recorded live on the fix, on the models they used before, and their
notebooks' prose re-read against the new runs. The liquidity-crisis study's
canonical FinRobot run was recorded again on 2026-10-01 and its notebook
executes again. Its resample, four replications and five-arm decomposition
are summaries of runs made under the 0.8.x harness and were not recorded
again; the README and notebook say so. `run_sync`, the bridge every adapter uses to
call an async framework, now runs every call on one long-lived event loop,
so a client a framework caches between calls keeps working; the OpenAI
Agents SDK's did not, and a live five-day run recorded 3 of 5 decisions.

The README, `rust/README.md` and the `facts` docstrings now name three
counts consistently: 19 graded rows in the one-year realism table, 18 of them
read by `facts.measure()`, and 17 long-run criteria.

### The agent-facing book

Seven `ModelParams` dials, 0.0 on every preset before pt-v20.
`book_depth_coefficient`, `book_depth_exponent` and `book_depth_reach` put
latent depth beside the maker's ladder, priced so that its own Q-th share
costs Y sigma (Q/V)^delta over the touch. `book_shared` makes agents' orders
execute in the engine's book and consume it: the ladder refills when the
maker re-quotes, and the latent depth at `book_refill_half_life`.
`book_resting` rests an unfilled limit order behind the depth at its price,
to fill against the model's flow or another agent. `fill_impact_coefficient`
adds each agent's permanent impact, gamma sigma Q/V on the mispricing, and
attributes it to the agent.

None of the seven is read by the model's own flow, so an untraded market is
the same at any setting and the known-answer simulation digest does not
move. The book's state is absent from the state hash and the snapshot on
every engine no agent has sent an order to.

The model's flow fills a resting order only at a price inside the maker's
quote for that tick. In the pre-release builds, a slice of flow that
emptied the settlement ladder walked on into whatever rested past it and
filled it at its own limit. A persona review found a buy at 4% of the bid filling
thousands of shares, sells at ten times the ask filling on a third of the
names in a day, an agent scoring +403% in ten days through `evaluate`, and
the order's price printed on the tape. The flow now stops at the ladder's
last price. A market with no resting orders settles exactly as before, so
no untraded digest moved. The book known answer moved (version 2): one of
its bids filled 0.8% below the last print and set the next print. The
traded known answer moved for the scripted limit-order agent only, from
its 148th fill. A resting order the maker's re-quote crosses is still
recorded as `liquidity="taker"` against `"mm"`, at the maker's price;
`docs/MODEL.md` says why. The leverage refusal now prints the projected and
allowed leverage to enough places that they differ, rather than reading
"2.00x, above the 2.00x limit".

An agent no longer trades with itself in the settlement book. A persona's
quoter rested a bid and an offer at 23.66 on AAC, and the next tick matched
the later sell against the earlier buy, both fills naming the agent: a wash
trade that added to its trades and turnover. Each tick posts the resting
orders in arrival order, and one that crosses now passes over its own
agent's orders and matches the next order behind them. Neither is
cancelled, so both rest until the flow or another agent fills them, and
`Engine.book` can show an agent's bid at or above its own offer. Between
ticks an agent's order already met a book without its own orders. No
known answer moved: none of their agents rests both sides at one price.

A resting fill can sit below the day's low or above its high, because a
bar keeps only each tick's last print and the flow can fill the order
earlier in the tick at its limit, inside the maker's quote. On 40 names
over four sessions 2% of resting fills did, every one inside the maker's
quote around the previous print. `tf.Limit`, `History` and
`docs/MODEL.md` say so, because a check of fills against bars will flag
them.

The Python surface is `Engine.submit`, `submit_many` (by agent label, then
list order), `cancel`, `open_orders`, `take_fills`, `take_impacts` and
`book_live`, all recorded in the order log and replayed. `Portfolio.execute`
routes through the engine when the book is live, and `Portfolio.submit_limit`,
`cancel` and `sync` join it. `World` takes `tf.Limit` and `tf.Cancel` in an
`act()` mapping and collects resting fills after each session, and
`externalities()` reports the levels one agent takes from another.

`tests/test_order_book_depth.py` holds the claims: off is off, price for
size follows the square-root law, consumption and refill, linear and
attributed permanent impact, round trips from one share to a whole day's
volume, the queue and partial fills, two agents crossing, and determinism
under replay, fork and restore. `tests/known_answer_book.py` is the book's
own determinism gate with every dial on, beside `known_answer.py`, and the
determinism workflow runs it on every target.
`tools/calibration/impact_curve.py` measures the impact curve against the
estimates in Toth and coauthors (2011) and Almgren and coauthors (2005).

### Bonds

Three simulated rate indices can join a roster: `UST2Y` and `UST10Y`,
constant-maturity 2-year and 10-year treasury indices, and `IGCORP`, an
investment-grade corporate bond index. None is a real security.
`Universe.random(n, seed=..., bonds=True)` appends them after the equities
and `tf.bonds()` builds them. Each returns `yield / 252 - D * dy + 0.5 * C *
dy^2` a day off the engine's own curve, with duration and convexity of 1.9
and 4.6, 8.5 and 84, and 7.0 and 100. They trade through the same fills,
portfolio, tape and TCA as the equities, on their own books: the
agent-facing book above holds equities only.

`pin_macro` and the scenario registry take the 2-year and 10-year yields,
and `curve_shock.yml` moves the whole curve 200bp on day 50: `UST10Y`
-15.35%, `UST2Y` -3.71% and `IGCORP` -12.30% that day. `rate_shock.yml` is
unchanged and reaches the 10-year only over the weeks after.
`baselines.Balanced` is a 60/40 book with a drift band, and
`evaluate(..., cash_interest=True)` pays cash the policy rate.

Without the indices, every digest and every preset is unchanged. With them,
every equity price, draw and macro value is identical to the run without,
because they take no draws and write nothing back. A new `bondsSha256` in
`tests/known_answer.json` covers a session with them.

Under pt-v19 the engine's curve is quieter than the real one: the 2-year
moves 0.46bp a day against 5.2bp over 2015-2025 and the 10-year 3.1bp
against 5.35bp, and bond and stock returns are uncorrelated where IEF reads
-0.16 and LQD +0.27. pt-v20's curve dials fix most of that: the 2-year
moves 4.48bp a day against 5.23bp and the 10-year 4.72bp against 5.41bp,
and the index's daily correlation with a Treasury bond's return is -0.154
against -0.161 and with an IG bond's +0.231 against +0.272 (long-run
criteria R1 to R4).

`rust/src/rates.rs` holds the pricing, the curve reads and the books, and
documents every number. An index level reprices whenever the yield it reads
has moved: at the open after the close's macro step, and on the first tick
after a pin. Carry accrues once, at the first open after a close. Nothing
interpolates toward a later yield, and no tracking noise is added, so no
price can reveal a yield before the close that sets it. `IGCORP` reads the
10-year plus a credit spread that is re-marked whenever the engine sets the
corporate yield or a caller pins it, so it carries rate risk between
central-bank meetings and reads a held corporate yield exactly.

The books are the equity maker's ladder around the index level, with a
0.6bp spread before cent rounding for the treasuries and 0.8bp for the
corporate index, widening with the VIX by the equity rule, and depth from
the median dollar volume of SHY, IEF and LQD over 2015-2025. A trade leaves
the maker holding inventory that skews its quotes by up to a half spread and
decays with a 15-minute half-life, so impact on an index is transient.

Every packaged scenario's effect on the three indices is in
`tests/test_bonds.py` and in each scenario file's notes. A 60/40 book of
equal-weight equities and a 6.5-year bond sleeve through each scenario is
`tools/bonds/sixty_forty.py`; the comparison with real bond markets is
`tools/bonds/realism.py`, against FRED's DGS2 and DGS10 and Yahoo's SPY,
SHY, IEF and LQD.

### The book and the rate indices together

The two branches were written apart, and two behaviours needed settling when
they merged. The agent-facing book holds equities only: `Engine.submit`
refuses a rate index by name, `Portfolio.execute` prices an index off its
own book whatever the book dials say (its flow waits in `pending_flow` for
`fills=`), and `Portfolio.submit_limit` on an index is refused. Under
`fill_impact_coefficient`, `run_session` had queued every external fill as
book flow, where the linear law skips a rate index, so an index's fills no
longer reached it. Rate-index fills now stay on the first tick's flow, where
the indices' books read them. `tests/test_bonds_with_book.py` covers both.
The state hash takes the rate instruments after every equity field and
before the agent-facing book, in the engine and in `manifest.state_hash`.

### Concentrated rosters in `envelope.check`

`envelope.check()` accepts a sector-concentrated roster when
`sector_concentrated` names one of the four mixes measured on pt-v19
(`sp500_like`, `tech_heavy`, `all_technology`, `defensive`), the horizon is
504 days or less, and every named statistic is a shape row that mix held. It
still refuses `sector_concentrated=True` with no mix named, any other mix, a
question that names no statistics, the level and crisis rows,
`sector_excess_corr` on an all-technology roster, `corr_persistence_acf1`
past 252 days, anything past 504 days and any preset but pt-v19. An unknown
mix name raises `ValidationError`. The measurement is thirty seeds at 252 and
504 days from fleet run `docs080b`, and its output is
`measurements/roster-shapes-pt-v19.json`. The `roster-concentration` gap now
lists the rows it still refuses as its statistics, where it listed three
shape rows. The four mixes were measured on pt-v19 only, so `check()`
accepts them for pt-v19 and refuses them on pt-v20 until they are measured
there.

The `forced_flow_threshold` summary that the parameter table reads is
reworded in plain terms, and `decay-curve-504.json` moves into
`measurements/`.

### Growth's floor

`gdp_growth` alone now has a floor of -10%. The other rates keep -5%. The
engine's `check_rate`, `pin_macro`, scenario checks and the fire-time check on
a relative change all use it. US real GDP fell 7.4% year on year to 2020 Q2,
and 10.0% at an annualised quarterly rate in 1958 Q1 (FRED GDPC1), so -5%
refused real downturns. The packaged `recession.yml` holds growth three points
lower. It was refused whenever the economy it met was already contracting
faster than 2%, which happened to one of the twenty published suite markets
under pt-v20. A run that worked before gives the same result: the change only
lets through runs that used to fail. `tests/test_suite_markets.py` runs all
twenty markets on pt-v19 and pt-v20.

### Found and fixed on the way to the default

Making pt-v20 the default exposed defects the suite could not see while it
ran pt-v19, each fixed without moving a digest that had already shipped.

- The agent-facing Oracle had no edge on pt-v20: moving each name's own
  shocks into fair value shrinks the cross-sectional spread of the
  mispricing from 0.30 to 0.015. `baselines.Oracle` now picks its rule from
  the preset's dials. Where the edge is cross-sectional it trades it as
  before; otherwise it trades each equity's expected return over the
  session, as a net position plus a residual cross-sectional book. On
  pt-v20 over 30 days it is positive on 12 of 12 markets. Capture is quoted
  on a 30-day fixture, and a blend's oracle component reads the same rule.
- `truth()` and `attribution` gain an eleventh factor, `fair_value_shift`,
  last in `Engine.FACTORS`, so the columns sum to the change in
  `mispricing_s` on every preset (pt-v20 missed by up to 0.0087 a row).
- Under `corporate_yield_daily` a pinned VIX leaked into the corporate
  yield, which fell from 2.809 to 2.421 per cent over five sessions of
  `hold(vix=45)`. A pinned session now takes no VIX term, a pinned
  corporate yield holds through the close, and the yield's daily move is
  capped at 0.50 points (Moody's Baa never moved more than 0.48 in a
  session, 1986-2026). `bondsSha256` moves to `cd6d532d` because its
  session pins the corporate yield.
- Snapshots carry pt-v20's unapplied opening draws, and the Python state
  hash and the ledger know its new keys.
- `compare()` refuses a comparison whose worlds differ only in levels held
  from day 0 on a preset whose opening books the day-0 gap into fair value
  (`opening_market_sigma` off zero), and names the step that measures the
  level instead.
- A macro path that leaves out the business-cycle phase lets pt-v20 run its
  own cycle. Notebook 09's real 2020-21 path now carries the NBER phases,
  and on it pt-v20's simulated index falls 28.5 per cent and is back at its
  high by 17 June 2020.

### Two packaged scenarios recalibrated

The owner's decision, from a measurement on pt-v20 on the certified
roster, each figure paired against the same seed with no scenario, seeds
301 to 330 (box ptv20g3).

`recession.yml` holds growth at -2 per cent rather than shifting it three
points, triples the VIX for sixty days where it went x1.5, widens credit 150
basis points as before, and cuts every company's earnings 40 per cent over
four quarters, holds them two and restores them over four. The index is
-44.7 per cent at 120 sessions, the depth of 2008 (-45 from Lehman to March
2009), where the old file read -5.8 on pt-v19 and -28.7 on pt-v20.

The recession also ends. As first recalibrated it held the cycle in
contraction for good, so the index was still about 60 per cent (log) under
its unshocked twin two years on. It now holds contraction for 15 months,
sets the cycle to trough on day 365 and to recovery on day 428, the NBER's
trough in June 2009, then lets the model's own cycle run. Growth is
released at the trough. Credit comes back over the following 30 months
along Moody's Baa yield of 2009-11. The file's earnings cut stacked on
pt-v20's own earnings cycle, so it now flattens to x0.65 after its first
121 sessions. It holds there to September 2009, the quarter in which S&P
500 trailing operating earnings bottomed ($39.61 against $91.47 in 2007),
and recovers to x0.96 by June 2010 and x1 by June 2011, so earnings
average 0.92 of their pre-shock level over 2010, as the S&P's did ($84).
The first 120 sessions, and every figure above, are unchanged. On the
leading dials with the permanent market of audit major 5, the index gains
back 54 per cent of its fall against its twin within a year of its lowest
point (the S&P 500 gained back 62 per cent after March 2009) and rises 64
per cent from its own low (the S&P 69), on seeds 301-330; 51 and 70 on
seeds 201-230. The file records the whole path.

`liquidity_crisis.yml` takes the VIX x3.5 where it went x2.0 and cuts
earnings 15 per cent over two months, back over four, with depth and credit
as before. The index is -10.0 per cent at 21 sessions and -33.9 at worst,
against March 2020's -28.8 and -33.9, where the old file read -1.5 at 21
sessions. The model prices a company off its current earnings with no
forward-looking valuation, so it cannot fall as fast as March 2020 did, and
each file says so. The fingerprints are `sha256:c0cbfcb7...` and
`sha256:7d8c8cc8...`. `rate_shock.yml` keeps its shocks and its fingerprint.

The earnings shocks write through `Engine.set_fundamentals`, which the order
log did not record, so a `RunManifest` of such a run failed its own digest.
The log now carries the write as `set_fundamentals`, and replay restores it.

The new `liquidity_crisis.yml` broke `examples/11-scenario-fork.py`. It read
the book around the last day of any intervention in the file, which the
earnings recovery moved to day 175, past the end of its 80-day run, so it
took no reading and stopped on a `TypeError`. It reads around the depth
window now, and the default test run executes it, along with a check that
names the test that runs each example script.

### The model specification and the support policy

`docs/MODEL.md` states the pt-v20 model as equations read off the code: the
macro economy and central bank, fair value and its level, the mispricing and
its factor structure, news, jumps, the three variance processes, the VIX,
crisis regimes, the market maker and the agent-facing book, agent order flow,
volume, the rate indices and scenarios. Each equation names its source line,
and each parameter carries its pt-v20 value, timescale and how it was set
(measured, derived, fitted, chosen or guard). A pt-v19 section gives every
equation and value where the earlier default differs.

`docs/STATISTICS.md` names the sets of realism statistics behind the counts
the documentation quotes, with every member: the one-year table (19, of
which `facts.measure()` reads 18), the two-year panel (15 rows, 14 graded)
and the long-run criteria (17 from this release, 15 in 0.8.x records), with
the 40 rows registered for pt-v20.

`docs/SUPPORT.md` takes effect with this tag. The LTS line covers 0.8.5 and
the patch releases after it, with fixes that leave every known-answer digest
unchanged for 24 months. A preset is frozen when it first ships and is never
removed. From this line on a new default comes only in a minor release, and
0.8.5 is the one exception because the policy starts here. `SECURITY.md`
names the line in its table of supported versions.

The policy's first precondition is in place. `tests/known_answer_presets.py`
runs one fixed 60-session market on every shipped preset and hashes each on
its own, `tests/known_answer_presets.json` holds the eighteen digests, and
`test_known_answer.py` checks them on every wheel target, so the
determinism workflow now compares five digests per platform. With the two
treasury yields left out, which 0.8.1 does not report, the harness gives the
same eighteen digests on the published 0.8.1 wheel as on 0.8.5.
pt-v20's row was added when it merged, with the eighteen before it
unchanged.

`.zenodo.json` carries what Zenodo's GitHub integration needs to mint a DOI
for each published release, once the owner switches it on (`RELEASING.md`,
"DOI (Zenodo)"). `CITATION.cff` asks for the preset beside the version, and
the README gains a section on citing a version and a preset, with a BibTeX
entry whose DOI is a placeholder until Zenodo mints one.

### pt-v20's grade in the repository

`tf.preset_record("pt-v20")["long_run"]` named twelve files in the
project's unpublished design notes, `criteria.py` among them, so nobody
outside could check the 40 of 40. `validation/pt-v20/` now holds that grade
(box `ptv20g6`, 2026-09-26): the adopted criteria, the twelfth
registration, `criteria.py`, `certgrade_box.py` and `v1.py`, the 31 scripts
and data files the box ran, and every file it wrote except 93 MB of raw
histories. The files keep the layout the box ran them in, so the recorded
commands run unchanged. `scripts-as-run.txt` gives each box file's sha256,
and they match the archive the box unpacked.

`validation/README.md` says how to check the grade. `criteria.py` needs
only Python, runs in under a second and writes `criteria-g6.txt`,
`criteria-g6.json` and the verdict again byte for byte;
`tests/test_validation.py` runs it on every test run. `certgrade_box.py`
also reproduces its grade byte for byte on the 0.8.5 tree.
`validation/pt-v20/run-box.sh` runs the whole grade again on a machine of
your own: it clones the engine at b89901979e5a, checks the simulation
digest, runs the jobs and grades the output. It has not been run end to end
outside the original box, which took 25 minutes on 96 cores.

The `long_run` block in pt-v20's record now names those published paths.
`tools/presets/record.py --long-run` rewrites a verdict's paths for any box
in its `PUBLISHED_GRADES` table, and the test holds the record to the
published verdict. pt-v19's block describes its 2026-09-23 grade, which
is not published. `provenance.py` entries that
cite `criteria.py` or the twelfth registration point at the same files.
Nothing about the simulation changed; every known-answer digest is the same.

`docs/MODEL.md` gains a section on the reference implementation the engine
was ported from. It is not published, and it stays unpublished until the
owner names it, so a value whose source is "reference implementation" has
no source a reader can check and should be read as an assumption. The
parity vectors it produced are in `rust/goldens/`; the code is not.

### 64-bit seeds

A seed is any integer from 0 to 2**64 - 1, on every surface that takes one:
`Engine`, `EngineBatch`, `Universe.random`, `GameRng`, `evaluate`, the
reference agents, `World` and its surgery seeds, the gym, `run_many`,
`sweep`, `rank`, the battery and its commit and reveal, `Checkpoint`,
`RunManifest`, the local MCP server and the WebAssembly build. Until now the
engine refused anything from 2**32 up with pyo3's "out of range integral
type conversion attempted". A reviewer who builds AI evaluations pointed out
what that allowed: a hidden seed has 2**32 values per roster, so a sealed
battery could be opened by simulating every seed against a market's first
prices, about 19,000 core-hours per market with the published engine.

Every seed below 2**32 gives the market it gave before. Their high 32 bits
are zero, and the derivation lets those bits in only when they are non-zero,
so no digest in `tests/known_answer.json`, `known_answer_book.json` or the
nineteen rows of `known_answer_presets.json` moved. A seed from 2**32 up
gets its own streams: every stream starts from all 64 bits of a SplitMix64
mix of the whole seed, on a PCG sequence no 32-bit seed uses, and for one
stream the map from seed to starting state is a bijection, so two seeds
never share a stream. `rust/src/rng.rs` states the formula, and
`docs/MODEL.md` has it under "Seeds". `tests/known_answer_seed64.py` hashes
a market on seed 2**63 + 12345, and the determinism workflow now compares
six digests per platform.

A seed outside the range, a negative one, a float or a bool raises
`ValidationError` naming the range, where a float was truncated before in
several Python surfaces. `manifest.verify` masked its sampling seed to 32
bits, so a seed of 2**32 + 5 drew seed 5's days and -1 drew 2**32 - 1's;
it now takes the whole seed and refuses a negative one. `reveal` returns
False for a list holding a value the engine would refuse. In WebAssembly a
seed is a Number up to `Number.MAX_SAFE_INTEGER` or a BigInt, and a larger
Number is refused rather than rounded. Draw a sealed seed with
`secrets.randbits(64)`.

### A digest for a traded run

Until now every known-answer digest covered the engine, and none covered a
run through `evaluate`. An agent benchmark reports that run.
`tests/known_answer_traded.py` runs the five reference agents and one
scripted agent that sends limit orders and cancels them through `evaluate`
on pt-v20, seed 20260930, a fixed 12-name roster and 10 days of 6 steps. For
each agent it hashes the order log (what `act()` returned at each step, the
prices the agent was shown, and what `explain()` answered), every fill with
the closing prices of that agent's market, and every scorecard field. The
lines in `errors` and `partial_fills` are hashed as counts, so rewording a
message moves nothing. `tests/known_answer_traded.json` keeps a digest per
agent and per part, and `test_known_answer.py` checks them on every wheel
target, naming the agent and part that moved. `known_answer.py` prints the
combined digest as its seventh line, so the determinism workflow now
compares seven digests per platform. The digest is the same on Python 3.11,
3.12 and 3.13.

The run names pt-v20, so a later default leaves it alone. A change to
pt-v20 before it ships, to a reference agent or to what `evaluate` scores
moves it, and is re-based with `python tests/known_answer_traded.py
--write` and a sentence in the baseline's note. The baseline records
pt-v20's row from `known_answer_presets.json` and fails when the two
disagree. Adding it moved none of the simulation digests in
`known_answer.json`, `known_answer_book.json` or `known_answer_presets.json`.

### Agents see a read-only market

An independent audit found that every harness handed agents the live engine
as `obs.engine`. An agent that forked it and ran the fork one step ahead made
11.4 per cent in five days on four seeds of four, and one that called
`set_fundamentals` on a name it held made 184 per cent. Neither scorecard
carried an error or a flag.

`obs.engine` is now a read-only `tradefloor.MarketView` in `evaluate`,
`rank`, `World` and its cohorts, and `tca.analyse`. It serves prices, the
public columns, each book, bars, the published macro fields without
`qe_pe_boost`, the curve and which names have news today. `obs.portfolio` is
a read-only `PortfolioView`. Anything else raises `tf.SandboxError`, which
names the opt-in. An agent with `privileged = True`, as the Oracle and an
`oracle` strategy signal have, also gets `obs.hidden`, a read-only
`HiddenState`, and its scorecard says `uses_hidden_state`.
`trusted_agents=True` hands every agent the live engine and portfolio as
before. The scorecard says `trusted`, `rank` marks the row and a World's
manifest records it under `agent_access`.

Each harness also compares the engine's state hash, fundamentals and
recording counters, and each portfolio, before and after every `act` and
`explain`. An agent that changed anything is scored `tampered` with an error
line naming the step, `rank` leaves it out of its table and says so, and
`tca.analyse` refuses it. The check reads and draws nothing, so every
known-answer digest is unchanged. `tests/test_sandbox.py` reproduces both of
the audit's agents.

A later review reached the live engine from a sandboxed agent through the
view's private slot, forked it and traded on the fork, and the card was
clean, because a fork writes nothing to the engine it came from. The engine
now counts calls to `fork`, `state_snapshot` and `restore_state`
(`Engine.copy_count`, not market state), and a sandboxed agent that moved
the count is scored `tampered` however it reached the engine.
`Engine.economy()` returns the snapshot's economy block without counting,
for `HiddenState`. `run_session`, `run_days` and `run_until` refuse a
day of the week outside 0 to 6, a volatility that is negative or not
finite, and a start outside the day. The start's minute may still carry
into the hour (09:60 is 10:00), as it always could.

The same review bounded what a hostile input can cost. The MCP run tools
cap `steps_per_day` at 22 and days x steps at the day cap's six steps a
day, and `start_job` checks a job's arguments before it takes a worker. A
replayed log (a received `RunManifest` or `Checkpoint`) is checked whole
before it runs, and a day in it may run at most 23,400 ticks
(`replay(max_ticks_per_day=...)` for a trusted log). The scenario reader
reads any line in linear time, refuses blocks nested over 32 deep and
integers past Python's digit limit, and `tradefloor scenario validate`
reports a bad file and reads the next. `Portfolio` refuses infinite cash
and leverage.

A second probe, on pt-v20, read three more things through the live engine:
the economy block of `state_snapshot()` (the true business-cycle phase,
`months_in_current_phase`, `phase_gdp_target`, `recession_probability` and
`earnings_cycle`), `Engine.earnings_anticipation`, which jumps on the close
of every true turn, and the fundamental, as log price less `mispricing_s`.
The view refuses all three, and its macro fields are now an allowlist of
published figures (`tf.sandbox.PUBLISHED_MACRO`), so a field the engine gains
later is refused until it is listed. The gym environment's policy sees only
arrays, but `env.engine` and `env.portfolio` were the live objects to any
training code holding the env; they are now the same views, and
`TradingEnv(trusted_agents=True)` gives the live ones back. The framework
adapters are agents under `evaluate` and `World`, so they hold the view and
their frameworks are shown the same payload as before. The MCP tools run
strategies with `trusted_agents=False`, stated at each call. One test per
route holds the refusals and the reads a trader keeps. The view's `curve`
and `rate_instruments` are properties now, as the engine's are; as methods
they raised on every call.

This is a guard and not a security boundary. Code in the same process can
still walk the interpreter to the engine, and any write it makes is caught,
but a second engine it builds and runs ahead writes nothing and is not. It
need not guess the seed: the harness's frames hold `seed` and `universe` as
locals, and `sys._getframe` reaches them from inside `act`.

**What breaks.** An agent that called anything on `obs.engine` beyond the
view, or wrote to `obs.portfolio`, now records a `SandboxError` on its
scorecard, or stops a `World`. Declare `privileged = True` for hidden state,
or pass `trusted_agents=True`.

### Orders an agent may send

The five 0.8.5 pre-release reviewers found that a bad order could end an
evaluation for every agent in it. `evaluate` crashed on a list return, a
non-string ticker, a complex quantity, and on `tf.Limit` or `tf.Cancel`,
which `World` already took. A stale recording scored as an agent holding
cash, and `"100"` and `True` traded 100 shares and one share.

`act()` returns a mapping of ticker to order, or `None` or `{}` to trade
nothing. A share count is anything `float()` reads as a finite number, so an
int, a float, a numpy scalar or 0-d array, a `Decimal`, a `Fraction` and a
torch scalar tensor all trade as before. A bool (Python's or numpy's), a
string, bytes, a complex number, NaN and an infinity are refused. In
`evaluate` a bad entry is a rejection with a line in the scorecard's
`errors`, and the rest of the mapping still trades. A list, a string or a
number returned in place of a mapping trades nothing that step and gets its
own error line. `tf.Limit` and `tf.Cancel` work in `evaluate` as they do
in `World`. A `ReplayMiss` now stops the run with the step, the agent and
the seed named.

The scorecard gains `equity_curve`, `max_drawdown_pct`, `ruined`,
`leverage_refusals` and `explanation_baseline`, and its repr shows
`errors=N`. `leaderboard` sorts tampered cards last, and
`versus_buy_and_hold` and `capture_ratio` leave them out. `evaluate` builds
one engine and forks it for the baseline and each agent, so pt-v20's
burn-in is paid once. None of this changes a price, and every known-answer
digest is unchanged.

**What breaks.** `True` and `"100"` as quantities, which traded, are now
refused. A falsy return such as `[]`, `0`, `""` or `False` used to pass as
a step with no trade. `evaluate` now records it as an error, and a `World`
on the default `on_refusal="raise"` raises `ValidationError` and ends the
run. Return `None` or `{}` instead, or build
the World with `on_refusal="skip"`.

### History before day 0

A 0.8.5 reviewer's 20-day breakout rule sat in cash for the first 21 of 252
days of every run while buy-and-hold was invested. Every `evaluate` and
`rank` run started at day 0 with no history, and `obs.engine.bars()` refuses
when nothing is recorded.

`evaluate`, `rank` and `World` take `history_days=N`, which runs the market
for N days before day 0 with nobody trading. The observation has a new
`obs.history` (`tf.History`) holding a daily bar per name and the published
macro figures for every day the run has closed. A bar's open, high, low and
close are the ones `Engine.bars(grain="day")` gives for a recorded day, and
its volume is the day's total in shares. The warm-up days are labelled -N
to -1 and are there at the first decision, and each scored day joins after
its close. `history.bars(ticker, last=20)` and `history.macro(last=20)`
return lists of dicts, so no extra package is needed. `tca.analyse` hands
agents the same history with no warm-up, and the `bars()` refusal now
points to it.

The warm-up runs before any scenario, pin or intervention, whose day 0 is
still the first scored day, and the untraded baseline in `evaluate` runs it
too. In a `World` the engine's order log holds the warm-up, so a manifest
rebuilds it, and a fork carries the history. The scored days continue the
warmed market, so on the same seed they are different days from a run
without the warm-up. The scorecard records `history_days`, and leaves it
out of `as_dict()` when it is 0.

With `history_days` at 0, the default, no price moves and the scorecard is
the one it was, so every known-answer digest and the scorecard digest in
`tests/test_python_versions.py` are unchanged. The reference agents and
`StrategySpec` strategies keep their own price history and do not read
`obs.history`. The MCP tools and the LLM adapters' payload do not carry it.
`tests/test_history.py` checks the warm-up against a market run by hand.

### Limit orders from LLM agents and the frozen payload

The framework adapters (callable, FinRobot, LangGraph, OpenAI Agents,
PydanticAI) sent market orders only, and one bad action refused the whole
decision. A reviewer porting a copilot that quotes at the bid could not
run it, and a decision with one hallucinated ticker lost every other order
in it.

Decision schema 2 (`DECISION_SCHEMA_VERSION = "2"`). An action may carry a
`limit_price`, with or without `order_type: "limit"`, and becomes a
`tf.Limit`: it trades at that price or better, and what does not fill waits
in the book until it fills, a new limit order on the symbol replaces it, or
the agent sends `side: "CANCEL"`, which becomes a `tf.Cancel()`. The
participation cap clips a limit order as it clips a market order. A bad
action is refused on its own, the other actions trade, and the refusal and
its reason are in the decision's `refused` list, the adapter's `record` and
the World trace. `tf.evaluate` writes each refusal to the scorecard's
`errors` through a new optional agent method, `refusals()`. A response with
no JSON object, no `actions` list or an unknown top-level key still refuses
the step. `decision_model()` no longer checks
the rules a JSON Schema cannot state, so the OpenAI Agents SDK, which raises
on the first invalid output, no longer loses a whole decision to one HOLD
that carries a quantity. FinRobot's `Action` and `Decision` are now
subclasses of the shared ones, so both parsers apply one set of rules.
`resample`, `flip` and `fingerprint` compare decisions by shape, and a limit
order's shape carries its price, so a buy at a limit and a buy at the market
count as different answers.

Observation payload 1 (`OBSERVATION_SCHEMA_VERSION = "1"`) is frozen for
the 0.8.x line: `docs/SUPPORT.md` lists every key, and
`tests/test_integrations.py` pins them. Three changes went in before the
freeze, and the first is that `portfolio.open_orders` lists the agent's
waiting limit orders.
`portfolio.gross_exposure`, a multiple of net worth with the name of the
`Portfolio` method that returns dollars, is renamed `leverage`. And
`return_5d` covers 30 step intervals, where the 30-row price memory made it
29 (4.83 days); the memory is 31 rows. Each recording made from 0.8.5
carries `observation_schema_version` and `decision_schema_version` in its
`meta`, and a replay refuses a recording made under another payload
version, naming both, before it looks anything up. The FinRobot mandate
(version 2), the PydanticAI mandate (version 3) and the LangGraph
instructions describe limit orders and CANCEL. The OpenAI Agents brief does
not change; the bound schema carries the new fields.

`tf.Limit` and `tf.Cancel` compare by value. They compared by identity,
and a fork copies a World's trace, so `agree` reported the shared history of
any World that had sent a limit order as different.

None of this changes a price. The traded scorecards of
`reference_agents` on a fixed seed are byte-identical before and after, and
every known-answer digest is unchanged.

**What breaks.** Code reading `payload["portfolio"]["gross_exposure"]`
reads `["leverage"]`. `parse_decision` returns a `Decision` with refused
actions where it raised `DecisionError` for a bad action, and
`orders_from` refuses an unlisted symbol into the `refused` list it is
given (it still raises `MarketRefusalError` when given none). The adapter's
`act()` may return `tf.Limit` and `tf.Cancel` values, and its `record`
holds a limit order as `{"quantity", "limit_price"}`. The callable,
OpenAI Agents and PydanticAI examples' rule reads `return_5d`, so their
scorecard rows moved (`examples/integrations/README.md`). Every committed
LLM recording was made under the old payload and misses at step 0, so a
recording of your own made before 0.8.5 will not replay. Six of the seven
in `tests/fixtures/` were recorded again live on this build: the callable,
OpenAI Agents, PydanticAI and LangGraph runs on pt-v20 and FinRobot's
rate shock on pt-v20 and liquidity crisis on pt-v16, the study's market.
`finrobot/rate-ladder.json` was not, because nothing replays it; the
liquidity-crisis study only reads it as the run that prompted
`on_refusal`. The 20 tests that replay the fixtures run again.

### The gym environment

`TradingEnv.reset()` without a seed used to replay the constructor's market
every time, even straight after `reset(seed=99)`, so a loop of 1000 resets
trained on one market 1000 times. The first `reset()` still runs the
constructor's seed. Each later `reset()` without a seed now runs a new seed
below `2**32`, drawn from the env's generator, so the loop meets 1000
markets and the same 1000 on every run. `reset(seed=n)` runs seed `n` and
reseeds that generator. `info["seed"]` is the seed an episode ran, and
`reset(seed=info["seed"])` replays it.

The generator is Gymnasium's `np_random`. The first `reset()` without a seed
used to leave it seeded from the operating system, so it differed on every
run. It is now seeded from the constructor's seed, which makes it
deterministic. Without Gymnasium installed the env builds the same
generator itself, so the drawn seeds are the same either way.

An action whose absolute weights add up to more than `max_leverage` allows
is now scaled down, every weight by one factor, to a gross of 1.96x under
the default 2x cap, and the step's `info["scaled"]` is `True`. The gap below
2x leaves room for fills that cost up to 1 per cent of what they buy. Before,
the env traded names in roster order until the cap refused one, so
`[1, 1, 1, 1, 1]` bought the first name at 1x and refused the other four.
The step also trades every position it shrinks before any it grows, so
moving 1.9x from one name into another no longer has the purchase refused
when the new name comes first in the roster.

**What breaks.** Training code that relied on `reset()` replaying one
market now sees a new one each time, and should call `reset(seed=n)` with
the seed it wants. An episode whose actions went over the cap trades a
different book and earns a different reward. Notebook 5's random policy
loses 83,412 over its episode where it lost 83,236, and its 0.40 row in the
size sweep now reads the scaled book. The change is in the env's Python
code and leaves the engine alone, so no known-answer digest moves.

### Speed

`evaluate` of five momentum strategies on 40 names over 20 days took 11.0 s
of CPU on pt-v20 and now takes 3.95 s. `rank` of the five reference agents
over 12 seeds of 5 days went from 66 s to 12 s. Every digest and every
scorecard is the same as before.

Building a pt-v20 engine took 0.70 s and takes about 0.01 s. The earnings
anticipation asks for the business cycle's stationary phase shares on every
close, 755 times in the burn-in alone, and each answer walked the survival
function of every phase. The answer depends only on the cycle's dials, so
the engine now keeps the last one.

`Engine.state_hash` took 1.2 ms and takes 0.09 ms, because each engine works
out its model fingerprint once. The harness hashes the engine before and
after every call into agent code, so this was a quarter of `evaluate`.
`Observation.position` no longer copies every holding on each call, through
a new `quantity_of(ticker)` on `Portfolio` and `PortfolioView`. The maker's
ladder, rebuilt every tick, makes two allocations a level instead of four,
which takes `run_days(20)` from 0.51 s to 0.42 s.

### Python versions and installs

Python 3.12 made built-in `sum()` over floats compensated, and the Python
code between the engine and the orders used it for net worth, gross
exposure, rebalancing weights and the scores. On `Universe.random(40,
seed=111)`, seed 7, ten days, the random baseline's orders split between
3.11 and 3.12 at step 29 in the last digit, and 557 of 2,428 logged orders
differed. The engine digests did not move, because the engine is Rust. The
package now adds floats left to right as 3.11 did (`tradefloor._arith`), so
3.11 results are unchanged and 3.12 and 3.13 match them. On 3.12 and later
an LLM agent's observation can change in its last digit, to the 3.11 value.
`tests/test_python_versions.py` compares an agent-driven run with digests
taken on 3.11 and runs in CI on 3.12 and 3.13. A run manifest records the
Python version.

`pip install "tradefloor[mcp]"` now installs pyarrow, which the `explain`
tool needs. Without the extra, `tradefloor-mcp` prints one line naming it
instead of two tracebacks. The README says to clone the repository before
running an example, since `examples/` is not in the package, and says the
`finrobot` extra installs only on Python 3.11 and only `--live` needs it.

`examples/08-claude-agent.py` replays a recorded Claude run by default
(owner decision 10), so it runs with no key and no network. The recording is
`tests/fixtures/claude/example-08.json`, and its `meta` names the model, the
preset, and digests of the system prompt and the answer schema. With
`TRADEFLOOR_LIVE_EXAMPLES=1` and a key the example calls Claude, once per
simulated day, and `--record` rewrites the recording. A replay refuses a
recording made under another prompt, schema or preset, and stops at the
first day whose prompt it holds no answer for.

### Wrong arguments and broken agents

A review of what a new user is told found wrong arguments reaching Python's
internals first ("'int' object is not iterable") and several mistakes that
ran to the end without a word. `evaluate`, `rank`, `World`, `tca.analyse`
and `Engine` now check their arguments and refuse a wrong one by name, with
a call that works. A class, a function or an uncalled `StrategySpec` factory passed as an agent
is refused before any market runs; it used to score `pnl=0.00`. So is a
scenario passed by name (`tf.Scenario.load(name)` loads it), a list of ticker
strings as a universe, a single number as `seeds`, a dict as `macro`, and
positional arguments to `Engine`. `Scenario.from_yaml` on a path that names
no file raises `FileNotFoundError`; it used to report a YAML syntax error.
`obs.price` and `obs.book` name an unknown ticker and, for a case slip, the
one meant. A negative count to `run_days` or `Universe.random` is refused in
words, not as an `OverflowError`, and a preset or sector name in the wrong
case says which name was meant.

`evaluate` warns, and changes nothing it runs, when an agent failed on every
step (its card read like one that held cash), when every order in a step was
a fraction of a share (portfolio weights sent as shares), and when a spec's
`top_k` is more than half the universe, which the ranked agents cap. A market
order the book could not fill in full is listed in the new
`Scorecard.partial_fills`, and the repr counts errors and partial fills.
`versus_buy_and_hold` and `capture_ratio` warn with the reason whenever they
return `{}`. `Checkpoint.of(..., verify=True)` replays the log and refuses a
checkpoint that does not reach the engine, which catches a wrong seed.
`ArrowStream`'s repr says how to read it, and `tradefloor.gym` names the `rl`
extra whether numpy or gymnasium is missing.

**What breaks.** Calls that valid runs never make are refused: `open_market()`
or `run_days()` on an engine whose day is open (each silently reopened the
day and moved the state hash; call `close_market()` first, and a day closed
by `run_session(close_at_end=True)` counts as closed), a ticker listed
twice in one universe (the second could never be traded), and a negative VIX
in `Macro` or `pin_macro`. Runs that were valid before run as they did, and
every known-answer digest is unchanged.

### Changes from the third pre-release review

None of these moves a known-answer digest or the market.

- An action an LLM adapter refuses is a rejected action. Since decision
  schema 2 an adapter refuses a bad action on its own, such as a ticker the
  roster does not have, and trades the rest of the decision. `evaluate`
  wrote the refusal to `Scorecard.errors` and did not count it in
  `rejected`, so `rank` reported it as a step where `act()` raised, with no
  first error. It is counted in `rejected` now, `AgentRecord.refused` holds
  the count per seed, and the report names the agent on a REFUSED line with
  the first refusal. An exception in `act()` is still reported as RAISED. A
  scorecard from an adapter run with refusals has a higher `rejected` than
  before.
- The rank report names the benchmark it read. Its rows say
  `vs buy_and_hold`, or `vs flat` under `benchmark="flat"`, where every row
  said "vs buy-and-hold" whatever was chosen.
- A seed on which an agent failed at every step and traded nothing has no
  score in the rank report. It is left out of the agent's excess P&L and
  its count of seeds ahead, the row says on how many seeds it failed, and
  the agent cannot win that seed. An agent that raised on every step of
  three seeds printed "ahead 2/3" in a falling market.
- On pt-v20 the rank report says that the Oracle ran and has no row, with
  its P&L over the benchmark's and the number of seeds it was ahead.
- `Scorecard` has `sharpe`, `volatility_pct`, `time_in_market` and
  `avg_gross_exposure`. They are read-only properties, shown in the repr
  and left out of `as_dict()`. Sharpe and volatility are annualised from
  the daily returns of `equity_curve`, with no risk-free rate subtracted.
  The other two read the new `exposure_curve`, gross exposure over net
  worth after each step. `tests/known_answer_traded.py` lists
  `exposure_curve` as read off fields it hashes, and does not hash it.
- The `Scorecard` repr prints `sharpe=n/a (short run)` for a run of fewer
  than `Scorecard.SHARPE_MIN_DAYS` (20) scored days, where the standard
  error of an annualised Sharpe ratio is 3.5 or more. The `sharpe`
  property still returns the figure.
- An agent whose `act()` returns something other than a mapping, such as a
  list of pairs, is reported on an UNUSABLE line with its count and the
  first seed and step, where it was a RAISED line saying `act()` raised,
  with no first error. `AgentRecord.unusable` and `first_unusable` hold
  them, and they are no longer in `AgentRecord.errors`. The REFUSED line
  no longer ends the refusal's own sentence with a second full stop.
- A `CallableAgentAdapter` replaying a transcript that names an
  instructions digest, built with no `AdapterInfo` or one without
  `instructions_digest`, warns that the check refusing a replay under a
  changed prompt is off.
- `from tradefloor.integrations import Transcript` works. It loads
  `integrations.common` when the name is asked for, so importing the
  subpackage still imports no adapter.
- `tf.tca.analyse` takes `history_days`, as `evaluate` and `rank` do. Both
  worlds start day 0 from the warmed market, and `Execution.history_days`
  records the warm-up.
- `envelope.check` refuses a question on short-lag clustering. The
  decay-shape gap's statistics were `abs_return_acf20` alone, so
  `check(horizon_days=252, statistics=["abs_return_acf1",
  "abs_return_acf5"])` read inside the envelope while the gap's own text
  said lag 1 reads a quarter of real. They are lags 1, 5 and 20 now, and
  each row's band warning still prints beside the refusal.
- A horizon past 252 days gets a reason that opens with one plain
  sentence, "A 450-day run is longer than the 252 days this model is
  certified for, so the certification does not cover it.", before the
  504-day and ten-year figures.
- The five gaps in `envelope.GAPS` state the current finding and nothing
  else. Their dated correction notes and run ids are below. The
  measurements they cited are the engine repository's fleet runs
  envgaps-085 (ba3f020, 2026-09-26, artefacts in
  `tools/calibration/results/envgaps-085-2026-09-26/`) and envgaps-pt-v20
  (2026-09-24), and three earlier runs whose output is not published.

What the gap texts carried before:

- horizon. From 2026-09-14 to 2026-09-20 it read "one row out at 504 days:
  sector_excess_corr, 0.10421 against a floor of 0.11", a decade-band
  verdict on an earlier vector. Before 2026-09-14 it read "the shipped
  pt-v19 holds ALL FOURTEEN at 504 days", measured on pt-v18 plus four dials
  with sector_loading 0.8. The first pt-v20 composition missed
  volume_abs_return_corr on the ruled bands from 1260 days and held 13 of
  14 on the decade bands. Until 2026-09-24 it quoted pt-v12's ten-year
  volatility, flat at 31.5 to 31.6 per cent, and pt-v12's 10 of 14 on the
  decade bands at 2520 days.
- decay-shape. Until 2026-09-24 it read "log-log slope -0.859 +/- 0.199, a
  ratio of 1.97", resolved to lag 12 and negative by lag 45, which was the
  2026-09-14 vector's curve. Before 2026-09-14 it read "about 2.2x steeper,
  and the curve turns NEGATIVE by lag 30", pt-v14's curve. The first pt-v20
  composition read 0.0342 at lag 1 and a slope of -0.615 +/- 0.129, and
  kept 61%, 47% and 23% of lags 1, 5 and 20 after de-trending. pt-v12's
  de-trended run of 2026-08-26 kept 86%, 77% and 29%, with a GJR shock
  half-life of 3.9 days, and read a raw slope of -0.597 at 2520 days and
  -0.867 de-trended.
- scenario-magnitude. Until 2026-09-24 it said a scenario's expected size
  was calibrated and the dispersion around it was not, which was pt-v10's
  and pt-v12's reading. Until 2026-09-23 the lever read 2.07x, the
  2026-09-14 vector's, with pt-v18 at 6.53x, pt-v16 6.23x and pt-v10 5.05x
  read with no burn-in. Before 2026-09-14 it read 5.28x, measured on a
  pt-v18 variant that never shipped (ptv19panel). The first pt-v20
  composition's driven gains were 0.16, 0.22 and 0.14. The event study
  agreed on five of six until 2026-08-27, two until 2026-09-24 and three
  until 2026-09-26. Before 2026-09-14 the text said sector structure was
  closed at 0.2081 and 0.1817; 0.1817 was pt-v13's 504-day reading and the
  shipped preset missed both horizons. Until 2026-08-26 it said industries
  held together in a crisis about a third as tightly as real ones, +0.035 on
  pt-v10 and +0.064 on pt-v7. pt-v3's driven correlations were -0.423,
  -0.496, +0.573 and +0.512, and pt-v10's residual sd was 1.76x real.
- macro-range. Until 2026-09-23 it read "peaks at 4.0% on every seed, with
  sd 1.2 around a mean of 2.0%", pt-v12's figures. The first pt-v20
  composition peaked at a median 3.1%, passed 4% on 5 seeds of 30 and
  reached the crisis cadence's condition on 29 days.
- roster-concentration. Until 2026-09-24 `check` refused every concentrated
  question, and the gap's statistics were cross_sectional_corr,
  annualised_vol_pct and corr_persistence_acf1. On pt-v12 (2026-08-26)
  every mix held 14 of 14 at 252 days, and at 504 days S&P-like held 13 of
  14, technology-heavy 11 of 14 and all-technology 10 of 13.

### Bar volume

`Engine.bars()` reported volume wrongly at every grain coarser than a tick.
The engine counts each name's volume as a running total that the open
resets to zero, and the tick rows served that total. `bars(minutes=N)` and
`bars(grain="day")` then summed it, so a day bar read about two hundred
times the day's volume and the five-minute profile climbed all day instead
of forming a U. Two reviewers found it: one seed's day bar read 296 times
the name's average daily volume while `column("volume")` read 1.5 times.

A bar's volume is now the running total at its last tick minus the total
before its first, at every grain. A tick row holds that minute's volume, so
the tick rows of a day add up to its five-minute bars and to its day bar,
and the day bar equals `column("volume")` at the close. A day run as several
sessions keeps one count, and with nothing recorded the fallback to the
last session subtracts what earlier sessions of the day traded. If you read
the tick column as a running total, take its cumulative sum per name and
day. `session_volumes()` still returns the running totals.

Prices, the tape and every known-answer digest are unchanged. Two certified
rows read day-bar volume through `facts.measure`. On pt-v20 over the held
roster and seeds 101 to 130, `volume_abs_return_corr` moves from 0.508 to
0.596 at one year and from 0.561 to 0.627 at two, and `volume_change_acf1`
from -0.254 to -0.268 and from -0.241 to -0.261. All four stay inside their
ruled bands, the two-year correlation 0.003 under its ceiling of 0.63.
`envelope.CERTIFIED`, `envelope.MEASURED_504` and `presets/pt-v20.json`
now carry these readings, re-measured on the fixed bars in every cell of
the certification run. The other rows reproduced to the last digit. Held-out
seeds read 0.612 and -0.266, the held-out universe 0.590 and -0.267, and
the level protocol 0.603 and -0.267, all inside their ruled bands.
`volume_abs_return_corr` is no longer at the real centre of 0.536 in the
mechanism blocks (2.9 to 3.2 standard errors above it), so the at-centre
count falls from 9 to 8 of 14 on both 252-day cells and from 11 to 10 on
the level protocol.
`facts.SEED_SD` and `facts.SEED_SD_504` are re-measured for the two rows on
their own pt-v1 protocol: `volume_abs_return_corr` falls from 0.0416 to
0.0143 at one year and from 0.0190 to 0.0087 at two, so a distance on that
row in seed standard deviations is now about 2.9 and 2.2 times larger.
`volume_change_acf1` moves from 0.0108 to 0.0119 and from 0.0085 to 0.0071.

### Found by the 0.8.5 audit

None of these moves a known-answer digest. A run that numbers its days from
the engine's counter, closes its days with `close_market`, never calls
`set_fundamentals` and runs no variance cascade hashes and logs as it did,
and its snapshots gain one key, `session_tick`. Scores of levered agents in
`evaluate`, `rank` and `World` move.

- The day number is a label. `run_days(first_day=N)` and `set_day(N)` were
  documented as labels, but the buyback factor read the same field as its
  elapsed time, so on pt-v20 `first_day=1000` moved prices by 0.17 in log
  within thirty days and `set_day(5000)` mid-day moved the next session by
  0.21, with no log entry and the state hash unchanged. The valuation now
  counts the days the engine has run. The label goes into the order log
  (`open_market` carries `day` when a run numbered the day its own way, and
  `set_day` is an entry of its own), so a replay numbers the days as the run
  did.
  `open_market` takes `day=`. A negative day is refused.
- A restore puts back the day stamp and the session tick. After a close the
  restore set the day one ahead of the original, so a pin after it
  re-marked prices off the wrong elapsed time and a fill was stamped day 4
  tick 0 where the original said day 3 tick 390. Snapshots carry
  `session_tick`, and `current_day` and `elapsed_days` where they differ
  from the counter. `session_tick` is not hashed: it moves no price, and
  hashing it would have moved every ledger leaf already written. A run that
  closes its sessions with `run_session(close_at_end=True)` leaves the
  session flag set, so its snapshots now carry the day just closed and its
  leaves move; the restore set that day one ahead.
- `set_fundamentals` is in the snapshot and the state hash, once the figures
  differ from the ones the engine was built with. A restore brought back the
  construction earnings while the hash check passed, so an earnings shock
  resumed at day 30 left the index 1.35 times the uninterrupted run twenty
  sessions later.
- The variance cascade (`garch_cascade_components` at 1 or more) is in the
  snapshot and the hash. Off on every shipped preset.
  `tests/test_restore_dial_sweep.py` restores every dial moved off pt-v20
  and runs in the slow lane.
- Inputs that made every price NaN are refused. `pin_macro(vix=...)` takes
  a level above zero and at most the higher of the model's `vix_ceiling`
  and the default preset's, 181.33, so presets that clamp at 80 still take
  the real March 2020 close of 82.69. `run_days`, `run_session` and
  `run_until` check volatility and day_of_week as `tick` does, and refuse a
  start at or past 24:00 (a start written as 9:60 still runs, as it always
  has). `patch_draws` refuses a non-finite normal or a uniform outside
  [0, 1]; `set_fundamentals` refuses an infinite value. `ModelParams`
  refuses `price_hard_cap` at or below zero and `buyback_payout_share`
  outside [0, 1]. A scenario refuses a VIX `set` or `hold` above 181.33,
  and a relative VIX shock that computes a level above it writes 181.33.
  A hold at 1000 made the index NaN on 9 of 30 seeds, and holds of 400 to
  800 turned a fear shock into a rally.
- Borrowing pays the policy rate in `evaluate` and `rank`.
  `Portfolio.accrue` charged a negative cash balance only with
  `cash_interest` on, which both leave off, so levered agents borrowed for
  free. On the 90 graded pt-v20 histories 1.8 times the index beat the
  index by 2.33 points a year that way, against 0.21 with the rate charged.
  `accrue` now charges a negative balance whether `cash_interest` is on or
  off, unless the portfolio was built with `margin_interest=False`. Idle
  cash still earns nothing unless `cash_interest` is on. Scores of levered
  agents move and the market does not. A levered agent's cash, which its
  observation shows, now falls by a day's interest at each close, so a
  prompt built from it changes once the balance is negative.
- A `World` never called `accrue`, so its portfolios earned and paid
  nothing. It now books a day's interest before each close, as `evaluate`
  does: a negative balance pays the policy rate, which is owner decision
  11 below, and a positive one earns it only with `cash_interest=True`.
- `Engine.fundamentals` had `set_avg_volume`'s docstring and
  `set_avg_volume` had none. `pin_macro`'s docstring says it writes today's
  value and points to `Scenario.hold` for a hold.

### Scoring changes from the owner decisions of 26 September

Owner decisions 8, 9 and 11 of 2026-09-26. None of them changes a price or a
known-answer digest.

- `explanation_accuracy` is scored on the question an agent is asked: which
  factor moved prices most that day. The scorer ranked all eleven
  attribution columns, and `fair_value_shift` moves no price. It books the
  part of a shock that left the mispricing for fair value, while the
  shock's own column holds the whole move, so every permanent shock counted
  twice and `fair_value_shift` was the answer on 102 of 300 days over three
  rosters and five seeds. The scorer now ranks the ten factors in
  `harness.DRIVER_NAMES`. It also read the attribution before the close, so
  a jump at the close never counted and `jump` could not be the answer; it
  now reads it after the close, and `explain(day)` is called there. On
  pt-v20 `random_noise` is the answer on 294 of those 300 days and `jump`
  on 5, so a constant answer scores 0.95 to 1.0, and `explanation_baseline`
  says what it scored on the same days. Example 08 offers Claude the ten
  names and describes the rule.
- Because a constant answer scores near the top on pt-v20, the accuracy is
  no longer shown alone. `Scorecard.explanation_edge` is the accuracy minus
  the baseline. The repr prints all three for an agent with `explain`,
  such as `explanation=0.967 vs baseline 0.983 (edge -0.016)`, and example
  08's table has a column for each. The rule itself does not change again.
- Fingerprint battery version 2 is the default (`tf.BATTERY_VERSION == 2`).
  It has seven cells, one per shipped scenario including `curve_shock`,
  each 120 days long, so a day-50 shock has seventy days after it instead
  of ten. The `curve_shock` cell's roster carries the three rate indices,
  and `Cell` has a `bonds` field for it. `tf.battery(1)` builds version 1
  unchanged, and its digests are the ones it gave before. A version 2 run
  is 840 days against 360, so an LLM agent asked once a day costs 840
  calls. `tf.sealed_battery` takes seven seeds for version 2.
- A `World` charges borrowing the policy rate before each close, as
  `evaluate` and `rank` already did, so a levered agent's score there is
  the one `evaluate` gives it. `evaluate`, `rank`, `World` and `Portfolio`
  take `margin_interest=False` to borrow for free. A scorecard from such a
  run has `margin_interest=False` and its repr says `free-borrowing`; a
  World's summary and manifest record it. The charge changes the cash a
  levered LLM agent is shown in a World, so two recorded runs stopped
  replaying, `tests/fixtures/finrobot/rate-shock.json` from step 228 (day
  38) and `tests/fixtures/pydantic_ai/rate-shock.json` from step 12 (day
  2). Both were recorded again, with the other LLM fixtures below.
- `margin_interest` and `cash_interest` must be True or False. `evaluate`,
  `rank`, `World` and `Portfolio` refuse None and strings, because
  `bool("False")` is True. `tf.battery(True)` is refused rather than read as
  version 1. `history_days` takes at most 2520, ten 252-day years.

### The MCP server after review

A review of the MCP server over stdio found results that read as answers and
were not. Every shipped scenario starts on day 30 or later, and each one, run
through `run_stress_scenario` at the default 20 days, came back `ok` with a
difference of 0.0 for every entrant. The tool now refuses a run that ends
before the scenario's first event and says how long a run reaches it, and
`build_scenario` refuses the same case. A result names the events that start
after the run or are still under way when it ends, and `list_scenarios` gives
each document's `first_event_day` and `last_event_day`.

`peak_day` reached `vix_shock` under its own name, which that constructor does
not take, and the `rate_shock` constructor lost to the shipped document of the
same name, so neither constructor could be timed. The constructors are now
`vix_shock` and `rate_ramp`, which calls `Scenario.rate_shock`. `vol_shock`
still runs `vix_shock` and is no longer listed.

A strategy named after a baseline replaced it, so `versus_buy_and_hold` was
measured against the caller's own strategy. The run tools refuse the five
baseline names. An authored instrument with neither `eps` nor
`book_value_per_share` is refused too, because the model values such a row
at the one-cent fair-value floor and its price falls toward it every day. On
a two-name roster buy-and-hold lost 26 per cent on day one.

`start_job` checks a job's arguments against the tool's signature and types
before the job starts. An unknown argument used to be accepted and fail later,
and a universe given as JSON text made the estimate raise after the job had
started, so the caller never saw its id. The estimate counts
`rank_strategies`' six default seeds and the steps per day, its costs were
measured again on pt-v20 after the engine build fell to about 0.02 s, and
`rank_strategies(seeds=[])` is refused. An exception that escapes
any tool comes back as a refusal with its type and message, where the SDK sent
only `Error executing tool <name>`.

Provenance carries the preset's `model_fingerprint`, which was an empty
string, and `tradefloor_version`; `pretium_version` stays for the 0.8 line.
Every tool parameter has a description in its input schema, `scenario` is typed
as a name or a document, and `start_job.tool` as the three jobbable tools.
`check_envelope` takes a mix name for `sector_concentrated` and a
`macro_regime` flag, and `run_stress_scenario` sets `macro_regime` when a
scenario drives inflation, growth or the cycle. The concentrated-roster caveat
points at `check_envelope` instead of an argument no run tool has.
`explain_price_move` no longer describes seven factors (pt-v20 has eleven).

**What breaks.** A stress run shorter than its scenario's first event, a
strategy named after a baseline, an authored row with nothing to value it on,
`rank_strategies(seeds=[])` and `explain_price_move(top_n=0)` are refused.
`list_scenarios` lists `rate_ramp` and `vix_shock` as the constructors.

### The Rust crate since 0.8.1

The crate takes the Python package's version, so it is 0.8.5 too, and Cargo
treats 0.8.5 as a compatible update to 0.8.1: `tradefloor = "0.8"` moves to
it on `cargo update`. It is not compatible. Code written against the 0.8.1
crate can stop compiling, and code that still compiles runs a different
default market. To stay on the old API, pin `tradefloor = "=0.8.1"`.

These signatures changed:

- Seeds are `u64` where they were `u32`: `Engine::new` and the other
  `Engine` constructors, `universe::random_universe`, `GameRng::new`,
  `GameRng::from_seed`, `GameRng::substream`, `GameRng::surgery` (both
  seeds), `Pcg32::new` and `engine::fixed_simulation_digest` (both
  seeds). A `u32` argument needs `u64::from(seed)`.
- `Engine::tick_components` returns rows of
  `market::factors::TICK_COMPONENT_COUNT` (9) entries, where it returned
  `[f64; 8]`. The ninth is the tick's fair-value shift.
- `market::factors::COMPONENT_COUNT` is one larger, for the new
  `FAIR_VALUE_SLOT`.
- `Engine::state_hash_with_pending` takes a fifth argument,
  `pending_fair_value`.

These public structs gained public fields, so a struct literal written for
0.8.1 no longer compiles: `SessionRequest` (`fills`), `TickInputs`
(`resting_orders`, `fill_impact`), `TickStock` (`fair_value_offset`),
`TickOutcome` (`agent_fills`), `LiveFactors` (`company_news_market`,
`noise_market_linear`), `DailyInputs` (`unemployment_adjustment`,
`fear_greed_published`, `yields`), `EconomyState` (`earnings_cycle`,
`vix_feedback`, `earnings_anticipation`, `unemployment_impulse`),
`OrderBook` (`cap`), `SessionBuffer` and `TickTruth` (`repriced`), and
`ModelParams` (37 fields, one per new coefficient). Build a `ModelParams`
with `ModelParams::preset` and `with_override`, and a
`SessionRequest` with the new `SessionRequest::new`, which fills in a quiet
session.

So that adding a field is no longer a breaking change, `ModelParams`,
`SessionRequest`, `SessionBuffer`, `SessionOutcome`, `TickTruth` and both
`TickOutcome` structs are now `#[non_exhaustive]`. Outside the crate they
cannot be written as struct literals or with `..base` update syntax. Use the
constructors above and `SessionBuffer::new`, then set or read fields on the
value. A pattern that destructures one needs a trailing `..`.

`params::DEFAULT_PRESET_NAME` is `pt-v20`, so `Engine::new` builds a
different market from the same seed than it did on 0.8.1. Pass
`ModelParams::preset("pt-v19")` to `Engine::with_params` for the old one.

The crate also declares `rust-version = "1.83"`, its README example now runs
a trading day (the 0.8.1 example called only `close_day`, which moves no
prices) and is compiled and run by `cargo test`, and the docs build without
warnings.

## 0.8.1

**Text only.** No coefficient, default or trajectory changes, and the
known-answer digest stays at `1e683b96`. The README, the `envelope` gap notes
and `check()` messages, the scenario target notes and the parameter summaries
now describe pt-v19. `check()` accepts and refuses the same questions.

**What 0.8.0 changed and its note left out**, if you keep state saved under
0.7.x. `ModelParams.from_preset` refuses an override that breaks an identity
pt-v19 claims, so `from_preset(garch_alpha=0.07)` now raises.
`from_preset_unchecked` skips the check and `identity_breaks` lists what
breaks. `Checkpoint.resume` and `RunManifest.reproduce` refuse anything
written under 0.7.x, and `Engine.restore_state` refuses a 0.7.x snapshot,
because the engine now has ten random streams where it had eight.
`state_hash` covers 13 more snapshot fields, so the same prices hash
differently. A `custom-XXXXXXXX` fingerprint covers every `to_dict()` entry,
and 0.8.0 added 48 settable dials, so custom names do not carry across. A
transcript recorded under a different preset raises `ReplayMiss`.
`envelope.score`, `envelope.certified`, `facts.compare_to_real_markets` and
`facts.report` take a `basis` argument that defaults to `ruled`, the
1987-2025 bands, where 0.7.x graded on 2015-2025. New public API:
`tf.crisis_epicentre_solve`, `Engine.noise_split` and
`Engine.crisis_episode`.

<!-- release-note-ends -->

### Text corrections after 0.8.0

No coefficient, default or trajectory moves, and the known-answer digest
stays at `1e683b96`.

`envelope`'s decay curve, slope and memory lag are re-measured on the
fifth composition of pt-v19: the slope reads -0.515 +/- 0.109 against the
-0.859 of the 2026-09-14 vector, and `MEMORY_VALID_TO_LAG` moves from 12 to
20. The `scenario-magnitude` gap now says what the driven 2020-21 window
measures on pt-v19, a response about a fifth of real AAPL's with a return
spread 1.10x real, where it described pt-v10 and pt-v12. The
`roster-concentration` gap carries pt-v19's roster measurement, which holds
every graded shape row at both horizons. `check` reports the 504-day count
on the default band basis first.

The `interventions.TARGETS` notes are re-measured on pt-v19: `qe_pe_boost`
moves nothing on pt-v16 and later, a policy-rate move reaches fair value
within days, and weaker growth lowers prices. The MCP attribution note
counts ten factors. Comments that said the crisis epicentre is off on every
shipped preset now name pt-v19 as the one that ships it. The `loss` and
`atlas` docstrings, `measurements/README.md`, the re-measurement report
header and the `ModelParams` field summaries the parameter table reads are
brought up to date, and the `crisis_blend_source` description no longer sits
on `crisis_blend_gain`. `ModelParams.identity_breaks` says that it checks the
default preset's claims unless it is given the preset a vector was built
from.

## 0.8.0

**The default preset moves to pt-v19.** A run that did not name a preset
will not replay against 0.7.x, and `KAT_VERSION` moves to 27. Naming a preset still replays exactly, and pt-v1
through pt-v18 stay selectable.

**pt-v19 passes a long-run check that pt-v18 fails.** Thirty 21-year
histories, plus 2008 and 2020 replayed with the real VIX, are graded on fifteen criteria a user would notice. pt-v19 meets all
fifteen and pt-v18 meets eight. The verdict ships in the preset record,
`tf.preset_record()["long_run"]`.

**What a user will notice.** Over 21 years pt-v19 has 1.35 bear markets a
decade against a real 1.12 (pt-v18: 2.95), index volatility of 16.6% against
18.1 (22.2), and a return of 6.3% a year (4.0). The VIX sits above 30 on 8.1%
of sessions against a real 8.2% (2.5%). A headline read five ticks late is
worth about 11 bp, not 136, because news is now priced within minutes.

**Still off.** Crashes are shallower than pt-v18's. The 2008 replay falls 41%
against the real 57%, where pt-v18 fell 51% but through a worst month far
more violent than the real one. The 2020 replay's worst month is about 30%
milder than real. Over two years the VIX forgets a shock a little too fast,
and the crisis lever reads 5.2x against a real 6.2x.

**New.** `Engine.session_news()` lists the day's news events, with their
price impact as the answer key, and `Engine.session_tick` counts ticks since
the open. `Scenario(vix_sets_variance=True)` lets a forced VIX set the
market's volatility.

<!-- release-note-ends -->

### The fifth composition of pt-v19 (2026-09-23)

pt-v19 was composed five times before it shipped. The fifth adds 23 dials to
the fourth, in four groups:

- the VIX law's long-run form. The anchor enters the VIX target rather than
  its rate (`vix_anchor_weight` 0.375, with slow memory
  `vix_anchor_memory` 1/18 and a weight that rises above a knee), the slow
  regime level is re-derived (`vix_level_sigma` 0.0181,
  `vix_level_loop_gain` 1.79), and the calm side of the variance target
  gets its own exponent (`market_vol_vix_exponent_below` 2.5);
- the macro clock and cycle. Rates compound and the calendar runs on 252
  sessions a year (`macro_compound_days_per_year`,
  `macro_calendar_days_per_year`), the cycle is calibrated on the US
  1990-2025 phases (`cycle_us_calibration`), the Fed lifts off by rule
  (`fed_liftoff_rule`), the market multiple carries buybacks
  (`market_pe_buybacks`), and certification opens at a random point in the
  cycle (`cycle_stationary_opening`);
- news priced within minutes (`news_absorption_half_life` 0.6,
  `news_absorption_drift_share` 0.12, `news_absorption_drift_half_life` 42,
  `news_quote_revision` 1), from Christensen, Timmermann and Veliyev's
  Table 7;
- the lagged down-beta tilt made live (`market_beta_down_asym_lag_live` 1,
  `market_beta_down_asym_lag` 0.46).

Three values are fitted (0.46, 1/18 and the VIX exponent 4.0) and three are
chosen (2.5, the live form of the lag, the 42-tick drift). The rest are
derived, from the tape or the literature. pt-v1 through pt-v18 do not move.

**Checked as one model.** `from_preset("pt-v19")` is bit-identical to the
fourth composition with the 23 dials set as an arm: 206 coefficients equal,
and the prices and the whole state equal after every session over five
seeds of 300 sessions.

**The record.** Re-measured by name on the certification box: in band on
every row in all four cells (15 at 252 days, 14 readable at 504, 15 and 15
held out), no misses. Level rows: `index_drift_pct` 7.65 against a real
7.37, `fear_gauge_dn1` 1.94 against 2.66, `fear_gauge_dn3` 5.42 against
5.73, `index_tail_dn3_pct` 1.14 against 1.21. The mechanism certificate
shows 10 of 10 at 252 days and 9 of 10 held out (`corr_asymmetry_lagged`,
20 of 30). VIX persistence passes the structural gate at one year (k 18
of 30) and reads low at two (k 10 of 30, reported, not gated). The crisis
lever reads 5.22x against 6.16. `sector_excess_corr` reads 0.090 against
0.164, in band.

**A preset record carries a long-run verdict.** The record's `long_run`
block holds the grade on fifteen criteria from 21-year runs and two crisis
replays, each row with the model's value, the real one and the rule.
`tools/presets/record.py --long-run VERDICT` writes it, refusing a verdict
not measured on the preset by name, and a `--panel` rebuild carries it
while the coefficients stand. pt-v19's block reads pass, 15 of 15.

**`Engine.session_news()` and `Engine.session_tick`.** The first lists the
current news day's events: ticker, sector, day and `price_impact`, which is
the answer key and must not reach an agent. The second counts ticks since
the day's open, `None` before a day has opened.

**The five agent fixtures are re-recorded again**, live, on the models
they used before: openai_agents on gpt-5.2, callable, pydantic_ai and
langgraph on claude-opus-5, finrobot on claude-sonnet-4-5. Four notebook
paragraphs described the old recordings and are rewritten from the new
ones. Two of them say the new and old recordings disagree, which is itself
a reason to run more seeds before reading a pattern.

`KAT_VERSION` 27: `tests/known_answer.json`'s simulation digest moves from
`f05e769f` to `1e683b96`.

**The example notebooks describe the model that ships.** Each is
re-executed on pt-v19 and its prose read against the new output. Three
fixes change behaviour. The liquidity-crisis study had not traded since
0.7.0: its roster was priced under the shipped default rather than pt-v16,
the preset it pins, so every recorded prompt missed and each decision was
counted unusable. It now prices under pt-v16 and a fast test replays its
first day. `09-a-pandemic-shaped-market` repairs its market through the QE
valuation channel, which pt-v19 does not use, so it is pinned to pt-v12 and
ends with the same path run on pt-v19. The scenario-fork cost check moves
from 50,000 shares to 20,000, because the larger sweep ran past a thinned
book and stopped measuring anything.

### The four compositions before it

The entries below were written as pt-v19 was built, over four compositions
before the one that ships. Their figures describe the composition they
name. Where one disagrees with the section above, the section above is the
shipped model.

**The fourth composition's panel (2026-09-22), superseded by the fifth.** Every row is
in its ruled band in all four cells of the record: fifteen of fifteen at
252 days, fourteen of fourteen readable at 504, fifteen of fifteen held
out, no misses. On the level protocol `index_drift_pct` reads 6.36
against a real 7.37, `fear_gauge_dn1` 1.91 against 2.66, `fear_gauge_dn3`
5.88 against 5.73 and `index_tail_dn3_pct` 0.78 against 1.21, all in
band. Nine of ten mechanism rows show their mechanism on both panels.
VIX persistence, which every record before 2026-09-21 refused, passes the
structural gate at one year and rises from one year to two by +0.007
against the tape's paired +0.012. A new graded row,
`crisis_sector_dispersion`, reads 1.36 against the tape's 1.34: crises
now have an epicentre sector, drawn per episode and pinnable from a
scenario. The crisis lever reads 3.11x against 6.16, up from 2.51x.
Furthest from real: the lever, and `sector_excess_corr` at 0.103 against
0.164, in band and seven tape errors short.

**A forced VIX can set the market's volatility (2026-09-23).** A scenario
built with `Scenario(vix_sets_variance=True)`, or with
`vix_sets_variance: true` in its YAML block or its `to_json` document, sets
the market factor's variance on every session it forces the VIX to the
level the variance law reverts to at that VIX, instead of moving one step
toward it. Replaying the real 2020 VIX on the candidate LMN-Q25A375, the
model's worst month peaks 2 sessions after the real one (20 without the
switch) and its stock correlation 9 sessions after (56 without). The switch
is off by default, and with it off nothing changes: the known-answer digest,
every preset, every scenario document and every fingerprint are as they
were. The engine side is `Engine.pin_macro(vix_sets_variance=True)`, which
marks tonight's close, and `Engine.vix_sets_variance_pending`.

**The rise ruler is the tape's paired reading (2026-09-21).** The second
gate's rise verdict compared each seed's two-year VIX persistence minus
its own first year with the difference of the tape's two independent
window medians. On the tape's own seventeen two-year blocks the paired
estimator reads +0.012, not +0.029; `facts.REAL_VIX_AR1_PAIRED_RISES`
derives the seventeen readings from the window records already in the
module and `facts.REAL_VIX_AR1_RISE` is their median. Every record's
rise block is regraded against it from its own interval; no verdict
changes, and pt-v19 still reads below.

**pt-v19 is recomposed: nine dials return to pt-v18's values, and every
seeded pt-v19 trajectory changes a third time.** A 2^6 factorial over the
six dial families that separate pt-v18 from the 2026-09-14 composition
(registered before it ran, 64 cells at 252 and 504 days,
both parents reproducing their committed records bit for bit) measured the
market variance family -- the GJR triple, the slow pole and the stochastic
level -- away from the tape on volatility level, cross-sectional
correlation, correlation persistence and the fear rows in 32 of 32 pairs
at both horizons, against one gain on kurtosis; and the idiosyncratic jump
family moving nothing beyond noise. Both return to pt-v18. The VIX law
stays, and only with the two crisis dials: every cell carrying it without
them runs away over a two-year window. This is cell 101011 of that
design, S 88.5 at 252 and 45.9 at 504 against pt-v18's 78.4 and 74.4 and
the previous pt-v19's 122.3 and 105.5, the fear rows on the tape at both
horizons, the sector row 3.7 to 4.2 tape se short at both, the crisis
lever 2.4x against a real 6.2x. Simon's ruling, 2026-09-20: no new preset;
pt-v19 is the vector that certifies. `KAT_VERSION` bumps to 23 and
`tests/known_answer.json` is regenerated; `metadataSha256` does not move,
for the eighth boundary running. The six dials that return to 0.0 leave
`DIAL_PROVENANCE` for `OUT_OF_SCOPE` with the gate each names, except
`jump_idio_vix_decoupled`, which is live on its own and is recorded as
`undetermined` in `POST_BASELINE`. The derivations the returned values
replace stay in the project's unpublished design notes. The record, the envelope tables
and the level block are regenerated on the certification box, and the
figures above this marker describe the previous vector until they are.

**The two fear rows enter the ruled band, and the bar's table is whole
but for one row.** `facts.REAL_MARKETS_RULED` and `REAL_MARKETS_RULED_504`
now carry `fear_gauge_dn1` at its whole-tape band, (0.39, 3.03) and
(0.59, 2.73), as `facts.RULED_FEAR_DN1_BAND`, read from the row's own
provenance block rather than typed; and `fear_gauge_dn3` at its shipped
whole-record ruler, (2.60, 9.58) at both horizons, as
`facts.RULED_FEAR_DN3_BAND`. The first was ruled on 2026-09-15
(`ruling-nineteen-rows-with-dn3-re-derived`, in the verdict ledger kept
in the project's unpublished design notes) and had sat in `RULED_UNREADABLE` since, waiting for a ruling already
made. The second was ruled on 2026-09-19 on the ruler's own construction
and power: over 173 retained arm readings the shipped band rejects 8, the
one section 14 form valid at the project's own window anchor rejects 5,
and the tighter front-anchored form rejects 12 but is cut where the rule
does not cut; and the choice is neutral on every verdict on the record,
since both shipped presets are in under every variant measured. The ruled
band reaches 35 of the bar's 38 cells, from 31; the three cells still
without one are `vix_ar1_debiased` at both horizons, whose adopted band is
owed a table entry, and `corr_persistence_acf1` at 504, behind the
row-definition ruling. No band value moves and no verdict on any committed
record moves: pt-v19 reads 1.7719 / 1.8082 and 6.3920 / 6.1676 on the two
rows, inside both bands at both horizons, as `envelope.certified` already
reported them against the shipped fallback.

**A slow stochastic level on the market factor's variance target, and the
determinism baseline that had gone stale under it.** `market_vol_level_
persistence` 0.9977 and `market_vol_level_sigma` 0.085, both defaulting to
0.0 and bit-identical there, put a lognormal AR(1) on the baseline variance
the two components revert to. Every candidate that buys fat tails by adding
variance-of-variance to the recursion is a random-coefficient recursion, and
those are the entries of the fourth-moment operator whose spectral radius
has to stay under one; it reads 0.9841 at the shipped triple. A term that
moves only `omega` does not appear in that operator at all, so the composed
condition separates and the tail does not come out of the moment
condition's budget. Its normal is drawn once a session on a NINTH stream,
`stream::MARKET_VOL_LEVEL`, unconditionally, so no settable can move the
draw schedule and the zero arm is the same random world as the live one.

Measured on one box, 120 rosters at both horizons: at the derived pair --
`sigma` 0.047, superseded by the 0.085 that ships -- it takes the whole-tape
nineteen from 19.60 to 17.23 at 252 days and 22.75 to 17.61 at 504. At the
pair that does ship, with `sector_loading` 0.60 beside it, the same
objective reads 23.1 at 252 and 21.8 at 504 against pt-v18's 31.6 and 41.4.
It was derived to buy the index tail row and it buys the tail
row, the pooled fourth moment, the correlation persistence, the volume
mean-reversion and the leverage effect -- every one of them a statistic
about how dispersed the market's own volatility is over a window. It costs
`vix_ar1_debiased`, which is the VIX loop amplifying the level, measured
here for the first time and named as undetermined in the derivation.

**`KAT_VERSION` bumps to 21 and `tests/known_answer.json` is regenerated,
for an era boundary that happened three commits ago.** The composed vector
became pt-v19 at `7e7c1a3`, eighteen coefficients moved at once and every
seeded trajectory with them, and the baseline was not regenerated. Nobody
saw it because every calibration box since `wtcomp1` was launched with
`SKIP_GATE_IF_KAT`, which skips the whole suite when the digest matches the
value it is handed -- so the gate reported green by not running, and this
test, which exists to say exactly this, was one of seventy-eight that were
failing unseen. `simulationSha256` moves to `1cc1c4088a05`, produced on
Windows x86_64 and Amazon Linux x86_64 before committing;
`metadataSha256` does not move, for the sixth boundary running.

**A checkpoint carries four states it had been dropping.**
`sector_variance`, `jump_excitation`, `sector_day_factor` and
`sector_target_day` are all live on pt-v19 and none was in
`Engine::state_snapshot` or in the state hash, so a restored or forked
engine continued a different market while its hash said it was the same
one, and a sampled verification passed days it should have failed. No
trajectory moves. `jump_excitation` follows the roster and was not resized
by `add_company` or `remove_company`, which is issue #148 again on a second
array.

**The scoring rule scores `fear_gauge_dn3`.** The row's tape side had a
centre, the pooled median +5.73 over the 107 sessions since 1990 at or
below -3 per cent, and no error, so `facts.rule_row` refused it by name and
every `loss.scoring_rule` result since the rule shipped was a sum over
eighteen of its nineteen rows, listed under `blind`. The error is now on the
record: a window-block bootstrap of the pooled median over the twenty
252-session windows since 1990 that hold at least one such session, all 107
sessions held, 2,000 draws at seed 20260905, sd 0.6539 on 19 degrees of
freedom, with the bootstrap centred 0.13 below the recorded centre. The
band's ten windows as blocks would have given 0.588 on 9 but hold 92 of the
107 and centre 0.40 below; the provenance records that as the stated limit
and does not use it. `tools/calibration/fear_band.py` now runs the bootstrap
it had claimed to since 2026-09-05, and `loss.rule_fingerprint` moves at
both horizons: a score taken before this change is not comparable with one
taken after it.

**The in-band count grades a preset with a ruler the project stopped
scoring with, so this changelog quotes rows and distances instead.** It
quoted a count here until 2026-09-14, in a sentence claiming fourteen of
fourteen in band and fourteen of fourteen at centre. The preset record that sentence describes says thirteen and
eleven. `facts.REAL_MARKETS` and `envelope.BANDS_504` are derived from
2015-2025 windows, which the 0.8.0 scoring rule replaced with whole-tape
centres and did not replace here, so the count grades a preset against a
ruler the project stopped scoring with. Read the named rows and their
distances instead. `envelope.certify` returns `in_band` and `room_sd` per
statistic, and every preset record carries its `misses` by name, so the
rows are always available.

**More figures describing an earlier pt-v19 than the one that ships,
corrected 2026-09-14.** The slow level's `sigma` opened this note as 0.047.
A derivation of the fourth-moment cascade produced that figure and a
later study of the level's persistence found the derivation in error; the shipped value is 0.085, and the `S`
figures quoted beside it were measured at 0.047 and are now labelled as
such. Two others were corrected outside this file, and both were the same
mistake. The crisis lever read 5.28x in `README.md` and in `envelope.py`'s
`scenario-magnitude` gap, measured on pt-v18 plus four dials with
`sector_loading` 0.8; `presets/pt-v19.json` records **2.0714** against real
markets' 6.16, which makes it the row this default reads furthest from
real, and under a third of pt-v18's 6.5258. And the 504-day
`annualised_vol_pct` read 23.81 in `envelope.py`, which was that same
four-dial preset's figure, surviving four regenerations of the table
beneath it; it reads 23.3899. The paragraphs below this marker are the
working log of a vector that moved several times, and a figure in one of
them describes the preset of its own day and not necessarily this one.

**pt-v19 takes three more dials.** `market_vol_vix_excursion` 1.0 makes the
market factor's variance target read the VIX's excursion above the level the
index's own conditional variance implies, instead of the VIX's level against
a fixed anchor. Under `vix_level_identity` the old form fed the factor's own
variance back to itself, which the GARCH derivation measured as the loop
counting its memory twice. Cutting it takes the loop's
amplification of a standing bias from about 2.7x to about 1.1x, and the
static map from asymptotically linear to sublinear: `implied(v)/v` at a
pinned VIX of 80 reads 0.474 against 0.651, and `ratio(80)/ratio(40)` reads
0.729 against a closed-form 0.707.

**`crisis_blend_gain` moves from 0.8275881 to 0, and the blend's form is
retired.** The tape's VIX has no crisis attractor: its conditional drift by
level is negative in every bin above 22.5 at five and twenty days, and
crisis spells above 30.88 have a median length of two sessions. Its
cross-sectional correlation is a function of realised common volatility,
`rho = -0.366 + 0.277 log(sigma)` with R^2 0.69 on 158 21-day sub-windows
of the forty-name reference roster, and the VIX level adds nothing once
volatility is in. The model's factor share of each name's variance already
gives that curve with no lift: thirty seeds on the held roster read slope
0.283 with every populated bin within 0.03 of the tape's. The blend keyed
a loading lift on the VIX level, which fed the identity, which fed the VIX
target, and free-running over 120 rosters that gave a positive one-day
drift of +0.82 at a VIX of 32.5 to 35 where the tape's is -0.35: a stable
crisis regime the tape does not have. At 0 the VIX distribution is the
tape's on every per-year statistic (runs with a maximum above 60 3.3 per
cent against the tape's 5.7 and the old 18.3; highest 73.9 against 82.69
and the old 120.4; days above 30.88 5.1 per cent against 7.2 and 9.7), the
spells have median 2 and p90 13 exactly as the tape's, and
`index_tail_dn3_pct` reads 0.624 at 252 days and 0.696 at 504. What it
costs is three persistence rows: `corr_persistence_acf1` on the held
roster at 504 days reads 0.1493 against a floor of 0.19, and
`abs_return_acf1` and `vix_ar1_debiased` worsen beside it. The old value
was buying those rows by holding the model in crisis. The deficit is
monthly-scale volatility and VIX persistence (VIX acf1 of 21-day means
0.46 against the tape's 0.62), owned by the reversion rate and the loop's
memory, and is derived next rather than covered by a lift. The row ships
red on this decision.

**`vix_ceiling` moves from 80.0 to 181.3295.** The ceiling bounds the VIX
after the reversion step, `x + 0.10 (target - x)`, so a session at the top
of the graded range moves the VIX from rest by 10.86 points and no session
the tape grades reaches a ceiling from rest. What reaches one is the
identity's own level on a variance excursion: at 108.63 the clamp was
touched on 4 of 30,240 seed-days, and on three of the four the index's
conditional variance implied a VIX above the ceiling with no fear response
at all. 181.3295 is the smallest `C` with `C - implied(C) >= 17.0 * 6.39`
on a settled pin ladder of the map the preset runs (ten rosters, burn 250,
pins 14 to 260), where `implied(C)` is the read-back the map sustains at a
pin of `C`, with a residual of 8.64 from the ladder's spread. The
condition holds for the settled map and not for the excursions the state
carries when it reaches a clamp; what the record shows at gain 0 is
measured: 0 of 30,240 seed-days at the clamp, highest VIX 73.9, highest
read-back 93.2. `economy::daily::fear_response_shape` asserts the update
rule against `update_economy_daily` with a silent RNG, and the ledger
entry carries the condition, the residual and the clip rate. Two earlier
values in this section are withdrawn: 108.63, which read a term of the
target as a bound on the state, and 173.1087, which solved the condition
on a ladder whose 40-session burn read the settled level 9 per cent low.

**`market_vol_alpha`, `market_vol_gamma` and `market_vol_beta` take the
tape's GJR fit**: 0.0066, 0.1556 and 0.8946, against the pt-v14 search
optima 0.28035004 and 0.69244622, which carry no error bar. The same
estimator on the same tape and window prefers the GJR form over the
symmetric one at a likelihood ratio of 305 on one degree of freedom. The
three are one measurement and none of them ships alone. Their sandwich
standard errors from the GJR fit itself are 0.0109, 0.0180 and 0.0085, so
the shipped alpha is 0.6 standard errors from zero and the tape's variance
responds to down moves through gamma. The ledger carried the symmetric
fit's bars beside these values for a day; it now carries the GJR fit's, and
its guard refuses a bar that does not name the estimate it belongs to.

**What the three buy.** On `facts.LEVEL_PROTOCOL` at thirty seeds with the
roster drawn per seed, `index_tail_dn3_pct` comes in from 3.0677 to 1.3280
at 252 days and from 4.6786 to 1.5905 at 504, both in band. The panel is
eighteen of eighteen at both horizons. `S` over nineteen rows is 26.575
against pt-v18's 42.128 at 252, and 38.747 against 43.994 at 504.

**The certified panels do not read the ceiling.** At gain 0 no measured
trajectory comes within 100 points of it, so every panel below is the same
at 173.1087 and at 181.3295 to the bit.

**`excess_kurtosis` at 504 days on the held roster reads 8.1160 against a
floor of 7.1**, 1.4 seed standard deviations above it. It read 7.3005 with
the blend on, 0.28 seed-sd above the floor; pt-v14, pt-v16 and pt-v18 read
10.8275, 9.4473 and 10.4101 on the same panel. The tape's coefficients
are the cause of the gap to those three: at the pt-v14 optima the unclamped
fast component had no finite fourth moment and its kurtosis was held down
only by `market_vol_ceiling_multiple`.


**pt-v19 is pt-v18 with four dials, each measured.** `vix_level_identity`
1.0 and `vix_decay_ratio` 1.0 make the VIX read the index's own conditional
variance instead of the market factor's through a wrong conversion;
`sector_loading` 0.8 pays for what that does to same-sector correlation;
`volume_idio_variance_gain` 0.20 switches on a per-name volume-variance
channel that had shipped at zero since it was written.

> SUPERSEDED, 2026-09-14. The three paragraphs that follow describe the
> pt-v19 of this boundary, and every one of their figures moved when the
> vector was recomposed. The shipped preset differs from pt-v18 in
> thirty-two coefficients, not four, and carries `sector_loading` 0.60.

**The deep fear row is the change.** `fear_gauge_dn3` reads the tape's
centre within a tenth of a standard error, where pt-v18 sat 3.8 below it
and passed its band at the ninth percentile. (On the shipped vector it
reads 6.3920 against a tape centre of 5.73, about one standard error above
it, where the sentence above this bracket says a tenth of one.)

**The crisis lever falls from 6.53x to 5.28x**, which follows from the VIX
reading a level it was not reading before. (On the shipped vector it falls
much further, to 2.0714.)

**`metadataSha256` does not move at this boundary.** pt-v19 carries
pt-v18's mispricing and crowd coefficients, so the vector `model_preset()`
reports is unchanged while the simulated one is not.

**The fear response rises across the whole graded range -- charter bar B4,
which no shipped preset had ever met.** `FLATTENS_AT` no longer has a row
for pt-v19, and `flattens_at` returns `None` for it. The dial that was
flattening it, `vix_target_shock_cap`, moves from 45.0 to 255.0 -- the image
of `vix_return_clamp` under the spike, `vix_return_gain * clamp`, at which
the cap cannot bind anywhere the clamp does not. It is derived rather than
searched and `provenance.DIAL_PROVENANCE` now carries it.

**The cap could be retired because the read-back stopped being blind to its
own regime.** `market::index_var` documented two mechanisms it omitted --
the crash amplifier and the crisis blend -- as "conditional on a tail the
closed form has no moment for". The moments exist and are elementary: with
the regime ratio `s = sqrt(v_f) / market_factor_sigma` and the amplifier
`A = 1 + m max(0, s|z| - T)`, the conditional variance carries
`E[z^2 A^2] = 1 + 2a(M_3 - c M_2) + a^2(M_4 - 2c M_3 + c^2 M_2)` with
`a = m s`, `c = T / s`, and `M_2`, `M_3`, `M_4` the standard normal's
truncated moments in `phi` and `Phi`. The crisis blend's spike is a
deterministic function of the close's VIX, so it enters as a loading shift
rather than as a moment. `IndexVarianceTerms` gains `crash_raw` and
`crisis_raw`, `total()` sums them inside the intraday-curve group, and
`Engine.index_variance_terms()` reports both.

The loop-gain run had found the consequence from the other direction: above
`crisis_vix_threshold` the index realised 4.0 to 4.9 times the variance the
VIX priced, against 1.2 to 1.4 below it, and its ruling was that
"`vix_target_shock_cap` as a brake is compensating for a read-back that
omits the crisis blend". The read-back now carries that step itself.

**The derived VIX anchor rises with the amplifier it now prices.** On
`Universe.random(40, seed=111)` it moves from 20.1656 to 20.5346, +1.83 per
cent, which is the 5.41 per cent the amplifier adds to the factor block at
the anchor's own regime ratio of exactly 1.0, through the factor's share of
the index's variance and the square root the identity takes. Every seeded pt-v19 trajectory changes, so the known-answer digest
moves and `KAT_VERSION` bumps.

**And pt-v19's certified panel does not survive it. The old read-back's
conservatism was load-bearing for the loop's stability. The size of that
is now measured rather than suspected.** On a pinned ladder -- `pin_macro(vix =
x * anchor)` before every open, then read what the identity implies, over
seeds 101 to 103 at 80 scored days per seed per pin -- the static map
`implied / pinned` is:

| pin `x` | 0.70 | 1.00 | 1.50 | 1.60 | 1.75 | 2.00 | 2.50 | 3.00 |
|---|---|---|---|---|---|---|---|---|
| pinned VIX | 13.5 | 19.3 | 28.9 | 30.9 | 33.8 | 38.6 | 48.2 | 57.9 |
| before | 0.980 | 0.835 | 0.745 | 0.736 | 0.727 | 0.716 | 0.698 | 0.689 |
| after | 0.963 | 0.828 | 0.764 | 0.761 | **1.156** | **1.267** | **1.335** | **1.425** |

The bar between the fourth and fifth columns is `crisis_vix_threshold`,
30.88. Below it the two agree within two per cent, so the calm regime is
barely moved: the median VIX over ten seeds goes 13.875 to 14.497 and the
derived anchor 20.1656 to 20.5346, which is the amplifier and the loop's
own amplification of it. Above it the old map stayed a contraction at 0.70
and this one crosses one and keeps climbing, so there is no fixed point below
`vix_ceiling`: days above the threshold go from 1.03 to 17.90 per cent and
the ceiling, never visited before, is reached on 37 of 2,520 seed-days.

On the certified LEVEL protocol that costs `index_tail_dn3_pct` its band --
5.6972 per cent against 0.47 to 1.96, where it read 1.5671 at band position
0.736 -- and `index_drift_pct` its floor, at 1.5545 against 2.9. `S` at 252
goes from 11.876 to 20.889 over nineteen rows.

**The read-back is right and the dials are what moved under it.** The
identity is asserted against `factors::calculate_live_factors` itself, so
the engine really does realise that much variance in a crisis.
`crisis_blend_gain` and `crisis_vix_threshold` were searched against a
read-back blind to them and are now un-derived: at saturation the blend raises every name's market
loading from `beta_i` to `beta_i + 0.811`, which is 3.3x on the factor
block, and nothing in the search ever saw what that does to the loop. The
loop-gain report's §8.2 named this outcome in advance and named whose call
it is. **pt-v19 is not shippable as the default until the crisis dials are
re-derived**, and `python/tradefloor/presets/pt-v19.json` is deliberately
left un-regenerated so that `test_preset_records.py` says so.

**The read-back also carries the downside transmission tilt now, which was
the larger omission of the three.** `market_beta_down_asym` scales one side
of a zero-mean draw and `market_beta_down_asym_lag`, which pt-v18 introduced
at 0.375, scales the whole transmission by `1 + lag` on the session after a
down market factor whatever the tick's own sign -- so it multiplies the
read-back's market block by `(1 + lag)^2` = **1.891 on about half of all
sessions**, and the module had it on its residual list rather than in its
sum. It needed no new machinery: `z^2 A^2` is even, so the amplifier cannot
tell the two half-lines apart, so the tilt splits the LOADING and leaves
the moment alone. `index_var::transmission_loadings` returns that loading's first
and second moments, `IndexVarianceTerms` gains `tilt_raw`,
`Engine.index_variance_terms()` reports `tilt`, and
`index_conditional_variance` takes the lag bit --
`factor_vol::prev_day_down`, the same accessor the tick reads, passed in
rather than re-derived. `index_unconditional_variance` now averages the
identity over that bit instead of evaluating it at the unlagged face: the
bit is a fair coin on a zero-mean accumulated sum, and an anchor read at one
face of a coin is the mean of nothing. On the module's own test roster the
two faces read 19.45 and 24.58 VIX points.

The identity is checked against `factors::calculate_live_factors` over the
Simpson quadrature at both blend wirings, both faces of the lag bit, four
tilt/lag pairs, three spikes and three factor variances, and holds to a part
in 10^9. The ORDER matters and is what that test is for: the tick applies
the tilt and the lag to `beta_i * F` and adds the crisis injection
AFTERWARDS, so the lag does not multiply the injection -- the reading that
looks more natural fails by 30 per cent at saturation and passes every
algebraic test in the file. What is still left out is the tilt's effect on
the transmission's MEAN, which `market_beta_down_asym_recentre` gives back
only in its unamplified, unlagged part; the leftover is a drift and not a
variance, and it makes `V_t` high where every other item on the list makes
it low. Measured on the tick: 0.29 per cent of the market block and 0.21
per cent of `V_t` at the anchor, rising to 0.62 and 0.56 at the pin
ladder's deepest rung.

**It moves the panel the way the missing term said it would.** The derived
VIX anchor rises again on `Universe.random(40, seed=111)`, 20.5346 to
23.7212, so every seeded pt-v19 trajectory changes a third time and
`KAT_VERSION` bumps to 17. On the certified LEVEL protocol at 252 days,
thirty seeds and the roster drawn per seed, `index_drift_pct` returns to its
band at **3.0420** from 1.5545, `index_tail_dn3_pct` falls to 5.2590 from
5.6972 -- still out -- and `S` over nineteen rows falls to **16.143** from
20.889, against pt-v18's 56.00. Seventeen of eighteen rows in band.

**And the crisis dials cannot close the last row, which is the finding.**
The stability condition is writable now. Under `vix_level_identity` the
VIX's deterministic map is `v -> implied(v)`: the fear excursion is made
zero-mean by `expected_return_spike`, and on a pinned ladder the loop's own
fixed point sits within a fifth of a VIX point of the identity's -- pinned at
14 with the blend off, `implied / pinned` reads 1.007 and the day's own update
reads -0.015 -- which is measured and not assumed. The state
lives on `[10, vix_ceiling]`, whose top is absorbing exactly when
`implied(v) >= v` near it, so the condition is `implied(v) < v` for every
`v` above the crisis threshold. `implied(v) / v` rises on the saturated
range and the spike is saturated at the ceiling for any threshold under
`vix_ceiling - ramp * cap`, **so the condition binds at the ceiling and
there alone -- and the binding constraint does not contain
`crisis_vix_threshold` at all.** At `crisis_blend_source` 1.0 it is a
quadratic in the gain with a closed-form positive root; measured on seeds
101 to 103 that root is `crisis_blend_gain` = **0.1496** against the shipped
0.8276, and re-measuring the ladder at it reads `implied(80) / 80` = 0.942.

That root does not settle it, and neither does any other value. With
`crisis_blend_gain` set to exactly **0.0** -- the blend switched off, not
reduced -- the VIX still reaches `vix_ceiling` on **81 of 7,560 seed-days**
over the certification protocol's thirty rosters, on three of them (110, 114
and 115). At `48cfcab`, with the tilt term absent and the same arm, it was
78 on the same three; before B4 it was 0 of 7,560 with no seed exceeding 60,
so the runaway arrived with B4.

**Over 120 rosters it is 11 of 120 at a gain of zero. The DRAW STREAM
carries it.** Holding the roster at one universe and
varying the market seed pins the VIX at its ceiling on **14 of 120** runs;
holding the market seed and varying the roster pins it on **0 of 120**, with
the highest VIX across those 120 rosters 68.37 against a ceiling of 80 --
and the runaway seeds are the same seeds either way, so replacing the roster
entirely does not change which streams run away. Roster properties barely
separate the two groups (`beta_w` 0.983 against 0.968, `sum w^2` 0.130
against 0.115); the factor variance's own peak over baseline separates them
sevenfold, 21.68 against 3.05. The shipped gain takes 11 runs of 120 to 30
and 164 ceiling days to 1,477, so the blend is the largest single multiplier
of the runaway and is still not its cause.

The chain, measured and each step separately:

- the market factor's variance process makes excursions of twenty to fifty
  times its target lasting tens of sessions, **and they are ordinary**. The
  fast component alone fails the fourth-moment condition -- `3 alpha^2 +
  2 alpha beta + beta^2` = **1.1035**, a figure already on the record in
  the GARCH derivation in the project's unpublished design notes, which
  also says what would otherwise have been got wrong here: the SHIPPED process is
  a 0.65/0.35 mixture, its own condition is the spectral radius of a 4x4
  matrix, and that reads **0.9870**, under one. The shipped factor variance
  has a finite fourth moment. Every dial it depends on is identical from
  pt-v16 to pt-v19. What the process has instead is heavy, finite
  dispersion -- variance-of-variance 3.4 times its mean squared, implied
  factor kurtosis 13, against the tape's own GARCH at 2.8 and 11.3 -- and
  the per-seed spread is the finite-sample dispersion of any GARCH at this
  persistence, reproduced by a bare recursion with no engine and matched by
  the tape's own year-to-year spread of realised variance. **That makes the
  finding worse rather than better:** the excursion the read-back turns into
  a ceiling-pinned VIX is the variance process behaving like the tape;
- those excursions are upstream of the read-back and of the loop. Pinned at
  VIX 14 with the loop cut and the target held at 0.45 times base, seed 114's
  factor variance sits at a median **11.7 times base** over eighty scored
  sessions on pt-v19 before B4, at `48cfcab` and at this commit alike, the
  three agreeing to within one per cent, where seed 101 reads 0.38;
- at the regime ratio that implies -- 3.74, where the amplifier's threshold
  sits half a conditional sigma out -- `amplifier_moments`' second moment is
  **3.48**, so the amplifier term is two and a half times the factor block
  and the identity reads an implied VIX of **157** out of a state the old
  read-back reported as high but bounded. Correctly: the identity is
  asserted against the tick. The loop then holds it at the ceiling.

So the dial whose loop gain B4 exposed is `crash_amplifier_slope` against
`market_vol_alpha` and `market_vol_beta`, not `crisis_blend_gain`. The
crisis blend sits on top of that and can make it worse -- the gain 0.8276
takes the ceiling from 78 seed-days to 487, and ten rosters run away instead
of three -- but no value of it makes the loop well. `index_tail_dn3_pct` is
a pooled rate and seeds 114 and 115 carry the whole miss: at the derived
root the row reads 2.2311 pooled and **0.8680 with those two rosters
dropped**.

**A gain of about 0.05 certifies. It is still not shippable.** The
row is monotone in the gain and crosses its band ceiling near 0.055; at
0.05 the panel reads **18 of 18 at 252 days** (tail 1.9522 against a
ceiling of 1.9600, `S` 17.974) and **18 of 18 at 504** (tail 1.7561, `S`
18.633). Three things are wrong with shipping it. It is a grid search on
one row, which is the practice charter bar B3 exists to end, and that row
is a `pooled_rate` with no seed scale -- `envelope.score` returns no
`room_sd` for it -- so the value cannot carry the error bar a `measured`
dial is required to carry. At 252 days it clears its band by four parts in
a thousand. And it does not fix the loop: at 0.05 the VIX still reaches
`vix_ceiling` on 93 of 7,560 seed-days, against 81 at a gain of zero and 0
before B4, so the map still has no fixed point below the ceiling on three
of the thirty rosters. It would be a preset that passes its bands by
switching off the mechanism the dial exists for, while the defect the bands
are failing to see stays where it is.

**The crisis dials are therefore NOT moved**, and
`python/tradefloor/presets/pt-v19.json` stays un-regenerated.

The routes that would settle it are all mechanism changes, and are recorded
in `market::index_var`'s module docs: normalise `crash_amplifier`'s
`shock_magnitude` by the conditional sigma, which is the alternative
`factors.rs` weighs, rejects and has already costed, and which
makes `E[z^2 A^2]` flat in the regime and removes the superlinear term from
the condition; or recalibrate `market_vol_alpha` and `market_vol_beta`,
which the GARCH derivation has already derived from the tape (0.1059 and
0.8787 against the shipped 0.28035 and 0.69245) and which every preset from
pt-v13 on carries; or give `crisis_blend_variance_damp` a moment, which asks for an
incomplete-gamma integral where the rest of the module needs only `phi` and
`Phi`.

**The first of those routes is taken. `crash_amplifier_conditional_sigma`
is a new dial, 0.0 on every preset up to pt-v18 and 1.0 on pt-v19.** At 0.0
the crash amplifier divides the market shock by `market_factor_sigma /
sqrt(390)`, a constant, so its argument is `s|z|` for the regime ratio `s =
sqrt(v_f) / market_factor_sigma`, and `E[z^2 A^2]` grows as the square of
`s`. At 1.0 it divides by the tick's own `market_sigma_tick`, the sigma the
draw was actually scaled by, so the argument is `|z|` and the closed form's
`a = m s`, `c = T / s` become `a = m`, `c = T`. Both amplifier moments are
then constants of the dials. The amplified factor block is linear in `v_f`
in the same way the unamplified block is, `implied(v)` is asymptotically
linear in `v`, and the map has a fixed point below `vix_ceiling` for any
excursion the variance process can make.

The dial is a switch. `factors.rs` branches at `== 0.0` and every other
value selects the conditional normaliser, so there is no half-normalised
shock and the magnitude is unused. It belongs in a two-level survey set
rather than on an interval axis; `atlas.SWITCH_DIALS` does not exist, so
`atlas_survey.ZERO_SHIPPED_RANGES` carries it with that written down, since
a Latin hypercube over [0, 1] never draws zero and would survey the dial
permanently on. `cycle_stationary_opening` and `garch_omega_sector_scaled`
have the same shape.

**pt-v1 through pt-v18 are bit-identical.** Measured over seventeen presets
and five seeds (101, 102, 103, 111, 114) as a digest of every name column,
every economy scalar, the market variance state and the draw counts at each
close: 85 of 85 agree, and the five pt-v19 rows are the only ones that move,
which takes `KAT_VERSION` to 18.

**The derived VIX anchor does not move, at 23.7212 on `Universe.random(40,
seed=111)`.** `index_unconditional_variance` evaluates the identity at `v_f
= market_factor_sigma^2`, where the regime ratio is 1.0 and the two
normalisers agree by construction, so this boundary moves the regime
response and leaves the level the VIX rests at alone. `metadataSha256` holds
for the fifth boundary running.

**The closed form is checked twice, and the second check is the one that can
tell the two branches apart.** `the_amplifier_moments_are_the_moments_they_
claim` integrates `A` as the tick writes it against the normal by Simpson
quadrature over 240,001 points at 3 slopes, 3 thresholds and 8 regime ratios
including the 1.0 the switch produces, and holds to a part in 10^9.
`the_conditional_normaliser_reproduces_the_index_the_tick_builds` drives
`factors::calculate_live_factors` over the same quadrature at both blend
wirings, three tilt and lag combinations, two spikes and three factor
variances, the deepest of them `v_f` = 1.25e-3, about 22 times base and
deeper than the peak excursion the census measured on the runaway seeds. It
carries a negative control at that depth: a read-back left on the old
normaliser has to read more than 1.5 times what the tick returns, so a build
whose read-back had not followed the tick fails rather than passes.
`the_conditional_normaliser_is_flat_in_the_regime` asserts the consequence
on `index_conditional_variance_terms`, that `crash_raw / factor_raw` holds
within 8 ulp across factor variances from 0.25 to 40 times base, with the
switch off as its negative control.

**Two local guards moved and both are costs rather than adjustments.**
`test_nonvacuity.py` drives a pinned VIX of 200 to force the circuit breaker
to bind, and a pinned VIX of 200 is exactly a deep regime, so on this build
the breaker binds on 0, 75, 16 and 54 rows across seeds 2024, 7, 101 and
555; the seed that test uses stopped binding. The scenario goes to 400 and
-0.95, where it binds on 592, 931, 555 and 624.
`test_facts.py::test_volume_and_volatility_arrive_together_since_the_volume_
fix` reads the median `volume_abs_return_corr` over twelve seeds at 0.4825
against 0.4927, still inside its 0.46 to 0.66 band, with the 0.7015 outlier
on seed 6 gone and the count of seeds outside the band going from three to
four. The certified row is measured rather than inferred from that: on
`facts.LEVEL_PROTOCOL` it reads 0.5136 at 252 days and 0.5551 at 504, in
band at both, so the fixture's per-seed count is a property of twelve seeds
on one roster. Its ceiling goes to five, which is the majority the count was
always there to assert, with both readings written down beside it.

**The census says the remedy cuts the runaway by 85 per cent and does not
end it, so it does not meet its bar.** Registered as `b4fix1` before the box
with a prediction of zero ceiling days and a stated stop condition. Measured
over 120 rosters at 252 sessions, free-running, with the crisis blend
switched entirely off: `vix_ceiling` is reached on **5 of 120 rosters over
25 seed-days**, against 11 of 120 and 164 with the switch off on the same
build. Six of the eleven runaway rosters stop reaching the ceiling at all
and the five that survive hold it for 2 to 9 sessions where those same five
held it for 6 to 39. At the shipped blend gain the ceiling days fall from 1,477 to 405.
Both switch-off arms reproduce the earlier census exactly, 11 of 120 with
164 days and 30 of 120 with 1,477, so the comparison is arm for arm on one
build.

**The static map is fixed, which is the half that worked.** On a pinned
ladder with the blend off, seeds 101 to 103, `implied(v) / v` reads:

| pinned VIX | 14 | 20 | 26 | 32 | 40 | 50 | 60 | 70 | 80 |
|---|---|---|---|---|---|---|---|---|---|
| switch off | 1.007 | 0.840 | 0.770 | 0.740 | 0.732 | 0.746 | 0.775 | 0.812 | 0.854 |
| switch on | 1.022 | 0.848 | 0.769 | 0.726 | 0.695 | 0.674 | 0.662 | 0.655 | 0.651 |

The switch-off row reproduces the map already on the record, which turns up
after pin 40. The switch-on row falls from pin 20 upward and flattens toward
a constant, which is an asymptotically linear map with slope under one. So
`implied(v) < v` holds at every pin with margin, and the ceiling is not an
absorbing state of the mean map.

**Which locates what is left.** A pinned ladder removes the day-to-day
excursion by construction, so a contracting mean map and a census that still
touches the ceiling on the hottest draw streams are consistent with each
other: what remains is the excursion around the map. The residual still
follows the draw stream, since holding the roster at one universe and
varying the market seed reaches the ceiling on the same seeds, and varying
the roster with the market seed held reaches it on 0 of 120. The loop's gain
is lower on the input side as well, with seed 219's factor variance peaking
at 16.58 times base where it peaked at 26.59.

**The panel.** On `facts.LEVEL_PROTOCOL` at 252 days, thirty seeds, the
roster drawn per seed: `index_tail_dn3_pct` comes in from 5.2590 to
**3.0677** against a band of 0.47 to 1.96 and is still out,
`index_drift_pct` is in band at **5.5439**, and `S` over nineteen rows is
**23.119** against pt-v18's 42.128 measured in the same run. Seventeen of
eighteen rows in band, at 504 as well, where the tail reads 4.6786 and `S`
is 27.933 against pt-v18's 43.994. pt-v18 measures 42.128 here where the
figure on the record is 56.00; pt-v18 is bit-identical across this change,
so that difference is not this commit and is recorded rather than resolved.

**The costs the 2026-08-22 note priced, re-measured on pt-v19** and paired
on the same thirty seeds and rosters, switch on minus switch off:

| row | 252 delta | 504 delta | 2026-08-22 price |
|---|---|---|---|
| `abs_return_acf1` | -0.0078 | -0.0677 | -0.03 |
| `excess_kurtosis` | -0.0902 | +0.4518 | -0.10 |
| `cross_sectional_corr` | -0.0015 | -0.0582 | -0.006 |

At 252 days every one is at or under the priced figure, at 0.26, 0.90 and
0.25 times it, and the panel's room absorbs them with a lot to spare, since
`excess_kurtosis` reads 8.9109 against a band of 1.6 to 41.0 and
`abs_return_acf1` 0.0587 against 0.02 to 0.22. At 504 days they are 2.3, 4.5
and 9.7 times the priced figures and the kurtosis sign flips;
`abs_return_acf1` spends about a third of its distance to its 0.04 floor and
stays in band. No row leaves its band because of them,
and the row that is out of band is the tail, which the switch improves.

The project's unpublished design notes carry the per-roster table, the
seven acceptance criteria scored one by one, and the full prediction
ledger. At that commit three of the seven were met and three
were not: there was no fixed point below the ceiling on five rosters, the
tail row was out of band, and the panel was 17 of 18. Every figure in this
section describes the preset as it stood then, and three more dials have
moved since; the entry at the top of this file carries what ships.

**Five dials leave the default's live surface and six join it.** Under
`vix_level_identity` the VIX is derived from the index's conditional
variance rather than declared, so `market_vol_vix_anchor`,
`vix_realised_vol_weight`, `vix_cycle_amplitude`, `vix_return_source` and
`vix_target_offset` are no longer read at all: the anchor is computed, the
phase table is left unconsulted, the read-back has nothing to blend with,
the identity always drives on the day's return, and the fitted offset gives
way to the closed form it was fitted to approximate. Each is live
again on any preset with the identity off, and every one stays settable.
Going the other way, `jump_sigma_market`, `jump_sigma_idio` and
`endogenous_news_sigma` now move the market with no jump and no news event
occurring, because a size is a second moment of the variance the VIX reads;
`vix_variance_premium` and `vix_return_gain_up` are read where they were
not; and `crisis_vix_threshold` is reachable at values the old anchor put
out of range. `tests/test_model_params.py` carries the traced reason for
each, and the project's unpublished design notes hold the note.

**The VIX anchor is now roster-dependent, and a short run opens above it.**
pt-v18 anchored every market at 15.98 whatever it held. pt-v19 derives the
anchor from the roster's own unconditional variance, so a forty-name market
anchors near 18.7 to 20.2 and a six-name one near 25.4, and the VIX opens
above the anchor and decays toward it over fifteen to twenty sessions:
measured at seed 42, a forty-name roster opens at 19.8 and reads 13.7 by
day ten, and a six-name roster opens at 36.4 against pt-v18's 16.6. Over
252 and 504 days, which is where the preset was certified, that opening is
a few per cent of the sample and the mean sits well under the anchor. Over
five or twelve days it is the whole sample. A study on a small roster or a
short horizon should expect a more volatile market than pt-v18 gave it,
and three of the re-measurements in this release are that effect.

**A dial that changes the index's variance now changes the macro path.**
The derived anchor sits in front of the 755-day burn-in, and the macro
chain draws at state-dependent sites, so such a dial moves the economy
stream's draw count. The MARKET stream is unmoved, which is the schedule a
preset member may never displace, and the suite now asserts that stream in
`run_many` as well as in the parameter probe.

**The integration scorecard table is re-measured** on pt-v19, and the
rate-shock demo's attribution check is asserted on its two channels rather
than on a still control: the agent's volatility channel is non-zero on 36
of 179 steps under pt-v18 and pt-v19 alike, and the fork step happened to
land in the quiet majority on one and not the other. Both arms read the
same volatility excess at the fork, so it cancels and the difference in
target exposure is the rate move.

**The shadow solver recovers less of a planted market jump.** On the
six-name synthetic the recovered share falls from 74-91 per cent on pt-v18
to 60-76 per cent here, because the derived VIX anchor opens that roster at
25.4 against pt-v18's 15.98 and the market innovation becomes a cheaper
explanation per nat of prior than the jump normal. The sign survives with
3.4 sigma to spare at the seed that moves furthest, and
`tests/test_shadow_solver.py` now asserts that sign against the preset's
own zero crossing in place of a proxy on the recovered normal. The jump
sizes `tools/shadow/shadow.py` publishes beside that threshold were
measured under pt-v16 and now say so. The estimator was already biased
before this boundary, returning -1.38 for a planted -3.10, and pt-v19
shrinks it further. The tool's production roster is forty tickers, where
the anchor inflation is far milder, so what this bounds is the six-name
synthetic.

**Five committed agent recordings are re-recorded live against pt-v19 as
it ships**: `callable`, `langgraph`, `pydantic_ai`, `openai_agents` and
`finrobot`, 145 exchanges over claude-opus-5, claude-sonnet-4-5 and
gpt-5.2. A recording is keyed by a digest of the exact observation the
model was sent, and every price in that observation moved when pt-v19 took
its final dials, so all five would have missed at step 0 -- and, since
each carried `model_preset: "pt-v18"`, the guard below refused them
first. The `PRESET = "pt-v18"` pin that stood in for a re-recording is
gone from the five example scripts and from the thirteen replay sites in
seven files that read it: `test_fingerprint.py`, `test_boundary.py`,
`test_render.py`, `test_callable.py`, `test_openai_agents.py`,
`test_pydantic_ai_replay.py` and `tools/boundary/run.py`. Each example
runs on the shipped default again, which is the market its own recording
was made in, and each recording names that market: `stamp_preset` wrote
`pt-v19` on the first exchange of every run, off the running engine,
before `save` could fall back to its default. The FinRobot recording
carries `recorded_utc` like the other four, through the shared stamp
above. `examples/experiments/liquidity-crisis/` keeps its `pt-v16` pin and
the two fixtures it reads are untouched.

**A re-recording is a new experiment.** The agents met a different market
and answered it differently. The common cause is in the prompts: both
rosters hold four names, so the derived VIX anchor opens the roster
`callable`, `openai_agents` and `pydantic_ai` share at 24.3276 against
pt-v18's 15.4618, and the duration roster `langgraph` and `finrobot` share
at 21.5390 against the same 15.4618, read off the day-zero prompt in each
fixture. `openai_agents` trades 7 times, as the pt-v18 recording did and
against the pt-v16 recording's 3, and the market refuses one leg of its
day-4 decision at 2.06x against the 2.00x cap where the pt-v18 run overshot
on no step at all; the pinned values in
`test_the_committed_recording_replays_end_to_end` move with it. `callable`
trades 12 times, as before, and returns +1.18 per cent against +1.81.
`pydantic_ai`'s shocked arm finishes at $10.37m against the control's
$10.59m, holding 7.8 per cent of net worth in the longest-duration name
against the control's 23.7, where under pt-v18 the same comparison read
39.4 against 32.9, in the other direction. `langgraph`'s arms finish at
$51.64m and $50.34m against $53.65m and $51.64m, the shocked arm lighter in
every name, with the largest cut falling on the mid-duration name and the
smallest on the long one. `finrobot`'s shocked arm ends holding 9.9 per cent of net worth in the
longest-duration name against the control arm's 16.2, and 62.3 per cent
of the shortest against 29.7, the same direction as under pt-v18, where
the long name read 16.0 against 22.0; the arms finish at $50.38m and
$50.27m.

**Two notebook passages state numbers the cells below them no longer
print.** `openai_agents/five_days.ipynb` sets out a three-row table of
briefs against trades, refusals and worst overshoot, and its committed row
reads 3 trades, 1 refusal and 2.19x; the run under it now reads 7, 1 and
2.06x. `pydantic_ai/rate_shock.ipynb` reads the shocked arm holding 20.1
per cent of the longest-duration name against the control's 27.2, and 20.6
against 16.8 of the shortest; the table above it now prints 7.8 against
23.7 and 2.9 against 8.5, so the first comparison survives the boundary in
direction and the second inverts. Both passages described the pt-v16
recording and had already drifted from the pt-v18 one they were shipped
beside. They are left as they stand, because rewriting a reading to match
a fresh run is a call about what the demonstration is for.

**A recording names the market it was made in.** `Transcript.meta` gains
`model_preset`: the simulation preset's fingerprint, in the vocabulary
`Scorecard.model_fingerprint` and `Engine.model_fingerprint` already use --
a shipped preset's name such as `pt-v18`, or `custom-XXXXXXXX` for an
overridden vector. Every adapter stamps the running engine's own
fingerprint on the first recorded exchange, and `Transcript.save` stamps
the shipped default for a transcript that never met an engine.
`replay_response` compares the recorded preset against the running one
before it looks the digest up, and raises `ReplayMiss` on a mismatch,
naming what was recorded, what is running, and the preset to pass to
`World` or `evaluate`. `ReplayMiss` rather than `DecisionError`, so a run
under `on_refusal="skip"` re-raises it instead of charging a wrong market
to the agent and completing. Before this, a moved preset showed up only as
every digest missing at step 0, and the seventeen failures at this
boundary were all one cause with no field in any artefact naming it.
`Checkpoint` has carried `model` against the same hazard since it existed.
The seven committed fixtures gain the field, with no other byte changed.

**Two of those seven were not recorded in the market they were assumed to
be.** Five belong to the integration examples and are `pt-v19`, the market
they were re-recorded in, which their green replays prove. The two the
liquidity-crisis study reads, `finrobot/rate-ladder.json` and
`finrobot/liquidity-crisis.json`, are `pt-v16`. Three independent readings
agree on that: the study pins `pt-v16` and was never part of the pinning
commit; the shipped default at the commit that recorded both files was
`pt-v16`; and both open at a VIX of 15.0000 with inflation at 0.0200, the
constants every preset through pt-v16 declares and neither pt-v18 nor
pt-v19 can produce on any roster. Day-zero prices are identical across
every shipped preset on one roster, so the macro opening is what dates a
recording. `tests/test_integrations.py` runs that measurement on every
fixture, so the next backfill has something to check itself against.

**A recording made before 0.8.0 still replays.** A transcript carrying no
`model_preset` cannot be compared against anything, so the replay goes
ahead and warns rather than refusing. Refusing would break every recording
a user already holds, on upgrade, over a fact this library never asked
anyone to record; `finrobot._refuse_a_changed_mandate` makes the same call
for a transcript carrying neither an instructions digest nor a mandate
version. The warning names the preset the replay is running and says that
a step-0 miss is the symptom to expect. Adding the field by hand is a
one-line edit to `meta`, so a recording that predates this does not have
to be made again.

**`finrobot.Transcript.save` stamps what every other save stamps.**
`finrobot.Transcript` predates the shared `Transcript` and kept its own
`save`, which wrote the bytes and stamped nothing, so the FinRobot
recording re-made at this boundary was the only one of five without a
`recorded_utc`. Both fields are facts about the artefact rather than about
the framework -- when the recording became a file, and the market a
transcript that never met an engine would run under -- so the two stamps
now live in one place, `common.stamp_artefact`, and both `save` methods
call it. `setdefault` on both, as before: a re-save keeps the recorded
time and market. A FinRobot transcript that never met a market now records
the shipped default as its floor, exactly as the shared class does, and
`stamp_preset` still overwrites that floor with the running engine's
fingerprint on the first recorded exchange.


## 0.7.1

**Three passages describing the state hash and the snapshot are corrected.**
`Engine::state_hash` and `PyEngine::state_snapshot` each said the pending
daily jump sat outside them. 0.7.0 moved it inside both, where the snapshot
carries it and the digest covers it, and the text stayed as it was. This
release changes documentation only, and every published digest holds.

**Two parameter comments named a preset that does not ship.**
`cycle_stationary_opening` and `vix_level_identity` described their zero
default as the value every preset before pt-v19 carries. There is no
pt-v19, and every shipped preset carries that zero.

<!-- release-note-ends -->

## 0.7.0

**The default preset moves to pt-v18.** Every seeded trajectory changes, so
a run that did not name a preset will not replay against earlier versions.
Naming a preset still replays exactly, and every preset from pt-v1 on stays
selectable.

**It is the first default to hold every certified row**, the four on the
level protocol as well as the fourteen shape rows: the index level returns
+5.80 per cent a year where pt-v16 lost 13.64. The crisis lever reads
further from real than pt-v16's.

**Every shipped preset now has a record**, measured on one ruler in one run.

**Every `Universe.random` roster re-rolls**; pin 0.6.2.

**A settable law keeps order-flow impact responding past ten times average
minute volume**: `order_flow_impact_law`.

**pt-v18 returns five first moments the model injected, grows fair value
with nominal output**, and gains a lagged downside wire and slower VIX mean
reversion.

**The index drift and two fear rows are graded**, and the certified set
splits into shape, level and crisis.

**An overnight process moves prices between sessions**, off on every
preset, and the day bar opens at the session's open.

**A run can commit to the state it held at every day's end**, and a
sampled check verifies k days.

**The per-name volume states follow the roster** through any listing or
delisting.

**Every print decomposes into the shock, the depth that absorbed it and
the breaker's share**, with an unbounded-depth counterfactual.

**The browser build compiles again**; 0.6.2 shipped it broken by a crate
rename.

<!-- release-note-ends -->

### The draw surface

**Every draw has an address**, a substitution table replaces one, a surgery
installs a window, and a second `run_days` call numbers days from the
engine's counter. **Each draw's effect on a target is measured** by a
finite difference, and a shadow run solves a real year's closes for their
draws. **A day's move decomposes to the draws that seeded it**, and every
node replays from the state the day started in. **A mechanism is a
specification the engine's Rust is generated from**, checked for its draw
effect and proven inert.

Kept here rather than in the release note because the note is budgeted as a
whole and this release's headline is the default. Nothing below the marker
is less true; it is less likely to be the first thing a reader needs.

### The default preset moves to pt-v18

The fourteen shape rows are in band at 252 and 504 days, on the
certification roster and a held-out one, at thirty seeds each -- as
pt-v16's were. What is new is the four rows certified on
`facts.LEVEL_PROTOCOL`, where the roster varies with the seed:

| row | band | pt-v16 | pt-v18 |
|---|---|---|---|
| `index_drift_pct` | 2.90-11.90 | -13.6431 OUT | +5.7957 IN |
| `fear_gauge_dn1` | 0.70-4.03 | 0.9500 IN | 1.5834 IN |
| `fear_gauge_dn3` | 2.60-9.58 | 1.9557 OUT | 3.2473 IN |
| `index_tail_dn3_pct` | 0.47-1.96 | 1.2749 IN | 1.5803 IN |

Two rows move from outside their bands to inside, and the level row sits
2.45 standard errors above its floor rather than merely on the right side
of it. Nine of the ten graded mechanisms are shown, against eight.

Read the band positions, which `envelope.py` now carries beside every
verdict: `fear_gauge_dn3` passes at position 0.09, close to its floor, and
the index tail rises to 0.75, nearer its ceiling than pt-v16's was.

**And one row reads further from real.** The steady-state crisis lever runs
6.53x against real markets' 6.16x, where pt-v16 read 6.23x -- from 1.1 per
cent above real to 5.9. It is the one row on the panel the new default
reads further from real than the old one, and `envelope.GAPS` says so.

`envelope.DECAY_252` and `DECAY_SLOPE` still describe pt-v14, as they have
since 0.6.0. Two defaults stale, stated in the module rather than fixed.

### Every preset on one ruler

`python/tradefloor/presets/pt-v1.json` through `pt-v18.json`, from one
`preset_panel.py` run. The documentation site quoted each preset's count
from the panel current when it shipped, so its rows compared rulers rather
than presets; they can be compared to each other now.

Running it found the ruler had drifted. The committed pt-v16 record was
measured at 0.6.0, and the `Universe.random` re-roll above landed after it,
so all 28 of that record's panel values had moved. Nothing failed: the test
that binds `envelope.py` to the record compares two artefacts written from
the same run.


### The horizon picks the ruler

A band table and a noise scale are each derived AT a horizon, and a panel
is measured at one. Pairing a 504-day measurement with the 252-day bands
had been done four times over in the calibration path, and nothing could
catch it, because the horizon lived in the caller: `facts.measure` records
`days` and nothing read it.

`tools/calibration/evaluate_axes.py` scored all four of its axes with the
default `band_distance_loss`, which is `facts.REAL_MARKETS` and
`facts.SEED_SD`, both derived at 252 days. Its `holdout_horizon` axis runs
504. So the one axis whose purpose is to vary the horizon was graded on the
horizon it varies away from, its band room divided by the other horizon's
noise scale, and the artefact labelled the result "the TRUE bands". That
verdict is half of `generalises`, which `calibrate.py`, `emit_preset.py`
and `report_tables.py` read. `examples/07-research-workflow.py` measured 60
days and handed the panel to `compare_to_real_markets`, whose bands come
from 253-bar windows.

`facts` now carries the horizons that HAVE a ruler and the two tables that
make each one up, and five functions that let a scoring call ask what
horizon its panel came from and what horizon its ruler was derived at. A
disagreement raises. A horizon with no band set is refused BY NAME, because
a nearer band set is not an approximation: the 252-day and 504-day tables
differ on twelve of fourteen rows and their noise scales differ by factors
from 0.80 to 3.23. `envelope.BANDS_504` registers itself, since `facts`
cannot name it and a table the checker cannot identify is one it cannot
refuse.

**What breaks.** `compare_to_real_markets` and `report` read
`facts["days"]`, so a panel measured at a horizon with no bands raises
where it used to return verdicts, and one that records no horizon raises
rather than being assumed to be 252. `envelope.score` looks its horizon up
instead of testing `horizon_days > 252`, so 756 and 1,008 are refused
rather than given the 504-day bands. `band_distance_loss` checks the panels
it is given against the tables it is handed, its own defaults included.
`shapley.ruler` withholds every band verdict at a horizon with no ruler,
the way that tool already withholds a row certified on another protocol.
Each verdict row carries `horizon_days` and `ruler`, and `report` names the
band set in its header.

Five test sites and one shipped example measured at 60, 120 or 180 days and
graded against the 252-day bands; each moves to a horizon that has a ruler.
The suite was making the mistake it exists to catch.

**Not written here: the release-note line above the marker.** That section
stands at 248 words of 250 and the sentence this change needs is about
twenty-five, so it cannot go in without trimming five other branches'
announcements. The line to add, when the budget gives: *A panel is graded
against the ruler for its own horizon, and one with no band set is refused:
a 60-day `compare_to_real_markets` now raises.*

### Three counts where one band answered two questions

No release-note headline: the `Unreleased` note stands at 248 words against
a budget of 250, so there is no room for one until the section is re-cut.

`facts.BAND_RULE` builds `[min - s, max + s]` over nine real windows: a
prediction interval for ONE real year, which a fresh correct year leaves 6.49
per cent of the time. The panel grades the MEDIAN of thirty seeds, whose
sampling sd is about a quarter of one seed's, so the graded quantity is known
about five times more precisely than the interval judging it, and the
interval was never built to exclude anything. On five of the fourteen shape
rows it contains the mechanism-absent reading outright, and measured with the
shipped preset's own seed noise a null model's graded median passes the band
with probability 1.000 on `abs_return_acf20`, `corr_asymmetry` and
`corr_asymmetry_lagged`, 0.92 on `corr_persistence_acf1`, and 0.50 on
`leverage_effect`, whose inward clamp sits exactly on its null. Fourteen of
fourteen in band was true and answered a question nobody was asking.

`facts.NULLS` records each row's mechanism-absent reading with its
derivation, and `MECHANISM`, `EQUIVALENCE` and `LEVEL_ONLY` partition `SHAPE`
by what a row can certify at all. `facts.mechanism_verdict` runs an exact
sign test of the per-seed readings against that null: SHOWN at
`facts.sign_cut(n, tolerance)` seeds on the real side, REVERSED at `n - cut`
or fewer, NOT SHOWN between. `envelope.certify` takes the per-seed panels the
certification run already produces and returns in band, mechanism shown and
at real centre, naming any row that is in band AND reversed.

Nothing in it is chosen. The nulls are identities; the cut is the binomial's
nearest to `BAND_RULE`'s own measured false-alarm rate, so the mechanism half
of the instrument is exactly as tolerant of a correct model as the fidelity
half; and `corr_persistence_acf1`'s null is the estimator's own small-sample
median, computed from the run's sub-window count rather than typed. It is
deliberately not a `z >= 1.85` test: the two standard-error estimators for a
thirty-seed median disagree by up to a factor of two on the skewed rows, and
two verdicts on the shipped default flip with the choice. Both are reported
as effect sizes and neither is the gate.

`abs_return_acf20` is reported and NOT counted at 252 days: the real
within-year effect is inside real year-to-year noise on the 1990-2025
reference, where a correct model would pass 17 per cent of the time. It
belongs at 504 days, where both references read +0.030, once that arm exists.

`REAL_MARKETS_WINDOWS` gains the four correlation-structure rows it lacked,
from the measurements its own summary triples came from, because the centre
diagnostic needs a row's dispersion across real years and a min, a median and
a max do not carry one. Every one of their bands re-derives from the readings
with no adjustment. `sector_excess_corr`'s recorded maximum moves from 0.200
to the windows' own 0.199, leaving its band where it was.

### The overnight process

Nothing moved a price between sessions. The price after `open_market` was
the price after the previous `close_market` on every name-night, so the
engine's true overnight variance share was identically zero against a
real 0.23 to 0.43, the forty-name reference panel over nine non-crisis
windows with a median of 0.33 by `tools/calibration/overnight_band.py`,
which reads the daily bars `tools/shadow/data.py` now fetches with the
open kept. And the day bar's `open` read the first tick's print, one tick
of movement presented as a gap (#179). A recorded day now carries the
engine's own open mark, taken at `open_market` before any tick, and the
day bar opens there; on the engine as it stands that mark is the previous
close, so the row reads exactly zero, which is the correct reading of a
model with no overnight process.

`overnight_variance_ratio`, zero on every preset and bit-identical there,
turns on `Engine::apply_overnight`, which does two things at each open
before the day's marks are set. It realises in the opening print the
state that changed between the sessions, the close's jump on `s` and the
macro step in fair value, so the jump's discontinuity lands where a real
gap sits; and it adds a draw on `s` with the session's own factor
composition scaled by the square root of the dial, because the reference
panel's nights and sessions read the same cross-sectional correlation.
The move reverts on the mispricing's own half-life and stays out of the
momentum roll. The session band anchors on the post-gap open, so the gap
sits outside it: the intent `market/mod.rs` has stated since D6,
delivered after describing an unexercised path since it was written.

The draws come from an eighth stream, `overnight`, taken unconditionally
and outside the three `draws_consumed` counts, so all three known-answer
digests hold at the zero every preset carries. The state snapshot widens
with it, 24 generator numbers, 16 draw counts and a tenth attribution
slot `overnight` that the truth table carries on the day's first row, so
every state hash and ledger leaf changes value while an earlier snapshot
still restores; every stream and component count is derived from one
constant per side rather than written out.

Measured on thirty seeds at 252 days on the certification roster, the
share follows `(J + 0.7 r (1 - J)) / (1 + 0.7 r (1 - J))` with the
realised jump `J` at 0.188: 0.231, 0.271, 0.306 and 0.354 at ratios of
0.10, 0.20, 0.30 and 0.45, entering the real band near 0.11 and reaching
the real median near 0.375, where the night's tail counts and kurtosis
sit inside their real ranges and its concentration sits on the band's
floor. The reversal reads -0.03 against a real -0.02, the level row does
not move, and thirteen of the fourteen shape rows hold at every ratio.
Three things the measurement found, all for the decision on adopting
the dial. Nothing downstream answers the night's variance, since the
GARCH innovation and the forced-flow trigger read the session and never
the gap. The buyback yield reads the post-gap price, so the payout term
is the one path from the night to fair value, found by the merge gate at
a millionth on a name whose open had gapped, and none from the night
back to its own size. And `volume_abs_return_corr` goes red at any ratio
above zero because a gap carries no volume against it. No preset carries
the dial; the response curve is in the project's unpublished design
notes.

### One band rule with a named centre

The project's rule for a window-derived band drops "the single most
extreme window" before taking the noise scale, and never said from what.
Two implementations answered differently: the fear and overnight band tools
trimmed around the median of the windows, the leave-one-window-out test and
the 505-bar tool around the mean. On every band both had produced the two
agreed except two edges, the 252-bar `cross_sectional_corr` floor and the
505-bar `sector_excess_corr` ceiling, and both shipped edges are the
median's. The median is also the centre the trim's purpose needs, since a
mean is pulled toward the member the trim is meant to drop. So
`facts.BAND_RULE` now states the rule with its centre, `facts.trimmed_sd`,
`shared_rule`, `round_outward` and `band_from_windows` implement it once,
and `fear_band.py` and the test import them, with no shipped band moving.

The band step is now derivable. Seven of ten shipped 252-bar bands did not
come out of the rule applied to `REAL_MARKETS_WINDOWS`, because the rule's
outward rounding and the design note's named literature moves lived only
in prose. `facts.REAL_MARKETS_ADJUSTMENTS` records the three moves as data,
each with its edge, direction and source: the volatility ceiling moved
outward to 36, the clustering floor clamped inward to 0.02, and the
leverage ceiling clamped inward to 0.00. A test derives every derivable
band as the rule plus its named adjustment, refuses an adjustment that
moves nothing or claims the wrong direction, and the six rows with no
entry must ship the rule's band exactly.

The leverage clamp's cost is stated rather than argued away. The 2020-07
window of the reference panel reads +0.014, inside the rule's ceiling of
+0.06 and outside the clamped 0.00, so the clamp rejects one real year
in nine. No current verdict turns on it, every certified reading being
negative; a reversed effect would read as "too weak" rather than "too
high". Whether the sign prior outranks the excluded window is a ruling,
recorded as open in the table and the test that used to present the
exclusion as the data's own finding.

### The participation law in order-flow impact

The shipped multiplier is `max(0.2, min(participation, 10) * 0.15)`, and
its elasticity in participation is zero below four thirds, one between
four thirds and ten, and zero again above ten. The floor is not an
independent constant: 0.15 times four thirds is 0.2, so the floor and the
line meet and the shipped law is one line clamped at both ends. So the
defect reported as saturation above ten times is wrong on both sides of
the band, in opposite directions.

`order_flow_impact_law` at 1.0 gives `0.15 * participation` up to the knee
and `1.5 * sqrt(participation / 10)` above it. It adds no constant: both
numbers are the ones already in the source, the knee does not move, the
branches agree at 1.5 where they meet, and the band between the clamps is
unchanged to the bit. Linear at this scale is Cont, Kukanov and Stoikov
(Journal of Financial Econometrics 12(1) 47-88, 2014); the square root is
Toth, Lemperiere, Deremble, de Lataillade, Kockelkoren and Bouchaud
(Physical Review X 1, 021006, 2011), and Almgren, Thum, Hauptmann and Li
(Risk 18(7) 58-62, 2005) measure 0.6 on the same object. The crossover is
the first paper's own claim: they derive the square root from their
linear model by a scaling argument, in their abstract.

At 1.0 the dial unclamps that law at both ends and crosses it to a square
root at the knee. It ships at 0.0, no preset turns it on, and the three
known-answer digests do not move. The repair changes what the library
tells a user a trade costs rather than what the market does, because the
order-flow channel is reachable only through injected flow.

Two limits. Where the repair's range ends is a property of the name, and
past that point a quoted cost reports where the session breaker sits.

Measured on two rosters, six names on seed 3 and twelve on seed 11, thirty
seeds each, reading the accumulated `order_flow_impact` attribution before
the cent grid and the breaker:

| band | shipped | derived | measured law | derived |
|---|---|---|---|---|
| below four thirds | 0.000 | 0 | 1.000 | 1 |
| four thirds to ten | 1.000 | 1 | 1.000 | 1 |
| above ten | 0.000 | 0 | 0.500 | 0.5 |

Both rosters give those six figures to three decimals. The realised
`cost_bps` elasticity above the knee is 0.521 on the first roster and
0.474 on the second against the same 0.5, and inside the band it reads
0.882 and 0.776 against 1, so the price surface compresses the shock a
little and the shock itself is exact.

What that is worth to a caller: over the same thirty seeds the median cost
of an order four hundred times a name's average minute volume is seven
times what it was, and at twelve hundred times it is twelve times. Below
the knee the change runs the other way and is mostly invisible, because a
price is on a cent grid and the median cost of the smallest orders reads
0.00 basis points under both laws.

Nothing a graded row can see. The order-flow channel is reachable only
through `TickInputs.order_volumes`, which is the empty slice at every
construction site but the two `order_flow=` paths, so a certified run
accumulates exactly zero through it: 360 attribution values across thirty
seeds, worst absolute value 0.0. Thirty seeds of five days run under both
laws are byte-identical across 2,808,000 bytes of price, and the ten-seed
certified panel returns all sixteen statistics identical to the bit, 14 of
14 in band either way. None of the graded rows measures an extreme in any
case: they are moments, autocorrelations, correlations and median
responses, and this lives at the tail of the size distribution.

Where the range ends is a property of the instrument. `price_breaker_
fraction` holds a name inside 25 per cent of its previous close and clamps
the PRICE, so a railed run carries the same impact vector as any other
railed run. On the thinnest name of a six-name roster the close moves
+13.412, +24.879 and +24.358 per cent at ten, a hundred and a thousand
times average minute volume, so the second is at the bound and the third
is the same place; every other name on that roster is clear.
`mispricing_cap` is not what binds, with `s` at about three per cent of
its 0.9.

A large gross flow hides a net order less than it did. Cont, Kukanov and
Stoikov have impact depending on the net imbalance and not on the gross it
arrived inside; the shipped law divides the whole participation term back
out above the knee, so gross size hides a net order almost completely.
Median cost of a fixed net order on the thinnest name, thirty seeds, as the
gross around it grows:

| gross padding | shipped | measured |
|---|---|---|
| none | 1345.0 | 1345.0 |
| one times minute volume | 1107.4 | 1219.3 |
| ten times | 435.6 | 770.9 |
| a hundred times | 60.7 | 284.5 |

So burying a net order inside a hundredfold gross flow hides it by a factor
of 22.2 under the shipped law and 4.7 under the measured one. The square
root halves the exponent on gross size rather than removing it, so this
moves toward the cited law without arriving at it.

`flow_impact` is the surface where this change is legible. On `analyse` the
book caps the fill at displayed depth and identical fills mean identical
flow, so the book can bind before the cost law does. That bound is measured
in `tradefloor/tca.py` on its own roster, where requests of twenty and a
hundred times average minute volume both fill the same 483 shares, and this
change does not move it.

The arm here that meant to measure that came back empty and is not evidence
for anything. Every order it placed was refused: it asked for a hundredth
of a 44-million-share daily volume, about 43 million dollars, against
`analyse`'s default cash of a million at two times leverage. Its 25 of 25
runs identical compares two runs in which nothing traded, which is a zero
measured where the phenomenon cannot occur.

Depth is a separate defect and this does not touch it. `order_imbalance`
already returns the dimensionless quantity the cited law works in, and
`calculate_live_factors` then divides by the same per-minute volume again,
so impact falls as depth squared where the cited law gives depth, which
is issue #182 and needs a decision the sources do not supply.

### The graded level row and the split of the certified set

The panel's first moment, `index_drift_pct`, was measured and reported
and deliberately not graded, because no band for it had been derived.
Its band is now derived from real series through `tools/shadow/data.py`,
which keeps the unadjusted close beside the adjusted one and accepts
sessions before 1970: `^GSPC` from 1950 gives the cap-weighted price
return, +7.75 a year as the mean of 75 calendar-year log returns with a
standard error of 1.87; `RSP` on its unadjusted close against `^GSPC`
gives the equal-weight premium in price terms, -0.38 over 22 calendar
years with a standard error of 1.24, and `^SPXEW` cross-checks it at
-0.85. The centre is 7.37 with a standard error of 2.25, and the band is
the centre plus or minus the larger of two standard errors and the
model's own resolution at thirty seeds, so 2.9 to 11.9. The derivation
is `tools/calibration/index_band.py` and the provenance in
`facts.REAL_MARKETS_PROVENANCE` is three URLs and a fetch date. A band
chosen so the current model passes was refused.

The certified set splits along `facts.SHAPE`, `facts.LEVEL` and
`facts.CRISIS`. The fourteen shape rows fill `envelope.CERTIFIED` and a
green panel means what it meant. The level row is read as a thirty-seed
mean (`facts.AGGREGATE`), because its seed standard deviation of about
6.5 points a year is a large fraction of its band, and its certified
value goes in `envelope.CERTIFIED_LEVEL`, held red until the model earns
it; `envelope.score` reports the counts per group, `envelope.certified`
and `describe_simulator` carry the groups and name a row whose certified
value is not yet measured, and `report` prints the level in its own
section. The rows stay structural in the loss until `facts.SEED_SD`
carries their seed sds on the pinned protocol, at which point they join
the live targets so that a search charges for the level it moves.

The level row's protocol varies the roster with the seed,
`facts.LEVEL_PROTOCOL`: a level is a property of the roster as much as
of the model, the held roster opens 0.78 of a population standard
deviation above fair value, and its first-year handicap exceeds the
band's half-width, so thirty market seeds on one roster would certify
that roster. The certified value is the mean over seeds 101 to 130 of a
run on `Universe.random(40, seed=s)` with market seed `s`.

### The fear gauge rows

`fear_gauge_dn1` and `fear_gauge_dn3` read the median change in the
volatility index on sessions whose cap-weighted close-to-close return is
at or below -1 and -3 percent. Two rows because the defect is a channel
that saturates on the down side: a graded row on the -3 percent bucket
alone would have scored it as mildly out of band for three eras, and
mildly out of band is the verdict that gets tuned at rather than fixed;
the -1 percent row reads inside its band on the same model. The -3
percent row is pooled across the certification seeds, because about a
third of 252-day runs hold no such session, and it reports its session
count beside its value. `measure` records each day before the close, so
the macro row for day d holds the gauge the session opened with and the
change answering session d is row d+1 minus row d; `fear_statistics`
pairs them that way and a test pins the convention with two correlations
that swap under the wrong pairing. The bands come from `^VIX` against
`^GSPC` since 1990 through `tools/calibration/fear_band.py`: the -1
percent row by the panel's shared rule over its ten windows, 0.70 to
4.03; the -3 percent row across every window since 1990 holding at
least five such sessions, 2.60 to 9.58, with the pooled median of +5.73
agreeing with the +6.03 the engine cites from FRED. A -5 percent bucket
and the up-side response are reported without bands. Every free-run
figure is held to its free-run value and never to a solved one.

### A generated roster opens at its own fair value

`Universe.random` drew a price, then drew a multiple around the sector
anchor and set earnings to the price divided by it. The multiple's scatter
ran uniformly from 0.55 to 1.6 of the anchor, which is symmetric in the
ratio and biased in the log of it: its mean in log is +0.029, so the
implied earnings came out systematically low and the valuation built on
them came out below the price it was built from. Book value had the same
shape against the loss-maker path. A drawn roster therefore opened above
fair value, at a cross-sectional mean log deviation of +0.050 over two
hundred rosters of forty names, with 58 per cent of names above fair
value, and the market spent a year unwinding that on a 60-day half-life.

Both ratios are now drawn log-uniformly between reciprocal endpoints, so
their mean in log is zero and a name is as likely to open cheap as dear.
The widths are preserved to within two per cent, so the cross-section is
as dispersed as it was and no longer tilted. Over two hundred rosters the
day-zero mean falls from +0.050 to +0.013 and the fraction above fair
value from 58 to 51 per cent. What remains is the valuation model's
neutral discount rate sitting 56 basis points below where the economy
opens, which compresses every profitable name's multiple by about one per
cent. That is a property of the opening macro state rather than of the
generator, and correcting it here would bake an economy constant into
universe generation.

What is centred is the draw, which is the thing that carried the bias. A
roster of forty names taken from it still scatters, and that scatter is
sampling error rather than bias: the day-zero deviation has a
cross-sectional sd of about 0.32, so a forty-name mean carries a standard
error of about 0.05 and any roster lands that far either side by chance.
The panel roster is one that draws high, reading +0.048 against the draw's
+0.013, and a different seed is as likely to read low.

Removing that too would mean correcting each roster to its own realised
mean, which is deliberately not done. The correction depends on the roster
size, so it is a second pass whose result depends on `n`, and it breaks the
invariant that a larger universe extends a smaller one. A generator that
silently re-centred every roster would also report a cross-section tighter
than the one it drew.

Measured on the panel roster over thirty seeds at 252 days on pt-v16, the
annualised index drift improves from a median of -22.155 to -18.344 per cent
a year, in the log convention. Every one of the thirty improves, by between
3.715 and 4.039 points, because the starting condition is a property of the
roster and not of the market seed. The drift is still negative on all
thirty: the remaining terms are a down-tilt in the market factor, a rising
rate path and an unexplained residual, none of which this touches.

**What this breaks.** The same name and seed no longer give the same
universe. Every generated name's earnings and book value move, and with
them every price path, so any published result citing `Universe.random`
re-rolls; `Universe.random(40, seed=111)` now fingerprints
9be68b9bc37e7978. Everything else about a generated name is bit-identical,
because both reconciled fields take exactly one draw each as they did
before and the stream position is unchanged. The determinism digest does
not move: the known-answer run builds its instruments by hand and never
calls the generator.

The certified panel does not move either, which is the same finding the
new drift row exists for. Over seeds 101 to 110 the fourteen graded
medians shift by at most 0.26 of their own across-seed noise and all
fourteen stay in band. Their recorded values, `SEED_SD` and the preset
records were nonetheless all measured on the roster the old generator
produced, and none has been re-measured. They are marked stale where they
are recorded rather than quietly restated.

### The pt-v18 era and the downside transmission tilt

The index figure this era is usually quoted by, -16.150 per cent a year to
-0.340, is measured on a HELD roster that opens about six points dearer
than the population, and the protocol is part of the number: across
varying rosters the same preset reads higher and clears the band the held
one fails. Any figure for this row travels with the roster it was taken
on.

The equal-weight index drifted -22.155 per cent a year at pt-v16 in the log
convention, measured over thirty seeds on the panel roster at 252 days,
against a real large-cap index's +8 to +10. It was negative on every seed.
Almost none of that was chosen. It is the sum of mechanisms that each moved
the first moment as a by-product of shaping something else, under a panel of
fourteen shape statistics that cannot see a first moment and read fourteen
for fourteen throughout.

pt-v18 is the era that gives those first moments back at their source.
pt-v17 is reserved by the open recomposition era, and a preset name is the
identity every published result cites, so this era takes the next free
number and the gap is deliberate.

The first of them is the downside transmission tilt. It scales one side of
a zero-mean draw, which moves that draw's mean, and a mean in a price
process is a drift: for a normal factor, the expectation of the down half
is minus sigma over the square root of two pi, so the tilt adds a negative
amount to every name on every tick whether the market is calm or not.
Nobody chose that. It is the by-product of a correlation mechanism that is
otherwise doing exactly what it was built to do.

`market_beta_down_asym_recentre` gives it back. At 0.0, which is every
preset before pt-v18, the branch is not taken and the trajectory is
bit-identical. At 1.0 the whole injected mean is returned.

Three things about the form are worth stating, because each was a choice.
The sigma is the CONDITIONAL sigma of the tick's own draw and not the
baseline constant, so the correction tracks the factor's variance process
instead of assuming it away, and it cannot be defeated by a VIX coupling or
a pinned scenario: a hotter tick injects more and gives back more. Beta is
per name, because the injection into a name IS its beta times the form, so
using one instead would leave a residual proportional to beta minus one,
which is a cross-sectional bias as well as a mean one. And the offset is
applied after the crash amplifier, because an offset added before it would
itself be amplified.

What is deliberately NOT corrected is the amplifier's own effect on the
tilt. The true injected mean is the closed form times a ratio that has no
closed form, measured between 1.00 and 1.38 across conditional sigmas and
sitting near 1.01 at the ones that occur. Correcting it would need either a
new bit-pinned transcendental or a fitted constant, and a fitted constant
is tuning rather than fixing. What it leaves is measured below rather than
argued.

Measured over thirty seeds in the log convention, the annualised index drift
improves from -18.344 to -11.347 per cent a year, and every one of the
thirty improves. The paired difference is +7.879 by median and +8.251 by
mean. Set that against the investigation's finding that switching the tilt
OFF entirely is worth 7.940: recentring recovers essentially all of the
drift the tilt costs while keeping the correlation asymmetry it exists to
produce.

The mechanism reading agrees with the drift reading. The tilt's own
contribution to the noise attribution is -0.389 per name per year at
pt-v16; with the tilt switched off it is -0.049, and with the tilt on and
recentred it is -0.052. Recentring lands within 0.007 of switching the
mechanism off, on a term worth 0.342, and that gap is the amplifier
residual named above. The -0.049 both arms share is not this correction
falling short; it is what the noise channel carries with no tilt at all.

The certified panel does not move. Over ten seeds the fourteen graded
medians shift by at most 0.55 of their own across-seed noise and all
fourteen stay in band, including the correlation asymmetry the tilt was
built for.

Adding a settable dial changes the SHAPE of every preset's coefficient
vector, because the digest is taken over the whole settable surface. Both
committed preset records therefore gained the new name at 0.0 and a new
digest, through a `--coefficients` mode that rewrites those two fields and
refuses to run if any existing coefficient moved. Every measured block in
those records is byte for byte as it was, and no preset was re-measured.

### The supply term behind the one-way rate path

The corporate bond yield rose on 24 of 30 seeds over a year and was
non-decreasing on most of them. The yield itself is recomputed at every
meeting as the ten-year plus a spread, so it carries no memory of its own.
It rose because the central bank hiked, the bank hiked because inflation
rose, and inflation rose because the oil price did.

The oil price rose because a supply term was left at zero. Oil demand draws
inventory down by `gdp_growth * 0.15` every day and `oil_supply_factor` is
the literal `0.0`, so inventory falls monotonically from its opening 50
whatever the world does. It reaches its floor around day 120 of a 252-day
run and stays there. The inventory pressure term is `(40 - inventory) *
0.08`, so at the floor it saturates at a standing push of `+3.2` a day on
the price, which oil's own mean reversion of 0.03 a day cannot hold. Oil
pins at its 150 clamp, and everything downstream follows.

So the one-way rate path lives in a supply term at zero, four steps
upstream. The yield is the last link in that chain.

`oil_supply_response` answers demand with supply. At 0.0, which is every
preset before pt-v18 and what the reference implementation does, the branch
is not taken and the trajectory is bit-identical. At 1.0 supply matches
demand in expectation, `inventory_change` is the noise term alone, and
inventory is a driftless random walk. That value is derived rather than
chosen: it is the stationarity condition of the process, read off the
process, using the coefficient already there. The pressure term is already
two-sided, pushing up below 40 and down above 60, so a driftless inventory
gives a two-sided oil price and a two-sided rate path without any of them
being made two-sided by hand.

Measured over five seeds, the corporate bond yield is monotone on 1 of 5
where it was monotone on 4 of 5, and its rise over the year falls from
+0.0200 to +0.0133. Over thirty seeds the annualised index drift, in the log
convention, improves from -11.347 to -9.865, a paired +1.178 by median and
+1.294 by mean, and every one of the thirty improves.

**That is a third of what the rate path is worth, and the rest is still
there.** The investigation prices the whole rate path at 3.805 points. Oil
still reaches 145.8 by day 251 and inflation still rises monotonically on
every seed, so answering demand with supply removed one driver and not the
family. What remains has been localised rather than guessed at: the
inventory walk is now driftless but wide enough to spend real time against
its floor, and the inflation process itself carries several one-sided terms
of its own, a wage-pressure floor at zero and a Phillips term that only
pushes one way while unemployment falls to 2.5 per cent. Naming which of
those dominates is the next measurement rather than this one's conclusion.

**And it costs one row.** `leverage_effect` reads +0.0006 against a ceiling
of 0.00, so the panel is 13 of 14 rather than 14 of 14. That row is the
stated side channel of the downside tilt, and the investigation found it
leaving the same band when the tilt was switched off entirely. The
exceedance is 0.008 of the row's own across-seed noise, so it is a hair.
The era is uncertified until the five steps are done, and the panel that
counts is the one measured then.

### The symmetrised OPEC rule

The rule reacts to the oil price against an 80 target. Below it by more
than 10 it cuts production with probability 0.6 and magnitude 3 to 6; above
it by more than 10 it raises production with probability 0.5 and magnitude
2 to 5. Expected `+2.700` against `-1.750`, so the cut is 1.54 times the
increase and the rule pushes oil up on net. The two branches read as a pair
that should mirror, and nothing in the code says the difference was
intended.

`oil_opec_symmetry` at 1.0 gives both sides one probability and one
magnitude range, each the mean of the two the rule already carries:
probability 0.55, magnitude 2.5 to 5.5. That is the one symmetric rule that
preserves the total intervention the rule performs, so it removes the
direction without choosing a side and without inventing a number. Expected
impact is then equal and opposite, and zero on net. At 0.0, every preset
before pt-v18, the original arithmetic runs in the original order and the
same draws are consumed in the same places.

**It is worth nothing on the drift.** It is corrected because it is wrong.
The rule fires every 90 days, so its bias is about +0.95 of oil price per
firing and under +3 across a year against a price that moves by 70. Over
thirty seeds the index drift, in the log convention, moves from -9.865 to
-9.871, a paired median of exactly 0.000. This is a correctness fix on a
rule that was wrong. It has its own section so a reader can hold it apart
from the terms that move the number.

### The compensated market jump

`jump_mean_market` is negative so that crashes are larger than rallies.
That is a real property of index returns and a legitimate thing to want.
But a jump arriving with probability `lambda` and mean `m` contributes
`lambda * m` to the expected return every day whether it fires or not, so
the skew came with a drift: -0.11769 per name per year at the day-zero
intensity, and 2.6 percentage points of annual index level. The value was
set once in the pt-v4 era by a search whose objective could not read a
first moment, and inherited unchanged through eleven presets. The drift was
never chosen, because nothing the search could read would have shown it.

The obvious repair is to solve for a smaller mean that buys skew without
the drift. No such value exists. For a compound Poisson jump the drift and
the skew are both linear in the mean, so trading one against the other is a
matter of degree and any answer would be a fitted constant.

`jump_mean_compensated` subtracts `lambda * m` instead, which is the
standard compensated-Poisson construction and makes the jump term a
martingale. Because the compensator is a DETERMINISTIC offset it moves the
first moment and leaves every central moment alone, so the skew and the fat
tail survive at the mean the calibration chose. **The mean does not move at
all.** The defect was a missing compensator, and the value stands.

`lambda` is the conditional intensity, already scaled by the VIX coupling,
so the compensator tracks the arrival rate. The investigation measured the
realised drift at 1.084 times the day-zero closed form for exactly that
reason, and a compensator on the day-zero rate would have left that 8 per
cent behind. It shows: over thirty seeds the annualised index drift improves
in the log convention from -9.871 to -7.145, a paired +2.799 by median,
where switching the jump mean off entirely was measured at 2.621.

The central moments hold, measured rather than asserted. Over six seeds the
paired moves are -0.045 of skew, +0.066 of excess kurtosis and -0.170 of
annualised volatility, the last two being 0.06 and 0.03 of their own
across-seed noise. Every one of the thirty seeds improves and two of them
now finish the year positive, which no arm of this model has done before.

The panel returns to 14 of 14. The leverage effect, which sat 0.008 of its
own seed noise outside its ceiling after the oil step, is back in band.

**One thing this measurement says that the mechanism did not.** The pooled
skew of this market is POSITIVE, at +0.12, both with the compensator and
without it. The market jump's mean is the mechanism the model has for
negative skew, and at the panel level the skew is the other way. That is
recorded rather than acted on: it says the jump mean was not buying what it
was described as buying, which is a question about the mechanism rather
than about its drift.

### The matched stop ladders

Forced flow from resting stop orders runs both ways: stop-losses under
longs on the way down, buy-stops over shorts on the way up. The two ladders
expressing it did not match. The downside fired at a 2 per cent move and
the upside at 3. The downside had four tiers and the upside three. At every
matched size the downside was the larger: 0.008 against 0.006, 0.005
against 0.004, 0.003 against 0.002, with a fourth downside tier of 0.001
that had no partner. Every one of those was a bare literal with no
parameter, so nothing could reach them and nothing recorded a reason for
the difference. Over a symmetric distribution of daily returns a ladder
that subtracts more than it adds is a drift.

`cascade_symmetry` matches the threshold and the tier magnitudes at the
mean of the two ladders: threshold 0.025, tiers 0.007, 0.0045, 0.0025 and
0.0005. That is the construction the OPEC rule uses. It chooses neither
side and preserves the pair's total intervention exactly, 0.029 across both
ladders before and after.

The GATES are untouched. A stop-loss sits under every long, so the downside
carries no condition beyond its threshold; a buy-stop needs shorts to
exist, so the upside keeps its short-interest gate. Those are finance
rather than an accident, and matching them would have removed a real
mechanism instead of an unchosen asymmetry.

Over thirty seeds the annualised index drift, in the log convention,
improves from -7.145 to -6.832, a paired +0.370 by median, and every one of
the thirty improves. The investigation prices the whole squeeze-and-cascade
block at 0.574, measured by switching it off; matching the ladders while
keeping the gates recovers two thirds of that and leaves the mechanism in
place.

**This one is matched rather than derived, and the difference matters.**
The tilt, the jump and the oil supply term each had a closed form or a
stationarity condition behind them, so their values were read off the
process. Odd symmetry in the return is the structural claim here. The mean
of the two ladders is a rule for choosing numbers under that claim, and the
process itself dictates none. Whether these literals should be parameters
at all stays open for the era's owner to settle.

The panel reads 13 of 14. The leverage effect is +0.0004 against a ceiling
of 0.00, which is 0.005 of that row's own across-seed noise. It is the
downside tilt's stated side channel and it has now crossed and re-crossed
that ceiling twice within this era.

### The valuation's growth term

Price is `fair_value * exp(s)`, the mispricing is stationary around zero
and `eps` is fixed when an instrument is built, so the only time variation
in fair value was the discount rate. The expected log change of the index
over any horizon was therefore zero in a stationary economy and negative
in one whose yields rise. Returning the five unchosen first moments above
leaves the index near zero, and a real equal-weight price index returns
eight to nine per cent a year nominal.

A premium placed in the mispricing process settles at a level. Under a
constant drift per step the stationary mean solves `m = phi * m + c`, so
the premium reaches `c / (1 - phi)` on the sixty-day half-life and grows
no further. Simulated at three, six and nine per cent a year it gave
levels of +0.010, +0.021 and +0.031 with third-year growth of zero.

`earnings_nominal_growth` puts the term in fair value instead, from a
quantity the economy already integrates. The macro chain compounds `gdp`
and `cpi` on every day it advances, so `N = gdp * cpi` is nominal output,
and at 1.0 the valuation reads `eps` and `book_value_per_share` multiplied
by `N_t / N_0`, with `N_0` read at construction. Both fundamentals move,
so the valuation stays homogeneous of degree one in nominal terms on the
earnings path and on the book path alike. The ratio is exactly 1.0 on day
zero, so the opening valuation and the initial mispricing taken from it
hold still. At 0.0, which is every preset before pt-v18, the branch is not
taken and the trajectory is bit-identical.

The term states no rate of its own. It reads the level the economy
reached, so the rate falls with growth and inflation wherever the cycle
takes them, and it goes below zero when the two turn negative together.
Measured over 1008 days on seed 1, where the cycle leaves expansion and
the run ends in a trough, nominal output reaches a ratio of 1.0685, which
is 1.67 per cent a year against the 4.342 a certified year delivers. So
4.34 is a property of the opening expansion rather than of the model, and
anyone quoting the term has to say over what window.

The two figures bracket the model's own long-run number, and the cycle
clock decides where inside them it falls. The business-cycle hazard draws
a monthly scale once a day, so a phase change arrives about thirty times
too often: 63 per cent of certified years opening in expansion see one
against 3 per cent on the per-month reading. The 1.67 is therefore
measured on a model that leaves expansion far more often than it should,
and the true figure sits between the two and nearer the upper one. That
makes the cycle correction worth more than its own row suggested, since
it decides what this term delivers over any window longer than a year.

The clock is the part of this that is easy to get wrong. The economy
compounds on a 365-day year and advances once per market day, while the
market trades 252 days and annualises by 252, so a certified year carries
252/365 of every annual rate. Measured on the panel roster at 252 days
over six seeds, nominal output grows a median of +4.353 per cent per
trading year, with mean growth of 3.353 and mean inflation of 2.931 over
the run, and `(3.353 + 2.931) * 252 / 365` is 4.339 against a measured
mean of 4.340. A test states that as an identity against the rates a run
held rather than as a value.

Measured over thirty seeds on the panel roster at 252 days, in the log
convention, which is the one every section above uses.

| quantity | median | mean | min | max | sd |
|---|---|---|---|---|---|
| index drift before | -6.832 | -8.208 | -23.706 | +1.410 | 6.418 |
| index drift after | -2.304 | -3.816 | -19.213 | +5.628 | 6.335 |
| recovered, paired per seed | +4.383 | +4.392 | +3.996 | +5.165 | 0.200 |
| nominal output integrated | +4.342 | +4.339 | +4.019 | +4.540 | 0.115 |
| recovery less nominal | +0.013 | +0.053 | -0.166 | +0.911 | 0.189 |

Every one of the thirty improves, and nine finish the year positive
against two before. The last row is the claim: the term delivers the
level the economy integrated and 0.013 of a point besides, with fifteen
seeds either side of zero, so it reads the economy rather than adding
anything of its own. In this row's own reporting convention, the
daily-rebalanced portfolio, the same thirty seeds read a median of -0.340
with thirteen above zero, against pt-v16's -16.150 with none.

The trailing multiple stays far from the cycle's gate inside the window
everything here is measured on. Over the same thirty seeds it reads a
median of 21.547 at day 251, a maximum of 24.220, and crosses 28 on none
of them.

The certified panel does not move. Thirteen of fourteen rows are in band
before and after, the largest paired median shift is 0.18 of that row's
own across-seed noise, and the row outside is the leverage effect at
+0.0035 against a ceiling of exactly 0.00. Its paired median moves -0.0004
under this step, which is toward the band, and its level sits at a
twentieth of its own across-seed standard deviation of 0.0760 above a
boundary drawn at zero. Seven of the ten panel seeds are above that
boundary and three below. The reading is about a band placed at exactly
zero rather than about this step.

The earnings share of nominal output is held constant, and the model
carries no quantity for that share, so 1.0 is the only setting read off
the process rather than chosen. A real price index also earns a return
above nominal output growth, through buybacks and the drift of that share,
worth three to four points a year. This model has nothing to derive that
from, so the gap is named here and left.

The trailing market multiple reads the same restated earnings. The daily
macro step computes a market-cap-weighted price over earnings, and the
expansion hazard adds `min(0.1, (pe - 28) * 0.005)` a day above a multiple
of 28, so a day-zero earnings figure divided into a price that grew with
nominal output would report a multiple rising because the mechanism ran.

What that is worth was measured on one trajectory rather than argued,
since the restatement is a single factor across names and the multiple a
day-zero denominator would give is the engine's own times the ratio on the
same day. Over 1008 days on seed 1 the restated multiple ends at 30.214
and crosses 28 on 32 days, for a summed hazard of 0.2536; the day-zero
denominator gives 32.284, 42 days and 0.6344. Inside a certified year
neither reaches the gate, because the multiple at day 251 is 21.671 at a
ratio of 1.0448. So this part of the change is worth nothing over the
window everything here is measured on and a third of the expansion hazard
over four years. The second number is what it is in the change for.

`N_0` is engine state and rides in the snapshot, so the state hash covers
one more field and a ledger leaf taken on an earlier build of this release
verifies against nothing taken now. Both ship in one release and no such
leaf exists outside this repository. Adding a settable dial also changes
the shape of every preset's coefficient vector, so both committed records
gained the new name at its inert default and a new digest, through the
mode that rewrites those two fields and refuses any moved coefficient. The
determinism digest is unmoved and the default preset is untouched.

### The oil seasonality dial

The daily oil update multiplied the whole new price by
`1 + 0.03 * sin(2 pi (day_of_year - 90) / 365)`. A shape applied to a level
every day compounds, so what a window sees is the product of its factors:
5.119 over the 252 game-days a certified year passes, and 0.921 over a full
365. The shape is near neutral over its own period and the horizon slices
it, taking 162 days of the up leg against 90 of the down. Summing the
term's own contribution to each day's change over year one gives +365.80 of
oil price against a net change of +72.10, so it pushed about five times
harder than the price moved and the mean reversion of 0.03 a day absorbed
the rest. Oil had no fixed point under it. It was a forced limit cycle with
a 365-day period that sat on its 150.0 clamp from day 180 on every seed,
and the inflation term, the meeting rule and the discount rate followed it
there.

`oil_seasonality_target` moves the shape onto the price the process reverts
toward. At 1.0 the whole amplitude multiplies the target and the level's
own factor is exactly 1.0, so the shape modulates where the price is pulled
toward by plus or minus 3 per cent and integrates to +0.672 per cent of oil
over a certified year. Between the ends the amplitude is split, `1 + g*a`
on the target and `1 + (1-g)*a` on the level, so its total is conserved and
only the point of application moves. The 0.03 is the amplitude the term
already carried, and this dial is a share of it. At 0.0, which is every
preset before pt-v18, the original arithmetic runs in its original order.

What it is worth, over five seeds at 252 days on the panel roster, paired
on the seed so the roster's own opening level cancels. The index gains
+1.303 points a year at the median in the log convention and +1.293 as a
portfolio, on 5 of 5 seeds, in a range of +1.105 to +1.914. The convention
gap moves -0.009, so both conventions carry the same gain and the move is
in the closes. All of it arrives through the discount rate, which is the
route the mechanism predicts: the fair value channel carries +1.263 on
every seed and the mispricing channel +0.021 with the seeds split.
Inflation at day 251 falls 1.055 points and the corporate bond yield 0.795,
each on 5 of 5.

Oil stops reaching its clamp. Days spent at the 150.0 ceiling fall from a
median of 69 to zero on every seed, and the highest price any seed reaches
is 108.6 where the arm without the dial reaches 150.0. That is the plainest
statement of the defect being gone. The day-251 median is 93.1, against the
86.7 the seasonal term's own arithmetic predicts on a target near 85, and
the difference is the inventory pressure, the dollar drag and the OPEC
rule, which the compounding factor used to dominate.

The certified panel moves, and the row that moves it cannot be decided
here. Over seeds 101 to 110 the arm without the dial reads 13 of 14 and
the arm with it 14 of 14, while pt-v18 as it ships, carrying the cycle
dial as well, reads 13 of 14 again. One row decides all three: the
leverage effect, at +0.0035, -0.0005 and +0.0038 against a ceiling of
exactly 0.00, on an across-seed noise of 0.0769 and a per-seed spread of
0.029 at ten seeds, with between five and seven of the ten seeds above
the ceiling in every arm. Those three arms span 0.0043, a twentieth of
the row's own noise, so ten seeds cannot say which side of a boundary at
zero this model belongs on.

The ceiling is the larger term and it describes the band's derivation.
`REAL_MARKETS_PROVENANCE` records that this band's top was derived at
+0.05 and clamped INWARD to 0.00, because every retrieved source agrees
the effect's sign is negative and a top above zero would certify a
reversed leverage effect as real-market behaviour. The nine non-crisis
reference windows run -0.113 to +0.014, and the single positive reading
is the 2020-21 meme-stock year. So the clamp moves the boundary by 0.05,
eleven times the 0.0043 these arms span, and the clamp decides the
verdict while the model's own level stays far inside it.

The derivation record states that the two inward clamps it needed decide
no current verdict. On this era's arms the leverage clamp decides every
one of them, and each verdict this section reports for that row, in
either direction, is a reading of the clamp.

The thirty-seed distribution and the four-year arm are measured elsewhere,
because neither runs on one machine.

### The cycle hazard's monthly scale

`weibull_hazard` returns `(shape / scale) * pow(months / scale, shape - 1)`,
and every scale in `cycle_hazard_params` is in months: 36 for an expansion,
6 for a peak, 12 for a contraction. A hazard whose scale is in months is a
rate per month, and `check_cycle_transition` compared it against a uniform
once a day, so the cycle ran about thirty times too fast. A full cycle took
2.6 trading years where the same constants read per month give 9.7, and a
252-day run opening at the start of an expansion left it 63 per cent of the
time against 3.

`cycle_hazard_per_month` reads the scale on the clock it was written in.
`months_in_current_phase` advances by 1/30 a day, so the month this model
keeps is 30 days and the divisor is read off the engine's own clock. At
0.0, which is every preset before pt-v18 and what the reference
implementation does, the branch is not taken. At 1.0 the daily probability
is the monthly rate divided by 30 to the last bit.

The conversion is applied after the condition ladder and after the clamp,
because every operand before it is a rate per month: the hazard's own cap
of 0.8, the ladder's additions of 0.1 and 0.15 for inflation, policy and an
inverted curve, and the clamp at 0.3. Converting earlier would leave the
ladder as a daily probability against a base hazard near 0.0004 a day, so
an inverted curve would raise the transition rate by 250 times where it now
triples it. The 9.7 years above assumes this placement. Dividing before the
clamp gives 9.59 instead, and the whole of that difference sits in the two
short phases.

So the 0.3 clamp becomes a cap on a monthly rate and the largest daily
probability is 0.01. On the hazard alone it binds for a peak past month
5.40 and a trough past month 2.57 and nowhere else, since an expansion
reaches it at month 338, a recovery at month 358, and a contraction's
hazard falls with duration. It shapes the mean peak from 183 days to 171
and the mean trough from 159 to 138.

Counted over thirty seeds at 1008 days, the clamp binds on 527 of 2082
peak rolls and 153 of 203 trough rolls on the hazard alone, against none
of either drawn per day, and on none of 18352 expansion or 1495
contraction rolls under either reading. A certified year reaches no trough
at all and records 0 of 2121 rolls clamped.

With the ladder a trough differs, and it differed before this dial
existed. A trough adds 0.1 for a policy rate under 3.0 and 0.05 for
unemployment over 8.0 against a hazard of 0.265 at its two-month minimum,
so the clamp binds on its first eligible roll under either reading, at 203
of 203 read per month and 97 of 97 drawn per day. The clamp was already
doing work in a trough, and what changed is that phases now last long
enough to reach one.

Inside one year the correction is worth nothing. Over thirty seeds at 252
days the paired median is +0.000 with a mean of +0.205, fourteen seeds up,
five down and eleven bit-identical, and the eleven are exactly the eleven
that never left an expansion under the fast clock. The two sets are equal
seed for seed. What moves is the phase: seeds leaving
expansion by day 251 fall from 19 of 30 to 1 of 30, and the mean days in
expansion rise from 226.2 to 250.7.

Beyond a year the clock decides how much of a study sits outside an
expansion, and four years show it. The spread between the best and worst
year's median drift falls from 12.252 points to 5.142 over thirty seeds at
1008 days. What remains is the run's own shape: year one carries the
roster's opening level decaying against the growth term, years two and
three run at +3.6 and +3.3, and year four falls back to +0.6 as the first
contractions arrive.

The phase lengths quoted above are the hazard alone. The condition ladder
adds to it, so each bounds a phase's length from above. The ratio of
thirty is unaffected, since both readings exclude the ladder equally.

**A claim in this section was wrong and is corrected here.** It said a
contraction's four ladder conditions shorten a deep one to 7.7 months
against a mild one's 23. Every contraction condition adds to the hazard,
so the ladder can only shorten a phase, but that arithmetic assumed all
four fire from the fourth month, and the four-year arms measure them
firing late: growth under -2.0 on day 1, the policy rate under 1.0 on day
190 at the median, unemployment over 10.0 on day 239. A spell's count of
fired conditions therefore records how long it has already run, so the
162, 226 and 335 days at one, two and three conditions sort spells by
duration rather than by depth. A deep contraction ended early by its own
ladder was looked for and measured absent. The wrong claim is quoted
rather than deleted, so a reader who met it can find out it was wrong.

Two entry points changed shape. `check_cycle_transition` and
`get_cycle_transition_probability` each take the dial, so a caller states
which reading it wants instead of inheriting one. Every caller outside the
engine passes 0.0, which is the reference implementation's reading, and the
economy parity vectors reproduce bit for bit against it.

### The valuation's neutral rate

`compute_target_pe` compresses a multiple by
`(discount - neutral) * RATE_PE_SENSITIVITY * duration`, so a name sits on
its sector anchor exactly when the discount rate equals the neutral point.
That point was the constant 0.04. The economy opens at a corporate bond
yield of 4.56 per cent and settles at 4.82, and it never visits 4.00, so
every profitable name opened about one per cent below the price the
generator drew for it and the market spent the year unwinding that on a
60-day half-life.

`neutral_discount_rate` is that point, settable, at 0.04 for every preset
before pt-v18 and 0.0456 for pt-v18. The value is read off the process
rather than chosen: the rate that zeroes the day-zero term is the yield
the economy opens at.

The generator is untouched. The multiple
this rate anchors is the same sector anchor the generator draws its
multiples around, so the two stay consistent under any neutral rate and a
roster opens at fair value whenever the engine's discount rate equals it.
The constant is read by no line of the generator's code. Its reconciliation
test now runs at three neutral points and asserts the day-zero mean is
bit-identical across them, which is the claim itself: at a discount rate
equal to the neutral point the rate adjustment is exactly 1.0 whatever that
point is.

The name was promoted from the carried read-only surface rather than added
beside it. `to_pairs` merges that surface with the settable one and sorts,
so a name moving between them leaves every preset's pairs, fingerprint and
coefficient digest untouched wherever its value has not moved. Both
committed preset records are therefore byte for byte as they were, and the
record test passes without re-recording. A second name would have put two
entries for one quantity in every record, with `neutral_discount_rate`
reading 0.04 about an engine using 0.0456.

`tradefloor.fair_value` takes the rate as an optional keyword, absent
meaning the old constant. A caller recomputing a run's fair value passes
that run's own value, because a helper holding the old constant while the
engine moved would disagree with the market it describes and the
disagreement would read as a print residual.

What it is worth, over five seeds at 252 days on the panel roster, paired
on the seed. The index gains +0.965 points a year at the median in the log
convention and +0.965 as a portfolio, on 5 of 5 seeds, in a range of +0.937
to +1.015. The whole of it is the mispricing channel at +0.965, with the
fair value channel at -0.005 and the seeds split. What moves is the level
the market opens at, and the discount path it travels afterwards stays
where it was. The oil price, the phase and the macro path are
bit-identical on every seed.

The day-zero level falls by 0.00968 on all five seeds, identically, because
it is a property of the roster and the valuation and not of the market
seed. A prediction registered beforehand said 0.0100 to 0.0115 and this
misses it low. The reason is structural rather than noise: 0.0107 is the
figure for a name valued on its earnings, and 3 of the 40 names on this
roster are valued on their book, where the multiple and this rate reach
nothing. Scaling by the 92.5 per cent that are on the earnings path
predicts 0.00990, and the remaining 0.00022 is the duration multiplier
varying from name to name.

The certified panel holds at 13 of 14 over seeds 101 to 110, with the
leverage effect the only row out at +0.0014 against a ceiling of exactly
0.00, where the arm without the dial reads +0.0038. That row straddles its
ceiling across every arm in this era and ten seeds cannot settle it. The
panel's own drift row, a portfolio return, reads +2.259 against +1.303.

### The economy's opening state

The economy opened at unemployment 4.00, inflation 2.00 and a corporate
bond yield of 4.56, and its own dynamics reach 2.50, 2.74 and 4.82. So
every certified year was measured on a window in which nothing had
settled, and the travel compressed the multiple one way.

`macro_burn_in_days` advances the economy alone before day zero, at 0 for
every preset before pt-v18 and 755 for pt-v18. The length is measured
rather than round: 755 is the day the last field the valuation reads
enters one stationary standard deviation of its mean and stays there.
Unemployment takes 119 days, inflation 419 and the ten-year 705.

Three things it does deliberately. The draws come from the economy's own
substream, so the market's day-zero draws sit where they did, and a
burn-in consumes economy draws by running the economy. The phase is held
for the burn-in's length, by restoring both the phase and its age whenever
a transition fires; restoring the phase alone leaves the age at zero,
which fires the phase-change shock the next day and lifts growth half a
point above its target for the rest of the run. The clock is reset at the
end, so the year still opens at the start of a phase.

The growth term's base is re-read at the end. `gdp` and `cpi` compound on
all 755 days, so a base left at its pre-burn-in value would open every
valuation about nine per cent above its own earnings.

What it is worth, five seeds at 252 days paired on the seed, against the
neutral rate alone. The fair value channel gains +0.942, on 5 of 5 seeds,
which is the economy sitting still while the year is measured. The whole
arm gains +0.363 points a year at the median.

The two rows do not compose, and the reason is oil. The neutral rate is
exact for a year that opens at 4.56, because every seed opens there. With
the burn-in the economy opens at a corporate yield of 5.236 at the median
over twelve seeds, with a spread of 4.828 to 5.960, because oil still has
no resting point: it opens between its own 35.0 floor and 120.8, at a
standard deviation of 22.7. So no single neutral rate zeroes the day-zero
term on every seed. 0.0482 is the corner an arm with oil pinned at 75.0
reaches, and this engine rests half a point above it.

The residual is named instead of fitted. At 0.0482 the mispricing channel
reads -0.351 on 5 of 5 seeds, which is that unclosed gap measured. The
value that would zero it at the median seed is near 0.0510 and is worth
about 0.7 points more. That value is the median of a distribution, so it
would be a fitted constant, and oil's resting point is what would make it
derivable.

### The buyback yield

Rows so far give back means the model injected and grow the valuation with
the economy's own output. What they leave is the return a real price index
earns above nominal output growth, and the model had no quantity to derive
it from.

`buyback_payout_share` is the share of earnings a company returns as net
buybacks, at 0.0 for every preset before pt-v18 and a third for pt-v18.
Retiring stock makes earnings and book per share grow faster than the
company does, by the buyback yield `payout_share * eps / price`. That yield
is earnings over price, so the term pays more where the multiple is low and
less where it is high.

This is the one CHOSEN constant in the era and it is marked as such. Every
other dial here is derived: a stationarity condition, a symmetric mean, a
unit, a measured transient, the yield the economy opens at. This one states
how US large-cap companies behave, from the filing record where total
shareholder return runs near half of earnings split between dividends and
net buybacks. A reader can check it against that source, which a value
fitted to this engine's own distribution would not allow.

The yield it implies is a check on the share, in that order. The model's
median annual earnings yield is 0.0555, so a third of it is a buyback
yield of 1.85 per cent, and US large-cap net buybacks over 2000 to 2025 run
near 1.5 to 2.0 per cent of market value.

The yield is evaluated at today's price and held over the elapsed time. The
exact factor is the exponential of the payout share times the integral of
the earnings yield, which needs a per-name accumulator and a nineteenth
column in the state hash. Measured against that integral on real price
paths: over 252 days on 200 name-seeds the difference is +0.026 points of
annual index return at the median, and over 1008 days on 120 name-seeds it
is -0.015. The multiple mean-reverts, so today's yield estimates the
period's average at both horizons, and the residual is named here rather
than removed.

A loss-maker neither retires stock nor issues it. A negative earnings yield
would grow the share count, and a company cannot return earnings it does
not have. That clamp carries none of the drift hazard this era keeps
finding in one-sided terms, because `eps` is fixed for a name at
construction, so it selects a fixed share of the roster once rather than
branching on a zero-mean quantity every day. On the panel roster it is 3
names of 40, and their measured lift is -0.05 points against +1.77 for the
index.

What it is worth, five seeds at 252 days paired on the seed: +1.765 points
a year at the median in the log convention and +1.738 as a portfolio, on 5
of 5 seeds, in a range of +1.672 to +2.011. The whole of it is the fair
value channel at +1.771, with the mispricing channel at -0.019. The oil
price, the phase and the macro path are bit-identical on every seed.

The shape is measured as well as the size. Across 185 name-seeds with
positive earnings the rank correlation between a name's lift and its
opening earnings yield is +0.773, and the cheapest quartile by yield gains
+2.543 points against +1.154 for the dearest. The term pays an earnings
yield, which is the property that separates it from a flat premium.

The certified panel reads 14 of 14 over seeds 101 to 110, and its own drift
row, a portfolio return, reads +4.193.

### The sequential base and two misattributed figures

Each step in this era was measured against the branch as it stood when that
step landed. That is the right thing for a changelog, which describes commits,
and the wrong thing for a decomposition, which describes mechanisms: a step
measured against a moving base carries whatever else moved with it.

Two figures above are affected. The burn-in's +0.363 was measured against the
neutral rate as it then stood, at 0.0456, while the burn-in's own commit moved
that rate to 0.0482. Isolated, with the rate held on both sides over thirty
seeds, the burn-in reads -0.028 and the rate step carries the figure. And the
oil rows are worth MORE than they are credited here, because the sequential
measurement charged part of each to whatever landed next.

The burn-in still does what its own falsifier said. The economy after
construction opens at the corner its dynamics reach, at unemployment 2.50
against 4.00. What it does not do is move the index.

### The one-year horizon of every figure above

Six of the era's terms have now been measured at 1008 days as well as 252,
and they do not behave alike. A term working through the mispricing is a
ONE-OFF LEVEL SHIFT, because `s` is a stationary process and a persistent
injection settles at an offset rather than drifting; removing it buys that
offset once. The tilt keeps 0.28 of its one-year worth when annualised over
four and the oil seasonality keeps 0.11.

A term working through fair value compounds: the growth term keeps 0.88. A
term changing the cycle clock is worth exactly nothing inside a certified year
and +1.824 a year over four, which makes it the second largest term at that
horizon having been the smallest at this one.

The buyback yield is not among the six. It is measured at 252 days only, and
a term paying an earnings yield out of a mean-reverting multiple has no reason
to behave like either group without being measured at the longer horizon.

So the era is worth about +18 at a certified year and about +10 annualised
over four, with a different ranking. A reader applying this section to a
multi-year study gets both the size and the order wrong.

### The commit the measurements name

Every figure in the section above was measured on a build of a commit
that is no longer reachable from this branch. The two commits that carry
the growth term and the convention change were pushed, the second was
then amended to rewrap five paragraphs, and the branch was force-pushed,
which orphaned the commit the sweep had already stamped into its output
files.

The tree is unaffected. The amended commit differs from the orphaned one
in CHANGELOG.md prose alone, so the build the numbers came from is the
build this branch carries. What was lost is the ability to resolve the
SHA those files name, and resolving it is the whole use of a citation.

So the SHA to cite for every figure here is this branch's second commit,
and the orphaned one should be read as an earlier spelling of the same
tree. The rule that produced this is worth keeping: a branch whose
commits are stamped into measurement output is a branch that is never
rewritten, and prose is not an exception to that.

### The index convention

`index_drift_pct` reported the mean across names of the daily log return.
An equal-weight index is a portfolio rebalanced to equal weights every
day, so its daily return is the mean of the SIMPLE returns, and the row
now reports that. The two are different quantities and the row is graded,
when a band for it exists, against a published index return, which is a
portfolio return.

The decompositions keep the log convention, and they have to. Log returns
are additive across time and across the terms of an identity, so a
contribution table that sums to a move can be written in them and cannot be
written in a portfolio return. Every attribution this engine reports is in
log returns, and so is every figure in the sections above.

The two differ by half the cross-sectional variance of the daily returns,
which is positive wherever the names disperse at all. On the panel roster
at 252 days it was measured at 1.910 points a year with a standard
deviation of 0.190 over eight seeds, so a figure quoted without its
convention is wrong by about two points of annual index level. A test
rebuilds the portfolio from the bars, compounding a notional level day by
day, and asserts the row is its annualised log growth; a second assertion
puts the gap against half the cross-sectional variance, so the difference
is the term it should be rather than an error in either.

Both conventions are named wherever a figure appears: in the row's own
docstring, in this file's sections above, and in the reason
`facts.REPORTING_ONLY` carries and `facts.report` prints beside the
number.

### The protocol behind every figure

Two seeds decide a run, and every figure in the sections above was
measured with one of them held. The market seed drives every draw the
engine takes; the universe seed decides the roster it takes them against.
Each arm above varied the market seed over 1 to 30 on `Universe.random(40,
seed=111)` held fixed.

That roster opens 0.78 of a population standard deviation above fair
value, so its LEVEL carries a draw as well as a model: one build reads
-8.603 on it against +3.989 and +7.050 on rosters 204 and 209. Those three
across-roster figures come from the era's roster sweep rather than from
any arm here, and the design note carries them with the roster's +0.038
mean log deviation, the population mean of -0.002 and the across-roster
standard deviation of 0.052 that the 0.78 is computed from.

A paired difference between two arms on the held roster is a property of
the model, because the roster's own draw is common to both and cancels. A
level is a property of that roster, and a level that has to describe the
model is measured by varying the universe seed instead.

How much that costs is measured. A roster sweep puts roster 111 at 1.12
standard deviations dearer than the population at the open, and index
drift moves at about minus a hundred points per unit of opening
mispricing, so this roster carries a handicap near six points a year.
Across a hundred rosters the preset this branch started from reads a
portfolio median of +1.55 a year with 65 of 101 rosters above zero, where
roster 111 reads about minus five. So every level in this section is that
roster's and reads about six points worse than the model does, while
every paired recovery is the model's. The design note holds an earlier and
smaller sample that puts the same roster at 0.78 standard deviations, and
the two have not been reconciled.

The paragraph is in the row's docstring as well, since that is where a
reader meets the number.

### The index drift row

`facts.panel_statistics` reports `index_drift_pct`, the annualised drift
of the equal-weight index over the measured window. It is the panel's only
first moment. The other fourteen statistics are shape
measurements, and a market can hold every one of them in band while
losing a fifth of its value in a year: nine are exactly invariant to a
constant drift added to every name because they centre their arguments
before measuring them, and the five built on an absolute return move by
less than a tenth of their own across-seed noise. A test states that,
adding a known drift to a recorded run and asserting the new row moves by
exactly the amount added while no graded row moves by a quarter of its
noise.

It carries no real-market band, so it earns no verdict, cannot pass,
cannot fail, and `envelope.score` refuses it as an unknown statistic. That
is a gap held open on purpose. The fourteen graded bands were each derived
from a real reference panel at this module's own estimators; a first-moment
band would have to be derived from a real index over a matched window, and
that work has not been done here. Shipping a plausible-looking band instead
would grade every future preset against a number nobody measured, which is
the unprovenanced-band defect this module already corrected once. The
reason is carried as data in `facts.REPORTING_ONLY` and printed by
`facts.report` beside the number, rather than retyped into prose that can
drift from it.

Two method choices are worth naming, because each is the difference
between this row and a flattering one. Every name counts, including one
too short-lived for the shape rows, since dropping it is survivorship bias
on exactly the quantity being measured. And a gap in a name's bars is
spanned rather than dropped, so the sum over the window is exact.

### The explanation tree

`Engine.explain(ticker, day)` returns a tree. The root is the day's log
move in the printed price. Its eleven children are the contributions that
make the move up: the nine `truth()` columns, which sum to the day's
change in `mispricing_s`, plus the valuation's own move and the change in
the log distance from the model price to the print. All eleven are
measured rather than left over, so their sum against the move is an
identity the engine can fail.

Under each contribution is the Rust function that computed it, the dials
that function reads, the state it read at the open and the addresses of
the draws it consumed. A contribution that takes no draw of its own has
no draw leaf and the caveats name it.

Every node replays. A fork of the engine as it stood before the day
opened takes the node's logged draw values at their addresses, the day's
own inputs are replayed from the run log, and the contribution is
measured again on that run. `check()` does it for every node and reports
what did not come back, over three claims at once: the eleven sum to the
move, each node reproduces the contribution it sits under, and where the
run recorded the day, the replay reproduces the tape. No formula is
re-implemented in Python, because a replay is the engine running the same
day from the same state under the same draws.

`Engine.keep_explanations(from_day, to_day)` turns the two records on:
the draw log on every stream, and a copy of the engine at each of those
days' opens. The log starts one day early, because the jump a day's
`truth()` table carries was drawn at the close before it. Both records
read and neither writes, so a market with a window open is the market it
would have been without one, and the known-answer digest is the same
digest either way. The cost is one engine copy per kept day, taken
without the recorded tape.

`run_days` and `World.run` open a day through one path, so both fill the
store, and a day an agent traded replays with the flow the agent sent.
The MCP server gains an `explain` tool, which returns the tree and its
caveats and exposes no replay.

### The day ledger

**A run can commit to the state it held at the end of every day.** A
`DayLedger` takes a canonical hash of the engine's state at every close,
and a `RunManifest` written with one carries the Merkle root over those
hashes. `tradefloor.manifest.verify` recomputes k random days from their
committed predecessors and checks each leaf against the root, so checking
k days costs k days of simulation whatever the length of the run.
`Engine.state_hash` covers every field a state snapshot carries, including
the macro chain and the generator positions the market digest leaves out,
and `tradefloor.manifest.state_hash` computes the same digest in Python
from `state_snapshot()`. Nothing about a trajectory moves: the manifest
field is additive under the schema it already had, and `reproduce()`
behaves the same with the field and without it.

### Draw surgery in a world

Four surgeries sit on a world beside its interventions. `point` replaces
one draw, `unfire` stops a day's market jump, `window` re-randomises one
stream over a range of days under a generator derived from the seed, the
stream and a surgery seed, and `transplant` copies another world's draws
of one stream address for address. Each is checked after its day runs:
the draw log must show the patched address drawn on that day, at the site
it was aimed at, with the value that was installed, and a schedule that
moved in between raises rather than reporting a surgery that landed
somewhere else. A delisting moves the schedule as a listing does, because
the jumps stream takes one uniform per active company.

`unfire` says what it did. `Engine.market_jump_intensity` reports the
threshold `apply_jumps` compares its market uniform against, so the
record carries whether the jump could fire and whether the surgery could
stop it. At an intensity of zero the jump cannot fire and the surgery is
a no-op; above one the value the surgery installs is itself under the
threshold, so the jump fires in both arms and the record says the surgery
could not stop it.

### The draw log's range

A second trace widens the log's range in both directions and keeps what
was already recorded, so a caller tracing a window on top of an earlier
trace loses nothing.

### Draw addressing and the patching layer

A draw's address is its stream, whether it was a uniform or a normal, and
how many draws of that kind the stream had taken. An overlay substitutes
a value at an address without skipping the generator step, so every
address after it keeps its value and the draw counts are identical with
and without one. A log records what each stream delivered, with the day
and the call site, and `Engine.market_day_layout` maps a day and a company
to the market normals it drew.

The day a draw carries is stamped at the open it belongs to. Opening a day
pushes its mark and takes its endogenous news draws, so a day stamped
after the open left one run carrying two numbers: a three-day run numbered
from 100 logged five streams on 100, 101 and 102 and the news stream and
the marks on 0, 1 and 2, and the layout of day 100 resolved to nothing.

`run_days` numbers from the engine's own day counter unless told
otherwise, so a second call continues the first instead of repeating its
numbers. A caller that wants the old behaviour passes `first_day=0`. This
moves the day column of a recorded second run, from 0 and 1 to 2 and 3.

The state hash covers the two snapshot fields this adds, the per-stream
draw counts and the table of substitutions, in the order the snapshot
carries them. Both decide what the engine draws next, so two states
alike in every column and differing by one installed substitution
diverge from that point, and a commitment that skipped the table would
call them one state. A ledger written before this change carries leaves
computed without them, and a leaf written after it hashes to a different
value for the same market.

The market schedule follows the active roster. At ten names and eight
ticks a day the stream takes 584 draws, 73 a tick, and 536 the day after
a delisting, with the settlement taking four uniforms per active name per
tick throughout.

A restore drops the day marks, which described the run it replaced. The
log costs 32 bytes a record, pinned beside the type: at 60 names and 390
ticks the market stream takes 145,470 draws a day, 4.7 MB a day and 1.17
GB over a year, and its time cost did not resolve above the noise of a
shared machine.

### The measured cost

On `Universe.random(8, seed=99)`, seed 42, twelve days at 30 ticks a day,
verifying k days runs k days of ticks and no more, for k of 1, 3 and 12.
The whole run is 360 ticks, so a four-day verification is a third of what
replaying it costs. A ledger written without the states reaches day d by
running to it, so a sample costs the sum of d plus one over the days it
drew, which the verify seed decides. `Verification` reports the days, the
day-runs and which of the two costs was paid.

### The ledger size

The states sit in the ledger, beside the manifest rather than inside it.
On `Universe.random(40, seed=7)`, seed 42, 252 days at 30 ticks a day with
`record=False`, the ledger writes 4.88 MB with the states and 16.9 kB
without them, next to a 61.8 kB manifest. A manifest is meant to be read,
so it carries the root, the count and the hash version.

### The per-name volume array and a changed roster

`tradefloor.manifest.state_hash` hashes each per-slot array at the width
the snapshot carries and refuses a snapshot whose arrays disagree with the
roster. `volume_idio` was sized at construction and was the one per-slot
array `add_company` and `remove_company` left alone, so a snapshot taken
after a listing or a delisting was refused and a run whose roster changed
could not be checked by the Python side. The resize landed in this same
release, so such a snapshot is accepted now, the Python side checks the
run, and its hash agrees with `Engine.state_hash` in Rust.

No price depends on the width. Every shipped preset holds
`volume_idio_sigma` and `volume_idio_persistence` at 0.0, so every value
in the array is exactly 0.0. The test here reads the widths off the
snapshot rather than pinning them, so it passed through the resize
unchanged.

### The session flag at a close

`run_session(close_at_end=True)` leaves the binding's session flag set
where `close_market()` clears it, so the two spellings of one close
produce different leaves for the same market. The columns, the macro
chain, the generators and the draw count are identical across them, which
is why nothing saw the flag until a leaf covered it. The flag is left
where it is: clearing it would change the trajectory of a run that calls
`run_session` twice without opening a market between them.

### The per-name volume states

**The per-name volume states follow the roster.** `volume_idio` holds one
state per company and is positional against the roster, alongside the four
per-slot arrays `add_company` and `remove_company` already carried. It was
in neither, so its width stayed at whatever the engine was constructed
with. A listing left the new company without a slot of its own, a delisting
left every survivor reading its old neighbour's state, and the per-day draw
count from the volume-idio stream followed the stale width.

This reaches the volume-idio generator position, and the state snapshot, of
any run that lists or delists an instrument. Such a run draws once per
company per day from the mutation onward, so its position on every later
day differs from the position the same run reached in 0.6.2, and its
snapshot records the array at the roster's width.

The change reaches nothing else. All sixteen shipped presets hold
`volume_idio_sigma` and `volume_idio_persistence` at 0.0, so every state
stays exactly 0.0 and no shipped price path moves. The known-answer digest
holds at KAT 13. A run with a fixed roster agrees with 0.6.2 on its prices,
its snapshot and all seven generator positions.

**A checkpoint of a roster-changing run saved before this will not
restore.** It carries the array at the construction width, which its own
roster disagrees with. `restore_state` refuses it, and the error names both
widths and issue #148. Reproduce such a run from its seed and its order log
to get a snapshot at the roster's width.

A run whose roster changes can now be checked day by day. The ledger's
per-day hash reads each per-slot array at the width the snapshot carries,
so while `volume_idio` kept its construction width the Python twin refused
every snapshot taken after a listing or a delisting. Measured on `c85ee28`,
which carries the ledger without this fix: the twin raises on the first
snapshot after a listing, saying the column carries 64 bytes where the
roster needs 72. On this branch the twin agrees with the engine through a
listing and a delisting, and the sampled verifier checks a nine-day run
across both.

### The measured comparison

Two builds ran the same three runs on `Universe.random(8, seed=99)` at seed
42 under pt-v16, one at `f47c149` and one with the fix. Digests here are
`tradefloor.manifest.market_digest`, which the package ships, so a reader
can recompute them. The fixed-roster run of three days held every field,
including its market digest of
`f12c3ff678c769867bec02bbd44882f8fdf5c3273fde7dd41f80d8d6266be0e3`, its
whole state snapshot and all seven generator positions.

The roster-changing run listed one instrument after day one and delisted
index 0 after day two. Its market digest held at
`37b5a9e719764f4b6df2b8d85291d0ce6f326146d838bd28a8d5a9b6734cdb78`, and its
`draws_consumed` count, which totals the market, economy and external
streams and does not reach the volume-idio stream, held at 73,739. Four
fields moved: the volume-idio generator position, the snapshot digest that
carries it, the array width after the listing, which went from 8 to 9, and
the survivors' states after the delisting under a model with
`volume_idio_sigma` at 0.4.

That last arm is one no shipped preset reaches. At sigma 0.0 every slot
holds exactly 0.0, so a survivor reading its neighbour's slot reads the
same number and the defect has no visible consequence. The test that states
the claim builds its own `ModelParams` in the test, so this work adds no
preset and no dial.

### The draw schedule

`update_volume_idio` draws once per slot at every close, before the check
that skips the write at zero coefficients. The count is therefore the
array's width, which from this release is the roster's width. A run that
never mutates its roster takes the count it always took, because the
constructor already sized the array to the roster.

The volume-idio stream is derived from the root seed alone, so its position
after a run is a function of the seed and the draw count. The tests rest on
that. Eight names for three days, twelve for two and twenty-four for one
all reach one position, and the roster-changing run reaches the position of
a twenty-five-name run of a single day. The pre-fix count appears in the
tests as a fixed-roster run of the construction width, so no digest is
copied into an assertion.

### The stale checkpoints

`set_volume_idio` refused a width its roster disagreed with before this
change, and that refusal is kept. A pad or a truncation would attach each
state to whichever company now sits at that index, and the restored market
would continue plausibly under states belonging to other names. The error
now names the width the snapshot carries, the width the roster holds and
issue #148, so a reader meets the explanation where the failure happens.

That guard is the boundary of the restore. Everything `restore_state`
writes before it takes the snapshot's value, and everything it writes after
keeps the engine's own, because the error propagates out of the guard and
the later writes are attempted and never reached. An engine that has caught
this error holds one run's market beside another run's macro state, so drop
it rather than running it on.

### Noise attribution

`tradefloor.noise.attribute` forks one arm per draw from a common state,
installs one patch, runs the same days with the same agent, and reports
the difference. Event streams are attributed one logged draw at a time
and the market stream by day aggregate, where a common shift of delta
over the square root of the tick count moves a day's sum by delta
standard deviations of that sum. Every arm's draw positions are compared
against the control's on all seven streams, and the result is a caveat
either way.

The rows are single-draw differences through a market with feedback, so
they do not decompose the target. One more arm installs every changing
patch at once and the result carries the joint move and the residual
between it and the sum of the rows, with a caveat that claims no total.

An event lands at its day's close and is first seen at the next open, so
the default horizon reaches one day past the window whenever an event
stream is attributed, and a stream whose rows are all zero says which of
the target's day or the horizon stopped the measurement short. A column
target is read at the day it names rather than wherever the arms stopped.

### The amplification report

`tools/calibration/amplification.py` compares two presets draw for draw
and names the gain per site. The verdict names the gain first and adds a
mechanism reading only where the correlation supports one, with the row
count, the contributing count and a standard error beside it, and the
three cut-offs printed as the conventions they are.

### Implied draws and the shadow run

For each real trading day, `tools/shadow/shadow.py` finds the day
aggregates under which the engine reproduces the day's observed closes,
feeds them in and walks the engine along the real path. The estimate is
the maximum a posteriori vector per day, by Levenberg-Marquardt on the
forward map, and the report says so: the series is shrunk by the prior on
an under-determined system, so the run measures the estimator's own null
on days the engine generated from a standard normal and compares against
that rather than against the prior's.

The sensitivity column is a finite difference taken fresh at the accepted
solution, because the optimiser's carried Jacobian is updated by secant
between refreshes and differed from a fresh one by a factor of nine on one
day of four. The binding clamp verdict reads the same fresh column.

The greedy jump step recovers a downward market jump and not an upward
one: the jump's mean is negative, so an upward jump needs a normal whose
prior the likelihood cannot repay. Measured on planted jumps, every
downward jump from -85 to -208 basis points was recovered and no upward
jump at any size to +112, and the two fired-count rows carry that
envelope.

A run writes its per-day solutions beside its report, so `--render`
regenerates the report on corrected code without solving again, and a
resumed run carries its whole record through the checkpoint rather than
only the prices and the stream positions. A render that recomputes a
column leaves the recomputed run beside the report too, so a reader who
wants the column rather than its median does not pay the 38 minutes
again. The window a fetch asks for is midnight UTC on the dates it names,
so the url is a function of the date and not of the machine's zone: a box
in UTC and a machine four hours west asked for windows four hours apart
and one close of 25,914 came back 1.13e-06 apart.

### The mechanism language

`tools/mechanism` holds a declarative specification of one mechanism: its
dials with defaults, the state it reads and writes, the stream it draws
from, and a body. A checker types every expression by its draw effect and
refuses a count that depends on a dial or on state, requires equal effect
on both branches of a conditional and proposes draw hoisting where they
differ, and proves the body inert at its defaults by evaluating it with
uniforms as symbols. Anything it cannot decide is a failure to prove; it
assumes only that a decided zero absorbs a multiply, because adding zero
is the identity everywhere except on a field holding negative zero.

An emitter turns a checked mechanism into Rust that uses only the `mathx`
surface, keeps source order, parenthesises every compound operand, never
emits `mul_add` and pins recorded constants to their bits, and refuses a
mechanism the prover rejected. The market and company jump mechanism is
re-expressed and the body of `Engine::apply_jumps` is generated from it,
with the known-answer digest as the proof that the emitted Rust is the
shipped mechanism. The specification's digest covers what the emitter
reads and leaves out prose it does not, and every declared dose is the
value a build has.

Preset records gain a mechanism set beside the untouched fingerprint: the
specification digest, the stream and the doses the preset runs.

### The prints table

**Every print says what it was made of.** `Engine.prints()` is a table
beside `bars` and `truth`, one row per instrument per tick: the print, the
model price behind it, and the two log distances between them. `shock` is
the distance from the last print to the model price, `absorbed` is the
distance from there to the tape, and the two sum to the print's own move.

**A depth counterfactual measures liquidity's share.**
`Engine.settle_depth_counterfactual(True)` settles every open tick a second
time against every resting level, under the same four uniforms and from the
same book state, and adds `unbounded_print` and `liquidity_share` to that
table. It takes no draw and its fills reach no company field, so the market
and the known-answer digest are the same with it on. A run takes three to
four times as long with it on, so it stays off until a caller asks for it.

### The depth bound

`settle_price_through_book` quotes only the levels a tick's flow can reach:
`min(BOOK_LEVELS, max(2, ceil(tick_volume / level_size) + 1))`, computed
before any draw. Quoting all ten was measured at roughly four times the
settlement cost for depth ordinary flow never touches. `SettleOptions`
gains `depth_multiplier`, read at that one site and nowhere else. The four
settlement uniforms, `fair_value` and `buy_fraction` are all decided
without it, so the same tick settled twice at two multipliers is a
controlled comparison rather than two markets.

At the shipped `1.0` the bound is returned untouched rather than multiplied
by one, so the change is a no-op a reader can check by looking. The
counterfactual runs at `f64::INFINITY`, which lifts the bound to every
level the maker quotes.

The second settlement runs inside the tick, on its own book, between the
real settlement and the maker-inventory carry, so it sees the state the
real one saw. It is served the four uniforms the real settlement was
served, rewound, so the stream position and `draws_by_stream` hold at the
values they had. It is skipped on the recorded-stream replay path, where
settlement draws from the caller's source and there is no buffer to rewind.

### The absorption column and the share

`absorbed` is measured against the printed tape, so it holds the second
circuit breaker as well as the book. On a halted name the breaker is what
absorbed the shock, and booking it to the book would be the more flattering
of two wrong answers.

`liquidity_share` is `log(print / unbounded_print)` over the print's own log
move. It comes out NEGATIVE on most rows that carry one. The depth bound
truncates a walk: an order that exhausts a shallow book stops there, while
against every resting level it keeps filling and prints further from where
it started. So the real print sits between the last print and the unbounded
print. The unbounded book's move is `1 - share` times the printed move, so
a share of -1 says the deeper book would have moved the price twice as far,
and nothing bounds the ratio by one. Measured over three days of twelve
names, 1,409 of the 1,516 rows where the bound moved a print are negative.

The share is exactly zero where the two prints coincide, which covers every
tick that did not settle, and NaN where the print did not move and the
deeper book would have moved it. Dividing anyway would put an infinity in
the column, and one infinity turns every mean taken over it into an
infinity too; that case was measured at 7 rows in 14,040.

The counterfactual prints one tick from the real state. It cannot say what
a deeper book would have done to the next tick, because the maker inventory
it would have left is discarded and the tick after this one is the one that
actually ran.

### The breaker's own column

`absorbed` is measured to the printed price, so it carries the second
circuit breaker as well as the book. `clamp` is the breaker's own part and
`absorbed - clamp` is the book's.

The two cancel, so one column could not carry both. Measured over three
stressed runs of eight names, the book and the breaker pull opposite
ways on every clamped print without exception, and on 90 of 146, 22 of 41
and 22 of 37 they cancel to the last bit. `absorbed` then reads exactly 0.0
on a name the breaker had just moved 513 basis points, which is the same
value it takes on a tick that never settled at all. Where it is non-zero the
clamp is a median 54% to 111% of it, and up to 26.8 times it.

`shock + absorbed` is still the print's own log move, so nothing that read
the two-term split has to change. The three-term form is
`shock + (absorbed - clamp) + clamp`, measured to a worst error of 2.91e-16
over 9,504 rows.

### One metadata key on the prints schema

The table carries a single `caveat` entry, computed from the state the
caller is in. `arrow::Schema::metadata` is a `HashMap` and the IPC writer
serialises it in that map's iteration order, which `RandomState` reseeds per
map, so three keys produced two different digests for one table inside a
single process. The field's type belongs to `arrow`, so nothing on this side
can supply a hasher; one entry has no order to vary. The two keys that went
were both derivable from the schema, and a consumer asking whether the depth
counterfactual ran should read the column list, which is the more reliable
answer.

A day whose sessions disagreed about the counterfactual gets a third caveat
of its own. Its columns are shorter than the day, so both are dropped rather
than served with a gap, and the caveat names that case instead of telling
the caller to set an option they already set.

### The reading in the liquidity-crisis example

`examples/experiments/liquidity-crisis` runs both arms with the
counterfactual on and reports what the book paid for. `market.liquidity` at
40% is a claim about depth, and the column reads it back off the tape. On
the last day of the post-fork window, flow reached the end of the quoted
depth on 0.76% of control prints and 2.04% of crisis prints, at the same
median share of -1.002 in both, and the mean distance from the model price
to the print was 23.3 and 34.7 basis points. The crisis changes how often
the book runs out rather than how far a print goes when it does. The arms
are the same arms, and their exposure numbers are unchanged.

### The browser build

`tools/wasm/build.sh` and `check.mjs` still built and checked against
`pretium.wasm` and `pretium.js` after 27223f2 renamed the crate to
`tradefloor`, so the wasm32 build failed outright: `wasm-bindgen` had
nothing at the path it was told to read. Fixed to `tradefloor.wasm`
and `tradefloor.js` in both files.

`check.mjs`'s one check, comparing the browser build's
`fixed_simulation_digest` against the native one, is otherwise
unchanged, and passes again now that the build reaches it.

### The phase table's two dials

`gdp_growth_range` is declared for all five phases and read at two sites,
both of which took `(lo + hi) / 2.0`, so the declared width did nothing.
`phase_target_range_draw` draws the target once on phase entry, uniformly
over the range the table already states, and holds it for the phase. Over
thirty seeds at a hundred years it widens the depth distribution without
moving its median. A uniform draw over (-3.0, 0.0) has the midpoint as its
mean, so the median was expected to hold: it moves 0.06, and episodes past
a three per cent fall go from 20 to 34 of about 450.

Both dials are 0.0 on every preset, pt-v18 included. Four items are
landing dials into one preset and each is measured alone, so a preset
assembled by turning them on one at a time has no arm that sees the pair
terms. This item is the evidence for that rather than an exception to it,
as the last paragraph here shows.

`trough_growth_floor` moves the trough's range floor from -1.0 to 0.0. It
stays in the surface rather than being deleted, because its measurement is
why the next change is known.

It was built to close the nine points between the engine's two frequency
rulers, the share of days in a contraction against the share with output
falling, where the real economy's two rulers agree to about one point. It
closes 1.52. A target is reached only if the phase lasts long enough to
approach it, and growth enters a trough near -3.0 after a contraction and
that phase's own -0.5 entry shock, then reverts by `gap * 0.12` a month.
Under the shipped range it never crosses zero; at 1.0 it crosses at month
11 or 12; a trough runs 2 to 6 months. So the binding constraint is the
reversion rate measured against the phase length, and the declared range
is beside the point.

The two do not compose. Each improves the model's depth spread alone and
together they make it worse than neither, because the pair eliminates
shallow recessions: the mildest episode goes from 0.29 per cent to 0.61,
and a distribution with no mild episodes cannot reach the 9.95 to 1 span
between the mildest and deepest post-1980 recession however deep its
worst gets.

### Two widenings re-date stored artefacts

NOT ON DEV YET. Both changes below sit on branches, so this section
describes what will be true if they land and carries no entry above the
marker until they do. It is written now because the measurements are
fresh.

`EconomyState` gains `phase_gdp_target`, the growth target a phase pulls
toward, held for the phase. `Engine.state_snapshot` separately widens in
three places: the generator array from 21 numbers to 24, the draw counts
from 14 to 16, and each name's attribution from nine values to ten. The
truth table gains an `overnight` column, which the schema records and
every hash ignores. Both enter `Engine::state_hash`, so every
recorded state hash changes value on every trajectory, the default preset
included, and `manifest.py` builds each ledger leaf from the same
snapshot, so every leaf changes and the root with it.

What a stored copy does depends on which artefact it is. A stored hash,
leaf or root compares unequal to a re-run and says nothing, which is the
case to plan for. An old snapshot put through `manifest.py` is refused
loudly and told what is missing, by width for the generator, the counts
and the attribution, and by name for the economy key. An old snapshot
restored into the engine is accepted, by the restore's stream ladder:
every stream added since the split restores from the snapshot when the
array is long enough to hold it and otherwise keeps the position this
engine derived from its seed, at 12 numbers for jumps, 15 for volume, 18
for news, 21 for per-name volume and now 24 for overnight. So the eighth
generator takes its seed-derived position, the counts are padded from
that same position, and a nine-wide attribution restores with the tenth
slot at zero.

A missing economy key behaves differently and worse. `econ_get!` reads
each field with an optional lookup, so a key the dict does not carry is
skipped in silence: a snapshot written before this release restores with
`phase_gdp_target` holding the midpoint the engine constructed, in place
of the value the run had. Nothing is raised and nothing is logged. At
the dials' zero nothing reads the field, so no shipped preset is
affected. That is issue #184, open and undecided.

Neither moves the three known-answer digests, measured on both branches
rather than argued, on four clean builds for the snapshot widening and on
the gate for the state field. That is a property of what those digests
cover rather than of these changes: the simulation digest covers a
trajectory and the metadata digest covers the nine reported coefficients,
and neither reads
the snapshot's layout. So a green determinism gate is not evidence that a
stored artefact survives, and two independent widenings landing in one
release is what made the gap visible.


## 0.6.2

**A scenario reaches the agent.** `market.liquidity` is the one scenario
lever that touches execution, and the figure an agent read was built once
and never re-read. A depth shock thinned the book while the volume the
agent saw, and the order cap it was clipped against, stayed at their
pre-crisis values. `World.run` and `evaluate` now re-read the column each
day a scenario fires.

**A bad answer no longer ends a run.** `World(on_refusal="skip")` records
an unusable agent response, trades nothing that step, and carries on,
counting it apart from the market-side `refused`. A recording that cannot
answer raises `ReplayMiss` and still stops the run.

**A dead live run keeps what it paid for.** Every adapter takes `prior=`, a
recording consulted before the provider, with a mandate guard and a
replayed-versus-called count.

**The agent's own noise floor is measurable.** `resample()` asks one
recorded decision N times per arm and reports the within-arm spread beside
the between-arm gap, refusing when the two arms' inputs differ beyond the
intervention.

**An exact roster reaches EDGAR, and a large universe reaches an agent.**
`fetch(ciks=)` returns those filers and no others, accounting for every
request. `observe(detail=)` renders a chosen few in full and the rest as
compact rows.

**Saved files are the same bytes everywhere.** `Snapshot.save`,
`Transcript.save` and `Survey.save` write bytes rather than text mode,
which emitted CRLF on Windows.

<!-- release-note-ends -->

### The file digest and the content digest

`Snapshot.hash` is computed over canonical JSON and was always portable.
That is the right definition and it does not change here. It is also not
the thing a reader reaches for when checking that two people hold the same
file: that is `sha256` over the bytes, and the library was making it a
property of the operating system.

The failure it caused, in full. An experiment saved a snapshot, recorded
`sha256` of the file in its published results, and shipped a validator that
compared the two. Everything passed. A clone of the same commit into a
clean directory produced a different digest:

```
edgar-2026-08-31.json   0b9f6bf946d8663d...   Windows working tree
                        959783efb512c335...   fresh clone, same commit
```

`.gitattributes` sets `* text=auto eol=lf`, so git normalised the 5,450
CRLF pairs on the way in and never put them back. The working tree and
every clone of it held different bytes, the published digest described the
working tree, and the validator compared the file against itself.

### Reading

A recording costs API calls to make, and every recording a Windows user
already holds carries CRLF. `Snapshot.load`, `Transcript.load` and
`Survey.load` are unchanged and still read them, so this fixes a
portability bug without creating a data-loss one.

### The guard

`tests/test_portable_writes.py` exercises each writer and then scans the
package source for a text-mode write anywhere, because four savers checked
one at a time leaves the fifth unguarded, and the fifth is where this came
from. On Linux every one of them passes trivially, which is how the
existing suite stayed green through the bug.

### The exact roster

`limit` with `rank_by` answers "the largest N filers", and an experiment
whose universe was decided elsewhere asks a different question. The two have
different failure modes: a ranked fetch returning 98 of 100 is still a ranked
universe, and an exact fetch returning 498 of 500 has lost two members, which
is the finding. So `ciks=` accounts for every request. A filer with no
diluted EPS, no share count, no submissions record, no listed ticker or no
sector mapping lands in `Snapshot.excluded` under its own reason, and
`notes["requested_ciks"]` carries the request so membership is checkable from
the file alone.

`limit` and `rank_by` grew a `None` default so that passing one beside a
roster could be refused. Resolving to the same 100 and `"equity"` as before,
so every released call returns the snapshot it returned.

### The large universe

Nine lines an asset reads well for four names and buries the question at four
hundred. The split is a rendering decision and not a narrowing: the allowlist
gains no field, the sector summary is arithmetic over the asset rows, and the
sealed-engine proxy and the hidden-value scan in `tests/test_finrobot.py` now
run over the large rendering as well as the small one.

The panel belongs to the experiment, so it travels in `state()` and the fork
agreement reads it. Two arms shown different names would be answering
different questions, and the price history, the last decision and the cadence
would all match while that went unrecorded.

### The dependency ceilings

`pyautogen<0.11` resolves to the AutoGen 0.4 rewrite, which installs
`autogen-agentchat` and `autogen-core` and provides no `autogen` module, so
`finrobot.functional.rag` fails on `No module named 'autogen'` before
`SingleAssistant` is reached. The rewrite starts at 0.3, so that is the
ceiling. `anthropic<2.0` admitted the 1.0 SDK, which removed
`anthropic.types.Completion` that autogen 0.2.35's client imports.

One consequence worth stating, because it decides which model a study
can use. `pyautogen` 0.2.35 sends `temperature` on every request: unlike
`top_k`, `top_p` and `stop_sequences`, which it drops when unset, the
parameter is non-nullable and defaults to 1.0. Claude Opus 5 and Sonnet 5
have deprecated it, and answer

```
400 invalid_request_error: `temperature` is deprecated for this model.
```

to any explicit value. They run through FinRobot at the default of 1.0.
A reproducible study wants temperature 0, and temperature 0 is the one
setting those models refuse, so every recorded run in this repository uses
`claude-sonnet-4-5-20250929`. Measured 2026-09-01 against the live API.

### The recording check

`tests/test_integrations.py` parsed every response in every committed
recording and read a failure as a corrupted file. `parse` is strict on
purpose, so a long enough recording of a real model contains output it
refuses, and the check forbade committing an honest one. It now compares the
number of refused responses against a count the recording declares in its
meta. An absent count means zero, so every fixture committed before this is
unchanged.

### The cost

`liquidity_crisis` takes quoted depth to 40%. Measured on
`Universe.random(6, seed=11)`, forked, with the scenario on one arm:

```
engine avg_volume column   543,983  ->  217,593     exactly x0.40
what the agent was shown   543,983  ->  543,983     unchanged
participation cap           27,199  ->   27,199     unchanged
order actually permitted    27,199  ->   27,199     unchanged
```

The agent asked for 60,000 shares in both arms and was allowed the same
27,199 in a book holding 40% of the ladder. The clip exists to stop an order
the market cannot absorb. It was sized against a market that no longer
existed. The agent never learned the order was unrealistic, because the only
signal was a worse fill.

`Observation.book()` on the same object DID show the thinned ladder, so the
observation disagreed with itself: one accessor in the crisis, one in the
market before it.

`liquidity_crisis.yml` says an evaluation reading only the price series will
score an agent as though it traded for free. The harness was doing a version
of that.

### The re-read

`World.run` re-reads `avg_volume` at the top of each day, straight after
`Scenario.apply`. That is the earliest point at which the day's value is
known, and once a day is sufficient because nothing in the engine writes the
column. `evaluate` does the same, guarded on a scenario being present: with
none there is nothing to move it, and a daily column copy through every
ordinary run would be work nobody asked for.

The engine's column starts equal to the instrument list, so with no scenario
in play the re-read returns exactly the value the old code held.
`tests/test_observed_depth.py` pins that, alongside the four cases that fail
without the fix.

### The two sites

Both `World.run` and `harness.evaluate`, three lines apart in different
files. `_run_untraded` builds no Observation and needed nothing.

### The case for the library

`compare` reports one trajectory per arm, which is the whole answer for a
deterministic policy and half of one for a language model. The agent is the
only stochastic component left in an otherwise bit-identical experiment, and
a single pair of trajectories cannot separate "the agent responded to the
intervention" from "the agent answered the same question two ways". Every
study running an LLM agent has to hand-roll the same paired resampling, and
none of them did.

A small N suffices here only because of the determinism, so the library
that provides the determinism should provide the measurement that cashes it
in.
Everything except the agent has already been eliminated by construction:
`agree()` verifies the whole engine state at the fork, and the two arms'
inputs at the first post-fork decision differ only in the intervened fields.
Outside this environment the same question would need to separate agent
variance from market noise, path dependence and different starting states,
with no counterfactual available at all.

### The measurement it exists to prevent

Live, both arms at temperature 0. At the first post-fork decision the two
prompts differed in 2 lines of 376, `federal_funds_rate` and
`corporate_bond_yield`, with every price, position and return byte-identical.
The recorded trajectories then diverged, readably:

- control: "Deploying excess cash into quality positions: buying IBM's dip"
- +200bps: "Reducing exposure to IBM after its sharp 4.2% single-day
  decline ... to manage downside risk"

Resampling those two exact prompts eight times each:

| arm | distinct answers in 8 | modal share | net (buys - sells) |
|---|---:|---:|---:|
| control | 4 | 62% | 0.62 +/- 0.99 |
| +200bps | 1 | 100% | 0.00 +/- 0.00 |

The between-arm gap of 0.62 sits inside control's own within-arm standard
deviation of 0.99. The recorded split was one of control's four available
answers. The study around it passed 71 publication checks.

The same numbers carry a second reading the feature reports on purpose. One
distinct answer in eight calls against four is a difference in decision
STABILITY rather than in direction. `compare` cannot see it. It is
observable at all only because the input was byte-identical eight times.

### The refusals

Inputs that differ beyond the intervention. A controlled resample needs
two arms answering one question, so a difference the intervention cannot
account for is refused and the error names the fields that moved. This is for the FIRST post-fork decision; by the second
the market has already answered the intervention and every line differs.

A zero-variance arm reports a standard deviation of 0 and a separation of
`None`. A ratio over zero is undefined rather than large, and `inf` printed
in a published table reads as an overwhelming result.

Refusals are counted, never dropped. An agent that returns unusable output
on three of twenty calls is a finding, and sampling until twenty parse would
hide it. Exactly N calls are made per arm.

No p-value. The gap is reported in units of the noise floor and the reader
judges; a significance test would imply an inference model nobody has
argued for here.

### The re-ask hook and the record

`FrameworkAdapter.reask(entry)` performs one live interaction from a record
entry and changes no adapter state: no price appended to the history, no row
added to the record, no write to the recorder. A resample happens after the
run, and the adapter's state belongs to the run, so all five adapters
implement it under a contract check that asserts the state is untouched.

`agent.record` entries gain `payload`. The record's own docstring says it
carries the whole chain, "observation to input to response to validated
action to order", and it began at the rendered input -- so nothing joined a
decision back to what the agent was shown, and an adapter that builds its
framework input from the payload rather than from text had nothing to
re-ask.


### The refusal policy

`World.run` called the agent with no guard, so a `DecisionError` from
`act` went out past the trace, past the checkpoint and past every artifact
the caller was about to write. The adapter layer documented the opposite:
"the caller decides whether that ends the run or costs the agent a step".
The caller is `World.run`, and the choice did not exist.

Measured on a live pilot: 24 names, 60 planned decisions, and on call 36 a
per-action `rationale` field. `parse` is right to refuse it -- dropping an
unknown field executes a trade the agent conditioned on something it never
got -- and 35 recorded interactions, 20 simulated days of shared history
and both arms of a fork went with it, at a malformed rate of 1 in 35. A run
long enough to be interesting is a run long enough to hit that.

An agent that returns unusable output is an agent behaving badly, and
behaving badly is a measurement. It belongs beside `refused` in the trace
rather than in a traceback.

`refused` and `unusable_responses` are two columns and are never summed. A
market that rejected an order and an agent that could not format an answer
are different failures with different remedies, and one column covering
both would make an unusable agent read as an illiquid market.
`Comparison.ROWS` carries both, because two arms with different refusal
counts are not comparable on turnover without the reader being told.

What this does not do: retry. A second attempt at the same question is a
second agent, and the experiment would then be measuring the retry policy.
`parse` is unchanged and stays strict.

### The exempt refusal

`replay_response` raises `DecisionError` when a recording has no answer for
an input, so a blanket skip turns a transcript covering nothing into an
agent that refused everything -- and the run then completes, writes its
artifacts and publishes that. Measured while building a study against this:
two arms replayed against a transcript covering neither, reported twenty
refusals each, and produced an empty series two hundred lines later.

So a missing entry and a recorded null both raise `ReplayMiss`, and
`World._ask` re-raises it while skipping everything else. A model that
answered badly is a fact about the agent; a recording that does not cover
the question is a fact about the experiment, and the two have opposite
remedies.

`ReplayMiss` subclasses `DecisionError`, so every caller written to catch
one and charge the agent a step keeps catching it. Only the skip policy
treats it differently.

### Resuming a recording

A refusal policy does not survive a rate limit, a dropped connection or a
keyboard interrupt. The recorder is written by the caller at the end, so a
run that died had paid for N calls and kept none of them in a form the next
run could use, and the second attempt re-asked every question it already
had an answer to.

`prior=` is consulted before the provider, on the same key the replay path
uses. The market is deterministic, so a resumed run reaches the same
prompts and computes the same digests, and every recorded answer is still
an answer to the question being asked.

Two guards. A `prior` whose `instructions_digest` differs from the current
one is refused at construction: instructions do not travel in the input the
key is computed over, so every recorded key would still match and the run
would complete, answering the instructions you have now with decisions
taken under the ones you had then. And the resulting recording carries
`replayed_from_prior` and `called_live`, so a file stitched from two
sessions cannot claim to be one.

Both counts are derived from the two transcripts rather than accumulated as
the run goes. A fork shares one recorder and gives each arm its own
adapter, so a counter living on an adapter would split across the arms and
each half would understate the file it describes.

`World.fork` now carries `on_refusal` to both arms, for the same reason it
carries every other setting: an arm that reverted to the default would die
on output its sibling counted and continued past.

## 0.6.1

**Four agent frameworks reach the same market.** `tradefloor.integrations`
gains adapters for the OpenAI Agents SDK, PydanticAI and LangGraph, alongside
a generic adapter over any plain Python function. Each hands its framework an
allowlisted observation and validates the decision that comes back, so two
frameworks can be compared on one seed through one harness. FinRobot, which
came first, keeps its own integration and extra.

```
pip install "tradefloor[openai-agents]"   # or [pydantic-ai], or [langgraph]
```

**Recorded decisions replay exactly.** A `Transcript` keys each exchange by a
digest of the exact input the framework was sent, so a run that cost money
replays for free, with the framework uninstalled and no network reached. The
key comes from the input, so an edited experiment stops instead of answering
the new question with the answer given to the old one.

**The examples run offline.** `examples/integrations/` carries a folder per
framework, each holding a script and a notebook that drive the real framework,
with a deterministic function where a model would sit. No API key, no provider
account, a few seconds each.

**Two fixes.** FinRobot's rendered observation named the participation cap and
not the funding cap, so an agent sizing to the only limit it saw could be
refused by one it never saw. It now states both. The Claude example printed a
scorecard for a run where every decision failed.

The market is unchanged: same digest, same preset.

Below the marker: the shared layer, the decision contract, version floors
and CI lanes.

<!-- release-note-ends -->

### Detail

**The shared layer.** `tradefloor.integrations.common` holds what every
adapter needs and no framework owns: the observation allowlist, the decision
schema and the Pydantic model derived from it, two-stage validation,
transcripts and replay, credential-screened adapter metadata, and the
`FrameworkAdapter` base an adapter completes by implementing one method.
`ReplayMixin` supplies the record-and-replay branch, so a new adapter states
`prepare()` and `call()` and gets the rest. The layer derives from the
FinRobot integration, which came first and settled those questions; the only
change to FinRobot itself is that its `DecisionError` now descends from the
shared one, so a caller can catch either.

**What a decision may contain.** The engine takes signed share quantities
through `Portfolio.execute`, so a decision names a symbol, a side and a
quantity. `parse_decision` refuses an unknown key at the top level or on an
action, naming it, because a silently dropped `stop_loss` would leave an
agent believing it has protection this market cannot give. An envelope
carrying no `actions` key is refused on the same reasoning, since unwrapped
framework state would otherwise score as a considered hold.

**The extras.** `openai-agents>=0.22`, `pydantic-ai-slim>=2.36` and
`langgraph>=1.2`. Each floor is the version its adapter was written and
tested against, since a floor at the major admits releases the adapter has
never met. `pydantic-ai-slim` supplies the `pydantic_ai` module without the
six provider SDKs the umbrella package adds. There is no aggregate extra: the
frameworks are alternatives, and installing three dependency trees to use one
would mostly install conflict surface.

**Reproducibility.** Tradefloor reproduces a run from its configuration and
the sequence of agent actions. A live model call sits outside that guarantee,
which is the gap the transcript closes: a recorded exchange replays exactly,
and `adapter.provenance()` records the framework, its version, the provider,
the model, the generation parameters and the decision cadence that a market
replay cannot reconstruct.

**The CI lanes.** The batch job in `suite.yml` installs the three frameworks
by name and asserts each one imports before pytest starts, on the reasoning
that file already carries for MCP and Gymnasium: a lane that skips is a lane
that reports green by not running. `finrobot` stays out of that install,
since its tests replay a recorded run and one of them can only execute while
the package is absent.

## 0.6.0

**`pt-v16` is the default.** The market itself is different, so a run that
took the default under 0.5.0 does not replay here. A run that names its
preset replays exactly, and every preset from `pt-v1` on stays selectable:

```python
eng = tf.Engine(seed=42, universe=u, model="pt-v14")
```

pt-v16 holds the complete card over twenty-six seed blocks at one hundred
seeds each, thirteen of them never touched by any search: 25 of 26 on the
union full house, 26 of 26 on both crisis instruments, and a driven noise
ratio of 1.12 against the candidate's 1.30. One row sits out of band, a
`corr_asymmetry` median at one block, 0.0025 past a floor whose own
derivation noise is 0.038.

**The VIX learns fear.** It tracked its own market's realized volatility at
0.16 correlation against a real 0.87, and decayed as fast as it rose.
Measured on ^VIX and ^GSPC over 2004-2025: tracking 0.16 to 0.57, spike
asymmetry 0.95 to 1.28 against a real 1.20, day persistence 0.90 to 0.985.

**A policy rate reaches equities before the first meeting.** The daily credit
floor touches the spread every day, so a policy-only ramp transmits inside
the window that used to hold it: 0.00% under pt-v14 against -3.34% on the
shipped default at 40 days. Pin `pt-v14` to keep the sharp boundary.

Below the marker: scenarios as a file you can hand to somebody else, forking
as a true copy of the engine, a stress-activated forced-flow segment shipped
inert, and manifest lineage.

<!-- release-note-ends -->

### Detail

**`pt-v16` is the default.** The market itself is different, so a run that
took the default under 0.5.0 does not replay under this release. A run that
names its preset replays exactly, and every preset from `pt-v1` on stays
selectable and bit-reproducing:

```python
eng = tf.Engine(seed=42, universe=u, model="pt-v14")
```

pt-v16 is the first preset to hold the complete card at the deepest standard
this programme runs, over twenty-six seed blocks at one hundred seeds each,
thirteen of the blocks never touched by any search:

| | `pt-v16` as shipped | the pre-trim candidate |
|---|---|---|
| union full house, both panels | **25 of 26** | 24 of 26 |
| crisis co-movement in range | 26 of 26 | 26 of 26 |
| crisis lever in tolerance | 26 of 26 | 26 of 26 |
| driven noise ratio | **1.12** | 1.30 |
| out-of-band rows anywhere | one, stated below | `corr_asymmetry` twice |

Three ideas compose it. `qe_pe_gain` 0.0 silences a channel whose driven input
is a proxy anticorrelated with measured Fed purchases at -0.485.
`vix_cycle_amplitude` 0.85, `sector_loading_beta_slope` 0.7 and
`market_beta_down_asym` 0.025 are the correlation-asymmetry composition, in
which down ticks of the factor transmit harder, funded by sector-loading
dispersion and seasoned by pulling the business-cycle share of the VIX in. The
six noise sources then scale together by 0.86, a trim that has to be joint,
since any single source alone re-balances the market and idiosyncratic split
and collapses correlations instead of re-levelling. `volume_move_response`
rises from 0.6 to 1.0.

**And the VIX learns fear.** Left as it was, the engine's VIX tracked its
own market's realized volatility at 0.16 correlation against a real 0.87
and decayed as fast as it rose. pt-v16 closes the loop: a third of the VIX
target is the variance process's own inverse (`vix_realised_vol_weight`
0.3), fear decays at six tenths of the rate it arrives (`vix_decay_ratio`
0.6, a new dial, bit-inert at 1.0), and the reversion slows to match
(`vix_mean_reversion` 0.06). Measured on ^VIX and ^GSPC over 2004-2025:
realized-vol tracking 0.16 to 0.57, spike asymmetry 0.95 to 1.28 against a
real 1.20, day persistence 0.90 to 0.985. The fold's price is the one
out-of-band row in the table: a `corr_asymmetry` median at one block,
0.0025 past a floor whose own derivation noise is 0.038. Crisis frequency
stays below real -- every mechanism that raised P(VIX>30) broke certified
statistics, three families measured to their deaths in the design record,
and a market afraid of itself at the right frequency belongs to a later
era's recalibration. The fear-event dials (`vix_jump_intensity`,
`vix_jump_scale`) ship inert, taking no draws at zero.

**A policy rate now reaches equities before the first meeting.** Equities
discount off the corporate bond yield, which the central bank recomputes from
the 10Y at meetings, the first of them 45 days out. A policy-only ramp
therefore moved nothing inside that window, and both the scenario
documentation and `tests/test_scenario.py` stated it as a fact: 0.00% at 40
days. `daily_credit_floor_gain` re-asserts both credit floors on every daily
step, so from pt-v15 onward the spread is touched daily and the ramp
transmits inside the window. Measured on `Universe.random(20, seed=4)` at sim
seed 5, read at 40 days: pt-v12 and pt-v14 give 0.00% and the shipped default
gives -3.34% on the median instrument. The 0.4.2 entry named this consequence
in advance and placed it at a preset boundary, which is where it arrived. Pin
`pt-v14` to keep the sharp boundary.

**What is still short, stated.** The `corr_asymmetry` median of -0.022 is
band-complete and sits below every real reference window, and the driven
window at 1.12 is the closest this model has come to the real 1.00 without
reaching it. Both gaps are named in the record.

**Scenarios: a named collection of interventions, in YAML or Python.**
`tf.Scenario` names targets from a registry of twelve fields the engine reads,
applies `set`, `add` or `multiply` on one of four shapes, and fingerprints the
resolved experiment. Every target carries a measured note saying what it is
worth: four of the twelve are too small to see over a hundred days, and
`macro.fear_greed` measures 0.00% everywhere. Six scenarios ship in the wheel,
`tradefloor scenario list|validate|show|diff|targets` reads a file without
running a market, `World.apply(scenario)` drives a counterfactual arm from a
document, MCP gains `list_scenarios`, and `RunManifest` records the resolved
scenario. A scenario built only from pins serialises as before, schema 1, byte
for byte. `Engine.pin_macro` gains `gdp_growth`, `unemployment_rate`,
`tariff_rate` and `oil_price`, with `Engine.macro_fields` as the read side,
and `Engine.set_avg_volume` writes the column the market maker quotes off.

**`tradefloor.counterfactual`: one agent in two worlds that differ by one
variable.** A `World` is the run loop of market, agent, portfolio and macro
path, with `checkpoint()`, `fork()` and `intervene()` between days. `agree()`
verifies that two arms started identical across nine checks, and `compare()`
finds the first step at which the macro, the decision, the orders, the prices
and the portfolios came apart. The agent is a parameter throughout, so
`tradefloor.integrations.finrobot` runs the same experiment with a real
FinRobot agent swapped in, behind an observation allowlist that keeps fair
value, the attribution and the macro path ahead on the Tradefloor side.
`examples/rate-shock/` and `examples/finrobot/` are the two studies.

**Forking is a copy of the engine.** `tf.branch` rebuilt a fork from a
hand-maintained field list that was incomplete in four ways, the serious one
being that a mid-day fork lost the day's endogenous news and priced
differently from its parent, live on `pt-v14` and every preset from `pt-v11`.
`Engine.fork` copies the engine and `tf.branch` calls it, so forks can now be
checkpointed, forked again and written to a manifest, with `universe` and
`seed` optional, and no trajectory moves as a result.

**Lineage and state.** `Checkpoint.fingerprint` digests the canonical
serialisation, `RunManifest.of(..., derived_from=checkpoint)` records it, and
`verify_lineage(checkpoint)` checks the claim on identity before history.
`state_snapshot` gains the day's endogenous news, the universe's remembered
stress and the per-name volume states.

**Flow composition: crashes get their sellers.** The engine gains a
stress-activated forced-flow segment -- a common sell lean in the price
path above a fear threshold, weighted by beta (leveraged names get sold
hardest) and drawing down a finite, checkpointed budget, because
deleveraging completes and stops (an instrument that held VIX 65 for sixty
days caught the infinite-sellers version grinding prices into their
clamps). Five dials, all shipped at zero and bit-inert there:
`forced_flow_gain`, `forced_flow_threshold`, `forced_flow_beta_exponent`,
`forced_flow_reservoir`, `forced_flow_replenish`. At the measured
configuration (gain 0.003, threshold 50, beta exponent 2, reservoir 400,
replenish 0.05) the replayed 2020 crash coheres at 0.78 against a real
0.78 where the preset alone reads 0.52 on a good seed and 0.22 on a bad
one, and crash dispersion improves -- at the price of a crash about eight
percent hotter than the real one. Funding that price inside the certified
preset was measured and failed, so the presets do not carry it: the
segment is for embedders who want a market that crashes like a market,
switched on with five documented numbers.

**Smaller fixes.** `truth(day=N)` and `bars(day=N)` select a day, having
previously discarded the argument. A failed `reproduce()` separates the three
cases the evidence distinguishes, `Checkpoint.from_json` names what is missing
on a truncated payload, and `market_vol_gamma` joins the reparameterised set.
Six environment knobs accept `TRADEFLOOR_` alongside `PRETIUM_`.

**Packaging.** `.gitignore` still named `python/pretium/` after the rename, so
a development build wrote an extension and a Windows debug database into the
source tree, both were committed, and maturin packaged the debug database into
every wheel built from such a tree, including the published 0.5.0. The ignore
rules now name the directory that exists.


## 0.5.0

**The library is now `tradefloor`**, formerly `pretium`, which published
through 0.4.3 and stays on PyPI and crates.io permanently, because published
results cite those versions. Install `tradefloor`, `import tradefloor`, crate
`tradefloor`, MCP server `tradefloor-mcp`, documentation at
https://tradefloor.dev. The rename changes no behaviour and reproduces the
same known-answer digest as 0.4.3. Preset names stay under the old prefix, as
does the manifest `pretium_version` key.

**pt-v15 registered: the slow-variance mixture, the credit floor and sector
dispersion.** pt-v14 plus six numbers, including the two-timescale variance
mixture carried inert since the pt-v4 era. Over thirteen thirty-seed blocks
the 504-day panel ties with pt-v14, crisis co-movement goes 12/13 to 13/13,
and the range across blocks falls from 0.0774 to 0.0464 inside a 0.0630 band
width, making it the first preset to hold both crisis instruments on all
thirteen. Selectable by name, with `pt-v14` the default.

<!-- release-note-ends -->


## 0.4.3

**0.4.2 changed `pt-v13` and `pt-v14`, and it should not have.** If you pinned
either preset, this release puts them back exactly as they were in 0.4.0 and
0.4.1, bit-identical on all fourteen certified statistics.

The 0.4.2 fix pointed the dollar's safe-haven gate at `crisis_vix_threshold`,
which both presets override to 30.88, so their dollar gate moved from 25.5 and
their trajectories moved with it, a breaking change shipped in a patch
release. All fourteen statistics moved and all fourteen stayed in band, the
largest displacement being 4.48% of a band width, so no result computed under
0.4.2 is wrong, though a run recorded under `pt-v14` before 0.4.2 does not
replay under it.

**The dollar gate is its own dial**, `usd_crisis_vix_threshold`, defaulted to
the same 25.5. A preset that wants both gates to move together sets both.

<!-- release-note-ends -->

## 0.4.2

Three reported defects, none of which changes a trajectory. Every preset runs
exactly as it did in 0.4.1.

- **A crisis threshold reached one gate and not the other.** Moving
  `crisis_vix_threshold` gated the gold crisis premium and left the dollar's
  safe-haven drift at the default 25.5, though the two describe one regime.
- **A meeting reports what it decided.** `advance_day` computed the central
  bank's `Decision` and its announcement variant and discarded both. Both are
  carried on `DayAdvanceOutcome` now, and `Decision` gains `as_str` and
  `Hash`.
- **A new dial, off everywhere, for a spread that can invert.** Between
  meetings the corporate bond yield goes stale while the 10y treasury keeps
  moving, so the credit spread drifts to a measured 0.42 against a floor of
  0.8. `daily_credit_floor_gain` re-asserts both floors daily, shipping at
  0.0.

<!-- release-note-ends -->

## 0.4.1

`pt-v13` and `pt-v14` reported a mispricing half-life they did not run. Both
said 68.26 days and both decayed at 60. The engine reads `mispricing_phi`,
which was always the 60-day value, so no trajectory moves. What was wrong is a
published fact, since `pt.model_preset()` reported 68.26 and a manifest
records it. Both presets now report 60, and results pinned to either preset in
0.4.0 are unaffected.

<!-- release-note-ends -->

## 0.4.0

`pt-v14` is the default, beating the preset before it by a wider margin than
any previous change on all 13 seed blocks measured.

| over 13 seed blocks | `pt-v12` | `pt-v14` |
|---|---|---|
| **two-year panel, blocks fully in band** | 3 of 13 | **11 of 13** |
| crisis correlation outside its real range | 4 of 13 | **2 of 13** |
| how far the crisis volatility jump misses real markets | 3.7% | **2.0%** |
| roster shapes in band | 131 of 138 | **137 of 138** |
| rosters it does better on, out of six it never saw | | **all six** |

Better on eight blocks, level on five, worse on none. Your numbers change if
you did not name a preset:

```python
eng = pt.Engine(seed=42, universe=u, model="pt-v12")
```

**What changed in the model.** Industry-level volatility carries more of the
market's shared movement and the market's own volatility memory was retuned to
pay for it, so stocks in different industries stop moving together quite so
uniformly in a crisis. Volume and volatility arrive together less tightly as a
result, 0.56 to 0.52 in a band running 0.46 to 0.66.

**Two new dials ship switched off**, `crisis_blend_variance_damp` and
`qe_pe_gain`. The `abs_return_acf5` band was re-derived from eight reference
windows instead of three, moving it to 0.01 to 0.12 with no change to any
preset's score.

<!-- release-note-ends -->

## 0.3.0

`pt-v12` is the default, and the first preset that looks like a real market
over two years as well as one.

| in band | `pt-v10` | `pt-v12` |
|---|---|---|
| one year | 14 of 14 | 14 of 14 |
| **two years** | 13 of 14 | **14 of 14** |
| a roster it never saw | 14 of 14 | 14 of 14 |

Thirty-seed medians. Only the two-year row moved. Your numbers change if you
did not name a preset.

**The fix was one number.** Volume stopped responding to a move at 4 percent,
so a stock down 12 traded like a stock down 4. That cap had been in the engine
since the first version and nobody chose it; the figure is now 12 percent.
Daily swings under a real macro path run 1.57x as wide as the real stock they
are compared against, against 1.555x before, recorded as the
`scenario-magnitude` gap.

**`pt-v11` also ships and is not selected by default.** It is the base
`pt-v12` is built on, and the first preset whose crises behave like real ones.

| in a crisis | `pt-v10` | `pt-v11` | real |
|---|---|---|---|
| volatility, calm to panic | 5.0x | 6.0x | 6.2x |
| how tightly names move together | 0.67 | 0.70 | 0.66 to 0.73 |
| how much industries hold together | +0.04 | +0.11 | +0.10 |

Two mechanisms did that. `crisis_blend_gain` was a fixed number already at its
maximum in any real crisis, so an earlier preset could only intensify a crisis
through company-specific movement, which pulled names apart. Companies now
also generate their own news, which reaches their sector peers.

**Seventeen new settings**, each at the value the engine already used, so no
preset from `pt-v1` to `pt-v10` moves. `ModelParams` goes from 70 coefficients
to 87, listed by `tf.ModelParams.settable()`.

**The envelope covers more than it did.** Six gaps become five, since `pt-v12`
holds volume change in band at both horizons, and two-year and five-year runs
are measured rather than assumed. The certified horizon stays 252 days. A
minute-at-a-time run and a batched tick loop disagreed on company news, and
both paths now print the same prices, a defect that affected `pt-v11` alone.

## 0.2.0

The default moved from `pt-v3` to `pt-v10`, so the market itself is different.
A run that names its preset replays exactly; a run that took the default does
not. `pt-v10` is the first preset to hold all fourteen statistics in band at
one year and thirteen of fourteen at two years, against twelve and seven for
the default before it, on training seeds, new seeds and a 60-name universe it
never saw.

| | `pt-v3` | `pt-v10` | real |
|---|---|---|---|
| days above its own crisis threshold | 0% | 10.2% | 12.5% |
| volatility, calm to panic | 3.07x | 5.05x | 6.16x |
| same-sector co-movement | 0.004 | 0.135 | 0.11 to 0.23 |

Correlation now has a memory and volume behaves at one year, leaving volume
change at two years as the one row of fourteen that still misses.

**Two ground-truth defects fixed.** A jump moved the mispricing state after
the tick loop, so on a day a jump fired the components did not sum to the
move, and a halted day booked its clamped price to nobody. `truth()` gains a
`jump` column and a `circuit_breaker` column, `Engine.FACTORS` is nine, and
the identity holds through a crisis to 1e-16.

**Two behaviour changes.** A VIX pin acts on the first day, and index-moving
order flow now costs about as much through other names' volatility as through
its own book. Snapshots also carry the log-volume state.

## 0.1.4

Two presets, four statistics, five settings. `pt-v3` is still the default and
`pt-v1` through `pt-v6` reproduce bit for bit. `pt-v7` is the first preset in
which same-sector names co-move more than cross-sector names, and `pt-v8` is
the first whose correlation has a memory. Both hold 13 of 14 in band at 504
days.

Four statistics join the panel: `corr_asymmetry`, `corr_asymmetry_lagged`,
`sector_excess_corr` and `corr_persistence_acf1`, so `pt-v3` now reads 12 of
14 at 252 days and 7 of 14 at 504 with the engine unchanged. Five settings
that were literals become dials at the value every preset already ran on:
`crisis_blend_source`, `sector_vix_coupling`, `fair_value_book_floor`,
`inflation_reversion` and `inflation_ceiling`.

**New gap: the economy cannot reach its own crisis regimes.** Endogenous
inflation peaks near 4.1 percent against a real CPI that reached 9.1 percent,
so an inflation regime needs a scenario to drive it. On real 2022 data over
six seeds, against a real S&P of -20.0 percent, the index reads -12.6% with no
scenario, -13.1% on the seven-hike path, and -23.3% on the published CPI path.

**What each macro field transmits**, measured by a shock on day 5 read on day
25:

| field | price move by day 25 |
|---|---|
| `vix` 15 to 60 | 39.2% |
| `qe_pe_boost` 0 to -0.30 | 38.3% |
| `corporate_bond_yield` 5.5% to 11.4% | 28.3% |
| `federal_funds_rate` 1.6% to 10% | 0.00% |
| `inflation_rate` 2% to 9% | 0.00% |
| `fear_greed_index` 50 to 0 | 0.00% |

Three fields act the day you move them and two wait for a central bank
meeting, because both work through the corporate bond yield. Inflation is the
lever for an inflation regime, since it steers the central bank into that
yield. `fear_greed_index` is settable and read by no pricing code.

## 0.1.3

Two presets. `pt-v3` is still the default, so nothing changes unless you ask
for a preset by name.

`pt-v6` holds 9 of 10 statistics at 252 days and 8 of 10 at 504, against 9 and
5 for `pt-v3`. The two tie at one year, so what `pt-v6` buys is tail room,
from 0.80 to 7.20 seed standard deviations. Use it for multi-year work where
the tail matters.

**A trade-off that was a wiring accident.** `pt-v4` reached the two-year tail
and lost `return_acf1` at one year, which came from one line: a jump moved the
mispricing state after the momentum roll had read it. `jump_momentum_share`
separates the two, so `pt-v5` is `pt-v4` with that dial at zero, and `pt-v6`
also halves the herding term. `garch_beta_dispersion` ships at zero, kept for
a small gain on 504-day kurtosis.

## 0.1.2

Fixes the PyPI project page, leaving the engine unchanged. The README linked
to examples and licences by relative path, which works on GitHub and 404s on
PyPI, so eleven links were dead. A test now fails on any relative README link,
and a second on an absolute link naming a file the repository does not hold.

## 0.1.1

A packaging fix. The engine did not move, so a result from 0.1.0 reproduces
here exactly. 0.1.0 published five wheels and no source distribution, because
PyPI refused the sdist for declaring its licence files at the package root
when the build had put them under `rust/`. This release ships the sdist with
the paths declared, and the v0.1.0 tag stays where it is, since moving it
would break the link between that tag and the wheels published from it.

## 0.1.0

First release. pretium simulates an equity market you can run a strategy
against: prices, a limit order book with price-time priority and partial
fills, and an economy that advances each day. Orders match against real depth,
so your trades move the price. On top of that sit agent evaluation, ranking
across seeds with paired sign tests, transaction cost analysis, sweeps and
replay, plus checkpoints with branching, a Gymnasium environment, five Arrow
tables and an SEC EDGAR loader.

Two things are less usual. The simulator computed every price, so it can say
why one moved, as seven factor contributions per instrument per tick that sum
to the move. The same seed also gives the same market, so you can run it twice
and price every fill against the market where you never traded.

**Determinism.** Five targets build a wheel, run one fixed simulation inside
it and compare digests on linux-x86_64, linux-aarch64, macos-arm64,
macos-x86_64 and windows-x86_64, all reproducing

```
5bd011be292f823ce1c360d1a12bf46de3362deee058a37283c74ab47069d0c1
```

A WebAssembly build gives the same numbers, so the engine can run in a browser
without becoming a second model.

**Realism.** Ten statistics are measured against real-market bands. At 252
days `pt-v3` holds nine of ten, on seeds and a roster the calibration never
saw. The tenth is the autocorrelation of volume changes, which misses by 13.7
seed standard deviations and sits outside the calibration objective
deliberately. Six further gaps say what each one stops you concluding.

**Versioning.** Anything that changes the simulated trajectory is a breaking
change here, however small, because a market that runs differently from the
same seed invalidates every published result that cited it. Coefficient
changes arrive as a new preset, and old presets keep running as they did.
