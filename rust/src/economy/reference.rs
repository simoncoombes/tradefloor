//! The reference implementation's daily macro step as it stands since
//! margin-call 6088cd43, transcribed whole.
//!
//! # Why a second step rather than more dials
//!
//! [`super::daily::update_economy_daily`] is the reference's August step
//! with this crate's own models grown on it behind dials. Since then the
//! reference rewrote the same step in ten places (its `accepted-drift.txt`
//! ledger, each entry marked PORT BEFORE CUTOVER):
//!
//! | ledger | what |
//! |---|---|
//! | c38d331, 897d49b | credit yields roll their SPREAD daily toward the shared formulas, 20-day half-life |
//! | 2ccb655 | the lagged real rate: a 180-day average of the real rate drags quarterly and monthly GDP and confidence |
//! | 3ed8d343 | Okun's coefficient per year, divided by 12 at the monthly step |
//! | 6cd070f | the market-priced series step on trading days only |
//! | 41163f4, f27-oil | oil supply leans against the inventory gap; oil clears on a fading balance shock net of the quantity response |
//! | 77b0138, 732e838, a1eee72, 136c7a5 | the VIX: target from the index's own downside volatility (HAR) or the phase table before five returns, a fitted daily step on the core VIX, event premia on top |
//! | f23-calendar | the target's earnings-season half point on the reporting calendar's dates |
//!
//! Each is a different model of something the dialled step already models
//! its own way (the VIX identity, `corporate_yield_daily`, the oil
//! dials), and choosing between them is the cutover decision, not a port.
//! What the parity contract needs is that the reference's step exists here,
//! draw for draw, so that decision can be made against a faithful copy. So
//! it is kept whole, in the reference's order, where it can be read against
//! the TypeScript line by line, and selected by [`DailyInputs::reference_step`]
//! (no preset sets it). `economy_parity.rs` holds it to the vectors.
//!
//! The WASM branches of the original (`isWasmEconomyReady()`) are not
//! transcribed: the vectors are generated with WASM absent (D1-D3, D5).

use super::daily::DailyInputs;
use super::state::*;
use crate::mathx::{self, clamp_via_min_max as clamp};
use crate::rng::Rng;

#[inline]
fn random_normal(rng: &mut impl Rng, mean: f64, std_dev: f64) -> f64 {
    mean + rng.next_normal() * std_dev
}

const DAYS_PER_MONTH: i64 = 30;
const DAYS_PER_QUARTER: i64 = 90;
const INFLATION_TARGET: f64 = 2.0;

const CORPORATE_SPREAD_FLOOR: f64 = 0.8;
/// Daily persistence of the growth outlook: `Math.pow(0.5, 1 / 63)`, a
/// 63-session half-life, as the reference's bits.
pub const GROWTH_OUTLOOK_PERSISTENCE: f64 = 0.9890579681360733;
/// The outlook's daily news, percentage points of growth per unit of
/// economic volatility.
pub const GROWTH_OUTLOOK_NEWS_SD: f64 = 0.2;
/// Percentage points of 10-year per point of outlook.
pub const TEN_YEAR_GROWTH_OUTLOOK_LOADING: f64 = 0.5;
/// The 10-year's own daily news grows by this share per point of inflation
/// above target.
pub const TEN_YEAR_INFLATION_UNCERTAINTY: f64 = 1.0;
const CORPORATE_SPREAD_CAP: f64 = 6.0;
const MORTGAGE_SPREAD_FLOOR: f64 = 1.5;
const MORTGAGE_SPREAD_CAP: f64 = 2.8;
const MORTGAGE_SPREAD_HARD_CAP: f64 = 3.5;
/// `Math.pow(0.5, 1 / 20)` as V8 computes it, `3feee8f34dd8042e`. Taken
/// as bits rather than from `mathx::pow`, which may differ by one ULP from
/// V8 on a non-integer exponent (`cycle_transition_probability`'s note).
pub const CREDIT_EXCESS_SPREAD_DECAY: f64 = 0.9659363289248455;

/// r*, the real rate at which policy neither drags nor lifts.
pub const NEUTRAL_REAL_RATE: f64 = 0.5;
const REAL_RATE_LAG_DAYS: f64 = 180.0;
const RATE_GDP_SENSITIVITY: f64 = 0.3;
const RATE_CONFIDENCE_SENSITIVITY: f64 = 2.0;
/// Okun: pp of unemployment per pp a YEAR of growth below ~2%.
pub const OKUN_COEFFICIENT: f64 = 0.5;
const PHILLIPS_CURVE_COEFF: f64 = 0.20;
const FISCAL_MULTIPLIER: f64 = 0.30;
const CRISIS_VIX_THRESHOLD: f64 = 30.0;

const GOLD_EQUILIBRIUM_BASE: f64 = 2200.0;
const GOLD_MEAN_REVERSION: f64 = 0.002;
const OIL_BASELINE: f64 = 75.0;
const OIL_OPEC_INTERVAL: i64 = 90;
/// Short-run price elasticity of oil supply plus demand (f27).
pub const OIL_SHORT_RUN_ELASTICITY: f64 = 0.15;
/// Long-run elasticity of oil supply plus demand (f27).
pub const OIL_LONG_RUN_ELASTICITY: f64 = 0.6;
/// Trading days for oil's quantity response to close its gap (f27).
pub const OIL_RESPONSE_ADJUSTMENT_DAYS: f64 = 252.0;
/// `Math.pow(0.5, 1 / 63)` as V8 computes it, `3fefa65ce55fc3bf`: a balance
/// shock's daily fade at its 63-trading-day half-life.
pub const OIL_BALANCE_SHOCK_DAILY_FADE: f64 = 0.9890579681360733;

