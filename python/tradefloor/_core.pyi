"""Type stubs for the compiled extension.

PyO3 generates `__text_signature__`, so `inspect.signature` and IDE parameter
hints already work. What it cannot generate is TYPES, so without this file a
type checker treats the whole package as `Any` and a library sitting inside a
larger research codebase gets no checking at its boundary.

Two conventions are encoded here that the runtime enforces and the types make
visible:

- Columnar reads return `bytes`, not arrays. They are raw little-endian f64,
  read with `numpy.frombuffer(buf, dtype="<f8")`. Typing them as `bytes` is
  honest about what crosses the boundary; calling them `ndarray` would imply a
  numpy dependency the core does not have.
- `Optional[float]` where the core distinguishes absence from zero. That is
  not decoration: an absent bond yield falls through to the policy rate while
  a zero yield is used as given, and the two produce different markets.
"""

from typing import Any, Iterable, Literal, Sequence

__version__: str

Side = Literal["buy", "sell"]
MarketStatusName = Literal["open", "pre_market", "after_hours", "closed"]
CycleName = Literal["expansion", "peak", "contraction", "trough", "recovery"]
Grain = Literal["tick", "day"]
ColumnField = Literal[
    "price", "previous_close", "previous_tick_price", "open", "high", "low",
    "volume", "avg_volume", "market_cap", "mispricing_s",
    "mispricing_s_prev_close", "mispricing_momentum", "last_daily_return",
    "maker_inventory", "garch_variance", "beta", "short_interest",
    "float_shares", "dividend",
]
# The twelve names `Engine.attribution` accepts, in `Engine.FACTORS` order.
FactorName = Literal[
    "reversion", "momentum", "crowd_lean",
    "company_news", "order_flow_impact", "short_squeeze_effect", "random_noise",
    "circuit_breaker", "jump", "overnight", "fair_value_shift", "dividend",
]

class ValidationError(ValueError):
    """Construction input rejected at the boundary."""

class OrderError(ValueError):
    """An order rejected by a market rule."""

# ---------------------------------------------------------------------------
# Layer 1
# ---------------------------------------------------------------------------

class GameRng:
    def __init__(self, seed: int, sequence: int) -> None: ...
    def next_float(self) -> float: ...
    def next_normal(self) -> float: ...
    def next_int(self, min: int, max: int) -> int: ...
    def next_bool(self, p: float) -> bool: ...
    def __copy__(self) -> GameRng: ...
    def __deepcopy__(self, memo: Any) -> GameRng: ...

class FairValue:
    fair_value: float
    target_pe: float
    sector_anchor_pe: float
    rate_adjustment: float
    qe_adjustment: float
    book_value_path: bool

def fair_value(
    *,
    eps: float | None = ...,
    sector: str,
    revenue_growth: float | None = ...,
    federal_funds_rate: float = ...,
    corporate_bond_yield: float | None = ...,
    qe_pe_boost: float | None = ...,
    book_value_per_share: float | None = ...,
    neutral_discount_rate: float | None = ...,
    qe_assets_ratio: float | None = ...,
    qe_pe_gain: float | None = ...,
    qe_pe_stock_gain: float | None = ...,
    rate_pe_sensitivity: float | None = ...,
    fair_value_book_floor: float | None = ...,
    model: str | ModelParams | None = ...,
) -> FairValue: ...

class MispricingState:
    s: float
    s_prev: float
    def __init__(self, s: float = ..., s_prev: float | None = ...) -> None: ...

def step_mispricing_daily(
    state: MispricingState, *, innovation: float = ..., shock: float = ...
) -> MispricingState: ...
def apply_mispricing(fair_value: float, s: float) -> float: ...
def characteristic_root_moduli(
    phi: float | None = ..., theta: float | None = ...
) -> tuple[float, float]: ...
def crowd_adjusted_root_moduli() -> tuple[float, float]: ...
def impulse_response(
    horizon_days: int, phi: float | None = ..., theta: float | None = ...
) -> list[float]: ...
def stationary_sigma(
    innovation_sigma: float, *, phi: float | None = ..., theta: float | None = ...
) -> float | None: ...

