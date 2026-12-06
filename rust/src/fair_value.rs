//! Fair value — Layer 2 of the stationary price decomposition.
//!
//! Ported from the reference implementation's fair-value module.
//!
//! # Why this module is held to a stricter standard than the rest
//!
//! The reference implementation's fair-value module contains **zero
//! transcendental calls** — `Math.max` and
//! ordinary arithmetic only. Every operation is exactly specified by IEEE-754,
//! so unlike the mispricing path (where Chrome, Firefox and Safari disagree
//! with each other about `Math.cos`; see the determinism notes) this
//! module can and must be **bit-identical** to the reference implementation.
//!
//! `tests/fair_value_parity.rs` therefore gates on exact equality across 250
//! recorded cases. Any mismatch is a defect here, not a rounding disagreement.
//!
//! # The conserved quantity
//!
//! The original module comment explains the design and is worth preserving in
//! substance: the old price layer integrated fourteen forces with no conserved
//! quantity, which is why no amount of coefficient tuning stabilised it. Fair
//! value is a **pure function** of current fundamentals and macro state —
//! recomputed, never integrated — so it cannot drift from fundamentals by
//! construction. Price is then `fairValue * exp(s)` with `s` stationary.
//!
//! Purity is not decoration here; it is the property the whole model rests on,
//! and it is why this struct holds no state and the functions take everything
//! they need as arguments.

/// Corporate bond yield at which `targetPE` sits exactly on its sector anchor.
use crate::mathx;

pub const NEUTRAL_DISCOUNT_RATE: f64 = 0.04;

/// PE compression per unit of discount rate above neutral.
pub const RATE_PE_SENSITIVITY: f64 = 1.5;

/// Floor on the rate adjustment, so extreme yields cannot zero a valuation.
pub const RATE_ADJUSTMENT_FLOOR: f64 = 0.5;

/// How much an earnings-growth premium extends duration.
///
/// Growth companies discount more value from far-future cash flows, so the
/// same rate move compresses their multiple more.
pub const GROWTH_DURATION_SCALE: f64 = 2.0;

/// Valuation anchor for loss-making companies, as a multiple of book value.
pub const LOSS_MAKING_PRICE_TO_BOOK: f64 = 1.2;

/// Absolute floor, so a degenerate balance sheet yields a positive finite
/// value rather than a NaN. Delisting is the engine's job, not arithmetic's.
pub const FAIR_VALUE_FLOOR: f64 = 0.01;

/// Fallback sector anchor.
///
/// The reference implementation writes `sectorConfig?.avgPe || 18`. That `||` is
/// **truthiness**, not a null check — see `sector_anchor_pe`.
pub const DEFAULT_SECTOR_ANCHOR_PE: f64 = 18.0;

/// The exactly four company fields the valuation reads.
///
/// Deliberately not a port of the whole `Company` type. `computeFairValue`
/// touches `sector`, `financials.eps`, `financials.bookValuePerShare` and
/// `financials.revenueGrowth` and nothing else, so widening this struct would
/// invent coupling the original does not have.
///
/// `Option` mirrors JavaScript's optional-chaining: `None` is the `undefined`
/// that `?? 0` turns into zero.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
#[non_exhaustive]
pub struct CompanyValuationInputs {
    /// The sector's average PE, already looked up from `SECTOR_CONFIGS`.
    ///
    /// Passed in rather than looked up here so this crate does not have to
    /// own a copy of the sector table, which would be a second source of
    /// truth for numbers the reference implementation already owns.
    pub sector_avg_pe: Option<f64>,
    pub eps: Option<f64>,
    pub book_value_per_share: Option<f64>,
    pub revenue_growth: Option<f64>,
    /// `financials.trendGrowth`: the company's sustainable revenue trend,
    /// read by the growth-fade multiple ([`compute_target_pe_growth_fade`])
    /// in preference to `revenue_growth`. Not read by the duration form.
    pub trend_growth: Option<f64>,
    /// The sector's trend growth (`SECTOR_CONFIGS[sector].avgGrowth`),
    /// already looked up, as `sector_avg_pe` is. Read only by the
    /// growth-fade multiple; `None` falls back to [`TERMINAL_GROWTH`].
    pub sector_avg_growth: Option<f64>,
}

/// The three economy fields the valuation reads.
#[derive(Debug, Clone, Copy, PartialEq)]
#[non_exhaustive]
pub struct EconomyValuationInputs {
    /// `None` means the field is absent, and the policy rate is used instead.
    /// A `Some(0.0)` is a real zero yield and MUST be used — see
    /// `discount_rate`.
    pub corporate_bond_yield: Option<f64>,
    pub federal_funds_rate: f64,
    pub qe_pe_boost: Option<f64>,
    /// Fed securities held outright over a neutral baseline. `1.0` is
    /// neutral and contributes nothing; `None` means the caller does not
    /// model the stock and is treated as neutral. Consumed only by the
    /// stock channel (`qe_pe_stock_gain`), which every preset before
    /// pt-v16-era work ships at 0.0.
    pub qe_assets_ratio: Option<f64>,
    /// The part of the next policy decision already priced, percentage
    /// points (`anticipatedPolicyChange`, 7fa6c66e): added to the discount
    /// yield, so an expected decision is in the multiple before the meeting
    /// and only its surprise moves it on the day. `None`, which every caller
    /// in this crate passes, adds nothing. See [`anticipated_policy_change`].
    pub anticipated_policy_change: Option<f64>,
    /// Expected inflation, percent: the reference's 10-year breakeven
    /// (`derived.breakeven10Y`). Read only by the growth-fade multiple, where
    /// it is offset in nominal growth (Fisher, [`equity_spread_over_growth`]);
    /// `None` reads as [`INFLATION_TARGET`].
    pub expected_inflation: Option<f64>,
}

