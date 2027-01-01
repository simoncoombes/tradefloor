# tradefloor

The Rust core of [tradefloor](https://github.com/simoncoombes/tradefloor), an
open-source market simulator for testing AI trading agents. The crate is a
deterministic simulator with a real limit order book.

A seed and a starting state run forward into prices, an order book with
depth, fills, volume, macro state and a full order log. The same seed
produces bit-identical output on Linux, macOS and Windows, because the
crate ships its own transcendental maths rather than calling the platform's
libm.

## What it gives you

- **Determinism across platforms.** A cross-platform gate runs on every
  release and compares digests of a fixed simulation on five targets. A
  seed, a roster and a model preset name are a complete specification of a
  market.
- **Emergent market impact.** Orders match against a real book with
  price-time priority, so a large order pays worse prices because it
  consumed levels, not because a slippage coefficient said so.
- **Ground truth.** The simulator knows the fair value it computed and the
  macro regime it is in, so both are readable. No real dataset has labels.
- **Named, frozen model presets.** Coefficients ship as twenty-one presets,
  `pt-v1` through `pt-v22` with no `pt-v17`, all selectable and all
  bit-reproducing. `pt-v22` is the default (`params::DEFAULT_PRESET_NAME`). A
  modified coefficient set fingerprints as `custom-XXXXXXXX` and can never
  present as a shipped one.
- **Futures and options.** `pt-v22` lists futures on the roster's index, the
  policy rate and oil, and American options on every company.
  `Engine::contracts` names them, `Engine::quote` reads a future and
  `Engine::chain` and `Engine::option_quote` read the options. Presets before
  it list none.
- **A published realism envelope.** A one-year realism table of 19 statistics
  graded against real-market bands (19 in band for `pt-v22`), and a long-run
  check of 190 gated rows over 21 years, all met by `pt-v22`.
  <https://docs.tradefloor.dev/how-its-measured.html> has both tables and the
  known gaps.

## Using it

```sh
cargo add tradefloor
```

A trading day is four calls: `set_current_day` with the day's number,
`open_market`, `run_session` for the ticks, then `close_day`, which settles
the day and steps the economy. This runs five days of a 20-name market, with
390 one-minute ticks a day as the Python package does:

```rust
use tradefloor::economy::{create_initial_central_bank_state, create_initial_economy_state};
use tradefloor::engine::{Engine, SessionBuffer, SessionRequest};
use tradefloor::market::GameTime;
use tradefloor::universe::random_universe;

let seed = 42;
let companies = random_universe(20, seed)
    .iter()
    .enumerate()
    .map(|(i, g)| g.to_init().to_tick_company(i))
    .collect();

let mut engine = Engine::new(
    seed,
    companies,
    create_initial_economy_state(&Default::default()),
    create_initial_central_bank_state(0),
    tradefloor::sectors::keys().iter().map(|s| s.to_string()).collect(),
);

let opening = engine.prices();
let mut buffer = SessionBuffer::new();
for day in 0..5 {
    engine.set_current_day(day);
    engine.open_market();
    let bell = GameTime::new(9, 30, 3);
    engine.run_session(&SessionRequest::new(bell, 390), &mut buffer);
    engine.close_day(day + 1);
}
assert_ne!(engine.prices(), opening);
```

`close_day` on its own does not trade, so a loop that skips `run_session`
leaves every price where it started. `SessionRequest::new` is a session with
no news and no orders; set its `news`, `order_volumes` or `fills` fields to
add them. `SessionBuffer` holds the last session's prices, volumes and
attribution, one row per tick.

To pause a run and continue it later, possibly in another process,
`engine.snapshot()` captures the whole state and `engine.restore(&snapshot)`
puts it back onto an engine built the same way, and the restored run
continues bit for bit. The `snapshot` module documents the fields, the checks
a restore makes, and `EngineSnapshot::to_bytes` and `from_bytes`, which give a
snapshot one exact binary form to store.

Every preset is fitted with the engine making its own news and jumps, one
economy step a session and no economic shocks. A host that adds its own
news, shocks or earnings revisions can keep a `tradefloor::flow::ExternalFlow`
beside the engine, feed it what it passes in, and call `assess` with the
engine's `params()` to learn which channels are outside the fitted flow.
`tradefloor::flow::CalibratedFlow::of` states that flow for any preset.

The Rust API is the engine itself and is low level: it takes tick requests
and day advances and hands back state.

## The Python package and the hosted app

Most users want the [Python package](https://pypi.org/project/tradefloor/),
which wraps this crate:

```sh
pip install tradefloor
```

It adds strategy evaluation over many seeds, forked worlds, packaged
scenarios, Gymnasium environments, adapters for LLM agent frameworks, Arrow
tables and a local MCP server.

The same engine runs at [app.tradefloor.dev](https://app.tradefloor.dev), with
nothing to install. Claude and other MCP clients connect to
`https://app.tradefloor.dev/mcp`, and there is an HTTP API. The app is in
beta, and the [hosted docs](https://docs.tradefloor.dev/hosted.html) list the
API and the limits.

Tradefloor Bench runs AI models and rule-based baselines through the same
simulated markets on this engine. The results are on
[tradefloor.dev](https://tradefloor.dev), and the
[methodology](https://docs.tradefloor.dev/benchmark.html) is in the docs.

Documentation, including the realism envelope and what the simulator is not
suitable for, is at <https://docs.tradefloor.dev/>.

## Driving the engine from a host

A host that owns the economy (a game, a trading desk simulator, anything
that feeds the engine its own macro state and news) needs these things from
this crate that the example above does not show.
[docs/EMBEDDING.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/EMBEDDING.md)
has the measurements behind each one, taken on `pt-v21`, and how much news
and how many shocks of your own the model can take.

**Choose your opening.** `Engine::new` and `Engine::with_params` run the
preset's own opening over the economy you pass. On `pt-v22`, as on `pt-v21`,
that is 755 days of the macro step before the first session, a draw of the
business cycle's phase, and 504 sessions of market prehistory that set the
volatility state. Use it for a market that starts on the library's default
economy, and read the settled economy back with `engine.economy()`. It
overwrites an economy of your own: on `pt-v20`, one passed in at a VIX of 45
in a contraction opened at 22.28 in an expansion. Build with
`Engine::with_params_keeping_opening` to keep exactly what you pass, and
check `engine.opening_settled()` once after construction if you want a
refactor that swaps the constructor to fail loudly. A kept opening runs no
prehistory, so its volatility state starts at the constructor's baseline and
its first quarter runs hot. Presets before `pt-v18` have no burn-in.

**Number your days and tick the session.** Call
`engine.set_current_day(day)` with the trading day, counted from zero,
before each `open_market`. Nothing else advances the day, and from `pt-v21`
the earnings and dividend calendars and the buyback yield read it. Tick only
the 390 minutes from 09:30 and step the economy once a session, which
`close_day` does; ticks outside the session add noise the preset was not
fitted with, and weekend macro steps run the macro calendar fast. A host
that passes economic shocks closes with `close_day_with_shocks`, which
keeps the rest of `close_day`.

**Keep splits out of the engine.** The engine has no stock split.
`set_fundamentals` moves fair value one for one with the earnings it
writes, so dividing a name's earnings by a split ratio without dividing
its price cuts its fair value by that ratio. Keep a split factor on your
side and send the engine earnings in its own units.

**Size buffers from the width constants.** A host that saves state into
flat arrays takes every width from the crate root: `COMPONENT_COUNT` (12
numbers in an attribution row), `TICK_COMPONENT_COUNT` (9 in a tick row),
`RNG_STREAM_WIDTH` (5 per random stream), `ENGINE_RNG_STREAMS` (10 streams)
and the others listed in the `widths` module. `EngineRngState::to_words`
and `from_words` pack and read the streams at those widths. A width derived from
something else, such as `S_COMPONENT_KEYS.len() + 1`, keeps compiling when
the engine gains a slot and under-sizes the buffer. A test pins every
value, and a change to one is a breaking change with its own CHANGELOG
line.

**Measure a day change from `prior_closes`.** For a close-to-close change
use `engine.prior_closes()`, the previous session's last print, and
`engine.last_closes()` for the session just closed. Each stock's
`previous_close` is the anchor the engine reads the day's return from, and it
is not that last print, because the close re-marks prices to newly published
macro data. From `pt-v21` it is the price the night started from, after the
re-mark and before the overnight move. On earlier presets it is the day's
opening price. Neither array of closes is part of the trajectory, and a host
that saves an engine between days carries them with `restore_closes`.

**Read the crisis line from the engine.** The VIX level above which the
crisis behaviour runs is a preset coefficient, 30.88325108 from `pt-v13` on
and 25.5 before. Read it with `engine.crisis_vix_threshold()` rather than
copying it, and `engine.vix_above_crisis_threshold()` applies the same
strict test the engine's gates use. It is settable like any coefficient:
`ModelParams::preset("pt-v22")?.with_override("crisis_vix_threshold", x)`.
The dollar's safe-haven bid has its own threshold,
`usd_crisis_vix_threshold`, 25.5 on every preset.

## Versions and API stability

The crate takes the Python package's version number and, from 0.10.0,
follows [Cargo's semver rules](https://doc.rust-lang.org/cargo/reference/semver.html)
for its public API. While the version is 0.x, a minor release (0.10 to
0.11) may break the API and a patch release (0.10.0 to 0.10.1) does not.
So `tradefloor = "0.13"` takes every patch release of 0.13 safely. The
release workflow runs `cargo semver-checks` against the newest published
crate and refuses to publish a patch release that breaks the API. Every break in a
minor release is listed in the CHANGELOG, and so is every change to a
state width or to what a constructor does with its arguments, which the
compiler cannot catch for you.

Releases before 0.10.0 did not follow this. 0.8.5 broke code written for
0.8.1, and `tradefloor = "=0.8.1"` stays on the old API.

## Building structs and matching enums

Every public struct with public fields is `#[non_exhaustive]`, so a release
can add a field without breaking your build. Outside this crate a struct
literal does not compile, `..Default::default()` included, and a pattern that
destructures one needs a trailing `..`. Build one with its constructor or
`Default`, then set or read fields on the value. `TickRequest::new` gives a
quiet tick, and the host sets the fields it needs:

```rust
# use tradefloor::engine::TickRequest;
# use tradefloor::market::{GameTime, NewsEvent};
let mut news = NewsEvent::default();
news.company_id = Some("ACME-0".to_string());
news.price_impact = Some(0.02);
let news = [news];

let mut request = TickRequest::new(GameTime::new(9, 30, 3));
request.volatility_multiplier = 0.9;
request.news = &news;
```

A host-built company follows the same shape. `TickStock::new(price,
shares_outstanding)` opens the stock at `price` with everything else empty,
and `TickCompany::new(id, ticker, sector, stock)` lists it:

```rust
# use tradefloor::market::{TickCompany, TickStock};
let base = tradefloor::sectors::by_key("technology").unwrap().base_daily_variance();
let mut stock = TickStock::new(120.0, 5e7);
stock.avg_volume = 2e6;
stock.garch_variance = base;
stock.beta = Some(1.3);
let mut company = TickCompany::new("ACME-0", "ACME", "technology", stock);
company.eps = Some(6.0);
```

The constructors for the structs a host builds:

| Struct | Build it with |
|---|---|
| `market::GameTime` | `GameTime::new(hour, minute, day_of_week)` |
| `market::TickStock` | `TickStock::new(price, shares_outstanding)` |
| `market::TickCompany` | `TickCompany::new(id, ticker, sector, stock)` |
| `market::OrderVolume` | `OrderVolume::new(buy, sell)` or `Default` |
| `market::NewsEvent`, `market::NewsImpactEntry` | `Default` |
| `engine::TickRequest` | `TickRequest::new(time)` |
| `engine::DayCloseRequest` | `DayCloseRequest::new(daily_innovations, sector_base_variances)` |
| `engine::DayAdvanceRequest` | `DayAdvanceRequest::new(game_day, timestamp)` |
| `economy::EconomyState` | `create_initial_economy_state(&options)` or `Default` |
| `economy::InitialEconomyOptions` | `Default` |
| `economy::CentralBankState` | `CentralBankState::new(start_timestamp)` or `Default` |
| `economy::EconomicShock` | `EconomicShock::new(kind, severity, gdp_impact)` |
| `rng::RngState`, `engine::EngineRngState` | `from_words`, from what `to_words` wrote |
| `universe::InstrumentInit` | `InstrumentInit::new(ticker, sector, initial_price, shares_outstanding)` |
| `agent_book::AgentOrder` | `AgentOrder::new(id, agent, ticker, side, limit, quantity, mode)` |
| `agent_book::BookState`, `engine::GdpPublication` | `Default` |

The inputs to the model's component functions, such as
`market::TickInputs`, `economy::DailyInputs`, `market::CloseInputs` and
`microstructure::CompanyMicrostructure`, have a `new` or `Default` too, and
each one's documentation says what it fills in. Structs the engine only
hands back, such as `engine::DayAdvanceOutcome` and `agent_book::AgentFill`,
have no constructor because a host never builds one.

Every public enum except `order_book::Side` is `#[non_exhaustive]` as well,
so a release can add a variant. Outside the crate a `match` on one needs a
wildcard arm, which decides what a variant from a later release means to the
host:

```rust
# use tradefloor::economy::ShockKind;
fn name(kind: ShockKind) -> Option<&'static str> {
    match kind {
        ShockKind::OilShock => Some("oilShock"),
        ShockKind::Pandemic => Some("pandemic"),
        ShockKind::War => Some("war"),
        ShockKind::Other => Some("other"),
        _ => None,
    }
}
```

## Saving the random streams

A host that keeps the whole engine uses `snapshot`. One that packs its own
arrays saves the random streams with `to_words`, which writes a stream as
`RNG_STREAM_WIDTH` numbers and the engine's ten as `ENGINE_RNG_STATE_WIDTH`,
and `from_words` reads them back:

```rust
# use tradefloor::engine::{Engine, EngineRngState};
# let companies = tradefloor::universe::random_universe(4, 1)
#     .iter().enumerate().map(|(i, g)| g.to_init().to_tick_company(i)).collect();
# let mut engine = Engine::new(
#     1,
#     companies,
#     Default::default(),
#     Default::default(),
#     tradefloor::sectors::keys().iter().map(|s| s.to_string()).collect(),
# );
let saved: Vec<f64> = engine.rng_state().to_words().to_vec();
assert_eq!(saved.len(), tradefloor::ENGINE_RNG_STATE_WIDTH);
engine.set_rng_state(EngineRngState::from_words(&saved)?);
# Ok::<(), String>(())
```

The words run in stream-id order, five per stream:

| words | stream | words | stream |
|---|---|---|---|
| 0 to 4 | market | 25 to 29 | news |
| 5 to 9 | economy | 30 to 34 | volume_idio |
| 10 to 14 | external | 35 to 39 | overnight |
| 15 to 19 | jumps | 40 to 44 | market_vol_level |
| 20 to 24 | volume | 45 to 49 | crisis_epicentre |

`EngineRngState::STREAM_NAMES` lists the same order. The struct declares
its `volume_idio` field before `news`, the reverse of the words, so a host
that packs the fields as declared puts those two streams in each other's
slots, and `from_words` restores them swapped without an
error, because both are valid streams. A host that already saved states
that way swaps the two blocks once when it loads one. To stay clear of the
order, save the streams under their names with `to_named_words` and read
them back with `from_named_words`, which matches by name and refuses an
unknown, repeated or missing stream.

Each stream is the LCG state and increment as the raw bits of an `f64`,
the Box-Muller spare or NaN for none, and the two draw counts. The first
two words are bit patterns and some are NaNs, so move them as bytes:
JavaScript may rewrite a NaN's bits and JSON has no NaN. A rewritten NaN
has an even increment word, and `from_words` refuses one.

## Scope of this crate

The published crate carries the engine, the unit tests in its source
modules and thirteen integration tests that run standalone:
`circuit_breaker`, `depth_counterfactual`, `fed_put`, `host_constructors`,
`host_day_restore`, `maker_ladder_allocations`, `platform_maths`, `postcut`,
`roster_mutation`, `shares_outstanding`, `snapshot_restore`,
`stream_alignment` and `vix_target_input`. The parity corpus that pins the
engine's output is 140 MB of fixtures and stays in the repository, so the
tests that read it are left out of the package rather than shipped in a
state where they cannot pass.

In the repository, the `suite.yml` workflow runs `cargo test --release`
with the parity corpus, `cargo clippy` with warnings as errors, a build on
the declared minimum Rust (1.83) and `cargo doc` with warnings as errors.
Before it publishes, `release.yml` packages the crate and runs
`cargo test --offline` on the package.

The minimum Rust is 1.83. A default build needs nothing more. The `python`
feature brings in `arrow`, and on Rust 1.83 or 1.84 a fresh resolve of its
dependencies reaches a `getrandom` that needs Rust 1.85. Resolve with a
Cargo of 1.84 or later, told to prefer releases your Rust can build, and
hold two crates back, as the workflow does:

```sh
CARGO_RESOLVER_INCOMPATIBLE_RUST_VERSIONS=fallback cargo generate-lockfile
cargo update -p const-random --precise 0.1.18
cargo update -p const-random-macro --precise 0.1.16
```

## Licence

MIT or Apache-2.0, at your option. See `LICENSE-MIT` and `LICENSE-APACHE`.