class PriceLevel:
    price: float
    quantity: float
    orders: int

class Fill:
    price: float
    quantity: float
    maker_order_id: str
    maker_id: str
    taker_id: str
    taker_side: str

class MatchResult:
    fills: list[Fill]
    unfilled: float
    average_price: float | None
    resting_order_id: str | None

class SweepCost:
    average_price: float
    worst_price: float
    filled: float

class OrderBook:
    company_id: str
    best_bid: float | None
    best_ask: float | None
    mid_price: float | None
    spread: float | None
    def __init__(self, company_id: str, last_price: float | None = ...) -> None: ...
    def post_limit(
        self, side: Side, price: float, quantity: float, *,
        owner: str, order_id: str | None = ...,
    ) -> str: ...
    def submit(
        self, side: Side, quantity: float, *, taker: str = ...,
        limit_price: float | None = ..., post_remainder: bool = ...,
        order_id: str | None = ...,
    ) -> MatchResult: ...
    def append_maker_level(
        self, side: Side, price: float, quantity: float, *, owner: str
    ) -> str | None: ...
    def sweep_cost(self, side: Side, quantity: float) -> SweepCost | None: ...
    def price_levels(self, side: Side, max_levels: int = ...) -> list[PriceLevel]: ...
    def depth(self, side: Side) -> float: ...
    def cancel_order(self, order_id: str) -> bool: ...
    def cancel_all_for(self, owner_id: str) -> int: ...

# ---------------------------------------------------------------------------
# Layer 2
# ---------------------------------------------------------------------------

class Instrument:
    """One tradable company.

    ``short_interest`` is a SHARE COUNT, not a fraction: the squeeze rule
    divides it by the float. Values strictly between 0 and 1 are refused for a
    company with a meaningful share count, because that is what a fraction
    looks like and the mistake is otherwise silent -- three hundredths of one
    share gives a ratio of 3e-11 and a squeeze that can never fire.
    """

    ticker: str
    sector: str
    initial_price: float
    shares_outstanding: float
    eps: float | None
    book_value_per_share: float | None
    revenue_growth: float | None
    avg_volume: float
    beta: float
    short_interest: float
    market_cap: float
    def __init__(
        self, ticker: str, sector: str, *, initial_price: float,
        shares_outstanding: float, eps: float | None = ...,
        book_value_per_share: float | None = ..., revenue_growth: float | None = ...,
        avg_volume: float = ..., beta: float = ..., short_interest: float = ...,
    ) -> None: ...

class Macro:
    vix: float
    federal_funds_rate: float
    corporate_bond_yield: float | None
    inflation_rate: float
    qe_pe_boost: float
    qe_assets_ratio: float
    fear_greed_index: float
    cycle: str
    def __init__(
        self, *, vix: float = ..., federal_funds_rate: float = ...,
        corporate_bond_yield: float | None = ..., inflation_rate: float = ...,
        qe_pe_boost: float = ..., qe_assets_ratio: float = ...,
        fear_greed_index: float = ..., cycle: CycleName = ...,
    ) -> None: ...

class News:
    ticker: str | None
    sector: str | None
    price_impact: float
    def __init__(
        self, *, ticker: str | None = ..., sector: str | None = ...,
        price_impact: float = ...,
    ) -> None: ...

class NewsImpact:
    ticker: str | None
    sector: str | None
    sectors: list[str]
    remaining_impact: float
    reversal_phase: bool
    def __init__(
        self, *, ticker: str | None = ..., sector: str | None = ...,
        sectors: Sequence[str] | None = ..., remaining_impact: float = ...,
        reversal_phase: bool = ...,
    ) -> None: ...

class TickResult:
    market_status: str
    draws_consumed: int
    active: int

class ArrowStream:
    num_rows: int
    num_batches: int
    columns: list[str]
    def __arrow_c_stream__(self, requested_schema: Any = ...) -> Any: ...