// The VIX (77b0138, 732e838, a1eee72).
const VIX_MIN_RETURNS: usize = 5;
const VIX_FULL_RETURNS: usize = 21;
const VIX_WINDOW_WEEK: usize = 5;
const VIX_WINDOW_MONTH: usize = 21;
const VIX_WINDOW_HALF_YEAR: usize = 126;
const VIX_WINDOW_NORMAL: usize = 1260;
const VIX_PEAK_LOOKBACK: usize = 63;
const VIX_HAR_WEIGHT_WEEK: f64 = 0.2;
const VIX_HAR_WEIGHT_MONTH: f64 = 0.5;
const VIX_HAR_WEIGHT_HALF_YEAR: f64 = 0.3;
const VIX_DOWNSIDE_WEIGHT: f64 = 2.0;
const VIX_REFERENCE_VOL: f64 = 16.0;
const VIX_PERSISTENCE_30D: f64 = 0.764;
const VIX_VARIANCE_RISK_PREMIUM: f64 = 3.45;
const VIX_DRAWDOWN_FEAR: f64 = 2.9;
/// Share of the gap to target the core VIX closes a trading day (fit).
pub const VIX_TARGET_PULL: f64 = 0.054;
const VIX_RETURN_RESPONSE: f64 = -1.108;
const VIX_OWN_NOISE: f64 = 0.05;

fn vix_phase_prior(phase: CyclePhase) -> f64 {
    match phase {
        CyclePhase::Expansion => 14.0,
        CyclePhase::Peak => 18.0,
        CyclePhase::Contraction => 25.0,
        CyclePhase::Trough => 22.0,
        CyclePhase::Recovery => 16.0,
    }
}

fn vix_phase_tilt(phase: CyclePhase) -> f64 {
    match phase {
        CyclePhase::Expansion => -1.0,
        CyclePhase::Peak => 0.5,
        CyclePhase::Contraction => 2.0,
        CyclePhase::Trough => 1.5,
        CyclePhase::Recovery => 0.0,
    }
}

/// The four fields the credit formulas read (`CreditYieldInputs`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CreditYieldInputs {
    pub treasury_yield_10y: f64,
    pub prime_rate: f64,
    pub vix: f64,
    pub cycle_phase: CyclePhase,
}

impl CreditYieldInputs {
    pub fn of(e: &EconomyState) -> Self {
        CreditYieldInputs {
            treasury_yield_10y: e.treasury_yield_10y,
            prime_rate: e.prime_rate,
            vix: e.vix,
            cycle_phase: e.cycle_phase,
        }
    }
}

/// The three fields the reference corporate yield reads
/// (`CorporateYieldInputs`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CorporateYieldInputs {
    pub treasury_yield_10y: f64,
    pub recession_probability: f64,
    /// `None` reads as [`LONG_RUN_INVESTMENT_GRADE_DEFAULT_PROBABILITY`].
    pub corporate_default_probability: Option<f64>,
}

impl CorporateYieldInputs {
    pub fn of(e: &EconomyState) -> Self {
        CorporateYieldInputs {
            treasury_yield_10y: e.treasury_yield_10y,
            recession_probability: e.recession_probability,
            corporate_default_probability: e.corporate_default_probability,
        }
    }
}

/// The long-run investment-grade default rate, debt-weighted (0.1%).
pub const LONG_RUN_INVESTMENT_GRADE_DEFAULT_PROBABILITY: f64 = 0.001;
/// Percentage points of spread per unit of recession probability: the
/// reference's `(2.2 - 1.05) / (0.70 - 0.10)` (the investment-grade spread in
/// a non-crisis recession and an expansion, over the two phases' recession
/// odds), carried as its bits.
pub const RECESSION_CREDIT_PREMIUM: f64 = 1.916666666666667;
/// Percentage points per unit of default probability: 100 x 60% loss given
/// default x the risk-neutral multiple of 2.
pub const EXPECTED_LOSS_SPREAD_PER_PROBABILITY: f64 = 120.0;
/// The spread's non-default part, the reference's
/// `1.05 - premium x 0.10 - 120 x 0.001`, as its bits.
pub const CORPORATE_NONDEFAULT_SPREAD: f64 = 0.7383333333333334;

/// `corporateSpread`: the non-default part, plus the issuers' expected loss
/// at risk-neutral odds, plus the recession premium at the economy's
/// recession probability, plus the active credit shocks' premium
/// (`crisis_premium`, [`crisis_spread_premium`]), clamped to `[0.8, 6.0]`.
/// The VIX is no input (the reference's 2026-11-30 credit rebuild).
pub fn corporate_spread(e: &CorporateYieldInputs, crisis_premium: f64) -> f64 {
    let default_probability = e
        .corporate_default_probability
        .unwrap_or(LONG_RUN_INVESTMENT_GRADE_DEFAULT_PROBABILITY);
    clamp(
        CORPORATE_NONDEFAULT_SPREAD
            + EXPECTED_LOSS_SPREAD_PER_PROBABILITY * default_probability
            + RECESSION_CREDIT_PREMIUM * e.recession_probability
            + crisis_premium,
        CORPORATE_SPREAD_FLOOR,
        CORPORATE_SPREAD_CAP,
    )
}

/// `crisisSpreadPremium`: the sum of the active shocks' credit spread
/// premia, each floored at 0, in their order.
pub fn crisis_spread_premium(active_shocks: &[EconomicShock]) -> f64 {
    let mut premium = 0.0;
    for shock in active_shocks {
        premium += mathx::max(0.0, shock.credit_spread_premium);
    }
    premium
}

/// `computeCorporateBondYield`: the 10-year plus [`corporate_spread`].
pub fn compute_corporate_bond_yield(e: &CorporateYieldInputs, crisis_premium: f64) -> f64 {
    e.treasury_yield_10y + corporate_spread(e, crisis_premium)
}

/// `computeMortgageRate30Y`: the 10-year plus a VIX-driven spread, at least
/// 50bp and at most 350bp over the 10-year. Not floored at prime since the
/// reference's 2026-12-01 change: prime is a short rate, and the 30-year
/// rate sat under it whenever policy was tight.
pub fn compute_mortgage_rate_30y(e: &CreditYieldInputs) -> f64 {
    let mortgage_spread = clamp(1.5 + (e.vix - 12.0) * 0.015, MORTGAGE_SPREAD_FLOOR, MORTGAGE_SPREAD_CAP);
    let mut rate = e.treasury_yield_10y + mortgage_spread;
    rate = mathx::max(e.treasury_yield_10y + 0.5, rate);
    if rate - e.treasury_yield_10y > MORTGAGE_SPREAD_HARD_CAP {
        rate = e.treasury_yield_10y + MORTGAGE_SPREAD_HARD_CAP;
    }
    rate
}