impl EconomyValuationInputs {
    /// Only the policy rate; the corporate yield and the QE terms are absent.
    pub fn new(federal_funds_rate: f64) -> Self {
        EconomyValuationInputs {
            corporate_bond_yield: None,
            federal_funds_rate,
            qe_pe_boost: None,
            qe_assets_ratio: None,
            anticipated_policy_change: None,
            expected_inflation: None,
        }
    }
}

/// The decomposition, as the attribution UI renders it.
#[derive(Debug, Clone, Copy, PartialEq)]
#[non_exhaustive]
pub struct FairValueBreakdown {
    pub fair_value: f64,
    /// The multiple actually applied. Zero on the book-value path.
    pub target_pe: f64,
    pub sector_anchor_pe: f64,
    pub rate_adjustment: f64,
    pub qe_adjustment: f64,
    /// True when valued off book because EPS <= 0.
    pub book_value_path: bool,
}

/// Just the multiple and its parts.
#[derive(Debug, Clone, Copy, PartialEq)]
#[non_exhaustive]
pub struct TargetPe {
    pub target_pe: f64,
    pub sector_anchor_pe: f64,
    pub rate_adjustment: f64,
    pub qe_adjustment: f64,
    /// The growth-fade premium over the sector at the neutral rate; 1.0 on
    /// the duration form, which has none.
    pub growth_adjustment: f64,
}

/// `sectorConfig?.avgPe || 18` — **truthiness**, deliberately.
///
/// In JavaScript `||` falls back on any falsy value, so an `avgPe` of `0`
/// yields 18, and so does `NaN`. A Rust `unwrap_or(18.0)` would keep the zero
/// and silently value every company in that sector at nothing.
///
/// Ten lines below, [`discount_rate`] uses `??`, which does the opposite. The
/// two coercions sit in the same function in the original and mean different
/// things; conflating them is the single most likely way to get this module
/// subtly wrong.
fn sector_anchor_pe(avg_pe: Option<f64>) -> f64 {
    match avg_pe {
        Some(pe) if pe != 0.0 && !pe.is_nan() => pe,
        _ => DEFAULT_SECTOR_ANCHOR_PE,
    }
}

/// `economy.corporateBondYield ?? economy.federalFundsRate` — **nullish**.
///
/// Only absence falls through. A corporate bond yield of exactly `0.0` is a
/// real observation and is used as-is, which is the opposite of
/// [`sector_anchor_pe`]'s behaviour on zero.
fn discount_rate(economy: &EconomyValuationInputs) -> f64 {
    let yield_pct = economy
        .corporate_bond_yield
        .unwrap_or(economy.federal_funds_rate);
    // A branch, so with nothing priced the rate is the expression that
    // stood, bit for bit.
    match economy.anticipated_policy_change {
        Some(a) => (yield_pct + a) / 100.0,
        None => yield_pct / 100.0,
    }
}

/// `anticipatedPolicyChange` (fedExpectations.ts): the share of the next
/// meeting's expected change (percentage points) the curve has priced,
/// `cycle_elapsed x expected_change`, or for a tenor of `tenor_days`
/// (Some, above zero) no more than the share of that tenor lying beyond the
/// meeting. The expectation itself, the Fed's own rule over the releases
/// still to come, is the host's: this crate's own anticipation is
/// `policy_anticipation`.
pub fn anticipated_policy_change(
    cycle_elapsed: f64,
    expected_change: f64,
    days_to_meeting: f64,
    tenor_days: Option<f64>,
) -> f64 {
    let mut weight = cycle_elapsed;
    if let Some(t) = tenor_days {
        if t > 0.0 {
            weight = mathx::min(weight, mathx::max(0.0, t - days_to_meeting) / t);
        }
    }
    weight * expected_change
}

// ── Growth in the multiple (the reference's F-26) ──────────────────────

/// Terminal nominal growth: 2% real plus the 2% inflation target.
pub const TERMINAL_GROWTH: f64 = 0.04;
/// Equity discount rate less terminal growth at the neutral discount rate.
pub const NEUTRAL_EQUITY_SPREAD_OVER_GROWTH: f64 = 0.045;
/// Half-life, years, of a sector's growth premium over the economy.
pub const SECTOR_GROWTH_FADE_HALF_LIFE: f64 = 7.0;
/// Half-life, years, of a company's trend over its sector's.
pub const COMPANY_GROWTH_FADE_HALF_LIFE: f64 = 1.0;
/// Floor on `k - g_L`.
pub const MIN_EQUITY_SPREAD_OVER_GROWTH: f64 = 0.01;
const COMPANY_EXCESS_GROWTH_MIN: f64 = -0.3;
const COMPANY_EXCESS_GROWTH_MAX: f64 = 0.4;
/// `Math.LN2` (`3fe62e42fefa39ef`).
const LN2: f64 = core::f64::consts::LN_2;