class ModelParams:
    """An immutable model coefficient set: a shipped preset or a named
    deviation from one. Parameters read as attributes."""
    fingerprint: str

    @staticmethod
    def from_preset(name: str = ..., **overrides: float) -> "ModelParams": ...
    @staticmethod
    def from_preset_unchecked(name: str = ..., **overrides: float) -> "ModelParams": ...
    @staticmethod
    def identity_breaks(
        params: "ModelParams", preset: str = ...
    ) -> list[dict[str, Any]]: ...
    @staticmethod
    def from_dict(values: dict[str, Any]) -> "ModelParams": ...
    @staticmethod
    def settable() -> list[str]: ...
    @staticmethod
    def digest_silent_at_zero() -> list[str]: ...
    @staticmethod
    def digest_silent_at_default() -> dict[str, float]: ...
    def to_dict(self) -> dict[str, Any]: ...
    def __getattr__(self, name: str) -> float: ...

class Engine:
    FACTORS: list[str]
    # The layout version `state_snapshot` writes as "state_schema".
    STATE_SCHEMA: int
    tickers: list[str]
    draws_consumed: int
    len: int
    # `cycle` here is the phase as published: under `cycle_publication_lag`,
    # the phase of that many sessions before.
    macro_state: Macro
    # Every field `pin_macro` writes, in the units it takes. Distinct from
    # `macro_state`, which is the seven-field `Macro` object, and from
    # `state_snapshot()["economy"]`, which is the core's percent form.
    # `cycle` and `gdp_growth` are the published figures: under
    # `cycle_publication_lag` the phase of that many sessions before, and
    # under `gdp_publication_lag` the last quarter's mean growth as released.
    # A pinned phase or growth reads back only once it is published.
    # `state_snapshot()["economy"]` holds the true phase and growth.
    macro_fields: dict[str, Any]
    model: ModelParams
    model_fingerprint: str
    model_params: dict[str, Any]
    order_log: list[dict[str, Any]]
    recorded_days: int
    recorded_book_rows: int
    session_ticks_written: int
    # Calls to fork, state_snapshot and restore_state on this engine. Not
    # market state; a fork starts at zero. The sandbox's tamper check reads it.
    copy_count: int
    # Ticks since the current day's open; None before this engine (or a
    # restored one) has opened a day.
    session_tick: int | None

    def __init__(
        self, *, seed: int, universe: Sequence[Instrument],
        macro_state: Macro | None = ...,
        model: str | ModelParams | None = ...,
        population: Any | None = ...,
    ) -> None: ...
    def __len__(self) -> int: ...
    # The population the engine was built with (`tradefloor.Population`),
    # or None for an isolated engine.
    @property
    def population_fingerprint(self) -> str | None: ...
    def population_spec(self) -> dict[str, Any] | None: ...
    def population_report(self) -> list[dict[str, Any]]: ...

    def open_market(self, *, day: int | None = ...) -> None: ...
    def close_market(self) -> None: ...
    def tick(
        self, hour: int, minute: int, day_of_week: int, *, volatility: float = ...,
        news: Sequence[News] | None = ...,
        news_impacts: Sequence[NewsImpact] | None = ...,
        order_flow: dict[str, tuple[float, float]] | None = ...,
    ) -> TickResult: ...
    # Start each session of a day where the previous one ended. The time of
    # day sets the activity profile, so an earlier start (9:30 every time,
    # say) replays those minutes and raises a RuntimeWarning.
    # `harness.session_clock(start, step, ticks_per_step)` returns each
    # step's start, or pass (9 + m // 60, m % 60) with m = 30 plus the ticks
    # already run today.
    def run_session(
        self, hour: int, minute: int, day_of_week: int, ticks: int, *,
        volatility: float = ..., close_at_end: bool = ...,
        news: Sequence[News] | None = ...,
        news_impacts: Sequence[NewsImpact] | None = ...,
        fills: dict[str, tuple[float, float]] | None = ...,
        flow_per_tick: dict[str, tuple[float, float]] | None = ...,
        # Refused at runtime since 0.8.5; typed None so a checker says so
        # first. Use `fills` for an agent's trades, `flow_per_tick` for a
        # standing rate.
        order_flow: None = ...,
    ) -> int: ...
    def run_days(
        self, days: int, *, hour: int = ..., minute: int = ...,
        day_of_week: int = ..., ticks_per_day: int = ..., volatility: float = ...,
        record: bool = ..., first_day: int | None = ...,
        ledger: Any | None = ...,
    ) -> int: ...
    def run_until(
        self, *, ticker: str, above: float | None = ..., below: float | None = ...,
        max_ticks: int = ..., hour: int = ..., minute: int = ...,
        day_of_week: int = ..., volatility: float = ...,
    ) -> int | None: ...

    # Columnar reads. Raw little-endian f64 bytes, not arrays -- read with
    # numpy.frombuffer(buf, dtype="<f8"). Typed as bytes because that is what
    # crosses the boundary; calling it ndarray would imply a dependency the
    # core does not have.
    def prices(self) -> bytes: ...
    def column(self, field: ColumnField) -> bytes: ...
    def dividends_today(self) -> list[float]: ...
    def distributions(self, day: int | None = None) -> Any: ...
    @property
    def day_count(self) -> int: ...
    # The twelve sum to the day's change in `mispricing_s`. On pt-v20 most
    # of a price's move is fair value moving, which they do not split up.
    def attribution(self, factor: FactorName) -> bytes: ...
    # The day's noise the per-name GJR steps on at the close: `random_noise`,
    # and under a night split the night's noise too, which `attribution`
    # books in `overnight` alone.
    def garch_innovation(self) -> bytes: ...
    # The earnings reports ahead (dates only), and the surprise each name's
    # opening print realised at the last open; empty and zero off the
    # calendar (`earnings_surprise_sigma` 0.0, every preset).
    def earnings_calendar(self, horizon: int = 63) -> list[dict[str, Any]]: ...
    def earnings_surprises(self) -> bytes: ...
    # The rate indices' own decomposition; zero in every equity's slot.
    RATE_COMPONENTS: list[str]
    def rate_attribution(
        self, component: Literal["carry", "duration", "convexity", "flow"]
    ) -> bytes: ...
    # One dict per rate index held (spec and state); empty without them.
    @property
    def rate_instruments(self) -> list[dict[str, Any]]: ...
    # The curve now, fractional; `investment_grade` only with rate indices.
    @property
    def curve(self) -> dict[str, float]: ...
    # The price index (`index_level_listed`): `level`, `close`, `divisor` and
    # `constituents`. None with the switch off.
    @property
    def index_level(self) -> dict[str, Any] | None: ...
    # The VIX within a session (`vix_intraday_live`): the projection of
    # tonight's published VIX on the session so far; the published VIX
    # outside one. None with the switch off.
    @property
    def live_vix(self) -> float | None: ...
    # The skew premium's noise now (`surface_skew_noise_sd`), skewness units
    # (a SKEW move is -10 times it). None with the dial at 0.0.
    @property
    def skew_noise(self) -> float | None: ...
    # Whether the model lists futures of any family: a property of the
    # model, True before the first close lists a VIX future. False on every
    # shipped preset.
    @property
    def lists_futures(self) -> bool: ...
    # Whether the model lists index options (`options_index_listed`). False
    # on every shipped preset.
    @property
    def lists_options(self) -> bool: ...
    # Whether the model lists American options on its names
    # (`options_names_listed`). False on every shipped preset.
    @property
    def lists_name_options(self) -> bool: ...
    # The tickers whose options are listed now, in roster order.
    def name_option_roots(self) -> list[str]: ...
    # The next scheduled meeting's change, percentage points, on the
    # economy as published and on the Fed's own reading: `(published, own)`,
    # the shadows `policy_anticipation_guidance` blends. None without a
    # forecast. A read.
    def policy_shadows(self) -> tuple[float, float] | None: ...
    # The forecast the last close computed (`forecast_horizon_sessions`):
    # `day`, `horizon`, and per horizon `vix`, `index_variance`,
    # `policy_rate` (fractional), `oil`, and `name_variance` by ticker. None
    # with the dial at 0 and before the first close.
    def forecast(self) -> dict[str, Any] | None: ...
    # The listed contracts, the index futures (`futures_index_listed`), the
    # VIX futures (`futures_vix_listed`), the policy-rate and term-rate
    # futures (`futures_rates_listed`), the oil futures
    # (`futures_oil_listed`) and the index options (`options_index_listed`):
    # `symbol`, `root`, `kind`, `expiry` (a session number), `roll`,
    # `multiplier`, `tick`, `settlement` and `front`, and an option's `right`
    # and `strike`. Empty with all off.
    def contracts(self) -> list[dict[str, Any]]: ...
    # A listed contract's quote: `bid`, `ask`, `mid`, `price`, `fair`,
    # `mark`, `basis_bp`, `index`, `rate` (fractional), `dividends`,
    # `sessions_to_expiry`, `multiplier`, `tick`, `daily_volume`,
    # `initial_margin`, `maintenance_margin`, `symbol`, `kind`, `expiry`,
    # `expected` and `premium`
    # (a VIX or rate future's; None for an index future) and `loading` (a VIX
    # future's). An index option's is a `chain` row with its scan margin.
    # Raises for a symbol not listed.
    def quote(self, symbol: str) -> dict[str, Any]: ...
    # The final settlements at session `day`, or all with None: `symbol`,
    # `root`, `kind`, `session`, `value`, `reference`, `event`
    # ("settlement", or a single-name option's "exercise" or "assignment"),
    # `agent`, `quantity`, `shares` and `cash` (the party's side of an
    # exercise; None and zeros on a settlement).
    def settlements(self, day: int | None = ...) -> list[dict[str, Any]]: ...
    # Instruct the exercise of contracts of a single-name option held long
    # at the next close (`options_names_listed`); returns the contracts
    # instructed for it. Raises OrderError where it cannot be made.
    def exercise(self, agent: str, symbol: str, quantity: float) -> float: ...
    # The position limit on a listed option, contracts per agent
    # (`option_position_limit`); None with the dial at 0.0.
    def position_limit(self, symbol: str) -> float | None: ...
    # Withdraw an agent's exercise instructions on a symbol; returns the
    # contracts withdrawn.
    def cancel_exercise(self, agent: str, symbol: str) -> float: ...
    # The exercise instructions waiting for the close: `agent`, `symbol`,
    # `quantity`.
    def exercise_instructions(self, agent: str | None = ...) -> list[dict[str, Any]]: ...
    # Rows AX1 and AX2 at the last close, as sentences; empty when they hold.
    def exercise_violations(self) -> list[str]: ...
    # Steps of the night session for index futures (`night_session_steps`),
    # the rest of the night with None; returns the steps walked.
    def run_night(self, steps: int | None = ...) -> int: ...
    # The options at one expiry, the index's (`options_index_listed`) or a
    # listed name's (`options_names_listed`, a tree's quotes), by strike,
    # the call before the put: the dealer's `bid`, `ask`, sizes, `mid`, `iv`,
    # the surface's `fair` and `surface_iv`, `delta`, `gamma`, `vega`,
    # `theta`, the carry, `multiplier`, `tick` and `open_interest`.
    def chain(self, root: str, expiry: int) -> list[dict[str, Any]]: ...
    # The implied-volatility surface on the index (`surface_ssvi`), or on a
    # listed name (`options_names_listed`).
    def surface(self, root: str = ...) -> VolSurface: ...
    # The scan's initial margin on `(symbol, signed contracts)` pairs of
    # options, and `(ticker, signed shares)` of the stock beside a name's
    # options, dollars: the worst loss over the scan's moves (under
    # `margin_option_scan_range`, ten moves over plus and minus that share of
    # a name's price), at least `margin_option_minimum` a unit of each
    # option; None with margin or options off.
    def option_margin(self, positions: list[tuple[str, float]]) -> float | None: ...
    # The scan's margin on `(ticker, signed shares)` of stock held alone in
    # listed names: the shares times the scan's move of the name (under
    # `margin_option_scan_range`, that share of their value); None with
    # margin or the name options off.
    def stock_margin(self, positions: list[tuple[str, float]]) -> float | None: ...
    # Static-arbitrage violations on every listed chain (row SV2).
    def option_arbitrage(self, root: str = ...) -> list[str]: ...
    # Each listed expiry read off its chain, in expiry order: `root`,
    # `expiry`, `sessions_to_expiry`, `forward`, `strike_low`, `strike_high`,
    # `strike_step`, `atm_iv`, `put_25d_iv`, `call_25d_iv`, `skew_25d` (the
    # put's less the call's). Empty with `options_index_listed` off.
    def option_expiries(self, root: str = ...) -> list[dict[str, Any]]: ...
    # The `random_noise` column split into the three draws it sums.
    def noise_split(self, part: Literal["market", "sector", "idio"]) -> bytes: ...
    def session_prices(self) -> bytes: ...
    def session_volumes(self) -> bytes: ...
    def session_mispricing_s(self) -> bytes: ...

    # `day=None` is every recorded day; `day=N` is that day alone, and a
    # day that was never recorded raises rather than returning nothing.
    # At tick grain `volume` is the running total since the day's open.
    def bars(
        self, *, day: int | None = ..., minutes: int | None = ...,
        grain: Grain | None = ...,
    ) -> ArrowStream: ...
    def truth(self, *, day: int | None = ...) -> ArrowStream: ...
    # day, tick, instrument_id, print, model_price, shock, absorbed, clamp,
    # repriced, and -- only when `settle_depth_counterfactual(True)` ran
    # before the session -- unbounded_print and liquidity_share. `clamp` is
    # the print breaker's part of `absorbed`; the book's is `absorbed -
    # clamp`. `repriced` is what was written to the price between the last
    # print and the tick (the close's re-mark under
    # `macro_publication_repricing`), so `repriced + shock + absorbed` is the
    # move from the last print. The schema's one metadata key says which
    # shape came back and why.
    def prints(self, *, day: int | None = ...) -> ArrowStream: ...
    def settle_depth_counterfactual(self, on: bool = ...) -> None: ...
    # Row d holds the values day d traded under, recorded before its close.
    # Compare row d + 1 with row d for the move day d caused; the last
    # close's values are on `macro_state`.
    def macro_table(self) -> ArrowStream: ...
    # One row per listed contract per recorded day, read at `record`; empty
    # on a model that lists no futures. `schema_version` metadata "1".
    def futures_bars(self, day: int | None = None) -> ArrowStream: ...
    # `settlements(day)` as Arrow: `session`, `symbol`, `root`, `kind`,
    # `value`, `reference`. `schema_version` metadata "1".
    def settlements_table(self, day: int | None = None) -> ArrowStream: ...
    # The index options' chains now as Arrow (`option_quotes`), every listed
    # expiry's or `expiry`'s: one row per option, with `day` the day count
    # when read; empty with `options_index_listed` off. `schema_version`
    # metadata "1".
    def chain_table(self, root: str = ..., expiry: int | None = None) -> ArrowStream: ...
    def book_table(self) -> ArrowStream: ...
    # `reseed`: None for plain copies; an int k gives copy i the reseed k + i,
    # a list of `count` ints one each. A reseed changes the random future,
    # not the world (the bindings say what moves).
    def fork(
        self, count: int = ..., reseed: int | Sequence[int] | None = ...
    ) -> list["Engine"]: ...
    def state_hash(self) -> str: ...
    def state_snapshot(self) -> dict[str, Any]: ...
    # `state_snapshot()["economy"]`, without counting in `copy_count`.
    def economy(self) -> dict[str, Any]: ...
    # `state_snapshot().get("dividend")`, without counting in `copy_count`.
    def dividend_states(self) -> bytes | None: ...
    def restore_state(self, snapshot: dict[str, Any]) -> None: ...
    def record(self, day: int) -> None: ...
    def clear_recording(self) -> None: ...
    def snapshot_book(
        self, *, day: int = ..., tick: int = ..., levels: int = ...
    ) -> int: ...

    # A ticker's book, or a listed contract's by its symbol.
    def book(self, ticker: str) -> OrderBook: ...
    # Agents' orders against this market's book, or a listed contract's
    # (`ticker` its symbol, `IDX.F0119`). `quantity` is
    # signed, positive to buy; `limit_price=None` is a market order. The
    # dicts' fields are listed on the bindings.
    def submit(
        self, agent: str, ticker: str, quantity: float, *,
        limit_price: float | None = ..., order_id: str | None = ...,
    ) -> dict[str, Any]: ...
    def submit_many(self, orders: Sequence[dict[str, Any]]) -> list[dict[str, Any]]: ...
    def cancel(self, order_id: str, *, agent: str | None = ...) -> bool: ...
    def open_orders(self, agent: str | None = ...) -> list[dict[str, Any]]: ...
    def take_fills(self, agent: str | None = ...) -> list[dict[str, Any]]: ...
    def take_impacts(self, agent: str | None = ...) -> list[dict[str, Any]]: ...
    @property
    def book_live(self) -> bool: ...
    @property
    def night_walked(self) -> bool: ...
    def arrival_order(self, day: int, step_of_day: int,
                      labels: list[str]) -> list[str]: ...
    def list_instrument(self, instrument: Instrument) -> int: ...
    def delist(self, index: int) -> str: ...
    def index_of(self, ticker: str) -> int | None: ...
    def pin_macro(
        self, *, vix: float | None = ..., federal_funds_rate: float | None = ...,
        corporate_bond_yield: float | None = ..., inflation_rate: float | None = ...,
        qe_pe_boost: float | None = ..., qe_assets_ratio: float | None = ...,
        fear_greed_index: float | None = ...,
        gdp_growth: float | None = ..., unemployment_rate: float | None = ...,
        tariff_rate: float | None = ..., oil_price: float | None = ...,
        cycle: CycleName | None = ...,
        epicentre: str | None = ...,
        vix_sets_variance: bool = ...,
        treasury_yield_2y: float | None = ...,
        treasury_yield_10y: float | None = ...,
        corporate_spread: float | None = ...,
    ) -> None: ...
    @property
    def vix_sets_variance_pending(self) -> bool: ...
    def set_avg_volume(self, values: Sequence[float]) -> None: ...
    def fundamentals(self) -> tuple[list[float], list[float], list[float]]: ...
    def fair_values(self) -> list[float]: ...
    def set_fundamentals(self, eps: Sequence[float], book_value_per_share: Sequence[float],
                         revenue_growth: Sequence[float]) -> None: ...
    def note_market_earnings(self, log_factor: float) -> None: ...
    def shares_outstanding(self) -> list[float]: ...
    def set_shares_outstanding(self, shares: Sequence[float]) -> None: ...
    def set_vix_target_premium(self, points: float, half_life_sessions: float = 0.0) -> None: ...
    def vix_target_premium(self) -> tuple[float, float]: ...
    def set_vix_target_floor(self, floor: float | None) -> None: ...
    def vix_target_floor(self) -> float | None: ...
    def draw_uniform(self) -> float: ...
    def draw_normal(self) -> float: ...
    @property
    def crisis_episode(self) -> tuple[bool, int, str | None]: ...
    def draws_by_stream(self) -> dict[str, int]: ...
    def index_variance_terms(self) -> dict[str, float] | None: ...
    def market_variance_target(self) -> tuple[float, float | None] | None: ...
    @staticmethod
    def surgery_draws(seed: int, stream: str, surgery_seed: int,
                      kinds: Sequence[str]) -> list[float]: ...
    # The process-wide cache of engines whose build played a market
    # prehistory. A hit is the same engine to the bit; 0 turns it off.
    @staticmethod
    def set_opening_cache_capacity(entries: int) -> None: ...
    @staticmethod
    def opening_cache_info() -> dict[str, int]: ...
    def market_jump_intensity(self) -> float: ...
    def set_day(self, day: int) -> None: ...
    def stream_positions(self) -> dict[str, tuple[int, int]]: ...
    def patch_draws(self, patches: list[tuple[str, str, int, float]]) -> None: ...
    def draw_patches(self) -> list[tuple[str, str, int, float]]: ...
    def trace_draws(self, stream: str, from_day: int, to_day: int) -> None: ...
    def draw_log(
        self, stream: str, from_day: int, to_day: int
    ) -> list[tuple[tuple[str, str, int], float, int, str, int]]: ...
    def day_marks(self) -> list[dict[str, Any]]: ...
    # The current news day's endogenous events: ticker, sector,
    # price_impact (the answer key; never an agent's), day.
    def session_news(self) -> list[dict[str, Any]]: ...
    def market_day_layout(
        self, day: int
    ) -> list[tuple[int, int, int, int]] | None: ...
    def keep_explanations(self, from_day: int, to_day: int) -> None: ...
    def explain(self, ticker: str, day: int) -> Any: ...