/// `rollCreditYield`: today's 10-year plus a spread moved a day's worth
/// toward today's formula spread from yesterday's traded spread.
pub fn roll_credit_yield(previous_yield: f64, previous_10y: f64, today_10y: f64, today_formula: f64) -> f64 {
    let previous_spread = previous_yield - previous_10y;
    let target_spread = today_formula - today_10y;
    today_10y + target_spread + (previous_spread - target_spread) * CREDIT_EXCESS_SPREAD_DECAY
}

/// `carryCreditSpread`: a yield moved by exactly the 10-year's move, in the
/// reference's association, so an unmoved 10-year returns it bit for bit.
pub fn carry_credit_spread(previous_yield: f64, previous_10y: f64, new_10y: f64) -> f64 {
    previous_yield + (new_10y - previous_10y)
}

/// `withOilBalanceShock`: an event's move in oil's price recorded as the
/// supply shortfall that clears at it. The price is the economy's after the
/// event; `previous_price` the one before.
pub fn with_oil_balance_shock(economy: &EconomyState, previous_price: f64) -> EconomyState {
    if !(previous_price > 0.0) || !(economy.oil_price > 0.0) || economy.oil_price == previous_price {
        return economy.clone();
    }
    let mut next = economy.clone();
    next.oil_balance_shock = economy.oil_balance_shock
        + OIL_SHORT_RUN_ELASTICITY * mathx::log_v8(economy.oil_price / previous_price);
    next
}

/// `measureIndexVolatility`'s output.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct IndexVolatility {
    pub returns: usize,
    pub rv_week: f64,
    pub rv_month: f64,
    pub rv_half_year: f64,
    pub rv_normal: f64,
    pub expected_vol: f64,
    pub drawdown: f64,
}

/// `measureIndexVolatility`: downside realised volatility over four windows
/// of the main index's daily closes (oldest first), its HAR forecast and the
/// drawdown from the trailing 63-session high. `None` before five returns.
pub fn measure_index_volatility(closes: &[f64]) -> Option<IndexVolatility> {
    let mut returns: Vec<f64> = Vec::with_capacity(closes.len());
    for i in 1..closes.len() {
        let prev = closes[i - 1];
        let cur = closes[i];
        if prev > 0.0 && cur > 0.0 && prev.is_finite() && cur.is_finite() {
            returns.push(cur / prev - 1.0);
        }
    }
    if returns.len() < VIX_MIN_RETURNS {
        return None;
    }
    let annual_variance = |n: usize| -> f64 {
        let k = std::cmp::min(n, returns.len());
        let mut sum = 0.0;
        for &r in &returns[returns.len() - k..] {
            if r < 0.0 {
                sum += VIX_DOWNSIDE_WEIGHT * r * r;
            }
        }
        (sum / k as f64) * 252.0
    };
    let var_week = annual_variance(VIX_WINDOW_WEEK);
    let var_month = annual_variance(VIX_WINDOW_MONTH);
    let var_half_year = annual_variance(VIX_WINDOW_HALF_YEAR);
    let var_normal = annual_variance(VIX_WINDOW_NORMAL);
    let expected_variance = VIX_HAR_WEIGHT_WEEK * var_week
        + VIX_HAR_WEIGHT_MONTH * var_month
        + VIX_HAR_WEIGHT_HALF_YEAR * var_half_year;

    let last = closes[closes.len() - 1];
    let mut peak = last;
    for &c in &closes[closes.len().saturating_sub(VIX_PEAK_LOOKBACK)..] {
        if c > peak {
            peak = c;
        }
    }
    Some(IndexVolatility {
        returns: returns.len(),
        rv_week: mathx::sqrt(var_week) * 100.0,
        rv_month: mathx::sqrt(var_month) * 100.0,
        rv_half_year: mathx::sqrt(var_half_year) * 100.0,
        rv_normal: mathx::sqrt(var_normal) * 100.0,
        expected_vol: mathx::sqrt(expected_variance) * 100.0,
        drawdown: if peak > 0.0 { mathx::max(0.0, 1.0 - last / peak) } else { 0.0 },
    })
}

/// `computeVixTarget`: the phase table until five returns, then the
/// 30-day expectation of the index's downside volatility plus the variance
/// risk premium, the drawdown's fear and the phase's tilt, handed over
/// linearly by 21 returns.
pub fn compute_vix_target(phase: CyclePhase, vol: Option<&IndexVolatility>) -> f64 {
    let prior = vix_phase_prior(phase);
    let vol = match vol {
        Some(v) => v,
        None => return prior,
    };
    let n = vol.returns as f64;
    let window = VIX_WINDOW_NORMAL as f64;
    let anchored_normal = (n * vol.rv_normal + window * VIX_REFERENCE_VOL) / (n + window);
    let scale = if anchored_normal > VIX_REFERENCE_VOL { VIX_REFERENCE_VOL / anchored_normal } else { 1.0 };
    let forecast = vol.expected_vol * scale;
    let normal = anchored_normal * scale;
    let expected30 = normal + VIX_PERSISTENCE_30D * (forecast - normal);
    let fear = VIX_DRAWDOWN_FEAR * vol.drawdown * scale;
    let market = expected30 + VIX_VARIANCE_RISK_PREMIUM + fear + vix_phase_tilt(phase);
    let handover = clamp(
        (n - VIX_MIN_RETURNS as f64) / (VIX_FULL_RETURNS - VIX_MIN_RETURNS) as f64, 0.0, 1.0);
    prior + (market - prior) * handover
}

fn is_leap(year: i64) -> bool {
    year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)
}

fn days_in_month(month: i64, year: i64) -> i64 {
    const DAYS: [i64; 12] = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    if month == 2 && is_leap(year) { 29 } else { DAYS[(month - 1) as usize] }
}