// ── The rate channel (the reference's equitySpreadOverGrowth) ──────────

/// Bernanke and Kuttner (2005): index percent per percentage point of
/// funds-target surprise (about 1% per unexpected 25bp).
pub const EQUITY_RESPONSE_PER_FUNDS_SURPRISE: f64 = 4.0;
/// Kuttner (2001): 10-year percentage points per point of funds surprise.
pub const TEN_YEAR_RESPONSE_PER_FUNDS_SURPRISE: f64 = 0.32;
/// The index's response to the real discount rate, percent per point: 12.5
/// (0.125% per basis point of the 10-year on a monetary surprise).
pub const TARGET_INDEX_RATE_DURATION: f64 =
    EQUITY_RESPONSE_PER_FUNDS_SURPRISE / TEN_YEAR_RESPONSE_PER_FUNDS_SURPRISE;
/// Share of a real discount-rate move that reaches `k - g_L`:
/// [`TARGET_INDEX_RATE_DURATION`] less the index's leverage duration (3.10:
/// the reference's 2026-12-01 leverage channel, indebted companies' interest
/// bills repricing to the market's yield as their debt rolls, at its sector
/// medians' D&A: from 2026-12-05 the depreciation on the plant its opening
/// balance sheets carry plus the amortisation of their acquired intangibles
/// (a REIT's ~19% of revenue), each sector at its own debt maturity (a REIT's
/// laddered ~6.5 years), a REIT at its EBITDA margin (net margin 19%) and a
/// rate-regulated utility bearing a coupon gap
/// only until its next rate case passes it on (3.73 before those, 3.28 on a
/// stock backed out of a capex rate, 3.40 on 5% of revenue)), over the
/// growth-fade multiple's own duration averaged over the reference's twelve
/// sectors at the neutral spread (22.55; [`growth_fade_duration`]), the rest
/// absorbed by the equity premium. The sector tables are the host's, so the
/// value is carried here; `fair_value_parity.rs` re-derives it from the
/// vectors' sector growth and leverage duration and checks these bits
/// against the reference's. The leverage channel itself (the reference's
/// `debtRepricingAdjustment`, a multiplier on the earnings capitalised that
/// reads each company's debt, coupon and rating yield) is not in this crate:
/// PORT BEFORE CUTOVER in the reference's drift ledger (`leverage-channel`).
pub const RATE_PASS_THROUGH: f64 = 0.41676444838924687;
/// The reference's inflation target, percent.
pub const INFLATION_TARGET: f64 = 2.0;

/// `k - g_L` (the reference's `equitySpreadOverGrowth`): expected inflation
/// is offset in nominal growth (Fisher), and the real discount yield (the
/// corporate yield plus the priced policy change, less expected inflation)
/// moves the neutral spread by [`RATE_PASS_THROUGH`] of its distance from
/// `neutral_rate` less the inflation target. Floored at
/// [`MIN_EQUITY_SPREAD_OVER_GROWTH`].
pub fn equity_spread_over_growth(economy: &EconomyValuationInputs, neutral_rate: f64) -> f64 {
    let discount_yield = economy
        .corporate_bond_yield
        .unwrap_or(economy.federal_funds_rate);
    let expected_inflation = economy.expected_inflation.unwrap_or(INFLATION_TARGET);
    // The reference adds `anticipatedPolicyChange`, which is 0 with nothing
    // priced: `+ 0.0` is that addition, bit for bit.
    let anticipated = economy.anticipated_policy_change.unwrap_or(0.0);
    let real_discount_rate = (discount_yield + anticipated - expected_inflation) / 100.0;
    let neutral_real_discount_rate = neutral_rate - INFLATION_TARGET / 100.0;
    mathx::max(
        MIN_EQUITY_SPREAD_OVER_GROWTH,
        NEUTRAL_EQUITY_SPREAD_OVER_GROWTH
            + (real_discount_rate - neutral_real_discount_rate) * RATE_PASS_THROUGH,
    )
}

/// `-d ln(multiple) / dx` of the growth-fade multiple at `x` (the
/// reference's `growthFadeDuration`): the duration a full pass-through of the
/// discount rate would give. `1 / x` where the multiple's 0.1 floor binds.
pub fn growth_fade_duration(x: f64, sector_excess: f64, company_excess: f64) -> f64 {
    let sector_fade_x = LN2 / SECTOR_GROWTH_FADE_HALF_LIFE + x;
    let company_fade_x = LN2 / COMPANY_GROWTH_FADE_HALF_LIFE + x;
    let bracket = 1.0 + sector_excess / sector_fade_x + company_excess / company_fade_x;
    if bracket <= 0.1 {
        return 1.0 / x;
    }
    1.0 / x
        + (sector_excess / (sector_fade_x * sector_fade_x)
            + company_excess / (company_fade_x * company_fade_x))
            / bracket
}