class VolSurface:
    # An implied-volatility surface (`Engine.surface`): `t` in sessions from
    # when it was read, `k` = ln(K / F).
    @property
    def root(self) -> str: ...
    @property
    def vix(self) -> float: ...
    @property
    def rho(self) -> float: ...
    @property
    def eta(self) -> float: ...
    @property
    def gamma(self) -> float: ...
    @property
    def skewness_target(self) -> float | None: ...
    @property
    def reached(self) -> bool: ...
    @property
    def skew(self) -> float: ...
    @property
    def elapsed(self) -> float: ...
    def theta(self, t: float) -> float: ...
    def total_variance(self, k: float, t: float) -> float: ...
    def iv(self, k: float, t: float) -> float: ...
    def forward(self, t: float) -> float: ...
    def rate(self, t: float) -> float: ...
    def dividends(self, t: float) -> float: ...
    def strip_vix(self, t: float) -> float | None: ...
    def strip_skew(self, t: float) -> float | None: ...
    def check(self) -> str | None: ...

class EngineBatch:
    seeds: list[int]
    tickers: list[str]
    draws_consumed: list[int]
    shape: tuple[int, int]
    model: ModelParams
    model_fingerprint: str
    def __init__(
        self, *, seeds: Sequence[int], universe: Sequence[Instrument],
        macro_state: Macro | None = ...,
        model: str | ModelParams | None = ...,
    ) -> None: ...
    def __len__(self) -> int: ...
    def open_market(self) -> None: ...
    def tick(
        self, hour: int, minute: int, day_of_week: int, *, volatility: float = ...
    ) -> None: ...
    def run_session(
        self, hour: int, minute: int, day_of_week: int, ticks: int, *,
        volatility: float = ...,
    ) -> None: ...
    def prices(self) -> bytes: ...
    def column(self, field: ColumnField) -> bytes: ...