/// The calendar date of a game day: day 1 is 1 January 2024 and anything
/// below 1 is day 1 (`new Date(2024, 0, Math.max(1, day))`).
pub fn game_day_date(day: i64) -> (i64, i64, i64) {
    let mut left = std::cmp::max(day, 1) - 1;
    let (mut y, mut m) = (2024, 1);
    loop {
        let dim = days_in_month(m, y);
        if left < dim {
            return (y, m, left + 1);
        }
        left -= dim;
        m += 1;
        if m > 12 {
            m = 1;
            y += 1;
        }
    }
}

/// `isEarningsSeasonDate` (reportingCalendar.ts): some sector's reporting
/// window covers the date. The windows, by month after the quarter's end:
/// in the first, 13-24, 15-28, 15-31 and 18-31; in the second, 1-14, 1-21
/// and 1-25 (each cut at the month's end).
pub fn is_earnings_season_date(year: i64, month: i64, day: i64) -> bool {
    const WINDOWS: [(i64, i64, i64); 12] = [
        (1, 13, 24), (1, 15, 28), (1, 15, 31), (1, 18, 31), (1, 18, 31), (1, 18, 31),
        (2, 1, 14), (2, 1, 14), (2, 1, 14), (2, 1, 21), (2, 1, 21), (2, 1, 25),
    ];
    let after = ((month - 1) % 3) + 1;
    let dim = days_in_month(month, year);
    WINDOWS.iter().any(|&(a, first, last)| a == after && day >= first && day <= std::cmp::min(last, dim))
}

/// `stepLaggedRealRate`.
pub fn step_lagged_real_rate(economy: &EconomyState) -> f64 {
    let prev = economy.lagged_real_rate;
    prev + ((economy.federal_funds_rate - economy.inflation_rate) - prev) / REAL_RATE_LAG_DAYS
}

fn growth_target_mid(phase: &PhaseCharacteristics) -> f64 {
    (phase.gdp_growth_range.0 + phase.gdp_growth_range.1) / 2.0
}

