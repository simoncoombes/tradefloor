# Reproducibility

What replays exactly, and where the promise stops: across platforms, across
releases, and when a saved state is restored.

## Seeds and platforms

The same seed gives the same market on every platform. Each release builds
for five platforms, runs one fixed simulation on each, and stops if any result
differs. tradefloor ships its own `exp`, `log`, `pow`, `sin` and `cos`, so
the system's math library cannot change a result.

`pt-v22` is the default from this release. It replaces `pt-v21`, the
default from 0.10.0 to 0.10.2, which replaced `pt-v20`, the default from
0.8.5. Every preset from `pt-v1` on can still be selected, and a market
with no agent orders in it replays exactly on its named preset in every later
release. Each release
checks that with a digest per shipped preset.

A run with agent orders in it replays exactly on the same release. Across
releases the promise is narrower. 0.8.5 changed how an agent's fills reach
the market, on every preset, so a traded run recorded before 0.8.5 matches up
to its first trade and differs after it. One traded `evaluate` run has a
digest from 0.8.5, checked on all five platforms: the reference agents on
the default preset (`pt-v22` from this release, `pt-v21` from 0.10.0,
`pt-v20` before it), with their orders, fills and scorecards.
[docs/SUPPORT.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/SUPPORT.md)
lists what each digest covers.

`pt-v22` lists index, rate and oil futures and options on every name. It is
the default from this release, so a run that left `model` out on an earlier
release gives a different market here. pt-v21 or any other shipped preset
can be named:

```python
eng = tf.Engine(seed=42, universe=u, model="pt-v10")
```

## Saved state

`engine.state_snapshot()` returns everything the engine needs to continue a
run, and `engine.restore_state(snapshot)` puts it back. A run snapshotted,
saved as JSON, restored in a new process and continued gives the same market,
bit for bit, as the run that never stopped. The test suite checks this on
the default preset and on `pt-v3`, at a close and in the middle of a
session, with a scenario in flight, and through `tf.Checkpoint` and
`tf.branch`.

A snapshot carries `state_schema`, which is `Engine.STATE_SCHEMA`, now 1.
`restore_state` refuses, and names the field, when a snapshot lacks a field
this engine needs, carries one it does not know, or holds a value of the
wrong type, length or range. It never keeps the engine's own value for a
missing field. A field that only some models carry is required exactly when
the engine's model sets the dial behind it, and the refusal names that dial.
A refused restore leaves the engine as it was.

Snapshots written by 0.8.5 to 0.8.8 carry no version and restore as version
1, because the snapshot layout did not change between those releases.
Earlier ones lack the day state and are refused, because the day they were
taken on cannot be recovered from them. A newer schema is refused. If you
know what a missing field held, write it into the dict and restore that.

The Rust crate has the same pair, and the Python methods call it:
`Engine::snapshot` returns an `EngineSnapshot` with the dict's fields in the
dict's order, and `Engine::restore` checks it under the same rules and
refuses with a `SnapshotError` that names the field. `EngineSnapshot::to_bytes`
and `from_bytes` give it one exact binary form, for a host that stores state
itself, a browser included. The engine does not count days or track whether
one is open, so a caller that does passes its count, its open flag and its
pending tape rows to `Engine::snapshot_with` as a `DayLoop`, and
`Engine::restore` hands them back. The crate's tests run a snapshot through
bytes into a new engine and continue it to the uninterrupted run, bit for
bit, on `pt-v20`, `pt-v19`, `pt-v16` and `pt-v3`, at a close and in the
middle of a session.

## Publishing a result

To let a reader rerun a result, publish its `RunManifest`: it records the
version, preset, seed, universe, macro state and scenario, and `reproduce()`
stops on a mismatch. It checks the market and carries no score: its `result`
block holds the market's `digest`, the number of `days` and `draws_consumed`.

To publish a score, pass `record="score.json"` to `tf.evaluate` or `tf.rank`.
That writes a `ScoredManifest` with the call, everything it read (the roster,
macro, scenario and model, embedded) and every scorecard, or for `tf.rank`
the `Ranking.as_dict()`. A reader runs
`tf.ScoredManifest.load("score.json").reproduce()`, which checks the build's
era first, re-runs the call and compares every field exactly, raising
`ReproductionError` naming the first that differs. Agents given as
`StrategySpec`s travel in the file. A hand-written agent can't, so its
decisions do: `reproduce()` replays them with no agent code, checking every
step's observation, and the manifest is `complete`. The design
is [SCORED-MANIFEST.md](SCORED-MANIFEST.md).
[docs/SUPPORT.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/SUPPORT.md)
says which release to pin for a long study.

## Result provenance

Every result this package writes out says what kind of result it is.
`Scorecard.to_record()` and `tca.Execution.to_record()` return the result's
`as_dict()` with a `provenance` field added, `rl.compare(...).to_dict()`
carries one, and every MCP result's `provenance` names its kind. The field
holds:

- `kind`: always `"synthetic"`. A result here describes how an agent behaved
  in the simulated market, not a backtest on recorded prices, a paper account
  or a live one. `tf.result_provenance.KINDS` names all four so a tool that
  mixes results from several sources can tell them apart.
- `version`, `preset` (None for a custom model), `model_fingerprint`,
  `universe_fingerprint`, `mode` (`isolated` or `populated`) and `seeds`.
- `envelope`: `{"checked": false}` unless you pass the `envelope.check`
  verdict for the question the run answers, as `to_record(verdict)`. Then it
  records whether the question was inside, with the refusal's reasons
  verbatim. It is never "inside" by default.
- `caveats`: when the result prices trading (a scorecard with trades, every
  execution report, every RL comparison), the sentence
  `tf.result_provenance.EXECUTION_CAVEAT`. Impact, slippage, partial fills and
  sliced-order cost rest on structure that is not calibrated below 65
  minutes or for crisis depth ([docs/REALISM.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/REALISM.md)).

The field is never part of a digest. `as_dict()` is unchanged, and it is what
known answers hash.

## Commitments to seeds

To show a score was not tuned to its seeds, publish `tf.commit(seeds, salt)`
before the run and the seeds and salt after it. Draw the seeds with
`secrets.randbits(64)`. `tf.reveal(commitment, seeds, salt)` checks the pair,
and `tf.sealed_battery(seeds, salt)` builds the fingerprint battery on those
seeds. `tf.fingerprint.fingerprint(agent)` hashes what an agent ordered
across that battery's fixed markets, so two versions of an agent, with a
changed prompt or in another framework, can be checked for whether they
ordered the same things. It says nothing about which of the two is better.
The default battery is version 2: seven markets, one per shipped scenario,
each run 120 days so a day-50 shock has seventy days after it.
`tf.battery(1)`, the six 60-day markets of earlier releases, still builds,
and a fingerprint compares only against one taken on the same version.