/// The growth-fade value per unit of earnings at spread `x`:
/// `max(0.1, 1 + sector / (fade_s + x) + company / (fade_c + x)) / x`.
fn growth_fade_multiple(x: f64, sector_excess: f64, company_excess: f64) -> f64 {
    let sector_fade = LN2 / SECTOR_GROWTH_FADE_HALF_LIFE;
    let company_fade = LN2 / COMPANY_GROWTH_FADE_HALF_LIFE;
    let value = 1.0 + sector_excess / (sector_fade + x) + company_excess / (company_fade + x);
    mathx::max(0.1, value) / x
}

/// [`compute_target_pe_at`] with growth taken as a growth-fade valuation,
/// the exponential form of Fuller and Hsia's H-model (the reference's
/// F-26, `computeTargetPE` since 6088cd43): earnings grow at
/// [`TERMINAL_GROWTH`] plus two fading excesses, the sector's trend over
/// the economy's (half-life [`SECTOR_GROWTH_FADE_HALF_LIFE`] years) and the
/// company's own trend over its sector's ([`COMPANY_GROWTH_FADE_HALF_LIFE`]),
///
/// ```text
/// P/E  proportional to  [1 + sum_j dg_j / (fade_j + x)] / x,   x = k - g_L,
/// ```
///
/// relative to the sector at the neutral rate, so a company growing at its
/// sector's trend at the neutral rate is valued at the anchor:
/// `target = anchor x growth x rate x QE`. The company's trend is
/// `trend_growth`, else `revenue_growth`, else the sector's; a non-finite
/// one counts as no excess. `rate_pe_sensitivity` is not read: the rate
/// response is the formula's own, with `k - g_L` from
/// [`equity_spread_over_growth`] (expected inflation offset in growth, the
/// real discount yield at [`RATE_PASS_THROUGH`]).
pub fn compute_target_pe_growth_fade(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    qe_gain: f64,
    qe_stock_gain: f64,
    neutral_rate: f64,
) -> TargetPe {
    let sector_anchor_pe = sector_anchor_pe(company.sector_avg_pe);

    let sector_growth = company.sector_avg_growth.unwrap_or(TERMINAL_GROWTH);
    let company_trend = company.trend_growth.or(company.revenue_growth).unwrap_or(sector_growth);
    let sector_excess = sector_growth - TERMINAL_GROWTH;
    let company_excess = if company_trend.is_finite() {
        mathx::min(COMPANY_EXCESS_GROWTH_MAX,
                   mathx::max(COMPANY_EXCESS_GROWTH_MIN, company_trend - sector_growth))
    } else {
        0.0
    };

    let neutral_x = NEUTRAL_EQUITY_SPREAD_OVER_GROWTH;
    let x = equity_spread_over_growth(economy, neutral_rate);
    let sector_at_neutral = growth_fade_multiple(neutral_x, sector_excess, 0.0);
    let company_at_neutral = growth_fade_multiple(neutral_x, sector_excess, company_excess);
    let company_now = growth_fade_multiple(x, sector_excess, company_excess);

    let growth_adjustment = company_at_neutral / sector_at_neutral;
    let rate_adjustment = mathx::max(RATE_ADJUSTMENT_FLOOR, company_now / company_at_neutral);
    let qe_adjustment = 1.0 + qe_gain * economy.qe_pe_boost.unwrap_or(0.0)
        + qe_stock_term(qe_stock_gain, economy.qe_assets_ratio);

    TargetPe {
        target_pe: sector_anchor_pe * growth_adjustment * rate_adjustment * qe_adjustment,
        sector_anchor_pe,
        rate_adjustment,
        qe_adjustment,
        growth_adjustment,
    }
}

/// The reference's liquidation floor, as a multiple of book value: what the
/// owners keep by stopping, the assets sold at their exit value (Berger, Ofek
/// & Swary 1996: about 55 cents on the book dollar for inventory and fixed
/// assets). The reference applies it on BOTH sides of zero earnings, so its
/// fair value is continuous there and never falls as earnings rise: the
/// construction [`ModelParams::fair_value_book_floor`](crate::params::ModelParams)
/// offers the presets at [`LOSS_MAKING_PRICE_TO_BOOK`] (1.2x book), at the
/// exit value instead. Presets keep their own loss-maker anchor and their
/// opt-in floor; only [`compute_fair_value_growth_fade`] reads this.
///
/// Why not 1.2x book: in the reference's opening universes 89 of 485
/// profitable companies (seeds 1-5) are worth less than 1.2x book on
/// earnings, mostly REITs, utilities and energy, and a floor that binds stops
/// a name moving with its earnings and with rates (REITs 2.7% per pp of the
/// 10Y instead of 13.4%). At 0.55x about 1% bind.
pub const REFERENCE_LIQUIDATION_PRICE_TO_BOOK: f64 = 0.55;