/// `updateEconomyDaily`, the reference step. Reads `volatility`,
/// `active_shocks`, `market_return_pct`, `game_day`,
/// `reference_index_closes` and `reference_trading_day` from `inputs` and
/// nothing else.
pub fn update_economy_daily_reference(
    economy: &EconomyState,
    inputs: &DailyInputs,
    rng: &mut impl Rng,
) -> EconomyState {
    let volatility = inputs.volatility;
    let market_return_pct = inputs.market_return_pct;
    let is_trading_day = inputs.reference_trading_day;
    let mut new_state = economy.clone();
    let phase = phase_characteristics(economy.cycle_phase);
    let day = inputs.game_day;

    let is_month_start = day % DAYS_PER_MONTH == 0;
    let is_quarter_start = day % DAYS_PER_QUARTER == 0;

    new_state.lagged_real_rate = step_lagged_real_rate(economy);
    let real_rate_drag_gdp = -(new_state.lagged_real_rate - NEUTRAL_REAL_RATE) * RATE_GDP_SENSITIVITY;

    let mut shock_gdp_impact = 0.0;
    let mut shock_inflation_impact = 0.0;
    for shock in inputs.active_shocks {
        shock_gdp_impact += shock.gdp_impact * shock.severity;
        if shock.kind == ShockKind::Pandemic || shock.kind == ShockKind::War {
            shock_inflation_impact += shock.severity * 2.0;
        }
    }

    let gdp_floor = -5.0 - (volatility - 0.5) * 10.0;

    if economy.months_in_current_phase < 1.0 / 30.0 + 0.001 {
        // The original's object literal evaluates every value, so the
        // contraction arm's draw is taken in every phase.
        let u = rng.next_f64();
        let shock = match economy.cycle_phase {
            CyclePhase::Contraction => -(2.0 + u * (1.0 + volatility)),
            CyclePhase::Trough => -0.5,
            CyclePhase::Recovery => 1.0,
            CyclePhase::Expansion => 0.5,
            CyclePhase::Peak => 0.0,
        };
        if shock != 0.0 {
            new_state.gdp_growth = clamp(economy.gdp_growth + shock, gdp_floor, 6.0);
        }
    }

    if is_quarter_start {
        let target_gdp = growth_target_mid(&phase) + shock_gdp_impact + real_rate_drag_gdp;
        new_state.gdp_growth = clamp(
            new_state.gdp_growth + (target_gdp - new_state.gdp_growth) * 0.25
                + random_normal(rng, 0.0, 0.3 * volatility),
            gdp_floor,
            6.0,
        );
    }

    new_state.gdp = economy.gdp * (1.0 + new_state.gdp_growth / 100.0 / 365.0);

    if is_month_start {
        let phase_gdp_target = growth_target_mid(&phase) + real_rate_drag_gdp;
        let gdp_gap = phase_gdp_target - new_state.gdp_growth;
        let gdp_correction_multiplier = if matches!(economy.cycle_phase, CyclePhase::Contraction | CyclePhase::Trough)
            && new_state.gdp_growth > 0.0
        {
            2.0
        } else if matches!(economy.cycle_phase, CyclePhase::Recovery | CyclePhase::Expansion)
            && new_state.gdp_growth < 0.0
        {
            2.0
        } else {
            1.0
        };
        new_state.gdp_growth = clamp(
            new_state.gdp_growth + gdp_gap * 0.12 * gdp_correction_multiplier
                + random_normal(rng, 0.0, 0.1 * volatility),
            gdp_floor,
            6.0,
        );

        let gdp_effect = (2.0 - new_state.gdp_growth) * OKUN_COEFFICIENT / 12.0;
        let nairu = economy.structural_unemployment;
        let nairu_pull = (nairu - economy.unemployment_rate) * 0.06;
        new_state.unemployment_rate = clamp(
            economy.unemployment_rate + phase.unemployment_trend * 0.3 + gdp_effect + nairu_pull
                + random_normal(rng, 0.0, 0.06 * volatility),
            2.5,
            15.0,
        );

        let unemployment_change = new_state.unemployment_rate - economy.unemployment_rate;
        new_state.jobs_created = clamp(
            200000.0 - unemployment_change * 500000.0 + random_normal(rng, 0.0, 30000.0 * volatility),
            -500000.0,
            500000.0,
        );

        let inflation_target = INFLATION_TARGET;
        let inflation_mean_rev_coeff = 0.55;
        let real_rate_suppression = if economy.federal_funds_rate > economy.inflation_rate {
            -(economy.federal_funds_rate - economy.inflation_rate) * 0.04
        } else if economy.federal_funds_rate > 3.0 {
            -(economy.federal_funds_rate - 3.0) * 0.015
        } else {
            0.0
        };
        let oil_inflation_effect = if economy.oil_price > 80.0 {
            (economy.oil_price - 80.0) * 0.01
        } else if economy.oil_price < 50.0 {
            (economy.oil_price - 50.0) * 0.005
        } else {
            0.0
        };
        let tariff_inflation_effect = (economy.tariff_rate - 5.0) * 0.01;
        let nairu_pc = economy.structural_unemployment;
        let unemployment_gap = new_state.unemployment_rate - nairu_pc;
        let phillips_curve_effect = -unemployment_gap * PHILLIPS_CURVE_COEFF;
        let usd_inflation_effect = -(economy.usd_index - 100.0) * 0.01;

        let mut wage_growth_target = economy.inflation_rate * 0.7 + (nairu_pc - economy.unemployment_rate) * 0.5;
        if economy.inflation_rate > 3.0 {
            let cola_floor = economy.inflation_rate * 0.8;
            wage_growth_target = mathx::max(wage_growth_target, cola_floor);
        }
        new_state.wage_growth = economy.wage_growth + (wage_growth_target - economy.wage_growth) * 0.15;

        let mut wage_pressure = mathx::max(0.0, new_state.wage_growth - 2.0) * 0.08;
        let spiral_condition = economy.wage_growth > 4.0 && economy.inflation_rate > 3.0;
        let spiral_boost = if spiral_condition {
            (economy.wage_growth - 4.0) * (economy.inflation_rate - 3.0) * 0.02
        } else {
            0.0
        };
        wage_pressure += spiral_boost;

        new_state.inflation_rate = clamp(
            economy.inflation_rate
                + (inflation_target - economy.inflation_rate) * inflation_mean_rev_coeff
                + phase.inflation_trend * 0.04
                + shock_inflation_impact * 0.02
                + real_rate_suppression
                + oil_inflation_effect
                + tariff_inflation_effect * 0.03
                + usd_inflation_effect * 0.03
                + phillips_curve_effect
                + wage_pressure
                + random_normal(rng, 0.0, 0.04 * volatility),
            -1.0,
            6.0,
        );
        new_state.core_inflation = clamp(
            economy.core_inflation + (new_state.inflation_rate - economy.core_inflation) * 0.3,
            -1.0,
            12.0,
        );

        let confidence_phase_adj = match economy.cycle_phase {
            CyclePhase::Contraction => -20.0,
            CyclePhase::Trough => -15.0,
            CyclePhase::Peak => 5.0,
            CyclePhase::Recovery => -5.0,
            CyclePhase::Expansion => 0.0,
        };
        let confidence_rate_drag = -(new_state.lagged_real_rate - NEUTRAL_REAL_RATE) * RATE_CONFIDENCE_SENSITIVITY;
        let confidence_base = 100.0 + economy.gdp_growth * 5.0 - economy.unemployment_rate * 3.0
            + confidence_phase_adj + confidence_rate_drag;
        let fear_greed_nudge = (economy.fear_greed_index - 50.0) / 50.0 * 2.0;
        let market_return_nudge = economy.rolling_market_return_30d * 3.0;
        new_state.consumer_confidence = clamp(
            economy.consumer_confidence + (confidence_base - economy.consumer_confidence) * 0.25
                + fear_greed_nudge + market_return_nudge + random_normal(rng, 0.0, 3.0 * volatility),
            40.0,
            130.0,
        );
        new_state.business_confidence = clamp(
            economy.business_confidence + (confidence_base - economy.business_confidence) * 0.20
                + market_return_nudge * 1.5 + random_normal(rng, 0.0, 4.5 * volatility),
            40.0,
            130.0,
        );

        let confidence_housing_adj = (new_state.consumer_confidence - 100.0) * 0.1;
        let housing_target = 100.0 - (economy.mortgage_rate_30y - 5.0) * 4.0 + economy.gdp_growth * 2.0
            + confidence_housing_adj;
        let volume_speed_factor = mathx::max(0.3, economy.housing_transaction_volume / 100.0);
        let housing_mean_rev = (clamp(housing_target, 75.0, 130.0) - economy.housing_index) * 0.08
            * volume_speed_factor;
        let recession_effect = if economy.recession_probability > 0.3 {
            -(economy.recession_probability - 0.3) * 2.0
        } else {
            0.0
        };
        let housing_change = housing_mean_rev + recession_effect + random_normal(rng, 0.0, 0.3 * volatility);
        new_state.housing_index = clamp(economy.housing_index + housing_change, 75.0, 180.0);

        let mortgage_effect = mathx::max(-0.3, -(economy.mortgage_rate_30y - 5.0) * 0.05);
        let housing_gdp_effect = if economy.gdp_growth > 2.0 {
            0.02
        } else if economy.gdp_growth < 0.0 {
            -0.05
        } else {
            0.0
        };
        new_state.home_starts_monthly = mathx::max(500000.0, mathx::min(2000000.0,
            economy.home_starts_monthly
                * (1.0 + mortgage_effect + housing_gdp_effect + random_normal(rng, 0.0, 1.0) * 0.02)));

        let rate_shock = mathx::max(0.0, economy.mortgage_rate_30y - 5.0);
        let volume_target = mathx::max(30.0,
            100.0 - rate_shock * 15.0 - mathx::max(0.0, (economy.unemployment_rate - 5.0) * 5.0));
        new_state.housing_transaction_volume = economy.housing_transaction_volume
            + (volume_target - economy.housing_transaction_volume) * 0.30;

        // Retail sales (`stepRetailSales`) are a host series: nothing in
        // this step reads them, and the engine leaves them to its host.

        if matches!(economy.cycle_phase, CyclePhase::Contraction | CyclePhase::Trough) {
            let ltu_target = economy.unemployment_rate * 0.4;
            new_state.long_term_unemployment_rate = economy.long_term_unemployment_rate
                + (ltu_target - economy.long_term_unemployment_rate) * 0.05;
        } else {
            new_state.long_term_unemployment_rate = mathx::max(0.5, economy.long_term_unemployment_rate * 0.97);
        }
        new_state.structural_unemployment = 4.0 + new_state.long_term_unemployment_rate * 0.3;

        let lfp_target = if matches!(economy.cycle_phase, CyclePhase::Contraction | CyclePhase::Trough) {
            60.0 - (economy.unemployment_rate - 5.0) * 0.5
        } else {
            63.0 + (economy.gdp_growth - 1.0) * 0.3
        };
        let lfp_drift = (lfp_target - economy.labor_force_participation) * 0.01;
        new_state.labor_force_participation = mathx::max(55.0, mathx::min(68.0,
            economy.labor_force_participation + lfp_drift));

        if matches!(economy.cycle_phase, CyclePhase::Contraction | CyclePhase::Trough) {
            let auto_stabilizer = 1.0;
            let discretionary = if economy.unemployment_rate > 7.0 {
                mathx::min(4.0, (economy.unemployment_rate - 5.0) * 0.8)
            } else {
                0.0
            };
            new_state.fiscal_stimulus = mathx::min(6.0, auto_stabilizer + discretionary);
            new_state.gdp_growth += new_state.fiscal_stimulus * FISCAL_MULTIPLIER / 12.0;
            new_state.government_debt_to_gdp = economy.government_debt_to_gdp + new_state.fiscal_stimulus / 12.0;
        } else {
            new_state.fiscal_stimulus = mathx::max(0.0, economy.fiscal_stimulus - 0.2);
            if new_state.gdp_growth > 2.0 {
                new_state.government_debt_to_gdp = mathx::max(60.0, economy.government_debt_to_gdp - 0.05);
            } else {
                new_state.government_debt_to_gdp = economy.government_debt_to_gdp;
            }
        }
    }

    new_state.cpi = economy.cpi * (1.0 + new_state.inflation_rate / 100.0 / 365.0);

    if is_trading_day {
        // ── Oil (41163f4, f27) ────────────────────────────────────────────
        let oil_balanced_inventory = 50.0;
        let oil_inventory = economy.oil_inventory_level;
        let oil_last_opec = economy.oil_last_opec_day;
        let oil_demand_factor = economy.gdp_growth * 0.15;
        let oil_supply_factor = oil_demand_factor + (oil_balanced_inventory - oil_inventory) * 0.02;
        let inventory_change = oil_demand_factor - oil_supply_factor + random_normal(rng, 0.0, 0.5 * volatility);
        let new_oil_inventory = clamp(oil_inventory - inventory_change, 0.0, 100.0);
        new_state.oil_inventory_level = new_oil_inventory;

        let mut oil_inventory_pressure = 0.0;
        if new_oil_inventory < 40.0 {
            oil_inventory_pressure = (40.0 - new_oil_inventory) * 0.08;
        } else if new_oil_inventory > 60.0 {
            oil_inventory_pressure = (60.0 - new_oil_inventory) * 0.08;
        }

        let day_of_year = ((day - 1) % 365) + 1;
        let oil_seasonality = 1.0 + 0.03 * mathx::sin(2.0 * std::f64::consts::PI * (day_of_year - 90) as f64 / 365.0);
        let oil_usd_drag = -(economy.usd_index - 100.0) * 0.08;

        let mut opec_impact = 0.0;
        if day - oil_last_opec >= OIL_OPEC_INTERVAL {
            new_state.oil_last_opec_day = day;
            let price_diff = economy.oil_price - 80.0;
            if price_diff < -10.0 {
                if rng.next_f64() < 0.6 {
                    opec_impact = 3.0 + rng.next_f64() * 3.0;
                }
            } else if price_diff > 10.0 {
                if rng.next_f64() < 0.5 {
                    opec_impact = -(2.0 + rng.next_f64() * 3.0);
                }
            } else if rng.next_f64() < 0.2 {
                opec_impact = (rng.next_f64() - 0.5) * 3.0;
            }
        }

        let oil_fundamental = OIL_BASELINE + economy.gdp_growth * 3.0;
        let balance_shock = economy.oil_balance_shock * OIL_BALANCE_SHOCK_DAILY_FADE;
        let market_response = economy.oil_market_response;
        let clearing_gap = clamp((balance_shock - market_response) / OIL_SHORT_RUN_ELASTICITY, -1.0, 1.0);
        let oil_target = oil_fundamental * mathx::exp(clearing_gap) * oil_seasonality;
        let oil_mean_rev = (oil_target - economy.oil_price) * 0.03;
        let oil_volatility = 2.0 * volatility;
        new_state.oil_price = clamp(
            economy.oil_price + oil_mean_rev + oil_inventory_pressure + oil_usd_drag + opec_impact
                + random_normal(rng, 0.0, oil_volatility),
            35.0,
            150.0,
        );
        // V8's own log: MUSL's differs in the last bit on some ratios (mathx::log_v8).
        let price_gap = mathx::log_v8(economy.oil_price / oil_fundamental);
        new_state.oil_balance_shock = if balance_shock.abs() > 1e-6 { balance_shock } else { 0.0 };
        new_state.oil_market_response = market_response
            + (OIL_LONG_RUN_ELASTICITY * price_gap - market_response) / OIL_RESPONSE_ADJUSTMENT_DAYS;

        // ── Gold ──────────────────────────────────────────────────────────
        let real_rate = economy.federal_funds_rate - economy.inflation_rate;
        let real_rate_drift = -real_rate * 0.8;
        let inflation_hedge = mathx::max(0.0, (economy.inflation_rate - 2.0) * 1.5);
        let crisis_premium = if economy.vix > CRISIS_VIX_THRESHOLD && economy.gdp_growth < -1.0 {
            mathx::min(5.0, economy.gdp_growth.abs() * 1.0 + (economy.vix - CRISIS_VIX_THRESHOLD) * 0.15)
        } else {
            0.0
        };
        let prev_market_return = economy.previous_day_market_return;
        let gold_safe_haven = if prev_market_return < -1.0 { prev_market_return.abs() * 2.0 } else { 0.0 };
        let inflation_premium_target = mathx::max(0.0, (economy.inflation_rate - 2.0) * 150.0)
            + (economy.inflation_rate - 2.5) * 50.0;
        let real_rate_penalty = -real_rate * 100.0;
        let gold_equilibrium = GOLD_EQUILIBRIUM_BASE + inflation_premium_target + real_rate_penalty;
        let gold_mean_reversion = (gold_equilibrium - economy.gold_price) * GOLD_MEAN_REVERSION;
        let sentiment_drift = (50.0 - economy.fear_greed_index) * 0.03;
        let gold_change = real_rate_drift
            + inflation_hedge
            + crisis_premium
            + gold_safe_haven
            + gold_mean_reversion
            + sentiment_drift
            + random_normal(rng, 0.0, 3.0 * volatility);
        new_state.gold_price = clamp(economy.gold_price + gold_change, 800.0, 5000.0);

        // ── Copper, the dollar, trade ─────────────────────────────────────
        let copper_demand = economy.gdp_growth * 0.02 + (economy.housing_index - 100.0) * 0.001;
        let copper_usd_drag = -(economy.usd_index - 100.0) * 0.003;
        let copper_change = copper_demand + copper_usd_drag + random_normal(rng, 0.0, 0.04 * volatility);
        new_state.copper_price = clamp(economy.copper_price + copper_change, 2.0, 8.0);

        let usd_target = 100.0 + (economy.federal_funds_rate - 2.5) * 3.0;
        let usd_mean_reversion = (usd_target - economy.usd_index) * 0.02;
        let safe_haven_drift = if economy.vix > CRISIS_VIX_THRESHOLD {
            (economy.vix - CRISIS_VIX_THRESHOLD) * 0.05
        } else {
            0.0
        };
        let usd_change = usd_mean_reversion + safe_haven_drift + random_normal(rng, 0.0, 0.3 * volatility);
        new_state.usd_index = clamp(economy.usd_index + usd_change, 80.0, 130.0);

        let tariff_effect = economy.tariff_rate * 0.5;
        let dollar_effect = -(economy.usd_index - 100.0) * 0.3;
        new_state.trade_balance = clamp(
            economy.trade_balance + (tariff_effect + dollar_effect) * 0.01 + random_normal(rng, 0.0, 0.5 * volatility),
            -200.0,
            50.0,
        );

        // ── The VIX ───────────────────────────────────────────────────────
        let vol = measure_index_volatility(inputs.reference_index_closes);
        let mut target_vix = compute_vix_target(economy.cycle_phase, vol.as_ref());
        let inflation_adj = mathx::max(0.0, (economy.inflation_rate - 3.0) * 0.2);
        target_vix += mathx::min(12.0, inflation_adj);
        let event_premium = mathx::max(0.0, economy.vix_event_premium);
        let faded_premium = event_premium * (1.0 - VIX_TARGET_PULL);
        new_state.vix_event_premium = if faded_premium > 0.01 { faded_premium } else { 0.0 };
        if let Some(floor) = economy.vix_target_floor {
            if floor > target_vix {
                target_vix = floor;
            }
        }
        let (y, m, d) = game_day_date(day);
        if is_earnings_season_date(y, m, d) {
            target_vix += 0.5;
        }
        let core_vix = mathx::max(9.0, economy.vix - economy.vix_premium_applied);
        let next_core = core_vix
            + VIX_TARGET_PULL * (target_vix - core_vix)
            + VIX_RETURN_RESPONSE * market_return_pct
            + random_normal(rng, 0.0, VIX_OWN_NOISE * core_vix);
        new_state.vix = clamp(next_core + event_premium, 10.0, 80.0);
        new_state.vix_premium_applied = mathx::max(0.0, new_state.vix - clamp(next_core, 10.0, 80.0));

        // ── The 10-year and the 2-year ────────────────────────────────────
        // The growth outlook (the reference's 2026-11-30 change): today's
        // news, the 10-year's share of it at once, and its level on the
        // anchor. The 10-year's own news grows with inflation above target.
        // No stock-bond step: the outlook replaced it.
        let debt_premium = mathx::max(0.0, (economy.government_debt_to_gdp - 100.0) * 0.002);
        let outlook_before = economy.growth_outlook;
        let growth_outlook = outlook_before * GROWTH_OUTLOOK_PERSISTENCE
            + GROWTH_OUTLOOK_NEWS_SD * volatility * inputs.reference_growth_news;
        new_state.growth_outlook = growth_outlook;
        let term_premium_10y = 1.0 + mathx::max(0.0, (economy.inflation_rate - 2.0) * 0.3) + debt_premium
            + TEN_YEAR_GROWTH_OUTLOOK_LOADING * growth_outlook;
        let fed_rate_for_10y = new_state.federal_funds_rate;
        let current_10y = new_state.treasury_yield_10y
            + TEN_YEAR_GROWTH_OUTLOOK_LOADING * (growth_outlook - outlook_before);
        let inflation_uncertainty = 1.0
            + TEN_YEAR_INFLATION_UNCERTAINTY * mathx::max(0.0, economy.inflation_rate - INFLATION_TARGET);
        // The expected policy path (the reference's 2026-12-01
        // `tenYearPolicyAnchor`): with `yields.rate_damping` d the anchor
        // reads the policy rate pulled toward TREASURY_NEUTRAL_RATE by d, the
        // reference's d being 1 - 0.32 (Kuttner 2001). 0.0 reads the rate
        // whole, as it stood. The 2-year reads it undamped.
        let policy_for_10y = if inputs.yields.rate_damping != 0.0 {
            fed_rate_for_10y
                - inputs.yields.rate_damping * (fed_rate_for_10y - super::daily::TREASURY_NEUTRAL_RATE)
        } else {
            fed_rate_for_10y
        };
        new_state.treasury_yield_10y = clamp(
            current_10y + (policy_for_10y + term_premium_10y - current_10y) * 0.05
                + random_normal(rng, 0.0, 0.03 * volatility * inflation_uncertainty),
            0.5,
            12.0,
        );
        new_state.treasury_yield_2y = fed_rate_for_10y * 0.85 + new_state.treasury_yield_10y * 0.15;

        // ── Fear and greed ────────────────────────────────────────────────
        let fear_greed_phase_bonus = match economy.cycle_phase {
            CyclePhase::Expansion => 15.0,
            CyclePhase::Peak => 5.0,
            CyclePhase::Contraction => -25.0,
            CyclePhase::Trough => -20.0,
            CyclePhase::Recovery => 10.0,
        };
        let market_sentiment = market_return_pct * 5.0;
        let fear_greed_base = 50.0 + economy.gdp_growth * 3.0 - (economy.vix - 15.0) * 0.8
            + fear_greed_phase_bonus + market_sentiment;
        new_state.fear_greed_index = clamp(
            economy.fear_greed_index + (fear_greed_base - economy.fear_greed_index) * 0.25
                + random_normal(rng, 0.0, 2.0 * volatility),
            0.0,
            100.0,
        );
    }

    let target_recession_prob = match economy.cycle_phase {
        CyclePhase::Expansion => 0.10,
        CyclePhase::Peak => 0.30,
        CyclePhase::Contraction => 0.70,
        CyclePhase::Trough => 0.50,
        CyclePhase::Recovery => 0.20,
    };
    let yield_spread = economy.treasury_yield_10y - economy.treasury_yield_2y;
    let inversion_premium = if yield_spread < 0.0 { mathx::min(0.25, yield_spread.abs() * 0.15) } else { 0.0 };
    let adjusted_target = mathx::min(0.95, target_recession_prob + inversion_premium);
    new_state.recession_probability = clamp(
        economy.recession_probability + (adjusted_target - economy.recession_probability) * 0.1,
        0.05,
        0.95,
    );

    new_state.months_in_current_phase = economy.months_in_current_phase + 1.0 / 30.0;

    if is_trading_day {
        new_state.previous_day_market_return = market_return_pct;
    }
    let prev_30d = economy.rolling_market_return_30d;
    if is_trading_day {
        new_state.rolling_market_return_30d = prev_30d + (market_return_pct - prev_30d) / 30.0;
    }

    new_state.corporate_bond_yield = roll_credit_yield(
        economy.corporate_bond_yield,
        economy.treasury_yield_10y,
        new_state.treasury_yield_10y,
        compute_corporate_bond_yield(&CorporateYieldInputs::of(&new_state), crisis_spread_premium(inputs.active_shocks)),
    );
    new_state.mortgage_rate_30y = roll_credit_yield(
        economy.mortgage_rate_30y,
        economy.treasury_yield_10y,
        new_state.treasury_yield_10y,
        compute_mortgage_rate_30y(&CreditYieldInputs::of(&new_state)),
    );

    new_state
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_v8_constants_are_the_powers_they_name() {
        // Within one ULP of this crate's own pow, and bit-equal to V8's.
        let d = (mathx::pow(0.5, 1.0 / 20.0).to_bits() as i64 - CREDIT_EXCESS_SPREAD_DECAY.to_bits() as i64).abs();
        assert!(d <= 1);
        assert_eq!(CREDIT_EXCESS_SPREAD_DECAY.to_bits(), 0x3feee8f34dd8042e);
        let d = (mathx::pow(0.5, 1.0 / 63.0).to_bits() as i64 - OIL_BALANCE_SHOCK_DAILY_FADE.to_bits() as i64).abs();
        assert!(d <= 1);
        assert_eq!(OIL_BALANCE_SHOCK_DAILY_FADE.to_bits(), 0x3fefa65ce55fc3bf);
    }

    #[test]
    fn game_days_map_to_the_reference_calendar() {
        assert_eq!(game_day_date(0), (2024, 1, 1));
        assert_eq!(game_day_date(1), (2024, 1, 1));
        assert_eq!(game_day_date(60), (2024, 2, 29));
        assert_eq!(game_day_date(61), (2024, 3, 1));
        assert_eq!(game_day_date(367), (2025, 1, 1));
    }

    #[test]
    fn earnings_season_is_the_union_of_the_sector_windows() {
        // January: 13th to the month's end; February: 1st to 25th; March: none.
        assert!(!is_earnings_season_date(2024, 1, 12));
        assert!(is_earnings_season_date(2024, 1, 13));
        assert!(is_earnings_season_date(2024, 1, 31));
        assert!(is_earnings_season_date(2024, 2, 25));
        assert!(!is_earnings_season_date(2024, 2, 26));
        assert!(!is_earnings_season_date(2024, 3, 15));
        assert!(is_earnings_season_date(2024, 4, 20));
    }

    #[test]
    fn a_held_ten_year_carries_a_credit_yield_bit_for_bit() {
        for y in [4.123456789, 7.000000001, 5.5] {
            assert_eq!(carry_credit_spread(y, 3.7, 3.7).to_bits(), y.to_bits());
        }
        assert_eq!(carry_credit_spread(5.0, 3.0, 3.25), 5.25);
    }

    #[test]
    fn the_vix_target_is_the_phase_table_before_five_returns() {
        let closes = [100.0, 99.0, 101.0, 100.5];
        assert!(measure_index_volatility(&closes).is_none());
        assert_eq!(compute_vix_target(CyclePhase::Trough, None), 22.0);
        // Twenty-one returns hand over completely.
        let closes: Vec<f64> = (0..22).map(|i| 100.0 * (1.0 - 0.001 * i as f64)).collect();
        let v = measure_index_volatility(&closes).unwrap();
        assert_eq!(v.returns, 21);
        assert!(v.drawdown > 0.0);
        let t = compute_vix_target(CyclePhase::Expansion, Some(&v));
        assert!(t.is_finite() && t != 14.0);
    }

    #[test]
    fn a_balance_shock_records_the_move_at_the_short_run_elasticity() {
        let mut e = create_initial_economy_state(&InitialEconomyOptions::default());
        let before = e.oil_price;
        e.oil_price = before * 1.2;
        let shocked = with_oil_balance_shock(&e, before);
        assert!((shocked.oil_balance_shock - 0.15 * mathx::log(1.2)).abs() < 1e-15);
        assert_eq!(with_oil_balance_shock(&e, e.oil_price).oil_balance_shock, 0.0);
    }
}