# ---------------------------------------------------------------------------
# Module level
# ---------------------------------------------------------------------------

def sectors() -> list[str]: ...
def sector_volatility(sector: str) -> float: ...
def sector_daily_sigma(sector: str) -> float: ...
def crisis_epicentre_solve(extra: float) -> dict[str, float]: ...
def random_instruments(n: int = ..., *, seed: int = ...) -> list[Instrument]: ...
def rate_instruments(tickers: Sequence[str] | None = ...) -> list[Instrument]: ...
def rate_specs() -> list[dict[str, Any]]: ...
def market_status(hour: int, minute: int, day_of_week: int) -> str: ...
def model_preset(name: str = ...) -> dict[str, Any]: ...
def preset_names() -> list[str]: ...
def calibrated_flow(model: str | ModelParams | None = ...) -> dict[str, float]: ...
def assess_external_flow(
    tally: dict[str, Any], model: str | ModelParams | None = ...
) -> dict[str, Any]: ...
def check_rate(name: str, fraction: float) -> float: ...
def check_seed(value: int, name: str = ...) -> int: ...
def version() -> str: ...
# A contract symbol in its canonical spelling, read: `symbol`, `root`,
# `expiry`, `kind`, `right`, `strike`. `tradefloor.contracts.parse`.
def parse_contract_symbol(symbol: str) -> dict[str, Any]: ...
# The canonical symbol of a future, or with `right` and `strike` an option.
# `tradefloor.contracts.format`.
def format_contract_symbol(root: str, expiry: int, right: str | None = None,
                           strike: float | None = None) -> str: ...
def fixed_simulation_digest(
    *, size: int, universe_seed: int, seed: int, days: int, ticks: int,
    preset: str,
) -> str: ...
def fills_stream(
    day: Sequence[int], step: Sequence[int], tick: Sequence[int],
    instrument_id: Sequence[int],
    quantity: Sequence[float], price: Sequence[float],
    worst_price: Sequence[float], notional: Sequence[float],
) -> ArrowStream: ...