/// [`compute_fair_value`] on the growth-fade multiple
/// ([`compute_target_pe_growth_fade`]), the reference's `computeFairValue`
/// on the inputs this crate carries (no macro earnings adjustment, accrued
/// dividend or maturing path: those read company state the host owns).
///
/// Two things the presets' form does not do, both the reference's:
///
/// - the going-concern value is the greater of earnings x the multiple and
///   the liquidation floor ([`REFERENCE_LIQUIDATION_PRICE_TO_BOOK`]) on both
///   sides of zero earnings, so there is no jump at zero;
/// - fair value is the going-concern value x (1 - `default_probability`),
///   the market paying for the going concern only in the states the company
///   survives (equity recovers nothing in a default). The probability is
///   the reference's one-year Merton / KMV default probability read at the
///   going-concern value (its credit.ts `assessCreditAt`), which reads the
///   company's balance sheet; the crate has no credit model, so it takes the
///   probability as an input, as it takes the priced policy change. 0.0 is
///   a company that owes nothing net of cash.
///
/// The comparison is written `!(earnings < floor)` as the reference writes
/// it, so a NaN earnings value stays on the earnings path and propagates
/// instead of being laundered into the floor's plausible price.
pub fn compute_fair_value_growth_fade(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    default_probability: f64,
) -> FairValueBreakdown {
    let eps = company.eps.unwrap_or(0.0);
    let liquidation = company.book_value_per_share.unwrap_or(0.0) * REFERENCE_LIQUIDATION_PRICE_TO_BOOK;
    // `+ 0.0` is the reference's accrued dividend, absent here: kept so the
    // arithmetic is the reference's operation for operation.
    let priced = |going_concern: f64| {
        mathx::max(FAIR_VALUE_FLOOR, going_concern * (1.0 - default_probability) + 0.0)
    };
    if eps > 0.0 {
        let pe = compute_target_pe_growth_fade(company, economy, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        let earnings = eps * pe.target_pe;
        if !(earnings < liquidation) {
            return FairValueBreakdown {
                fair_value: priced(earnings),
                target_pe: pe.target_pe,
                sector_anchor_pe: pe.sector_anchor_pe,
                rate_adjustment: pe.rate_adjustment,
                qe_adjustment: pe.qe_adjustment,
                book_value_path: false,
            };
        }
    }
    FairValueBreakdown {
        fair_value: priced(liquidation),
        target_pe: 0.0,
        sector_anchor_pe: sector_anchor_pe(company.sector_avg_pe),
        rate_adjustment: 1.0,
        qe_adjustment: 1.0,
        book_value_path: true,
    }
}

/// The STOCK channel of QE valuation: concave in the level of holdings.
///
/// The flow channel above it is linear in monthly purchases and measured
/// against a proxy; fed the real series it overshoots (the 2020 peak reads
/// 1.29 on a scale built for 0.10). The portfolio-balance literature puts
/// the valuation effect on the STOCK of holdings, with diminishing returns,
/// so this term is `gain * ln(holdings / baseline)`: zero at the neutral
/// baseline, concave above it, and symmetric-in-log below. Gain 0.0 -- every
/// preset today -- contributes literal `+0.0`, which is bit-inert.
fn qe_stock_term(gain: f64, ratio: Option<f64>) -> f64 {
    if gain == 0.0 {
        return 0.0;
    }
    match ratio {
        // Floored away from zero so a malformed ratio cannot mint a NaN
        // that would freeze every book downstream.
        Some(r) => gain * mathx::log(mathx::max(r, 1e-6)),
        None => 0.0,
    }
}

/// Company-specific target PE: anchor x rate adjustment x QE adjustment.
pub fn compute_target_pe(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    qe_gain: f64,
    qe_stock_gain: f64,
    neutral_rate: f64,
) -> TargetPe {
    compute_target_pe_at(company, economy, qe_gain, qe_stock_gain, neutral_rate, RATE_PE_SENSITIVITY)
}

/// [`compute_target_pe`] at a given rate sensitivity
/// (`ModelParams::rate_pe_sensitivity`).
pub fn compute_target_pe_at(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    qe_gain: f64,
    qe_stock_gain: f64,
    neutral_rate: f64,
    rate_pe_sensitivity: f64,
) -> TargetPe {
    let sector_anchor_pe = sector_anchor_pe(company.sector_avg_pe);
    let discount = discount_rate(economy);

    // Negative growth clamps to zero, so duration never falls below 1 — a
    // shrinking company is not *less* rate-sensitive than a flat one.
    let revenue_growth = company.revenue_growth.unwrap_or(0.0);
    let duration_multiplier = 1.0 + mathx::max(0.0, revenue_growth) * GROWTH_DURATION_SCALE;

    let rate_adjustment = mathx::max(
        RATE_ADJUSTMENT_FLOOR,
        1.0 - (discount - neutral_rate) * rate_pe_sensitivity * duration_multiplier,
    );

    // `qe_pe_gain` is 1.0 on every preset before it, so this is bit-inert
    // there. It exists because this is the only macro channel in the model
    // with no gain between input and response, and round 76 measured it
    // carrying more of the driven-window excess than the VIX channel does.
    let qe_adjustment = 1.0 + qe_gain * economy.qe_pe_boost.unwrap_or(0.0)
        + qe_stock_term(qe_stock_gain, economy.qe_assets_ratio);

    TargetPe {
        target_pe: sector_anchor_pe * rate_adjustment * qe_adjustment,
        sector_anchor_pe,
        rate_adjustment,
        qe_adjustment,
        growth_adjustment: 1.0,
    }
}

/// Fair value per share, with its decomposition.
///
/// Two paths. Profitable companies are valued on earnings times the target
/// multiple. Loss-makers are valued off book — which closes a real gap in the
/// old model, where an unprofitable company had no fundamental anchor at all,
/// precisely when it was most distressed.
pub fn compute_fair_value(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
) -> FairValueBreakdown {
    compute_fair_value_with(company, economy, 0.0, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE)
}

/// [`compute_fair_value`] with the book floor extended to profitable companies.
///
/// `book_floor` is `ModelParams::fair_value_book_floor`. At 0.0 this is exactly
/// the function above and the reference implementation's behaviour; `fair_value_parity` calls
/// the two-argument form and is untouched.
///
/// # The discontinuity this exists to close
///
/// The reference switched hard at `eps > 0` until 2026-12-02 (it now floors
/// both sides at its liquidation value: [`compute_fair_value_growth_fade`]).
/// Measured, book value 20.00 and a transportation anchor:
///
/// | eps | fair value |
/// |---|---|
/// | 4.30 | 64.07 |
/// | 1.00 | 14.90 |
/// | 0.00 | 24.00 |
/// | -19.49 | 24.00 |
///
/// Fair value FALLS to 14.90 and then JUMPS UP to 24.00 as earnings cross into
/// loss, so a barely profitable company is worth less than a bankrupt one with
/// the same book. Today that is close to harmless, because `eps` is fixed when
/// an instrument is built and nothing walks it through zero. A time-varying
/// earnings path -- an airline going 4.30 to -19.49 across 2020 -- drives
/// straight through it, and the price chases a fair value that dips and then
/// inverts.
///
/// At 1.0 the floor applies on both sides, so fair value is continuous at zero
/// and non-decreasing in earnings.
///
/// # Why it is off by default
///
/// It is not a small correction. 46.7% of instruments from
/// `Universe.random(4000, seed=7)` have `eps * pe` BELOW
/// `book * LOSS_MAKING_PRICE_TO_BOOK`, some at a fifth of
/// it, so switching it on re-values a large part of a typical universe and
/// re-bases every calibrated statistic. Adopting it is an era boundary and a
/// recalibration, not a bug fix, and it ships inert until that work is done.
///
/// That figure was 42.8% before the universe generator reconciled a drawn
/// roster to its own fair value, and it named no roster to be re-measured
/// on. It is measured here on the opening macro state at the commit that
/// reconciled the generator; a single 40-name roster reads a long way from
/// it either side, so the large draw is the one to quote.
pub fn compute_fair_value_with(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    book_floor: f64,
    qe_gain: f64,
    qe_stock_gain: f64,
    neutral_rate: f64,
) -> FairValueBreakdown {
    compute_fair_value_at(company, economy, book_floor, qe_gain, qe_stock_gain, neutral_rate,
                          RATE_PE_SENSITIVITY)
}

/// [`compute_fair_value_with`] at a given rate sensitivity
/// (`ModelParams::rate_pe_sensitivity`).
pub fn compute_fair_value_at(
    company: &CompanyValuationInputs,
    economy: &EconomyValuationInputs,
    book_floor: f64,
    qe_gain: f64,
    qe_stock_gain: f64,
    neutral_rate: f64,
    rate_pe_sensitivity: f64,
) -> FairValueBreakdown {
    let eps = company.eps.unwrap_or(0.0);

    if eps > 0.0 {
        let pe = compute_target_pe_at(company, economy, qe_gain, qe_stock_gain, neutral_rate,
                                      rate_pe_sensitivity);
        // The floor is a BRANCH at zero, not arithmetic, for the same reason
        // `market_vol_slow_weight` is: every preset before this parameter
        // existed must reproduce bit for bit, and that is the only spelling
        // that owes nothing to an argument about how floats behave.
        let earnings_value = mathx::max(FAIR_VALUE_FLOOR, eps * pe.target_pe);
        let fair_value = if book_floor == 0.0 {
            earnings_value
        } else {
            let floor = company.book_value_per_share.unwrap_or(0.0)
                * LOSS_MAKING_PRICE_TO_BOOK
                * book_floor;
            mathx::max(earnings_value, floor)
        };
        return FairValueBreakdown {
            fair_value,
            target_pe: pe.target_pe,
            sector_anchor_pe: pe.sector_anchor_pe,
            rate_adjustment: pe.rate_adjustment,
            qe_adjustment: pe.qe_adjustment,
            book_value_path: false,
        };
    }

    let book_value = company.book_value_per_share.unwrap_or(0.0);
    FairValueBreakdown {
        fair_value: mathx::max(FAIR_VALUE_FLOOR, book_value * LOSS_MAKING_PRICE_TO_BOOK),
        target_pe: 0.0,
        // Note: the anchor is still reported on the book path, but the rate
        // and QE adjustments are hardcoded to 1 rather than computed. That is
        // the reference implementation's behaviour and callers may read it, so it is
        // reproduced rather than "improved" into a full breakdown.
        sector_anchor_pe: sector_anchor_pe(company.sector_avg_pe),
        rate_adjustment: 1.0,
        qe_adjustment: 1.0,
        book_value_path: true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn econ(y: Option<f64>, fed: f64, qe: Option<f64>) -> EconomyValuationInputs {
        EconomyValuationInputs {
            corporate_bond_yield: y,
            federal_funds_rate: fed,
            qe_pe_boost: qe,
            qe_assets_ratio: None,
            anticipated_policy_change: None,
            expected_inflation: None,
        }
    }
    fn co(
        pe: Option<f64>,
        eps: Option<f64>,
        book: Option<f64>,
        g: Option<f64>,
    ) -> CompanyValuationInputs {
        CompanyValuationInputs {
            sector_avg_pe: pe,
            eps,
            book_value_per_share: book,
            revenue_growth: g,
            trend_growth: None,
            sector_avg_growth: None,
        }
    }

    /// The growth-fade multiple: at the sector's own trend and the neutral
    /// rate it is the anchor exactly; faster trend growth raises it, and a
    /// rate rise lowers it.
    #[test]
    fn the_growth_fade_multiple_is_the_anchor_at_the_sectors_trend() {
        let mut c = co(Some(25.0), Some(4.0), Some(20.0), None);
        c.sector_avg_growth = Some(0.10);
        c.trend_growth = Some(0.10);
        let neutral = econ(Some(4.0), 2.5, Some(0.0));
        let at_trend = compute_target_pe_growth_fade(&c, &neutral, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert_eq!(at_trend.growth_adjustment, 1.0);
        assert_eq!(at_trend.rate_adjustment, 1.0);
        assert_eq!(at_trend.target_pe, 25.0);
        let mut fast = c;
        fast.trend_growth = Some(0.20);
        let quick = compute_target_pe_growth_fade(&fast, &neutral, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert!(quick.growth_adjustment > 1.0);
        let high = econ(Some(7.0), 2.5, Some(0.0));
        let slow_hi = compute_target_pe_growth_fade(&c, &high, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        let fast_hi = compute_target_pe_growth_fade(&fast, &high, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert!(slow_hi.rate_adjustment < 1.0 && fast_hi.rate_adjustment < 1.0);
        // trend_growth is read before revenue_growth.
        let mut both = fast;
        both.revenue_growth = Some(-0.5);
        assert_eq!(compute_target_pe_growth_fade(&both, &neutral, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE), quick);
    }

    /// The anticipated decision is added to the yield only when given: with
    /// none the rate is the expression that stood.
    #[test]
    fn an_anticipated_change_moves_the_discount_rate_only_when_priced() {
        let mut e = econ(Some(5.0), 2.5, None);
        assert_eq!(discount_rate(&e), 0.05);
        e.anticipated_policy_change = Some(anticipated_policy_change(0.5, 0.5, 20.0, None));
        assert_eq!(discount_rate(&e), (5.0 + 0.25) / 100.0);
        // A tenor shorter than the wait to the meeting prices none of it.
        assert_eq!(anticipated_policy_change(0.5, 0.5, 20.0, Some(10.0)), 0.0);
    }

    /// TRAP 1: `||` is truthiness — a zero anchor becomes 18, not zero.
    #[test]
    fn zero_sector_anchor_falls_back_to_default() {
        assert_eq!(sector_anchor_pe(Some(0.0)), DEFAULT_SECTOR_ANCHOR_PE);
        assert_eq!(sector_anchor_pe(None), DEFAULT_SECTOR_ANCHOR_PE);
        assert_eq!(sector_anchor_pe(Some(f64::NAN)), DEFAULT_SECTOR_ANCHOR_PE);
        assert_eq!(sector_anchor_pe(Some(32.0)), 32.0);
    }

    /// TRAP 2: `??` is nullish — a zero yield is REAL and must be kept.
    ///
    /// The mirror image of trap 1, in the same function.
    #[test]
    fn zero_bond_yield_is_kept_not_replaced_by_the_policy_rate() {
        let kept = discount_rate(&econ(Some(0.0), 9.0, None));
        assert_eq!(kept, 0.0, "a 0% yield must be used, not treated as absent");

        let fell_through = discount_rate(&econ(None, 9.0, None));
        assert_eq!(
            fell_through, 0.09,
            "an absent yield falls through to fedRate"
        );
    }

    /// TRAP 3: negative growth clamps, so duration stays at 1.
    #[test]
    fn the_qe_gain_is_inert_at_one_and_scales_the_channel() {
        let c = co(Some(20.0), Some(1.0), None, Some(0.1));
        let mut e = econ(Some(10.0), 3.5, None);
        e.qe_pe_boost = Some(0.20);

        // 1.0 is what every preset before the dial carried, and the whole
        // channel is `1 + gain * boost`, so this must be bit-identical to
        // the arithmetic it replaced.
        let shipped = compute_target_pe(&c, &e, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert_eq!(shipped.qe_adjustment.to_bits(), (1.20f64).to_bits());

        // Half the gain is half the boost.
        assert_eq!(compute_target_pe(&c, &e, 0.5, 0.0, NEUTRAL_DISCOUNT_RATE).qe_adjustment.to_bits(),
                   (1.10f64).to_bits());
        // Zero removes the channel without removing the valuation.
        let off = compute_target_pe(&c, &e, 0.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert_eq!(off.qe_adjustment.to_bits(), (1.0f64).to_bits());
        assert!(off.target_pe > 0.0);
    }

    /// The stock channel: off is bit-inert whatever the ratio says, the
    /// neutral ratio contributes nothing at any gain, and the response is
    /// concave -- doubling holdings adds less the second time.
    #[test]
    fn qe_stock_channel_is_inert_off_and_concave_on() {
        let base = econ(Some(10.0), 3.5, Some(0.05));
        let mut high = base;
        high.qe_assets_ratio = Some(2.2);
        let c = co(Some(20.0), Some(4.0), None, Some(0.1));

        // gain 0.0: the ratio cannot matter, to the bit
        let off_base = compute_target_pe(&c, &base, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        let off_high = compute_target_pe(&c, &high, 1.0, 0.0, NEUTRAL_DISCOUNT_RATE);
        assert_eq!(off_base.qe_adjustment.to_bits(), off_high.qe_adjustment.to_bits());

        // neutral ratio: no contribution at any gain
        let mut neutral = base;
        neutral.qe_assets_ratio = Some(1.0);
        assert_eq!(
            compute_target_pe(&c, &neutral, 1.0, 0.13, NEUTRAL_DISCOUNT_RATE).qe_adjustment.to_bits(),
            off_base.qe_adjustment.to_bits(),
        );

        // concave: 1.0 -> 2.0 adds more than 2.0 -> 4.0... no: ln doubles
        // equally per doubling; concavity in the LEVEL: equal increments of
        // ratio add less and less.
        let term = |r: f64| {
            let mut e = base;
            e.qe_assets_ratio = Some(r);
            compute_target_pe(&c, &e, 1.0, 0.13, NEUTRAL_DISCOUNT_RATE).qe_adjustment
        };
        let d1 = term(2.0) - term(1.0);
        let d2 = term(3.0) - term(2.0);
        assert!(d1 > d2 && d2 > 0.0, "equal level steps must add less: {d1} then {d2}");
    }

    #[test]
    fn negative_growth_does_not_shrink_duration() {
        let shrinking = compute_target_pe(
            &co(Some(20.0), Some(1.0), None, Some(-0.9)),
            &econ(Some(10.0), 3.5, None),
            1.0,
            0.0,
            NEUTRAL_DISCOUNT_RATE,
        );
        let flat = compute_target_pe(
            &co(Some(20.0), Some(1.0), None, Some(0.0)),
            &econ(Some(10.0), 3.5, None),
            1.0,
            0.0,
            NEUTRAL_DISCOUNT_RATE,
        );
        assert_eq!(
            shrinking.rate_adjustment.to_bits(),
            flat.rate_adjustment.to_bits()
        );
    }

    #[test]
    fn rate_adjustment_never_falls_below_its_floor() {
        let extreme = compute_target_pe(
            &co(Some(32.0), Some(4.0), None, Some(0.5)),
            &econ(Some(40.0), 3.5, None),
            1.0,
            0.0,
            NEUTRAL_DISCOUNT_RATE,
        );
        assert_eq!(extreme.rate_adjustment, RATE_ADJUSTMENT_FLOOR);
    }

    #[test]
    fn loss_makers_take_the_book_path() {
        for eps in [0.0, -0.01, -5.0] {
            let fv = compute_fair_value(
                &co(Some(24.0), Some(eps), Some(10.0), None),
                &econ(Some(4.0), 3.5, None),
            );
            assert!(fv.book_value_path);
            assert_eq!(fv.target_pe, 0.0);
            assert_eq!(fv.fair_value, 12.0, "10 x 1.2");
        }
    }

    #[test]
    fn the_floor_binds_on_both_paths() {
        let degenerate_book = compute_fair_value(
            &co(Some(24.0), Some(-1.0), Some(-50.0), None),
            &econ(Some(4.0), 3.5, None),
        );
        assert_eq!(degenerate_book.fair_value, FAIR_VALUE_FLOOR);

        let tiny_eps = compute_fair_value(
            &co(Some(14.0), Some(1e-12), Some(5.0), None),
            &econ(Some(4.0), 3.5, None),
        );
        assert_eq!(tiny_eps.fair_value, FAIR_VALUE_FLOOR);
    }

    /// Purity is the property the whole decomposition rests on: same inputs,
    /// same output, no hidden state, no ordering effect.
    #[test]
    fn is_a_pure_function() {
        let c = co(Some(32.0), Some(4.2), Some(31.7), Some(0.15));
        let e = econ(Some(4.0), 3.5, Some(0.05));
        let first = compute_fair_value(&c, &e);
        for _ in 0..100 {
            assert_eq!(compute_fair_value(&c, &e), first);
        }
    }
}
