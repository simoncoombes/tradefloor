"""The runtime parameter seam: ModelParams, Engine(model=), the fingerprint.

Four properties, each with the test that fails if it is lost:

- **Bit-identity at defaults** — the phase-1 acceptance gate. An engine
  built from an explicit `ModelParams.from_preset("pt-v1")` reproduces the
  const build's market bit for bit, draw for draw. This is the known-answer
  machinery gaining a second subject, NOT a change to
  the KAT itself: `known_answer.py` stays untouched, its committed v8
  digest guards the const build, and this file proves the preset build is
  that build.
- **A perturbation moves the market** — otherwise the identity above would
  be evidence of a stale wheel, not of a seam. Every settable parameter is
  either shown to move the trajectory or is asserted inert for a documented
  reason under the probe's conditions.
- **The draw schedule cannot move** — `draws_consumed` is identical across
  parameter vectors per seed. That is the §5.2 membership rule made
  mechanical, and the CRN guard the calibration instrument stands on.
- **The fingerprint cannot lie** — bit-identity with the shipped preset is
  the ONLY way to be called "pt-v1"; everything else is custom-XXXXXXXX,
  immutably, and it travels: Scorecard, RunManifest, Checkpoint, fork.
"""

import json
import struct

import pytest

import tradefloor

DEFAULT = tradefloor.ModelParams.from_preset().fingerprint

UNIVERSE = tradefloor.Universe.random(10, seed=3)

#: The preset `PERTURBATIONS` was measured on: pt-v20, the default from 0.8.5
#: to 0.9.1 (see the note in the test that reads it).
TABLE_PRESET = "pt-v20"


def run_market(model=None, *, seed=42, days=3, universe=UNIVERSE):
    kwargs = {} if model is None else {"model": model}
    engine = tradefloor.Engine(seed=seed, universe=universe, **kwargs)
    for _ in range(days):
        engine.open_market()
        engine.run_session(9, 30, 3, 78)
        engine.close_market()
    return engine


def market_state(engine):
    """Every continuous column plus the draw count, as exact bits."""
    n = len(engine.tickers)
    out = {}
    for field in ("price", "previous_close", "open", "high", "low", "volume",
                  "market_cap", "mispricing_s", "garch_variance"):
        out[field] = struct.unpack("<%dd" % n, engine.column(field))
    out["draws"] = engine.draws_consumed
    # PER STREAM, because the total mixes two claims. The market stream is
    # what a preset member may never displace; the economy stream is where a
    # macro dial's own mechanism lives, and a dial that changes the macro
    # path changes which state-dependent macro draw sites fire. Asserting
    # the total made those one number, which was harmless while the default
    # ran no macro at construction and became wrong at 0.7.0, when
    # `macro_burn_in_days` put 755 days of macro in front of every run.
    by_stream = dict(engine.draws_by_stream())
    out["draws_market"] = by_stream["market"]
    out["draws_economy"] = by_stream["economy"]
    return out


# -- property 1: bit-identity at defaults ----------------------------------

def test_the_preset_constructed_engine_is_the_const_build_bit_for_bit():
    """The acceptance gate. Three constructions, one market: the default,
    the preset named as a string, and an explicitly built ModelParams. The
    committed known-answer digest guards the first; this makes the other
    two the same engine."""
    default = market_state(run_market())
    named = market_state(run_market(tradefloor.ModelParams.from_preset().fingerprint))
    built = market_state(run_market(tradefloor.ModelParams.from_preset()))
    assert default == named
    assert default == built


def test_an_override_equal_to_the_preset_is_the_preset():
    # Bit-identity is the membership rule, not construction history: the
    # same value must produce the same model, fingerprint and trajectory.
    same = tradefloor.ModelParams.from_preset(
        **{k: v for k, v in tradefloor.ModelParams.from_preset().to_dict().items()
           if k in tradefloor.ModelParams.settable()})
    assert same.fingerprint == tradefloor.ModelParams.from_preset().fingerprint
    assert market_state(run_market(same)) == market_state(run_market())


def test_the_shipped_half_life_keeps_the_recorded_bits():
    # The derived-bits policy: sameness of value means sameness of bits.
    same = tradefloor.ModelParams.from_preset("pt-v1",
                                           mispricing_half_life_days=60.0)
    assert struct.pack(">d", same.mispricing_phi).hex() == "3fefa1e827a1b38c"
    assert struct.pack(">d", same.s_phi_tick).hex() == "3fefffc1e1385e9e"
    assert same.fingerprint == "pt-v1"


# -- property 2: a perturbation moves the market ----------------------------

#: Every settable parameter, with a perturbed value and whether the 3-day
#: 10-name probe above is expected to see it move. The inert entries are
#: not dead parameters — each names the condition its effect waits on, and
#: a parameter that moved nothing WITHOUT such a reason fails the test.
PERTURBATIONS = [
    ("market_factor_sigma", 0.02, True),
    ("sector_factor_sigma", 0.004, True),
    ("idio_sigma_scale", 1.0, True),
    ("order_flow_coefficient", 80.0, False),   # needs order flow; none sent
    # Same reason, and it is the whole reason the known-answer digests do
    # not move: this dial is reachable only through `TickInputs`
    # `.order_volumes`, which an untraded run leaves empty. Flow reaches it
    # from `flow_per_tick`, `tick(order_flow=...)`, and agents' fills on
    # presets with `fill_impact_coefficient` at 0.0. At zero volume the raw
    # imbalance is the literal 0.0 under both laws.
    ("order_flow_impact_law", 1.0, False),     # needs order flow; none sent
    # The same channel, scaled after the imbalance: zero times the
    # reference depth is still +0.0.
    ("order_flow_depth_law", 1.0, False),      # needs order flow; none sent
    ("informed_flow_fraction", 0.5, False),    # needs order flow; none sent
    ("news_sector_weight", 0.6, False),        # needs news; none sent
    ("news_market_weight", 0.4, False),        # needs news; none sent
    ("crash_amplifier_threshold", 1.0, True),
    ("crash_amplifier_slope", 0.4, True),
    # Perturbed DOWNWARD, because the default already carries it: pt-v19
    # sets it to 1.0, so the perturbation that says something is the one
    # back to the baseline normaliser. It moves on a three-session probe for
    # the reason the dial exists -- at 1.0 the amplifier fires on the same
    # few per cent of ticks in every regime, and at 0.0 a calm regime puts
    # the threshold about nine conditional sigmas out and the amplifier is
    # silent -- so the two builds differ on the first session that draws a
    # two-sigma market factor.
    ("crash_amplifier_conditional_sigma", 0.0, True),
    # Which VIX the factor's variance target reads. Perturbed UP to 1.0, the
    # excursion form, because the default is back on the anchor form: pt-v19
    # carried 1.0 from its third composition (2026-09-21) until the fifth
    # (2026-09-23) returned it to 0.0 for the anchor form of the VIX law, so
    # the 0.0 that stood here became the default's own value and the row
    # stopped being a perturbation. It moves on a three-session probe because
    # the default runs `vix_level_identity`, so the VIX leaves the derived
    # anchor on day one and the read-back the ratio is measured against is a
    # different number from the anchor from the first close onward. On a
    # preset without the identity the two forms would be incomparable, which
    # is what `params.rs::the_excursion_switch_requires_the_identity` refuses
    # to let ship, so COMPANIONS carries the identity for a base that ships it
    # off (the nominal-growth derivation's pt-v18); on the default it is a
    # no-op.
    ("market_vol_vix_excursion", 1.0, True),
    ("crisis_blend_ramp", 0.7, False),         # needs VIX > 25.5; macro
    ("crisis_blend_cap", 0.4, False),          # starts at the default 15
    # The crisis blend's source only acts above the crisis threshold, which a
    # 3-day probe at the default VIX never reaches; it is shown live under a
    # held VIX 45 in tests/test_sector_crisis.py. The sector draw's VIX
    # coupling IS live here: the endogenous VIX leaves the anchor on day one,
    # so the ratio is never exactly 1.0 and the sigma moves. A first draft
    # marked it False on the anchor argument and the probe disagreed.
    ("crisis_blend_source", 0.0, False),     # perturbed away from the default (1.0 since pt-v7); still needs VIX > the crisis threshold, which three sessions do not reach
    # The crisis blend's variance damp (§80). Like `crisis_blend_source`
    # above it needs the crisis spike, which needs VIX past the threshold --
    # three sessions do not get there, so the probe sees nothing.
    ("crisis_blend_variance_damp", 0.5, False),
    # Per-name idio volatility as beta^k (§47). Every name has a beta and
    # the exponent bites on the first tick, so the probe sees it at once.
    ("idio_sigma_beta_exponent", 1.5, True),
    # Gain on the QE valuation channel (§76). INERT through pt-v19 because
    # qe_pe_boost was 0.0 at the probe: the bank buys assets only at the
    # zero bound, and pt-v19's burn-in at seed 42 stays in its opening
    # expansion with fed funds at 3.25 per cent.
    #
    # LIVE ON pt-v20 (0.8.5), through the bank's own QE rather than a
    # scenario. pt-v20's burn-in at seed 42 turns the cycle: peak by day 35,
    # contraction by 230, trough by 405, recovery by 450 and expansion by
    # 605 (sampled every five days). The contraction takes fed funds to
    # zero, `economy/central_bank.rs` writes `qe_pe_boost = 0.10 *
    # purchases / 120`, and the probe opens with the boost at 0.0375 and
    # `qe_assets_ratio` at 1.0116. So `fair_value.rs`'s `qe_adjustment`,
    # `1 + qe_gain * boost + qe_stock_term(..)`, is off 1.0 on every tick.
    # The move is a fraction of a cent on most names and the print rounds it
    # away: volume moves on eight names and one name's low by a cent, and
    # no macro field differs at the probe's close.
    #
    # INERT AGAIN since pt-v20's graded arm (2026-09-26), measured. Its
    # burn-in at seed 42 now leaves fed funds at 0.0 with the bank's QE
    # inactive and `qe_pe_boost` 0.0 when the probe opens (unemployment's
    # partial adjustment is among the dials that moved the macro path), so
    # the term is 1.0 on every tick. Was (0.5, True).
    ("qe_pe_gain", 0.5, False),
    # The dollar's crisis gate (0.4.3). Lowering it to 15 does fire the
    # safe-haven drift, but the dollar reaches equities only through the
    # macro chain: usd_index moves inflation, inflation moves the economy,
    # the economy moves fair value. Three sessions do not get there, which is
    # also why nothing in the suite caught the 0.4.2 regression this dial
    # exists to prevent. It is exercised directly in economy/invariants.rs.
    # ---- THE BURN-IN MOVED THE PROBE'S STARTING LINE ------------------
    #
    # Nine entries below read `False` until 0.7.0 and read `True` now, and
    # not one of their reasons was wrong. Every one said some version of
    # "INERT over a probe this short": the OPEC rule fires every 90 days and
    # the probe runs three; oil sits in a dead zone until it leaves it; an
    # expansion's minimum duration is six months; the dollar reaches equities
    # only through three links of the macro chain; the first meeting is day
    # 45. All still true of the MECHANISM.
    #
    # What changed is where the probe starts. pt-v18 ships
    # `macro_burn_in_days` at 755, and `Engine::with_params` runs those days
    # before the caller's first, so three sessions from CONSTRUCTION are now
    # three sessions from day 755. Oil has left the dead zone, OPEC has
    # decided eight times, the cycle has run through phases and the bank has
    # met. The gates these notes describe are all behind the probe.
    #
    # They are flipped rather than the burn-in being switched off here,
    # because `True` is the true answer for the SHIPPED model: a user who
    # perturbs one of these on the default and runs three days does see the
    # market move. The old reasons are kept, marked, because the mechanism
    # they describe is the reason each one was ever inert -- and it is what
    # would make it inert again under a preset with no burn-in.
    # -------------------------------------------------------------------
    ("usd_crisis_vix_threshold", 15.0, True),  # was False; the burn-in reaches it (see above)
    # The daily credit spread floor (#48). It only bites once the 10y treasury
    # has drifted far enough under the stale corporate yield to breach the 0.8
    # floor, which takes about 120 days on the deterministic channel. Three
    # sessions do not get there, so the probe sees nothing -- the floor is
    # exercised directly in `economy/invariants.rs` instead.
    ("daily_credit_floor_gain", 0.0, False),
    # 0.25, not 1.0: the default carries 1.0 since pt-v11, so perturbing TO
    # it is a no-op and the test read "not wired through". The value has to
    # differ from whatever the default holds, as an era boundary
    # keeps breaking.
    ("sector_vix_coupling", 0.25, True),
    ("garch_omega", 1e-5, True),
    ("garch_alpha", 0.12, True),
    ("garch_beta", 0.7, True),
    ("garch_gamma", 0.0, True),
    # 1.01 bound under pt-v1 and stopped binding at pt-v3: the calibrated
    # persistence is lower (alpha+beta 0.740 against 0.820), so a 3-day
    # probe never drives the variance 1% above its long-run level for the
    # ceiling to catch. 0.9 puts the ceiling below that level, which binds
    # on any preset and keeps the parameter's wiring proven rather than
    # excused.
    ("garch_vix_coupling", 0.8, False),    # scales the clamp reference by (vix/anchor)^e, and the harness runs at the anchor, where that is exactly 1.0 at any coupling
    # Inert for the reason above it and for one more of its own: the
    # exponent only ever sees the ratio the coupling multiplies, and at the
    # anchor that ratio is exactly 1.0, where `mathx::pow(1.0, e)` is
    # exactly 1.0 at every e. So the probe cannot separate this dial from
    # its partner and neither can move on it. What it takes to see the dial
    # is a held VIX away from the anchor, which is a scenario probe and not
    # a three-session harness.
    ("garch_vix_exponent", 1.4176, False),
    # LIVE at the 0.8.0 vector adoption. The old reason was measured and was
    # true of pt-v10: at 0.9, 1.05, 2.0 and 20.0 the trimmed idiosyncratic
    # scale kept per-name variance under the clamp's reference, so the ceiling
    # never bound. pt-v19 now ships the per-name memory at `garch_beta` 0.7905
    # and a sector variance state, and per-name variance reaches a multiple of
    # 0.9. The dial has not changed; what it gates now happens.
    ("garch_ceiling_multiple", 0.9, True),
    ("garch_floor_multiple", 0.99, True),
    ("garch_omega_sector_scaled", 1.0, True),
    # The innovation the per-name GJR is fed: the name's own noise in the
    # units the coefficients were fitted in, instead of the whole
    # `random_noise` column. LIVE on the probe and on the first close it
    # reaches: `garch_variance` is one of the columns compared, the day's
    # own-noise sum is a strict part of the column the shipped path feeds,
    # and the divisor is the scale the ticks actually drew at, so the two
    # innovations differ on day one for every name that traded.
    ("garch_innovation_commensurate", 1.0, True),
    ("idio_sigma_floor", 0.0, True),
    ("market_vol_alpha", 0.2, True),
    ("market_vol_beta", 0.7, True),
    # The market factor's GJR leverage. Ships at 0.0 on every preset, so
    # the perturbation has to be TO a non-zero value; measured to move the
    # probe at 0.05 and at every larger value tried, and to move no draw.
    ("market_vol_gamma", 0.3, True),
    # The slow component's GJR loading (crash-vol-state). Ships at 0.0, so
    # the perturbation is TO the design's stage-1 value; the default runs a
    # slow component, so a down day loads it from the first close.
    ("market_vol_slow_gamma", 0.6, True),
    # The return memory's gain, read with its half-life as the companion
    # (refused without one). LIVE: the first close moves the memory and the
    # next session draws at the multiplied variance.
    ("market_vol_leverage", 3.0, True),
    # INERT: unread at `market_vol_leverage` 0.0, the default's value.
    ("market_vol_leverage_half_life", 40.0, False),
    # LIVE with the memory on (its companions): counting falls only moves
    # the memory on every up day.
    ("market_vol_leverage_down", 1.0, True),
    # LIVE with the memory on (its companions): counting a day in its own
    # sd moves the memory on every session drawn off the baseline.
    ("market_vol_leverage_standardise", 1.0, True),
    # The fast return memory's gain, read with its half-life as the
    # companion (refused without one). LIVE: the first close moves the
    # memory and the next session draws at the multiplied variance.
    ("market_vol_leverage_fast", 1.0, True),
    # INERT: unread at `market_vol_leverage_fast` 0.0, the default's value.
    ("market_vol_leverage_fast_half_life", 5.0, False),
    # LIVE with the fast memory on (its companions): counting rises only
    # moves the memory differently on every down day.
    ("market_vol_leverage_fast_up", 1.0, True),
    # The roster's beta normalised at construction (tails). Ships at 0.0, so
    # the perturbation is TO a roster whose cap-weighted beta is one; LIVE
    # from the first tick, which loads every name on the market factor by
    # its beta.
    ("market_beta_normalise", 1.0, True),
    # The day's market t scale (d1tail). Ships at 0.0, so the perturbation
    # is TO the tape's GJR-t fit; LIVE from the first open, which draws a
    # multiplier on the session's market variance.
    ("market_day_tail_df", 7.0, True),
    # LIVE with the day scale on (its companion): the close's variance
    # update reads the day as it landed rather than at its own variance.
    ("market_day_tail_state_share", 1.0, True),
    # The shock share's rotation with the factor's own excursion, added at
    # 0.8.0. Ships at 0.0, so the perturbation is TO a non-zero value.
    # MEASURED to move the probe at 0.20 and to move no draw, on either
    # stream: the rotation is arithmetic on state the close already holds.
    # It moving the market is not a claim that it moves the STATISTIC it was
    # built for -- the `alphax2` box refuted that -- and the two are
    # different questions, which is why one is a test and the other was a
    # box.
    # RE-FLAGGED 2026-09-20: unread while the DEFAULT ships
    # `market_vol_level_sigma` 0.0 again (the recomposition), the same gate
    # the two level rows below name. LIVE AGAIN 2026-09-21: the rotation is
    # clamped by the GJR fourth-moment bound, which the recomposed triple
    # (alpha 0.28, gamma 0.0) sat at, so no rotation was safe and the dial
    # read inert; with the tape's triple (0.0066, 0.1556) the bound has
    # headroom and the rotation moves the trajectory.
    ("market_vol_alpha_excursion", 0.20, True),
    # The slow variance LEVEL's two dials, added at 0.8.0 and turned ON in
    # pt-v19 on 2026-09-14. BOTH read True now, and persistence reads True
    # only BECAUSE the default ships `market_vol_level_sigma` 0.085.
    #
    # It read False until the adoption and the reason is worth keeping:
    # SIGMA is the switch. The close branches on
    # `market_vol_level_sigma == 0.0` and never enters the recursion, so on
    # any preset shipping the level off, persistence cannot reach the
    # variance at all. This row therefore measures the DEFAULT and not the
    # dial -- which is what this table's docstring says every row here does
    # -- and it flipped on the day the default changed, with the assertion's
    # own message naming the two possibilities and the stale inert reason
    # being the right one.
    #
    # Sigma is live even at zero persistence: a white-noise level is still
    # a level.
    #
    # Neither moves a draw on either declared stream, and that is worth a
    # line rather than an inference: the level's own normal is taken once a
    # session on `stream::MARKET_VOL_LEVEL`, unconditionally, whatever the
    # dials read. A dial that gated its own draw would put the schedule on
    # a settable, which is the thing the draw-schedule rule forbids.
    # RE-FLAGGED 2026-09-20: the recomposed pt-v19 ships the level OFF
    # again, so persistence is back to unread; sigma alone is still the switch.
    ("market_vol_level_persistence", 0.99, False),
    ("market_vol_level_sigma", 0.05, True),
    # The VIX's own slow log-level (2026-09-21). Sigma is the switch and is
    # live on its own, riding the draw the factor level already takes;
    # persistence is unread while sigma is 0.0. The default ships sigma
    # 0.0173 since the ptv19gjr composition (0.0181 since the fifth), so
    # persistence is read.
    ("vix_level_persistence", 0.99, True),
    ("vix_level_sigma", 0.03, True),
    # The loop's transmission of that level into the VIX, divided out of the
    # level's dispersion (2026-09-21). Ships at 0.0 on every preset before
    # pt-v19, so the perturbation had to be TO a non-zero value, and the
    # default ships `vix_level_sigma` 0.0181, so the level it corrects is
    # there to be corrected and the dial is read. The default shipped 2.4684
    # from the third composition and ships 1.79 since the fifth, so the
    # perturbation is to 1.7486, the gain the third composition's derivation
    # gives at the square and a value no preset ships: the level's
    # innovation and its stationary opening change scale, the opening draw
    # is the same draw at a different scale, and no draw moves on any
    # stream.
    ("vix_level_loop_gain", 1.7486, True),
    # The VIX's own slow reversion toward the identity's anchor (2026-09-22).
    # Ships at 0.0 on every preset -- the term is not added at all there -- so
    # the perturbation has to be TO a non-zero value, and 0.046081 is the
    # DERIVED one: the kappa at which the linearised loop's slow pole equals
    # the tape's 0.9965. The default runs `vix_level_identity` 1.0, so the
    # anchor the reversion pulls toward exists and the dial is read; the
    # invariants refuse it off the identity, which COMPANIONS carries. No
    # draw is added or moved: the term is arithmetic on the day's own state.
    ("vix_anchor_reversion", 0.046081, True),
    # The anchor in the VIX's TARGET rather than its rate (2026-09-23).
    # Shipped at 0.0 until the fifth composition, which ships the calm
    # weight 0.375; 0.609944 is the slow-pole weight at exponent 4.0, a
    # different identity no preset ships. Read on the identity, which the
    # default runs; no draw is added or moved.
    ("vix_anchor_weight", 0.609944, True),
    # The anchor's slow memory. Read only with a weight, which the default
    # ships (COMPANIONS carries it for a base without one); 0.05 against the
    # default's 1/18. No draw is added or moved.
    ("vix_anchor_memory", 0.05, True),
    # The macro compounding clock (2026-09-23). Perturbed back to 365.0, the
    # calendar-year division every preset through pt-v18 ships, because the
    # default compounds over the year's 252 sessions since the fifth
    # composition and 252.0 here had become the default's own value. It
    # moves the market (every name is valued against an economy compounded
    # through the 755-day burn-in) and no draw is added or moved.
    ("macro_compound_days_per_year", 365.0, True),
    # The macro calendar, the US cycle table, the Fed lift-off branch and
    # buybacks in `market_pe` (2026-09-23, macro-cycle), all four ON in the
    # default since the fifth composition, so each row is perturbed back to
    # the value every preset through pt-v18 ships; the values that stood
    # here (252.0, 1.0, 1.0, 1.0) had become the default's own. None adds a
    # draw site; each changes which state-dependent macro sites fire.
    # The calendar moves the release days, the phase clock and the meeting
    # schedule, so it moves the market and which macro draw sites fire
    # (ECONOMY_STREAM_MOVERS).
    ("macro_calendar_days_per_year", 365.0, True),
    # Off, the bank never lifts off zero on its Taylor rule, so the burn-in's
    # rate path and the valuation that reads it move (fed funds 3.25 against
    # 2.75 at the probe's opening, seed 42, on pt-v19). On pt-v20 the burn-in
    # reaches the zero bound in its contraction (see `qe_pe_gain` above) and
    # the rule first lifts the rate between burn-in days 716 and 720, so the
    # probe opens at 0.50 per cent with the rule and 0.0 without. The rate
    # reaches fair value through the discount, by less than the print's
    # cent, so volume moves and the printed columns do not. It moved the
    # economy stream on pt-v19 and does not on pt-v20: see
    # ECONOMY_STREAM_MOVERS below.
    #
    # INERT since pt-v20's graded arm (2026-09-26), measured: its burn-in
    # at seed 42 leaves fed funds at 0.0 at the probe's opening with the
    # rule as without it, so no valuation reads a different rate and no
    # economy draw moves. Was (0.0, True).
    ("fed_liftoff_rule", 0.0, False),
    # Waits on a meeting at the zero bound with unemployment between target
    # plus the dial and target plus 1.0, which this short probe doesn't reach.
    ("fed_liftoff_gap", -0.21, False),
    # The bound's compression under the taper: read only at the zero bound,
    # with `treasury_zlb_haven_gain` set and the VIX above 20, which this
    # short probe doesn't reach.
    ("treasury_zlb_taper_start", 1.851, False),
    ("treasury_zlb_taper_end", 0.933, False),
    # LIVE on this probe since the fifth composition, and the reason it read
    # inert is the reason it moves now. The US table changes phase durations
    # only, and under the old default the burn-in restored the opening
    # point, an expansion at age zero, so no transition fell inside three
    # sessions. The default now DRAWS its opening from the table's own
    # stationary law (`cycle_stationary_opening` 1.0), so the table decides
    # the phase and age the run opens at: at seed 42 an expansion 96 months
    # old on the US table, a recovery 21 months old on the shipped one, with
    # fed funds 3.25 against 0.75. It moves the economy stream too
    # (ECONOMY_STREAM_MOVERS). With the drawn opening off it is inert again
    # on both streams, measured.
    ("cycle_us_calibration", 0.0, True),
    # INERT on this probe, measured, and the old reason still holds with
    # the direction flipped: market_pe is read only by the expansion hazard
    # above a multiple of 28, and with buybacks left out the multiple rises
    # by about the buyback yield a year, which three sessions after the
    # burn-in do not carry past 28.
    ("market_pe_buybacks", 0.0, False),
    # The anchor's centre and its level law (2026-09-23, vix-law-levels).
    # Read only with a weight, which the default ships since the fifth
    # composition (COMPANIONS carries it at the default's 0.375 for a base
    # without one); no draw is added.
    ("vix_anchor_centre", 0.27, True),
    # 0.47, LAW2's exponent (vix-law-levels section 4), because the default
    # ships LAW's 1.0 since the fifth composition and the 1.0 that stood
    # here had become the default's own value. It read True all the same,
    # on the 0.45 weight its companion then carried, which moved the
    # market by itself; the companion is the default's 0.375 now, so this
    # row reads the exponent alone. The probe's VIX (20.4 to 23.5 at seed
    # 42) sits above the default's knee, where the law raises the weight.
    ("vix_anchor_weight_level", 0.47, True),
    # 1.0, the cap AT the knee, so the weight stops rising where the law
    # starts it. The 1.75 that stood here moved nothing of its own
    # (measured with the companion at the default's weight): the cap binds
    # at `r K`, 1.75 or 2.2159 knees up, and the probe's VIX stays under
    # both, so the row read True only on its companion's 0.45 weight. At
    # 1.0 the cap binds across the whole of the probe's range above the
    # knee, which is the path the dial acts on.
    ("vix_anchor_weight_level_cap", 1.0, True),
    ("vix_anchor_weight_level_knee", 0.261, True),
    # Runs the level law BELOW the knee as well. The probe's VIX sits above
    # the default's knee, so the branch is not reached there (measured with
    # the companion at the default's weight), and the row read True only on
    # its companion's 0.45 weight. COMPANIONS puts the knee at the reference
    # itself (0.0, `K = L * anchor`), in BOTH arms, so the probe's VIX is
    # below it and the branch is read.
    ("vix_anchor_weight_level_below", 1.0, True),
    # The calm side's exponent on the market variance target (2026-09-23,
    # calm-regime). The default's VIX sits under its anchor, so the branch is
    # read; 2.0 against the default's 2.5 since the fifth composition. No
    # draw is added or moved.
    ("market_vol_vix_exponent_below", 2.0, True),
    # Moves on the default, which ships the slow regime level live
    # (`vix_level_sigma` 0.0181), so the knee it takes `L` out of differs.
    ("vix_anchor_weight_level_knee_fixed", 1.0, True),
    # The crisis epicentre (2026-09-22), and both rows are INERT here for
    # the reason `crisis_blend_source`, `crisis_blend_ramp` and
    # `crisis_blend_cap` are: the mechanism is gated on the VIX being above
    # `crisis_vix_threshold` (30.88 on the default), the harness starts at
    # the default 15 and three sessions do not reach it, so no crisis
    # EPISODE is ever entered. Nothing COMPANIONS can do fixes that without
    # confounding the reading: the only dial that would let an episode start
    # in three sessions is the threshold itself, and moving it in the
    # perturbed arm alone turns on the crisis blend, the universe stress
    # memory and the economy's crisis premium in the same breath, so the row
    # would pass on three other mechanisms.
    #
    # What DOES measure them is in tests/test_crisis_epicentre.py, which
    # holds the VIX above the threshold and reads the episode, the draw, the
    # multiple and the bit-identity at 0.0 directly.
    # The default ships 1.93 since the fourth composition, so the
    # perturbation is to 1.41, the tape's 2020 reading; still inert on this
    # harness for the reason above.
    ("crisis_epicentre_extra", 1.41, False),
    # Inert twice over: the gate above, and its own gate. The counter is
    # read only inside a running episode, and no episode is entered while
    # `crisis_epicentre_extra` is 0.0 -- which is the default.
    ("crisis_epicentre_end_sessions", 5.0, False),
    # The market-side warm-up, added 2026-09-14 and shipping at 0.0 on
    # every preset. MEASURED True on the probe below, and the reason it
    # can be is the same reason `market_vol_level_persistence` reads True:
    # the DEFAULT ships `market_vol_level_sigma` 0.085, so the level's
    # stationary-opening arm runs, the warm-up's branch is inside it, and
    # the first close hands the factor's two variance components a state
    # they would otherwise have spent a hundred sessions travelling to. On
    # a preset shipping the level off this dial would be inert -- which is
    # the row this table measures the DEFAULT for, exactly as the two rows
    # above do.
    #
    # It moves NO draw on any stream and it is not merely unconditional
    # like the level's own normal: it takes no draw at all. The warm-up is
    # a deterministic function of the level draw the close already makes,
    # which is what let it land without declaring a stream.
    # RE-FLAGGED 2026-09-20: inert again with the level off, exactly as the
    # comment above predicted for "a preset shipping the level off".
    ("market_burn_in_sessions", 504.0, False),
    ("market_vol_ceiling_multiple", 0.5, True),
    ("market_vol_floor_multiple", 2.0, True),
    ("market_vol_vix_coupling", 0.0, True),
    # The slow variance component, added at pt-v4. The WEIGHT is the
    # switch: the update takes an explicit zero-weight branch, so with
    # weight 0 neither of the other two can reach the variance at all.
    # With weight non-zero the mixture is live even at zero persistence
    # and gain, because the slow component then sits at the target rather
    # than tracking the fast one -- which is a different variance, so the
    # weight moves the market on its own. That asymmetry is why it reads
    # True here and the other two read False.
    ("market_vol_slow_persistence", 0.99, True),    # live since pt-v15 carries the weight
    ("market_vol_slow_gain", 0.1, True),            # live since pt-v15 carries the weight
    ("market_vol_slow_weight", 0.5, True),
    # -- the derived-anchor era (0.8.0) -------------------------------------
    # INERT UNDER THE IDENTITY, and not read at all. This dial's whole job is
    # to be the VIX at which every coupling's ratio is exactly 1.0, and
    # pt-v19 DERIVES that number from the index's own unconditional variance
    # (`engine.rs`, `derive_vix_anchor`) rather than reading it: every
    # coupling site takes `Engine::vix_anchor`, and the dial survives only in
    # the no-index fallback, which a live roster never reaches, and in the
    # non-engine convenience wrappers. Measured on the probe: perturbing to
    # 22.0 leaves the derived anchor at 20.8139, the VIX path bit-identical
    # and not one column moved. Live again on any preset with the identity
    # off -- it moves nine columns on pt-v18, and on pt-v19 with the identity
    # held at 0.0.
    ("market_vol_vix_anchor", 22.0, False),
    ("mispricing_half_life_days", 10.0, True),
    ("momentum_theta", 0.5, True),
    ("mispricing_cap", 0.001, True),
    ("crowd_valuation_gain", 0.05, True),
    ("crowd_momentum_gain", 0.2, True),
    ("crowd_lean_cap", 0.0, True),
    ("price_breaker_fraction", 0.0001, True),
    ("price_hard_cap", 25.0, True),
    # Volume tracking the market factor's variance, added at pt-v4. Unlike
    # the three slow-variance rows this one acts alone: the variance it
    # reads is already moving under any preset.
    ("volume_variance_gain", 1.5, True),
    # Universe memory (pt-v4). Inert here for exactly the reason
    # crisis_blend_ramp and crisis_blend_cap are: the blend they modify
    # only exists above CRISIS_VIX_THRESHOLD, and a 3-day probe starting
    # at the default VIX of 15 never gets there. Shown live under that
    # condition by `test_universe_memory_acts_above_the_crisis_threshold`.
    ("universe_stress_decay", 0.97, False),    # needs VIX > threshold
    ("universe_stress_weight", 1.0, False),    # needs VIX > threshold
    # The business cycle reaching the market. Inert in the probe for a
    # third variant of the same reason: it feeds the crisis blend, which
    # only exists above CRISIS_VIX_THRESHOLD, AND a 3-day probe starts in
    # Expansion, whose stress intensity is exactly 0.0.
    ("regime_stress_points", 12.0, False),     # needs a non-expansion phase
    # Information transfer between sector peers (pt-v4). Inert in the probe
    # for the simplest reason of all: the probe fires no news, and with no
    # company-tagged event there is no announcer whose surprise could reach
    # anyone. Shown live by `test_peer_transfer_moves_a_name_the_news_never_named`.
    ("news_peer_weight", 0.2, False),          # needs company-tagged news
    ("news_peer_weight_down", 0.5, False),     # needs company-tagged BAD news
    # Decoupling the slow variance component's target from VIX (pt-v4).
    # Inert in the probe for two reasons at once: the slow component has zero
    # weight in every shipped preset, so there is no slow target to decouple,
    # and a 3-day probe at a flat default VIX has no spike to track anyway.
    ("market_vol_slow_vix_damp", 0.5, True),   # live since pt-v15 carries the weight
    # Endogenous jumps (pt-v4). Every row here is inert ALONE, and each waits
    # on a different partner, so they are listed separately rather
    # than as one mechanism. An intensity of 1.0 fires a jump on every day and
    # still moves nothing, because the size is zero -- occurrence without
    # magnitude is not an event. A size or a mean moves nothing either,
    # because nothing occurs. The pair is shown live by
    # `test_jumps_move_prices_when_intensity_is_on`.
    ("jump_intensity_market", 1.0, True),   # live since pt-v10 turned this mechanism on
    ("jump_intensity_idio", 1.0, True),   # live since pt-v10 turned this mechanism on
    ("jump_mean_market", -0.05, True),  # was False; the burn-in reaches it (see above)        # needs an occurrence
    # The two SIZES went live at 0.8.0, and NOT through an occurrence: the
    # probe still fires no jump, and the jump attribution over the three days
    # is uniform across the roster and equals the compensator exactly. A jump
    # size is a second moment of the index's conditional variance
    # (`market/index_var.rs`: `lambda (mu^2 + sig^2) - (lambda mu)^2` for the
    # market arm, `weight_sq lambda_i sigma^2` for the idio one), and under
    # `vix_level_identity` that variance IS the VIX -- both the anchor derived
    # at construction and the read-back taken each day. So the size moves the
    # fear channel with nothing having happened. Measured: 0.05 takes the
    # derived anchor from 20.81 to 31.47 and the VIX from 22.02 to 33.47 on
    # the market arm, 20.81 to 20.21 and 22.02 to 21.42 on the idio one.
    # Inert again with the identity held at 0.0, which is why "needs an
    # occurrence" was right for every preset before pt-v19.
    ("jump_sigma_market", 0.05, True),
    ("jump_sigma_idio", 0.05, True),
    # Whether herding continues a jump. Inert for the same reason as the
    # sizes above and one more: at the default preset no jump ever fires, so
    # there is nothing for the share to withhold from the momentum term.
    # INERT again since pt-v20's graded arm (2026-09-26), measured: the
    # burn-in at seed 42 no longer reaches it. Was (1.0, True), and False
    # before that.
    ("jump_momentum_share", 1.0, False),     # perturbed away from the default (0.0 since pt-v6); needs a jump inside the three sessions, which is a 7% chance a day
    # A spread across names, applied at the day close. It DOES move the
    # trajectory on its own: unlike the jump parameters it needs no
    # occurrence, only a roster with more than one market cap in it.
    ("garch_beta_dispersion", 0.05, True),
    # The book floor extended to profitable companies. Live immediately and
    # not subtly: 42.8% of instruments from `Universe.random` have
    # `eps * pe` below `book * 1.2`, so at 1.0 a large part of any universe
    # is re-valued on the first tick.
    ("fair_value_book_floor", 1.0, True),
    # The persistent volume component (pt-v4). The innovation is live alone:
    # even at zero persistence it injects a fresh multiplier each day, and
    # that reaches volume on the next tick. Persistence is NOT, because at a
    # zero innovation there is nothing to persist -- `0.9 * 0.0 + 0.0 * z`
    # is 0.0 forever. Measured, after this table first claimed otherwise.
    ("volume_persistence", 0.9, True),   # live since pt-v10 turned this mechanism on
    ("volume_innovation_sigma", 0.3, True),
    # The continuous size effect (pt-v4). Smoothness is live alone: at the
    # shipped exponent it immediately moves every name off its tier. The
    # exponent is NOT, because at zero smoothness the power law is never
    # evaluated -- it waits on the blend, exactly as the jump sizes wait on
    # an occurrence.
    ("size_effect_smoothness", 1.0, True),
    ("size_effect_exponent", 0.30, False),     # needs smoothness > 0
    # The continuous SPREAD curve (pt-v4). Same shape of dependency: the
    # blend is live alone, the exponent waits on it.
    ("spread_size_smoothness", 1.0, True),
    ("spread_size_exponent", 0.80, False),     # needs smoothness > 0
    # The crisis gates, promoted from carried-read-only (pt-v4). VIX mean
    # reversion is live in the probe -- it moves the macro chain every day.
    # The crisis threshold is NOT, for the reason crisis_blend_ramp is not:
    # a 3-day probe at the default VIX of 15 never reaches 25.5, so moving
    # the gate moves nothing. Shown live by
    # `test_the_crisis_threshold_acts_above_itself`.
    ("vix_mean_reversion", 0.30, True),
    # INERT UNDER THE IDENTITY, for the reason the identity exists. The blend
    # this weight controls mixes the phase anchor with the realised read-back,
    # and under `vix_level_identity` the read-back IS the whole target, so
    # there is nothing left to blend it with: the branch in
    # `economy/daily.rs` is guarded on `!identity_level` and is not taken, and
    # the dial's only other read sits in the same dead `else` chain. Measured:
    # not one column moves, and the VIX path is bit-identical. Live on any
    # preset with the identity off.
    ("vix_realised_vol_weight", 0.5, False),
    # The LEVEL identity, and it moves the market on its own: the VIX's
    # whole target becomes the index's conditional variance in points,
    # which the macro chain reads every day and the market reads back
    # through the factor's variance target the same day.
    #
    # 0.0, not 1.0: pt-v19 SHIPS this at 1.0, so perturbing TO it reproduces
    # the default and the vector fingerprints as `pt-v19` rather than
    # `custom-`, which fails the assertion below for a reason that has
    # nothing to do with the parameter. It is the same class of thing the
    # pt-v3 note in the test body below records, and the same hazard
    # `market_beta_down_asym_recentre` carries its own warning about.
    # The interior has no reading either: the dial is a switch,
    # tested `!= 0.0` at all six of its read sites, so 0.5 and 2.0
    # fingerprint as custom and then run the default's trajectory bit for
    # bit. Turning it OFF is the only other admissible value, the way
    # `cycle_stationary_opening` is perturbed to its only other one, and it
    # does not land on pt-v18, which differs in three further dials.
    # Measured: the derived anchor goes 20.8139 to 15.9843 and the VIX 22.02
    # to 15.40, nine columns and 2.3e-1 of a price at the widest name.
    # PAIRED with `market_vol_vix_excursion` -> 0.0; see `COMPANIONS` below.
    ("vix_level_identity", 0.0, True),
    # LIVE UNDER THE IDENTITY, and the old reason -- "the branch that reads
    # it is not taken" -- is now the exact opposite of the truth. The premium
    # is read at BOTH identity sites, the anchor derived at construction and
    # the read-back taken each day, and at neither of them off it. It does
    # NOT cancel out of the couplings' ratio, which is the reading a first
    # draft of this entry expected: the VIX is a STATE reverting toward the
    # target at `vix_mean_reversion` from wherever the burn-in left it, with
    # additive noise, a premium-free zero-mean correction and a clamp, and
    # nothing in that path is scale free. Measured on the probe: VIX/anchor
    # is 1.070619 at the shipped 0.252 and 1.056882 at 0.5, and the anchor
    # moves 20.81 to 24.94.
    ("vix_variance_premium", 0.5, True),
    # INERT UNDER THE IDENTITY: the amplitude scales the phase table around
    # its mean, and under `vix_level_identity` the target's first branch is
    # taken and the phase table is never read at all -- the business cycle
    # reaches the VIX through the variance processes or not at all. Those two
    # arms are the dial's only read sites in the crate. Perturbed AWAY from
    # the shipped value all the same, so the entry proves the wiring the
    # moment a preset turns the identity off.
    ("vix_cycle_amplitude", 1.0, False),
    # INERT UNDER THE IDENTITY, which does not read it: the zero-mean
    # correction is sized against the SESSION's own conditional sigma, so the
    # identity always drives on the day's return and the source's blend is
    # never evaluated. Its other read is a guard that computes the day return
    # when EITHER the source or the identity is on, so under the identity the
    # day return is computed whatever the source says. Still perturbed AWAY
    # from the default of 1.0, so it reads live the moment the identity is
    # off.
    ("vix_return_source", 0.0, False),
    ("vix_return_gain", 150.0, True),         # the channel reads the day since pt-v10, and the harness's days fall
    # LIVE UNDER THE IDENTITY, and through the day-INDEPENDENT read rather
    # than the up-day one. `expected_return_spike` is subtracted from the
    # target every day under `vix_level_identity`, and at the linear exponent
    # it is `0.5 (gain - gain_up) sigma (2/sqrt(2 pi))`: pt-v19 ships both
    # gains at 17.0, so the correction is exactly 0.0 at the default and
    # perturbing either half makes it non-zero on the first day of the
    # burn-in. Measured: at 60.0 the VIX at the first close goes 22.2838 to
    # 63.0661, and that day FALLS, so no up session is involved. The old
    # reason is kept because it is what makes this inert off the identity:
    # the up branch of `return_spike_for` needs an up day, and the harness's
    # three sessions fall.
    ("vix_return_gain_up", 60.0, True),
    # The exponent bends the response the gain scales. It moves the market
    # for the same reason the gain does -- the channel reads the day and
    # the harness's three sessions fall -- and it is perturbed AWAY from
    # the linear 1.0, which is the one value at which the branch is
    # bit-identical to the arithmetic that predates the dial.
    ("vix_return_exponent", 1.4, True),
    # INERT ON pt-v20 (0.8.5), and live on pt-v19. The clamp truncates the
    # session's index return before the fear channel reads it
    # (`economy/daily.rs`, `current_mkt_ret_vix`, the day's return under
    # the identity). On pt-v19 the probe's first session falls 0.45 per
    # cent, so 0.12 binds on day one and every later session reads a
    # different VIX. On pt-v20 the first two sessions fall 0.04 and 0.10
    # per cent, inside the clamp, and the third falls 1.01: the clamp binds
    # there and moves that close's VIX from 21.1425 to 20.4335, which no
    # tick after it reads. At 0.08 it binds on the second session and moves
    # volume, `mispricing_s` and `garch_variance`, measured.
    #
    # LIVE since pt-v20's graded arm (2026-09-26), measured: 0.12 moves
    # price, low and market cap on the probe, and no economy draw. The arm
    # prices the close's macro step at the close
    # (`macro_publication_repricing`), so a VIX the clamp moves at a close
    # now reaches that close's prices. Was (0.12, False).
    ("vix_return_clamp", 0.12, True),
    ("vix_target_shock_cap", 40.0, False),   # binds only past a 12-point excursion
    ("inflation_ceiling", 10.0, False),       # binds only when inflation reaches 6%
    ("inflation_floor", -3.0, False),         # binds only when inflation reaches -1%
    ("inflation_reversion", 0.15, True),  # was False; the burn-in reaches it (see above)      # monthly; reaches prices via the bond yield at the first meeting (day 45)
    # INERT again at 0.8.0, and NOT because the gate moved or the VIX did --
    # because `crisis_blend_gain` derives to 0.0 and the blend it gates is
    # retired (the VIX-dynamics measurement on the tape: the tape has no
    # crisis attractor, its conditional drift is negative in every
    # level bin above 22.5, and the model's stable fixed point at VIX 33-36
    # was the blend's).
    #
    # It was True while the gain was non-zero: the derived anchor runs the
    # probe at 21.79 to 22.28 instead of pt-v18's 15.58 to 15.73, so a gate at
    # 18.0 is crossed and the blend fired. The crossing still happens; there
    # is nothing on the other side of it.
    #
    # The ladder this table's convention asks for, MEASURED on the default
    # preset (three days, seed 42, the probe above), which separates a dead
    # dial from a dead mechanism:
    #
    #   crisis_vix_threshold 18.0 alone ............. 0 columns move
    #   with crisis_blend_gain 0.5 .................. 9 columns move
    #   with crisis_blend_gain 2.0 .................. 9 columns move
    #   crisis_blend_gain 2.0 alone ................. 0 columns move
    #
    # So the wiring is intact and the pair is JOINTLY live and individually
    # inert: the threshold needs a gain to gate, and the gain needs a
    # threshold the probe can reach (the shipped one is 30.88, out of its
    # range, which is why the entry below has always read False). A table
    # that perturbs one dial at a time cannot see a mechanism held shut by
    # two, and this comment is where that is on the record.
    ("crisis_vix_threshold", 18.0, False),
    ("jump_vix_coupling", 1.0, True),  # was False; the burn-in reaches it (see above)
    # Inert on the probe for a reason about the PROBE and not the wiring:
    # the market jump fires at 0.0566 a day and none of the three sessions
    # draws one, so `market` is exactly 0.0 and the guard adds nothing. With
    # `jump_intensity_market` at 1.0 beside it the two builds differ from the
    # session after the first jump, which is the counterproof this row cannot
    # take on its own. Not paired in COMPANIONS: the pairing would be a
    # second dial moved for the probe's convenience, and the inert reason is
    # the honest reading.
    ("jump_market_variance_share", 1.0, False),
    ("crisis_blend_gain", 2.0, False),
    # Was inert with reason "sigma ships at 0.0, so alone this generates
    # zero-impact news". True since pt-v11 put sigma at 0.03 and pt-v12 made
    # it the default, so raising the rate now moves the market on its own.
    ("endogenous_news_intensity", 0.25, True),
    # LIVE at 0.8.0, and the old reason is still true of the EVENT path: the
    # probe's news uniforms deliver no event, and the `company_news`
    # attribution is exactly 0.0 for every one of the ten names. What changed
    # is that a news SIGMA is also a term of the index's conditional variance
    # (`market/index_var.rs`: `weight_sq * intensity * sigma^2`), and under
    # `vix_level_identity` that variance IS the VIX. So the dial reaches the
    # market as a second moment without a single event occurring: 0.05 takes
    # the derived anchor from 20.81 to 23.63 and the VIX from 22.02 to 24.80.
    # Inert again with the identity off, which is the whole of the pairing
    # this entry used to describe.
    ("endogenous_news_sigma", 0.05, True),
    ("news_peer_vix_coupling", 4.0, False),      # multiplies a peer weight that is zero on every preset, and a crisis spike the harness never reaches
    # How fast endogenous news is priced (2026-09-23, news-speed). INERT on
    # this probe for the reason `endogenous_news_sigma` gives above: the
    # probe's news uniforms deliver no event, so there is no move to time
    # and no news term to re-quote on. `test_news_absorption.py` moves them
    # on days that have news. None takes a draw. The companions below carry
    # the half-life the two drift dials are refused without.
    #
    # The default ships the derived profile (0.6, 0.12, 42) and the re-quote
    # since the fifth composition, so the values that stood here had become
    # the default's own. The profile dials move to test_news_absorption.py's
    # FAST profile (1.0, 0.2, 30.0) rather than back to 0.0, because 0.0 on
    # the half-life or the share is refused while the default's drift dials
    # are non-zero (they would be read by nothing); the re-quote switch goes
    # back to 0.0, the value every preset through pt-v18 ships.
    ("news_absorption_half_life", 1.0, False),
    ("news_absorption_drift_share", 0.2, False),
    ("news_absorption_drift_half_life", 30.0, False),
    ("news_quote_revision", 0.0, False),
    # pt-v20's tape and cross-section (2026-09-24). The book centred on the
    # model price and the closing cross both reach the print on the first
    # session; the fair-value share splits every stock-specific shock from
    # the first tick; the opening spread re-draws each name's opening
    # mispricing, and so its whole path.
    #
    # RE-VALUED at 0.8.5, when pt-v20 became the default: the 1.0 that
    # stood here for the tape and the cross is the default's own. The
    # weight moves to 0.5, the blend of the last print and the model price
    # (`market/tick.rs`, the `quote_from` branch between 0.0 and 1.0), which
    # moves every column on the first session; the cross goes back to 0.0,
    # the value every preset through pt-v19 ships.
    ("quote_model_weight", 0.5, True),
    # The cross prints the session's 15:59 tick (`market/tick.rs`,
    # `intraday_t == 389/390`), and the probe's sessions stop at 10:47, so
    # no probe session has a close to cross, on or off.
    ("closing_auction", 0.0, False),
    ("fair_value_news_share", 0.5, True),
    ("opening_mispricing_sigma", 0.05, True),
    # The market-wide share splits the market factor's draw from the first
    # tick; the market opening spread re-draws the index's opening level.
    ("fair_value_market_share", 0.5, True),
    # The yield curve (pt-v20). Each moves the macro chain from the first
    # close, and the corporate yield reaches every price through fair value
    # on the next session.
    ("treasury_10y_noise", 0.06, True),
    # Perturbed back to 0.0 at 0.8.5, since pt-v20's 0.022 is the default
    # (0.02 stood here against pt-v19's 0.0). Off, the 2-year is the
    # formula of the policy rate and the 10-year and takes no normal
    # (`economy/daily.rs`, `own_2y`): 395 fewer economy draws over the
    # burn-in and the probe, which displaces every later economy draw, so
    # the macro path and every column move. 0.02 against 0.022 moves
    # neither, measured: the 2-year's own path reaches no price in three
    # sessions.
    ("treasury_2y_noise", 0.0, True),
    # The flight to quality, both dials LIVE on pt-v20 (0.8.5), where they
    # read inert against pt-v19's default. `economy/daily.rs`: with
    # `flight_to_quality_day` on, the 10-year shifts by the session's own
    # index return times the gain with no gate, while inflation is under 3
    # per cent (2.5 at the probe); off, it reads the previous closing
    # minute behind a 0.5 per cent gate that return never crosses. pt-v20
    # ships the day switch on at a gain of 0.008, so each probe close moves
    # the 10-year, and `corporate_yield_daily` carries that into fair
    # value's discount on the next session. The switch goes back to 0.0,
    # pt-v19's value, which moves price, high, low, volume and market cap;
    # 0.05 on the gain moves every column.
    ("flight_to_quality_day", 0.0, True),
    ("flight_to_quality_gain", 0.05, True),
    # Back to 0.0 at 0.8.5, pt-v19's value, since 1.0 is pt-v20's. Off, the
    # corporate yield moves only at a meeting and fair value's discount sits
    # still between them; on, it moves every session by the 10-year's move
    # and the VIX slope. Every column moves.
    ("corporate_yield_daily", 0.0, True),
    # The aggregate earnings cycle (pt-v20). Inert on the probe for depth,
    # upside and half-life. RE-TRACED at 0.8.5 on pt-v20, which ships depth
    # 0.35 and upside 0.09: the reason that stood here ("the upside at its
    # default 0.0 ... the level opens at 0.0") was pt-v19's. `engine.rs`
    # sets the level at construction to the target of the phase the economy
    # opens in, `+depth * upside` in an expansion, and books it into the
    # names' fair-value levels so no opening price moves. The probe opens in
    # an expansion and stays in it, so the level sits on its target, the
    # pull `pull * (target - level)` is zero every session, and nothing a
    # price reads changes.
    #
    # RE-MEASURED 2026-09-26, when pt-v20 took its graded arm (depth 0.2 and
    # `macro_publication_repricing` 1.0): all three now move the probe, and
    # all three are inert again with the repricing switched off on the same
    # base (measured), so the reason above still holds for the tick. With
    # the switch on, the close's re-mark (`Engine::reprice_to_published_macro`)
    # reads fair value with the level on both sides of the macro step and
    # writes the price, which is where they reach it. Were False.
    ("earnings_cycle_depth", 0.3, True),
    ("earnings_cycle_upside", 0.1, True),
    ("earnings_cycle_half_life", 30.0, True),
    # LIVE on pt-v20, inert on pt-v19. With a depth, a non-zero sigma adds a
    # normal to the level every session (`engine.rs`, `Site::EconomyCycle`
    # 1), so the level leaves its target on the probe's first session and
    # `nominal_scale` carries `exp(level)` into every valuation. The draw is
    # taken on every burn-in session too, 1,121 more economy draws, so it
    # moves the economy stream (ECONOMY_STREAM_MOVERS). pt-v19 ships depth
    # 0.0 and the branch is not entered.
    ("earnings_cycle_sigma", 0.002, True),
    # LIVE on pt-v20 (depth 0.35) but INERT on this probe: the probe's
    # economy sits in one phase at its target level throughout, so the
    # anticipated level is a constant offset, and the stationary opening
    # books a constant into the names' fair-value levels, moving no price.
    # It moves prices at a turn of phase (tests/test_anticipation.py).
    #
    # RE-VALUED 2026-09-26: 126 is pt-v20's own value since its graded arm,
    # so the row perturbs to 63, and it is LIVE there: through
    # `macro_publication_repricing`, whose re-mark reads the anticipated
    # level at each close. With the repricing off on the same base it is
    # inert, for the reason above (measured). Was (126.0, False).
    ("earnings_anticipation_half_life", 63.0, True),
    # RE-VALUED 2026-09-26: 3.0 is pt-v20's own value since its graded arm.
    # Was (3.0, True).
    ("rate_pe_sensitivity", 4.0, True),
    # INERT on every probe by construction: it moves what the engine
    # REPORTS as the phase (`macro_fields`, `macro_state`), never the phase
    # a price or a draw reads. tests/test_cycle_publication_lag.py holds
    # the lag itself. RE-VALUED 2026-09-26: 252 is pt-v20's own value since
    # its graded arm, so the row perturbs to 126; still inert, measured.
    ("cycle_publication_lag", 126.0, False),
    # INERT on every probe by construction: it moves what the engine
    # REPORTS as GDP growth (`macro_fields`, `macro_table`), never the
    # growth output and earnings compound. tests/test_gdp_publication_lag.py
    # holds the figure itself. RE-VALUED 2026-09-26: 21 is pt-v20's own
    # value since its graded arm, so the row perturbs to 42; still inert.
    ("gdp_publication_lag", 42.0, False),
    # LIVE: the probe's economy burns in for hundreds of sessions, and the
    # partially adjusted unemployment rate it opens at reaches inflation,
    # the bank and the curve. tests/test_unemployment_adjustment.py holds
    # the mechanism. RE-VALUED 2026-09-26: 84 is pt-v20's own value since
    # its graded arm, so the row perturbs to 42; LIVE, and it moves the
    # economy stream as before (two fewer economy draws, measured).
    ("unemployment_adjustment_half_life", 42.0, True),
    # Unemployment's anchor and oil's interior (issues #170 to #172), each a
    # switch at 0.0 on every preset. LIVE on the probe through the 755-day
    # burn-in: each moves the unemployment rate, the oil price or the
    # inflation the bank and the curve read before the first session.
    ("unemployment_natural_pull", 0.1, True),
    ("unemployment_okun_coefficient", 0.5, True),
    ("unemployment_natural_rate", 4.5, True),
    ("oil_inventory_reversion", 0.002, True),
    ("oil_inflation_passthrough", 1.0, True),
    # The oil law's reversion, noise and inventory level effect (pt-v22, the
    # oil law), each a branch at 0.0 on every preset. LIVE: each moves the
    # oil price the burn-in's inflation and the bank read.
    ("oil_mean_reversion", 0.0035, True),
    ("oil_noise_sd", 1.4, True),
    ("oil_inventory_level_gain", 30.0, True),
    # The convenience premium on oil's target (pt-v22, the oil law's
    # storage), LIVE: it moves the oil price the burn-in's inflation reads.
    ("oil_convenience_yield", 2.0, True),
    # Oil's long factor and its pull (Schwartz and Smith 2000), LIVE: the
    # random walk moves the oil price the burn-in's inflation reads.
    ("oil_target_drift_sd", 0.018, True),
    ("oil_target_drift_reversion", 0.001, True),
    # The pushes at their shipped long-run response, and the noise as a
    # share of the price, LIVE: each moves the oil price.
    # INERT on the probe by construction: at the standing reversion (0.03,
    # oil_mean_reversion 0.0) the split's two parts recombine to the shipped
    # step, so the switch moves the price only beside a slower reversion.
    ("oil_pushes_in_target", 1.0, False),
    ("oil_noise_log_sd", 0.017, True),
    # The dollar as a level the oil curve carries, LIVE.
    ("oil_dollar_elasticity", 1.2, True),
    # Oil inventory's noise anchored to EIA's stocks, LIVE: it moves the
    # inventory the oil price reads.
    ("oil_inventory_noise_sd", 0.35, True),
    # The dollar's measured persistence and noise (FRED DTWEXM), LIVE: the
    # dollar reaches oil's drag, and through it inflation and the bank.
    ("usd_mean_reversion", 0.00095, True),
    ("usd_noise_sd", 0.43, True),
    # The dollar's crisis drift at FRED DTWEXM's measured 0.001. INERT on the
    # probe: its VIX closes at 19.7, 19.3 and 21.6, under the 25.5 threshold
    # (`usd_crisis_vix_threshold`), so the bid never fires; a gain of 0.5
    # moves nothing either. It acts only in a crisis. Measured 2026-10-10.
    ("usd_safe_haven_gain", 0.001, False),
    # Core inflation for the bank (headline less the oil pass-through's
    # part), LIVE with its companion pass-through: the probe's oil sits at 98,
    # off the anchor, so the meeting reads a lower inflation and the prices
    # move. Without the companion the shipped three-way branch pays nothing
    # in the 50 to 80 band the probe's burn-in mostly holds.
    ("fed_core_inflation", 1.0, True),
    # Core inflation for the curve, INERT on the probe's market columns: its
    # headline closes at 1.1, under the term premium's 2, the flight to
    # quality's 3 and the haven's 4, so no gate the three sessions read
    # changes; the 10-year differs from the burn-in's months above 2 by
    # 1e-17 and no price reads that. Measured 2026-10-11.
    ("treasury_core_inflation", 1.0, False),
    # The zero bound's pieces, LIVE: the probe's funds rate closes at 0.0 and
    # its VIX at 21.6, so the unmet put (with its companion put and path) and
    # the zero bound's compression both move the 10-year and the prices.
    # Measured 2026-10-11.
    ("treasury_zlb_path", 1.0, True),
    ("treasury_zlb_haven_gain", 0.05, True),
    # The Taylor rule's neutral real rate: the probe's meetings read the rule.
    ("fed_neutral_real_rate", 2.0, True),
    # Core inflation's trend: its opening draw moves the month-start step.
    ("core_trend_sd", 0.17, True),
    # The persistence alone is read by nothing (the sd is 0).
    ("core_trend_persistence", 0.993, False),
    # The expansion's inflation and rate hazards. INERT on the probe
    # (measured 2026-10-11): the dials only replace the legacy 0.1 where an
    # expansion has inflation above 4 or the funds rate above 5, and the
    # probe's path never does.
    ("cycle_inflation_hazard", 0.0219, False),
    ("cycle_rate_hazard", 0.0013, False),
    # The eve's decision: the probe's meetings deliver the eve's silent
    # shadow instead of re-reading the day, which moves its rate path.
    ("fed_eve_decision", 1.0, True),
    # INERT: the guidance's signal moves only the forecast the contracts
    # read, and no stock price reads the forecast.
    ("policy_guidance_signal_sd", 5.0, False),
    # The owed step left out. INERT on the probe: read only with
    # treasury_path_anticipated, which pt-v20 leaves off.
    ("treasury_path_owed_excluded", 1.0, False),
    # The 2-year's carry through a meeting. INERT on the probe's market: the
    # burn-in's meetings move the 2-year (pt-v20's own 2-year noise leaves it
    # a gap to keep: 0.15% against 0.23% after the third close, measured
    # 2026-10-11), but no column this table reads takes the 2-year.
    ("treasury_2y_meeting_carry", 1.0, False),
    # The 2-year's expected path. INERT on the probe's market: it moves only
    # the 2-year's target, and no column this table reads takes the 2-year.
    ("treasury_2y_expected_path", 1.0, False),
    # The reversed flight to quality's cut. INERT on the probe: pt-v20's curve
    # reads headline, which the probe's path keeps under 4.
    ("flight_to_quality_reversal_cut", 0.5, False),
    # The priced meeting's half-life. INERT on the probe: pt-v20 has
    # policy_anticipation off, so no change is priced to smooth.
    ("policy_anticipation_half_life", 10.0, False),
    # The anticipated path. INERT on the probe: pt-v20 has
    # treasury_path_pricing off, so there is no path to move.
    ("treasury_path_anticipated", 1.0, False),
    # The Fed's guidance. INERT on the probe: pt-v20 has
    # policy_anticipation off, so no shadow is priced.
    ("policy_anticipation_guidance", 0.5, False),
    # Oil's bounds from WTI in real terms. INERT on the probe: its burn-in's
    # oil stays inside 35 to 150, so moving the bounds outward moves nothing.
    ("oil_price_floor", 16.4, False),
    ("oil_price_ceiling", 279.0, False),
    # INERT by construction: nothing a price reads is downstream of the
    # index (tests/test_fear_greed_published.py). RE-VALUED 2026-09-26: 1.0
    # is pt-v20's own value since its graded arm, so the row perturbs back
    # to 0.0, pt-v19's, where the index reads the true phase and growth
    # while pt-v20's lags publish them late; still inert, measured.
    ("fear_greed_published_inputs", 0.0, False),
    # LIVE on the probe: pt-v20 moves the corporate yield at every close
    # (`corporate_yield_daily`), so every close's macro step moves fair
    # value, and with the switch on the price takes it as the step ends
    # (`Engine::reprice_to_published_macro`) rather than at the next tick.
    # RE-VALUED 2026-09-26: 1.0 is pt-v20's own value since its graded arm,
    # so the row perturbs back to 0.0, pt-v19's; LIVE, measured.
    ("macro_publication_repricing", 0.0, True),
    ("opening_market_sigma", 0.05, True),
    # The agent-facing book (2026-09-24, feature/order-book-depth). INERT on
    # this probe by construction: every one is read only on the path an
    # agent's order takes, and the probe sends none. The settlement the
    # model's own flow runs is the maker's ladder at any setting.
    # `test_order_book_depth.py` moves them with agents in the market. The
    # companions carry the parents each is refused without.
    #
    # RE-VALUED at 0.8.5, when pt-v20 took the book as the default: the
    # shared book, resting orders, refill half-life and fill impact that
    # stood here are pt-v20's own values. The two switches go back to 0.0,
    # pt-v19's; the refill to 10.0 and the fill impact to 0.5, off both
    # presets' values. Inert at every one, measured, for the reason above.
    ("book_depth_coefficient", 0.5, False),
    ("book_depth_exponent", 0.6, False),
    ("book_depth_reach", 2.0, False),
    ("book_depth_nesting", 1.0, False),
    ("book_shared", 0.0, False),
    ("book_refill_half_life", 10.0, False),
    ("book_resting", 0.0, False),
    # INERT: read only by a World cohort of two or more agents, and the
    # probe runs none. tests/test_arrival_order.py moves it with a cohort.
    ("book_arrival_shuffle", 1.0, False),
    ("fill_impact_coefficient", 0.5, False),
    # The metaorder memory (sqrt-impact). INERT on this probe by the same
    # construction: it is fed only by agents' taker flow, and the probe
    # sends none. The four shape dials are read only with the coefficient
    # on; the coefficient's companion is the half-life it is refused
    # without. `test_impact_memory.py` moves them with agents trading.
    ("impact_memory_coefficient", 0.5, False),
    ("impact_memory_half_life", 120.0, False),
    ("impact_memory_slow_half_life", 15600.0, False),
    ("impact_memory_slow_weight", 0.1, False),
    ("impact_memory_crossover", 0.001, False),
    # INERT on this probe: both read only on an agent's resting orders, and
    # the probe sends none. tests/test_wash_round_trip.py moves them (r17
    # wash).
    ("impact_memory_refill", 1.0, False),
    ("book_cross_at_limit", 1.0, False),
    # INERT on this probe: read only when agents' orders rest in a tick's
    # settlement book, and the probe sends none.
    # tests/test_book_settle_every_order.py moves it.
    ("book_settle_every_order", 1.0, False),
    ("sector_loading", 1.0, True),               # the literal 0.5 made reachable: doubling a name's exposure to its own sector moves it from the first tick
    ("sector_loading_beta_slope", 0.8, True),    # spreads the loading across names by beta, so the cross-section moves even though the mean loading does not
    ("volume_idio_variance_gain", 1.0, True),    # couples volume to the name's own variance, which is non-trivial from the first tick
    ("volume_idio_scale_on_vol", 1.0, True),     # the same coupling on the volatility ratio: pt-v20 carries the gain at 0.2, so volume, and the flow it settles, moves from the first tick
    ("maker_ladder_tick_spacing", 1.0, True),
    ("market_ladder_tick_spacing", 1.0, True),   # the market's own settlement ladder one tick apart: the background flow fills at different prices from the first tick
    ("quote_spread_vix_slope", 0.05, True),      # the stock quote's VIX slope off the shipped 1/30: every quote above VIX 15 is wider from the first tick    # the maker's levels behind the touch one tick apart: a slice that walks past the touch fills at different prices from the first tick
    # 0.5, not 12.0: RAISING the cap is inert in this short window because
    # no name here moves more than the shipped 4 percent from its open,
    # which is the measurement that makes the cap a CRISIS dial. Lowering
    # it binds on any day past half a percent, so it tests the wiring.
    ("volume_move_cap", 0.5, True),              # saturates volume on any day past half a percent
    ("volume_move_floor", 0.9, True),            # every name trades more on every day
    ("volume_move_noise", 0.05, True),           # narrows the return-unrelated part of volume
    ("volume_move_response", 0.9, True),         # steepens volume against the size of the day's move
    # Takes the jump out of the move the volume scale reads. LIVE on the
    # probe although no MARKET jump fires in it: an idiosyncratic jump does,
    # somewhere in ten names over three sessions, so that name's carried
    # jump is taken out of its day's move, it trades a different volume, and
    # volume reaches the price through the book.
    ("volume_move_jump_share", 0.0, True),      # the volume scale stops counting a jump as an intraday move
    ("garch_cascade_components", 6.0, True),     # replaces one variance timescale with six
    # Inert ALONE: both only read inside the cascade, and the cascade only
    # runs when garch_cascade_components >= 1. A PAIR, like the endogenous
    # news dials above.
    ("garch_cascade_ratio", 5.0, False),
    ("garch_cascade_weight", 0.5, False),
    ("volume_idio_persistence", 0.8, False),     # a PAIR like the news dials: persistence alone carries an innovation of zero, so every per-name state stays exactly 0.0
    ("volume_idio_sigma", 0.25, True),           # the innovation half: non-zero sigma moves volume from the first day, and volume reaches price through the book      # the crisis blend only fires above the VIX gate, which the harness does not cross         # anchored: the harness runs near market_vol_vix_anchor, where the rate scale is exactly 1.0 at any coupling
    # -- the fear-gap era (0.6.0) ------------------------------------------
    # Down-transmission: on a down tick of the market factor the through-rate
    # is boosted. pt-v16 ships the contemporaneous wire at 0.025, so the
    # probe's first down tick shows it.
    ("market_beta_down_asym", 0.08, True),
    # The lagged twin, on the session AFTER a down day. Ships at 0.0 and the
    # probe runs three days, which is enough to carry one across.
    ("market_beta_down_asym_lag", 0.05, True),
    # WHERE that twin's condition is sampled. The default preset ships the
    # wire itself (0.375, 0.46 since the fifth composition), so flipping the
    # sampling re-times a live boost and the trajectory moves. Perturbed
    # back to 0.0, the open's bit, because the fifth composition samples the
    # wire on the live session (1.0) and the 1.0 that stood here had become
    # the default's own value. It takes no draw at any value, so it is not
    # an economy-stream mover and `draws_market` must not budge.
    ("market_beta_down_asym_lag_live", 0.0, True),
    # Gives back the first moment the contemporaneous tilt injects. It is
    # gated on that tilt being nonzero, and pt-v16 ships it at 0.025, so
    # the probe's market moves. On a preset with the tilt at 0.0 this dial
    # is inert by construction, which its own unit test states.
    #
    # 0.5 and not 1.0: pt-v18 IS the default plus this dial at 1.0, so
    # that perturbation reproduces a named preset and the vector stops
    # fingerprinting as `custom-`. Any entry here that lands exactly on a
    # named preset breaks the assertion below for a reason that has
    # nothing to do with the parameter.
    ("market_beta_down_asym_recentre", 0.5, True),
    # Gives back the part of the tilt's mean the lagged wire multiplies in,
    # on a session after a down day. Gated on the tilt, the wire and the
    # recentring all being on, which the default carries, so the probe's
    # market moves once a lagged session comes.
    ("market_beta_down_asym_lag_recentre", 1.0, True),
    # Which part of a market shock `fair_value_market_share` makes
    # permanent. RE-VALUED 2026-09-26: pt-v20's graded arm carries the
    # market share at 1.0 and this switch at 1.0, so the row perturbs back
    # to 0.0, the whole market input, and is LIVE (measured). Was (1.0,
    # False), inert while the default carried no market share.
    # tests/test_market_linear.py holds it.
    ("fair_value_market_linear", 0.0, True),
    # A ceiling on the volatility whose market shocks the market share
    # makes permanent. RE-VALUED 2026-09-26: pt-v20 carries 1.5, and 2.0
    # and 0.0 are both inert on this probe (measured), whose market sigma
    # never reaches 1.5 times the base; 0.5 binds on every tick and is
    # LIVE. Was (1.5, False). tests/test_market_linear.py holds it.
    ("fair_value_market_vol_cap", 0.5, True),
    # INERT on this probe: the share it puts back is read only above the
    # ceiling (1.5 base sigmas on pt-v20), which the probe's market sigma
    # never reaches (see the ceiling's row above: 2.0 and 0.0 are inert
    # here too). tests/test_market_linear.py holds the mechanism (r16 spike).
    ("fair_value_market_excess_share", 1.0, False),
    # INERT on this probe: the discount applies only while the VIX is above
    # its knee (40 on pt-v20, 30 by default), and the probe's three calm
    # days sit below it. tests/test_vix_discount.py holds the mechanism.
    ("fair_value_vix_discount", 0.2, False),
    # INERT at 25: pt-v20 carries the discount since its graded arm, so the
    # knee is read, but the probe's VIX stays under 25 as well as under
    # pt-v20's 40 (measured; a knee of 15 moves every column).
    ("fair_value_vix_knee", 25.0, False),
    # INERT: the smoothed exposure is pulled toward the VIX's excess over
    # the knee, which is zero on this probe (above), so it stays 0.0 at
    # any half-life. Was inert because the default carried no discount.
    ("fair_value_vix_half_life", 10.0, False),
    # INERT on this probe for the same reason as the half-life above: the
    # exposure is read only while the VIX has been above the knee, which the
    # probe's calm days never reach. tests/test_vix_discount.py holds it
    # (r16 spike).
    ("fair_value_vix_release_half_life", 60.0, False),
    # INERT on this probe: the knee pulls only a name whose fair-value level
    # sits more than the knee below the roster's mean, and three calm days
    # open no name more than about 0.9 below it. Its half-life is read only
    # with the knee set (COMPANIONS). tests/test_relative_knee.py holds the
    # mechanism (r17 floor).
    ("fair_value_relative_knee", 2.0, False),
    ("fair_value_relative_half_life", 252.0, False),
    # INERT: both read only on a session a caller pinned a macro field, and
    # the probe pins nothing. tests/test_macro_pins_hold.py holds the
    # mechanisms.
    ("macro_pins_hold", 1.0, False),
    ("pinned_vix_feedback", 1.0, False),
    # INERT: read only with `pinned_vix_feedback` on and a VIX pinned that
    # session; tests/test_pinned_vix_variance.py holds the mechanism.
    ("pinned_vix_variance_share", 0.7, False),
    # INERT: all three read only with `pinned_vix_feedback` on and a VIX
    # pinned that session; tests/test_pinned_vix_calm.py holds them (r17).
    ("pinned_vix_calm_knee", 17.6, False),
    ("pinned_vix_calm_share", 0.3, False),
    ("pinned_vix_priced_cap", 1.0, False),
    # LIVE: the default carries buyback_payout_share, and a cap of a tenth
    # of a per cent binds on every profitable name from the first session.
    ("buyback_yield_cap", 0.001, True),
    # The market's cycle nowcast (r13). LIVE: the anticipation reads the
    # belief's pi . g, which the first session's report moves off the true
    # phase's g, and the default reprices at the close
    # (`macro_publication_repricing`) and moves the corporate yield daily.
    ("cycle_nowcast_accuracy", 0.4, True),
    # LIVE: the default moves the corporate yield daily, and the blend
    # prices the multiplier toward its occupancy mean and carries the
    # formula's change on the daily path, so the corporate yield and the
    # rate term of every fair value move from the first meeting.
    ("corporate_spread_cycle", 0.75, True),
    # The anticipation's left-out drift (r13 macro-clock). LIVE: the default
    # runs the anticipation, so the first close adds rho (A - e) to D, the
    # valuation reads (A - e) - D, and the default reprices at the close
    # (`macro_publication_repricing`).
    ("earnings_anticipation_drift_share", 1.0, True),
    # INERT: D's half-life is read only with the share above set.
    ("earnings_anticipation_drift_half_life", 252.0, False),
    # LIVE: the probe's first meeting finds true growth under 2 per cent,
    # inflation under target plus 1.5 and the rate above zero, so the bank
    # cuts a quarter point where the ladder held, and the rate term of every
    # fair value moves.
    ("fed_growth_cut", 2.0, True),
    # INERT on this probe: the drawn schedule publishes a turn no sooner than
    # 84 sessions after it, so over the probe's three days the published
    # phase is the opening phase, as the fixed 252-session lag's is.
    # tests/test_macro_clock.py holds the schedule.
    ("cycle_publication_lag_draw", 1.0, False),
    # LIVE: the default carries buyback_payout_share, and the accrued
    # share count replaces the term that compounds today's yield over the
    # elapsed days from the first session.
    ("buyback_accrual", 1.0, True),
    # The thirteenth registration's bond timing (r13). INERT: the probe's
    # universe holds no rate instruments, so there is no rate book to
    # re-mark, and the equities never read one; with rate indices listed the
    # close re-marks them to the published curve (tests/test_bond_timing.py).
    ("rate_close_remark", 1.0, False),
    # INERT for the same reason: the live mark is computed only for an
    # engine holding rate indices and only ever moves their prints. Carries
    # the close's re-mark as its companion, which it requires.
    ("rate_intraday_live", 1.0, False),
    # What derivatives read (pt-v22 phase 1). INERT by construction: the
    # index, the live VIX and the forecast read the state and write only
    # their own fields, so no price moves (tests/test_derivative_foundations.py).
    ("index_level_listed", 1.0, False),
    ("vix_intraday_live", 1.0, False),
    ("forecast_horizon_sessions", 21.0, False),
    # The forecast's clamped oil (`oil_forecast_clamp`): INERT for the same
    # reason, it changes only what the forecast publishes.
    ("oil_forecast_clamp", 1.0, False),
    # The spread the forecast's expected OPEC decision reads: INERT for the
    # same reason.
    ("oil_forecast_opec_spread", 1.0, False),
    # The growth oil's forecast reads: INERT for the same reason.
    ("oil_forecast_cycle_growth", 1.0, False),
    ("oil_forecast_path_law", 1.0, False),
    # The path law's start (step 4c's construction fixes): INERT for the
    # same reason, with the path law as its companion.
    ("oil_path_law_zero_return", 1.0, False),
    ("oil_path_law_belief_start", 1.0, False),
    # The forecast's derived dials: INERT for the same reason, and read only
    # with the horizon set.
    ("forecast_vix_dispersion", 0.3, False),
    ("forecast_vix_dispersion_half_life", 21.0, False),
    ("forecast_vix_dispersion_skew", 0.8, False),
    # The slow level's nowcast: INERT for the same reason (it changes only
    # what the forecast publishes); its companions set the level and the
    # horizon it needs.
    ("forecast_vix_level_nowcast", 0.4, False),
    ("forecast_vix_level_nowcast_half_life", 126.0, False),
    ("forecast_vix_level_nowcast_centre", 2.9, False),
    ("forecast_policy_shadow_discount", 0.25, False),
    ("forecast_policy_persistence", 0.5, False),
    ("forecast_policy_reversion", 0.1, False),
    ("forecast_policy_neutral", 1.7, False),
    # The index futures and their night session (pt-v22 phase 1). INERT by
    # construction: a future reads the index, the dividends and the forecast
    # and draws only on its own stream, so no stock price moves
    # (tests/test_index_futures.py). Each carries the switch it requires as
    # its companion; the basis dials are read only with the futures listed.
    ("futures_index_listed", 1.0, False),
    ("basis_sd", 3.7, False),
    ("basis_persistence", 0.42, False),
    # The basis's night share: the futures' own noise, no price moves.
    ("basis_night_share", 0.76, False),
    ("night_session_steps", 10.0, False),
    # The index futures' metaorder memory (pt-v22). INERT untraded: it reads
    # only agents' futures flow, so with no agent trading a contract every
    # price, the basis and the state are the run without it.
    ("futures_impact_memory", 0.65, False),
    # Its half-life: INERT untraded for the same reason.
    ("futures_impact_memory_half_life", 780.0, False),
    # The VIX futures (pt-v22 phase 1). INERT by construction: a VIX future
    # reads the published and live VIX and the forecast, draws nothing and
    # writes only its own state, so no stock price or VIX moves
    # (tests/test_vix_futures.py). The switch carries the forecast's horizon
    # it requires; the loading's dials, the switch.
    ("futures_vix_listed", 1.0, False),
    ("futures_vix_live_fast_share", 0.27, False),
    ("futures_vix_live_fast_half_life", 1.3, False),
    ("futures_vix_live_slow_half_life", 28.6, False),
    # INERT: the premium's slope moves only the VIX futures' own marks.
    ("futures_vix_premium_response", 1.0, False),
    # The rate futures (pt-v22 phase 1). INERT by construction: a rate future
    # reads the policy rate each close sets and the forecast, draws nothing
    # and writes only its own state (tests/test_rate_futures.py).
    ("futures_rates_listed", 1.0, False),
    # INERT: the rate futures' premium moves only their prices, which no
    # stock price reads.
    ("rate_premium_per_fixing", 1.0, False),
    # The oil futures (pt-v22 phase 1). INERT by construction: an oil future
    # reads the oil price and the forecast, draws nothing and writes only its
    # own state (tests/test_oil_futures.py).
    ("futures_oil_listed", 1.0, False),
    # The contracts' margin (pt-v22 phase 1). INERT by construction: it reads
    # the marks and writes only its own state (tests/test_margin.py). The
    # tail allowance carries the coverage it requires.
    ("margin_scan_coverage", 0.99, False),
    ("margin_scan_tail", 1.3, False),
    ("margin_scan_option_tail", 0.8, False),
    # INERT: the portfolio-margin minimum floors the option margin, which
    # reads quotes and writes nothing; the pre-trade check is read by accounts.
    ("margin_option_minimum", 0.375, False),
    ("margin_option_scan_range", 0.15, False),
    ("margin_pretrade_check", 1.0, False),
    ("margin_liquidation_worked", 1.0, False),
    ("margin_deficit_liquidates", 1.0, False),
    # The index options, their surface and their dealer (pt-v22 phase 2).
    # INERT by construction: the surface and the options read public state,
    # draw nothing and write only their own state, so no stock price moves
    # (tests/test_index_options.py). Each carries what it requires as its
    # companion.
    ("surface_ssvi", 1.0, False),
    ("surface_skew_physical", -0.8, False),
    ("surface_skew_physical_slope", 0.3, False),
    ("surface_skew_premium", -1.0, False),
    ("surface_skew_premium_slope", 0.5, False),
    ("surface_skew_noise_sd", 1.0, False),
    ("surface_skew_noise_half_life", 100.0, False),
    ("surface_curvature", 1.0, False),
    ("surface_index_curvature", 0.8, False),
    ("surface_index_vertex", 0.5, False),
    ("surface_index_tenor_exponent", 0.4, False),
    ("surface_index_tenor_strip", 1.0, False),
    ("surface_curvature_exponent", 0.5, False),
    ("surface_term_premium_short", -0.03, False),
    ("surface_term_premium_long", 0.1, False),
    ("surface_earnings_weight", 1.0, False),
    ("options_index_listed", 1.0, False),
    ("option_dealer_spread", 0.004, False),
    ("options_index_forward_from_future", 1.0, False),
    ("options_names_listed", 1.0, False),
    ("surface_name_premium", 0.1, False),
    ("surface_name_skew", 0.5, False),
    ("option_position_limit", 1.0, False),
    ("option_name_inventory_slope", 0.0002, False),
    ("option_name_inventory_half_life", 10.0, False),
    ("option_name_spread_otm", 1.4, False),
    ("option_name_spread_itm", 0.7, False),
    ("option_name_spread_tenor_exponent", -0.2, False),
    ("surface_name_earnings_premium", 1.2, False),
    ("surface_name_term_slope", 0.1, False),
    # The VIX's fear memory (pt-v22 phase 1). LIVE: the first close's VIX
    # sits off its target, the memory takes up a share of the gap, and the
    # target the step reverts to moves, which the factor's VIX-coupled
    # variance carries into prices. Carries its half-life as the companion,
    # without which it is refused.
    ("vix_fear_uptake", 0.2, True),
    # INERT: read only with vix_fear_uptake non-zero.
    ("vix_fear_half_life", 20.0, False),
    # LIVE with the companion start of 15: at pt-v20's 30 no meeting in the
    # probe's burn-in or its three sessions reads a VIX of 30 (measured: the
    # row at 0.25 alone is inert), and at 15 the first meeting cuts a
    # quarter point and the macro path moves (+34 economy draws).
    ("fed_stress_cut", 0.25, True),
    # LIVE: with the cut on (the companion), a start of 15 in place of 30
    # fires it in the burn-in, as above.
    ("fed_stress_vix", 15.0, True),
    # LIVE: with the cut on and starting at 15 (the companions), a gap of
    # 0.5 in place of 1.0 closes the gate at a meeting the base cuts at
    # (measured; 2.0 and 5.0 move nothing on this probe).
    ("fed_stress_inflation_gap", 0.5, True),
    # LIVE: a name's fair value accrues its next dividend from the first
    # session after its state is made, so every payer's `s` moves at once.
    # tests/test_dividends.py holds the mechanism.
    ("dividend_payout_share", 1.0, True),
    # The four below are read only with dividend_payout_share set, so each
    # row carries it as a companion (COMPANIONS) and reads the dial on it.
    # A cutoff of zero stops every name with non-negative revenue growth
    # from paying.
    ("dividend_growth_cutoff", 0.0, True),
    # The accrual before a declaration is the amount the rule would declare
    # today, which the speed sets.
    ("dividend_adjustment_speed", 1.0, True),
    # LIVE at 1.0: the accrual before a declaration is the amount the rule
    # would declare today, and at a ceiling of the target yield itself it
    # binds on any name whose close sits under its price EMA (measured).
    ("dividend_yield_ceiling", 1.0, True),
    # LIVE: pt-v20 carries buyback_payout_share 0.75, and substitution takes
    # each payer's dividend payout out of its buyback term.
    ("dividend_buyback_substitution", 1.0, True),
    # The business cycle in the market factor's volatility (bear-dynamics).
    # Ships at 0.0, so the perturbation is TO the design's measured ratio:
    # LIVE, the first close sets the multiplier at its phase's value (the
    # derived expansion multiplier, since the default carries 0.0 there)
    # and the next session draws at the scaled variance.
    ("market_vol_cycle_ratio", 2.0, True),
    # LIVE with the ratio on (its companion): an explicit expansion
    # multiplier replaces the derived one from the first close.
    ("market_vol_cycle_expansion", 0.75, True),
    # INERT even with the ratio on (its companion): the first close puts
    # the multiplier on its target whatever the half-life, and the probe's
    # phase does not change in three sessions, so there is nothing to
    # smooth. Measured.
    ("market_vol_cycle_half_life", 21.0, False),
    # LIVE with the ratio on and an expansion multiplier over one (its
    # companions): the power is read while the multiplier is at or over
    # one, and the VIX coupling's denominator is scaled from the first
    # close.
    ("market_vol_cycle_relative", 1.0, True),
    # LIVE with the ratio on (its companion): the derived expansion
    # multiplier is under one, where this power is read, and the VIX
    # coupling's denominator is scaled from the first close.
    ("market_vol_cycle_relative_calm", 1.0, True),
    # INERT even with the ratio on and an expansion multiplier of 2 (its
    # companions): the multiplier is over one from the first close, but
    # the factor's variance moves toward the scaled baseline at its own
    # rate and its sigma does not cross `fair_value_market_vol_cap`'s
    # ceiling within the probe, so the scaled ceiling changes nothing yet.
    # Measured; tests/test_market_vol_cycle.py sees it move over 15
    # sessions.
    ("market_vol_cycle_cap_relative", 1.0, False),
    # INERT with the ratio on (its companion): the switch acts only on a
    # session whose VIX a caller pinned, and the probe pins nothing.
    # tests/test_market_vol_cycle.py pins one.
    ("market_vol_cycle_pin_neutral", 1.0, False),
    # INERT for the same reason: nothing pins the probe's phase.
    ("market_vol_cycle_pin_phase", 1.0, False),
    # INERT with the ratio on (its companion): the probe's engine is not in
    # a trough, where alone the share is read. Measured.
    ("market_vol_cycle_trough_release", 0.5, False),
    # INERT with the ratio on (its companion): the first close lands the
    # multiplier on its target and the probe's phase does not change in
    # three sessions, so it never falls. Measured.
    ("market_vol_cycle_release_half_life", 5.0, False),
    # INERT with the ratio on (its companions): the probe's engine is in
    # neither a contraction nor a trough, where alone the rally is read; its
    # window moves no price. Measured.
    ("market_vol_cycle_recovery_release", 1.0, False),
    # INERT: read only with the release above set.
    ("market_vol_cycle_recovery_scale", 0.1, False),
    # INERT on this probe: the time-held fade's clock counts the phase's
    # closes and moves no price, and both of its fades act only past a
    # contraction's or trough's onset (158 and 111 sessions on the US
    # table), which three calm sessions never reach.
    ("market_vol_cycle_hold_onset", 0.9, False),
    # The aggregate earnings level's step: a common shift of every name's
    # fair-value level at the close.
    ("fair_value_aggregate_jensen", 1.0, True),
    ("fair_value_aggregate_half_life", 1959.0, True),
    # INERT: read only with an aggregate dial set, which the probe is not.
    ("fair_value_aggregate_remark", 1.0, False),
    # INERT: read only with fair_value_aggregate_jensen set, which the probe is not.
    ("fair_value_aggregate_expected", 1.0, False),
    # INERT: the look-through reads only a `market.earnings` write, which the
    # probe never makes; its companions are read only with it set.
    ("earnings_lookthrough_half_life", 598.0, False),
    ("earnings_lookthrough_gain", 0.1605, False),
    ("earnings_lookthrough_discount_half_life", 5267.0, False),
    # INERT: past the onset only (its companion), which the probe never is.
    ("market_vol_cycle_hold_fade", 0.335, False),
    # INERT: read only with the fade set.
    ("market_vol_cycle_hold_half_life", 295.0, False),
    # INERT: past the onset only (its companion), which the probe never is.
    ("market_vol_vix_hold_half_life", 198.0, False),
    # INERT on every column this probe reads, at any value: the premium
    # scales the PUBLISHED VIX only (`Engine::published_vix`) and nothing
    # inside the engine reads the quote, and on this probe's three calm days
    # the memory sits below the knee as well. Carries its cap as a companion,
    # without which it is refused. tests/test_vix_stress_premium.py holds
    # the mechanism, including prices bit-identical with it on.
    ("vix_stress_premium", 1.0, False),
    # INERT: read only with vix_stress_premium non-zero.
    ("vix_stress_premium_knee", 0.5, False),
    # INERT: read only with vix_stress_premium non-zero.
    ("vix_stress_premium_cap", 0.25, False),
    # INERT: read only with vix_stress_premium non-zero.
    ("vix_stress_premium_memory", 0.0556, False),
    # INERT: read only with vix_stress_premium non-zero.
    ("vix_stress_premium_undo", 1.0, False),
    # INERT on this probe, measured: the put reads the index's fall since
    # the last meeting, and the burn-in's prices do not move, the probe's
    # three sessions hold no meeting, and no burn-in meeting is at a VIX of
    # 30 or more, so nothing is cut, held or owed. Carries its half-life as
    # a companion, without which it is refused. tests/test_fed_put.py holds
    # the mechanism.
    ("fed_put_gain", 5.0, False),
    # INERT: read only with fed_put_gain non-zero.
    ("fed_put_threshold", 0.05, False),
    # INERT: read only with fed_put_gain non-zero.
    ("fed_put_half_life", 126.0, False),
    # INERT: read only with fed_put_gain non-zero.
    ("fed_put_emergency_vix", 40.0, False),
    # INERT: read only with fed_put_gain non-zero.
    ("treasury_put_pricing", 1.0, False),
    # LIVE: the burn-in's VIX sits above 20 on some sessions with inflation
    # under 4, so the 10-year's term premium falls, and fair value reads
    # the rate. No draw: the economy stream is untouched.
    ("treasury_haven_gain", 0.015, True),
    # sim/r15-postcut. INERT: the probe's published VIX never reaches
    # fed_stress_vix, so the clock never starts and no rise is held.
    # tests/test_postcut.py holds the mechanism.
    ("fed_stress_hold", 63.0, False),
    # LIVE: the probe's first meeting changes the rate, so the forecast the
    # curve reads moves the 10-year, the corporate yield and every fair
    # value. No draw.
    ("treasury_path_pricing", 1.0, True),
    # INERT: read only with treasury_path_pricing non-zero.
    ("treasury_path_half_life", 63.0, False),
    # LIVE: the 10-year's anchor reads the rate pulled toward 2.5 from the
    # first close, and fair value reads the corporate yield on it. No draw.
    ("treasury_policy_damping", 0.5, True),
    # sim/r17-c10c. INERT on this probe: the shadow meeting on its calm
    # economy would hold (or cut, which the cut share of 0.0 leaves
    # unpriced), so nothing is priced and no yield moves. No draw either
    # way. tests/test_policy_anticipation.py holds the mechanism.
    ("policy_anticipation", 1.0, False),
    # INERT: read only with policy_anticipation non-zero.
    ("policy_anticipation_cut_share", 1.0, False),
    # LIVE: the default moves the corporate yield every close
    # (`corporate_yield_daily`) by the formula's VIX slope, and the VIX moves
    # every session, so cutting the slope moves the discount rate fair value
    # reads. No draw.
    ("corporate_spread_vix_cut", 0.5, True),
    # LIVE: the gap steps on every session's index return and the daily move
    # carries it into the corporate yield, which fair value reads. Carries
    # its half-life as a companion, without which it is refused. No draw.
    ("corporate_spread_equity_gain", 1.5, True),
    # INERT: read only with corporate_spread_equity_gain non-zero.
    ("corporate_spread_equity_half_life", 126.0, False),
    # INERT: credit's repricing lag is read only with
    # corporate_spread_equity_gain non-zero, which pt-v20 leaves off.
    ("corporate_spread_equity_lag", 5.0, False),
    # INERT: the lagged term is read only with corporate_spread_equity_gain
    # non-zero, which pt-v20 leaves off (and it is refused without the lag).
    ("corporate_spread_equity_lag_gain", 0.9, False),
    # The market's next-session reversal moves every name on every open tick
    # after the first.
    ("market_factor_reversal", 0.08, True),
    # INERT: the VIX's power is read only with the reversal set, which pt-v20
    # leaves off.
    ("market_factor_reversal_vix_power", 2.0, False),
    # INERT: the reversal's transient share is read only with the reversal
    # set, which pt-v20 leaves off.
    ("market_factor_reversal_transient", 1.0, False),
    # INERT: the pre-open news is read only under a night split, which
    # pt-v20 leaves off (and it is refused without one).
    ("news_preopen_share", 0.259, False),
    # INERT here: it moves only when an event is drawn, and the probe's news
    # uniforms deliver none (as for the absorption profile above).
    # test_news_session_release.py moves it on days that have news.
    ("news_session_release_share", 1.0, False),
    # The close's re-mark (pt-v20 sets macro_publication_repricing) leaves
    # its growth to the opening print the companion's night split prices.
    ("remark_growth_open_share", 0.707, True),
    # INERT: the 10-year's priced gap needs its gain, and the term reads the
    # leverage gap, which pt-v20 does not carry.
    ("treasury_equity_lag", 21.0, False),
    # INERT: read only with the leverage gap carried, which pt-v20 leaves off
    # (and it is refused without the lag).
    ("treasury_equity_lag_gain", 2.0, False),
    # Credit's own state: its opening draw moves the meeting's corporate
    # re-anchor, and with it the discount rate.
    ("corporate_spread_noise_sd", 0.025, True),
    # INERT: read only by a VIX pin; the probe pins nothing.
    ("pinned_vix_sets_variance", 1.0, False),
    # INERT: both read only on a forced close of a pinned VIX, and the probe
    # pins nothing; tests/test_pinned_vix_variance_map.py holds the mechanism.
    ("pinned_vix_variance_map", 0.263, False),
    ("pinned_vix_variance_map_exponent", 2.687, False),
    # INERT: read only by a VIX pin; the probe pins nothing.
    ("pinned_vix_return", 0.005375, False),
    # INERT: the half-life alone is read by nothing (the sd is 0).
    ("corporate_spread_noise_half_life", 16.0, False),
    # The 10-year's own term premium: its opening draw moves the 10-year's
    # anchor, and with it the meeting's corporate re-anchor.
    ("treasury_term_premium_sd", 0.06, True),
    # INERT: the half-life alone is read by nothing (the sd is 0).
    ("treasury_term_premium_half_life", 49.0, False),
    # The market's fall in the cycle's hazard (sim/r17-b12). Carries its
    # half-life as a companion, without which it is refused. INERT on this
    # probe: the ladder reads the gap only in an expansion or at a peak past
    # its minimum age, and the gain the knee leaves at 0.0 adds hazard only
    # on a fall below the slow average, so the probe's roll is not moved.
    # The cycle's roll takes its one uniform whatever the probability, so no
    # draw either way. tests/test_cycle_equity_hazard.py holds the mechanism.
    ("cycle_equity_hazard", 5.0, False),
    # INERT: read only with cycle_equity_hazard non-zero.
    ("cycle_equity_hazard_knee", 0.05, False),
    # LIVE: the stationary opening's law and the burn-in read it, so the
    # phase the run opens in, and every field the burn-in relaxes under it,
    # can move. It takes no draw of its own; the burn-in's phase path moves
    # which macro sites fire (ECONOMY_STREAM_MOVERS).
    ("cycle_equity_hazard_opening", 0.05, True),
    # LIVE: the run opens with a copy's volatility state (the VIX, the factor
    # variance, the names' GARCH), so every price moves from the first tick.
    # The copy draws from surgery generators of its own; the run's market
    # stream is untouched.
    ("market_prehistory_sessions", 21.0, True),
    # LIVE, on its companion prehistory: the run opens with the copy's
    # mispricing and valuation state, booked into the fair-value levels, so
    # the same draws price from other levels from the first tick. No stream
    # moves: the copy draws from generators of its own.
    ("market_prehistory_valuation", 1.0, True),
    # INERT: read only with fed_put_gain non-zero, and then only at a
    # meeting's restart of the put's clock. tests/test_fed_put_carry.py holds
    # the mechanism.
    ("fed_put_carry", 1.0, False),
    # INERT: read only at a meeting, where it holds a rise, and the
    # three-session probe holds none; its window moves no price.
    ("fed_drawdown_hold", 0.05, False),
    # The variance-neutral down-tick REALLOCATION: the idiosyncratic shock
    # is suppressed on a down tick of the factor and inflated on an up tick.
    # Ships at 0.0 on every preset, so the perturbation is TO a non-zero
    # value. MEASURED at 0.05, 0.10, 0.15, 0.20, 0.50 and 1.00 -- every
    # continuous column moves at every one of them, and NO stream's draw
    # count moves at any of them, market or economy or the total.
    #
    # The draw line is the point of the entry rather than a by-product.
    # This dial reshapes a shock the tick has ALREADY taken, so there is no
    # branch anywhere in it that a draw sits behind; a version that needed a
    # number would have needed a stream of its own, and would have been a
    # larger change than a reallocation.
    #
    # Neutrality is not what this row measures and could not be: it is a
    # SECOND-MOMENT identity over the half-lines of the factor and this
    # probe is three sessions on ten names. The identity is measured in
    # `market/factors.rs`'s own tests and quantified at finite tick counts
    # by `the_variance_residual_is_the_binomial_one`.
    ("market_idio_down_suppress", 0.15, True),
    # How much of oil demand supply answers. INERT over a probe this short,
    # and the reason is the mechanism rather than a wiring gap. Inventory
    # opens at 50 and the oil price feels it only outside the 40-to-60 dead
    # zone, where the pressure term is exactly zero. Demand draws inventory
    # down by about 0.45 a day, so half of that is 0.22 a day and three days
    # separate the two arms by well under one unit: both are still deep in
    # the dead zone and the prices are identical. The dial bites around day
    # 120, when the unanswered-demand arm reaches the floor.
    ("oil_supply_response", 0.5, True),  # was False; the burn-in reaches it (see above)
    # How much of the OPEC rule's direction is removed. INERT over a probe
    # this short for a plainer reason than its neighbour: the rule fires
    # only every 90 days and the probe runs three, so the branch is never
    # reached and no draw it would change is taken.
    ("oil_opec_symmetry", 0.5, True),  # was False; the burn-in reaches it (see above)
    # WHERE oil's seasonal shape acts. It moves the oil price on the first
    # day, and INERT on the market all the same, because oil reaches a price
    # only through the inflation term at daily.rs, which is a dead zone
    # between 50 and 80. Oil opens at 75 and the seasonal down leg takes both
    # arms to about 73 on day one, so both sit inside the dead zone, the
    # discount rate never hears about it and the valuation never moves. Over
    # 252 days oil leaves that zone in both directions and the dial bites.
    ("oil_seasonality_target", 0.5, True),  # was False; the burn-in reaches it (see above)
    # The clock the cycle hazard is read on. It read INERT over a probe this
    # short for a reason the mechanism stated rather than one the value
    # hid: the engine opened at zero months in phase and an expansion's
    # minimum duration is six months, so check_cycle_transition returned
    # before it drew until day 180 and the probe ran three.
    #
    # LIVE since the fifth composition, and that reason is why. The default
    # now draws its opening from the cycle's stationary law
    # (`cycle_stationary_opening` 1.0), and at seed 42 that is an expansion
    # 90-odd months old, past its minimum, so the transition roll is taken
    # on every day of the 755-day burn-in. At 0.5 the expansion turns to
    # peak late in the burn-in (it is still an expansion at 1.0), which moves
    # the market and the economy stream (ECONOMY_STREAM_MOVERS). With the
    # drawn opening off it is inert on both again, measured, which is the
    # old reason still standing where its condition does.
    ("cycle_hazard_per_month", 0.5, True),
    # The compound reading of the monthly hazard (pt-v20 reads it per month,
    # which the switch needs). LIVE through the burn-in, as the clock above:
    # the drawn opening is walked on the compound law, so seed 42 opens at a
    # different age, and the burn-in's transitions come sooner. Measured on
    # this probe: every continuous column moves, the economy stream by +34
    # draws, the market stream by 0.
    ("cycle_hazard_compound", 1.0, True),
    # The floor moves only the trough's growth range (`economy/daily.rs`,
    # `effective_gdp_range`, which returns the declared range unless the
    # phase is a trough). INERT through pt-v19, whose burn-in at seed 42
    # never leaves its opening expansion.
    #
    # LIVE ON pt-v20 (0.8.5): its burn-in passes through a trough from about
    # day 405 to 450 (see `qe_pe_gain`), and the first macro field to differ
    # does so by day 420, in the trough: growth -2.021 against -1.991 per
    # cent. The difference reaches fair value by less than the print's cent
    # on most names, so volume moves on every name and one name's high by
    # a cent.
    ("trough_growth_floor", 0.5, True),
    # MOVES the market on the probe, and the entry is a DECOMPOSITION
    # rather than a verdict, because three readings of it were wrong
    # before this one.
    #
    # The block is gated on `months_in_current_phase < 1/30 + 0.001` and
    # the clock advances 1/30 a day, so it fires on days 0 and 1 and
    # never again. `draws_consumed` runs +1 after one day and +2 from
    # the second and stays there, which is the whole of the exemption
    # this dial takes in ECONOMY_STREAM_MOVERS below.
    #
    # WHICH channel moves the market is separable without a new
    # instrument, because 0.5 and 1.0 take the SAME draw at the same
    # stream position and differ only in the coefficient. Measured at 1,
    # 2, 3, 5, 10 and 20 days: 0.5 and 1.0 are BIT-IDENTICAL in every
    # column at every horizon, while both differ from 0.0 by the same
    # amount -- nothing on day one, then 2.1e-3 of a price at the widest
    # name on days two and three, and 1.5e-3 still at twenty.
    #
    # So the probe's move is the draw's displacement of the ECONOMY
    # substream, and the coefficient reaches no market column at all
    # inside twenty sessions. Day 0 is `day % DAYS_PER_MONTH == 0` and
    # `% DAYS_PER_QUARTER == 0` both, so the drawn target IS read and
    # the economy does differ between those two arms; the market does
    # not hear it. Sequence, measured on the same runs: the VIX carries
    # the displacement at the end of day one (14.8477 against 15.1255,
    # and 15.1255 for both perturbed arms) before any price column has
    # moved.
    #
    # That sharpens drift-vix's rule rather than refuting it -- a
    # displaced draw moves a probe in proportion to how directly its
    # consumer reaches the observable, and how soon. It also resolves
    # the registered prediction in both directions: the market moves,
    # in two sessions rather than twenty, and the valuation path the
    # COEFFICIENT takes shows nothing across the whole span. Whether it
    # bites over a certified year is what `phasenull` was launched to
    # measure, and this does not answer it.
    #
    # The `False` that stood here was never exercised. Until the
    # exemption below landed, this test failed on the draw-count
    # assertion first and stopped, so the `moves` verdict was argued
    # and never run.
    #
    # THE OPENING THAT DECOMPOSITION WAS MEASURED ON IS CARRIED AS A
    # COMPANION since the fifth composition. The default now draws its
    # opening from the cycle's stationary law, and at seed 42 the burn-in
    # ends in an expansion 96 months old with no phase change in it or in
    # the probe's three sessions, so the block above never fires and the
    # row read inert on both streams. That is a fact about where a drawn
    # opening lands, not about the dial. COMPANIONS sets
    # `cycle_stationary_opening` back to 0.0 in BOTH arms, where the burn-in
    # restores the opening point (an expansion at age zero), days 0 and 1
    # are phase-change days again, and the dial moves the economy stream by
    # +2 and the market, as measured above.
    ("phase_target_range_draw", 0.5, True),
    # The phase-entry growth shock on the first session only. LIVE through
    # the burn-in: pt-v20's at seed 42 passes through a full turn of the
    # cycle (see `qe_pe_gain`), and each entry it lives through takes one
    # shock and one uniform fewer, which moves growth and with it the
    # market. Measured on this probe: every continuous column moves, the
    # economy stream by -94 draws, the market stream by 0.
    ("phase_entry_shock_once", 1.0, True),
    # The yield at which the target multiple sits on its sector anchor.
    # 0.05 rather than either shipped value: 0.04 is the default this probe
    # perturbs and 0.0456 is pt-v18's, and an entry landing on a named
    # preset's value would fingerprint as that preset. It moves the market
    # on the first tick, because every name's fair value is recomputed from
    # it before a single price is formed.
    ("neutral_discount_rate", 0.05, True),
    # Days the economy is advanced alone before day zero. It moves the
    # market on the first tick, because every name is valued against an
    # economy that has travelled. It also moves `draws_consumed`, which is
    # why it is in ECONOMY_STREAM_MOVERS below: a burn-in consumes economy
    # draws BY running the economy, so the count is the mechanism rather
    # than a side effect of it.
    ("macro_burn_in_days", 30.0, True),
    # Whether day zero's cycle phase and its age are DRAWN from the
    # cycle's stationary law instead of being the same point on every run.
    # It moves the market on the probe: the drawn phase reaches the VIX
    # through the phase table on day one and the couplings turn that into
    # variance, and the two construction draws displace the economy
    # substream besides. Perturbed to 1.0, the only other admissible
    # value -- see the dial's own note on why the interior has no reading,
    # and `test_stationary_opening.py`, which asserts that every non-zero
    # value gives the same run.
    #
    # It also moves `draws_consumed`, which is why it is in
    # ECONOMY_STREAM_MOVERS below -- and the probe is the wrong instrument
    # for that: at seed 42 over three days the count reads IDENTICAL,
    # because the two construction draws are cancelled exactly by the
    # phase-change block at `daily.rs:285`, which a drawn age past two
    # days skips on both of the days it would fire. Measured over six
    # seeds at 1, 2, 3, 5, 10 and 30 days the difference runs 0, +1, +2,
    # +4 and +30, so the zero here is a coincidence of one cell.
    #
    # Perturbed back to 0.0 since the fifth composition, which ships the
    # drawn opening (1.0, by the owner's ruling of 2026-09-23) and made the
    # 1.0 that stood here the default's own value. The coincidence above
    # does not recur on the new default: the drawn opening lands mid-phase
    # and the transition roll runs through the burn-in, so the fixed opening
    # takes 128 fewer economy draws at seed 42.
    ("cycle_stationary_opening", 0.0, True),
    # The share of earnings returned as net buybacks. It reaches the
    # valuation on the first tick that has a day behind it, and the probe's
    # first tick is day 0, where the elapsed time is zero and the factor is
    # exactly 1.0. Over the probe's three days it bites on the second and
    # third, so the market moves.
    ("buyback_payout_share", 0.5, True),
    # The overnight move's variance as a fraction of a session's. It moves
    # the market from the second day's open: a name has no `s` before its
    # first tick, so the first session opens where it always did, and every
    # open after it carries a gap.
    ("overnight_variance_ratio", 0.5, True),
    # The night as a SHARE of the day. Each moves the market from the
    # second day's open, as the ratio does, and the session's draws from
    # the first tick, which are scaled by sqrt(1 - share).
    ("overnight_market_share", 0.5, True),
    ("overnight_idio_share", 0.2, True),
    # The night's student t, read under its companion share: the scale
    # multiplies the night's own draw from the second open on.
    ("overnight_idio_df", 4.0, True),
    # THE EARNINGS CALENDAR, each read under its companions (the calendar
    # needs a split, and its sizes the calendar). INERT over a probe this
    # short: the earliest reaction session is the fifth (the smallest real
    # offset, 8, less the jitter's 3), so the probe's three sessions carry
    # no report. `tests/test_earnings_calendar.py` holds the mechanism.
    ("earnings_surprise_sigma", 3.0, False),
    ("earnings_surprise_df", 4.0, False),
    ("earnings_session_sigma", 1.5, False),
    ("earnings_followthrough_sigma", 1.1, False),
    ("earnings_volume_multiple", 1.3, False),
    # The cycle a name holds back for its report. INERT over the probe:
    # the share is of the cycle's MOVE, and at seed 42 the cycle sits at its
    # phase's target through the probe's three closes, so there is nothing
    # to hold back (it moves on a phase change, measured in
    # `tests/test_earnings_calendar.py`).
    ("earnings_cycle_report_share", 1.0, False),
    # How much of the jump's drift is given back. The compensator is
    # subtracted every day whether or not a jump fires, so unlike its two
    # neighbours it bites on the first close.
    ("jump_mean_compensated", 0.5, True),
    # How far the two stop ladders are matched. INERT over a probe this
    # short, and the mechanism says why. Both ladders read the PREVIOUS
    # completed day's return and neither fires until a name has moved more
    # than two or three per cent in a day. Three days of a calm market
    # produce no such day, so no branch is reached and nothing this dial
    # touches is evaluated. Over 252 days it bites: the thirty-seed sweep
    # separates the arms.
    ("cascade_symmetry", 0.5, False),
    # Scales the stop and squeeze ladders, which fire on a previous day's
    # move past 2.5 per cent; no name on the probe's 78-tick sessions moves
    # that far, so the ladders add nothing to scale.
    ("cascade_gain", 0.5, False),
    # How much of nominal output growth the valuation's earnings carry. It
    # reads a level the economy compounds daily, so it moves the market as
    # soon as one day has closed rather than waiting on a branch: over the
    # probe's three days the ratio reaches about 1.00025 and the perturbed
    # arm values every name a fraction above the base one.
    #
    # 0.5 rather than 1.0 for the reason the recentre entry above gives, and
    # because a share is the reading this dial has: 1.0 holds the earnings
    # share of nominal output constant and every value below it lets that
    # share fall.
    ("earnings_nominal_growth", 0.5, True),
    # The exponent on the VIX ratio in the market variance target. The
    # endogenous VIX leaves its anchor on day one, so the ratio is never
    # exactly 1.0 and any exponent but the shipped one moves the target.
    #
    # ABOVE THE ANCHOR ONLY since the fifth composition, which ships
    # `market_vol_vix_exponent_below` 2.5: below the anchor the target reads
    # that dial, and the probe's VIX (20.4 to 23.5 at seed 42) sits under
    # the ratio's denominator for all three sessions, so this dial alone
    # moved nothing. COMPANIONS sets the calm exponent to 0.0 in BOTH
    # arms, the branch where this exponent is read on both sides of the
    # anchor, so the probe reaches it and nothing else differs.
    ("market_vol_vix_exponent", 1.5, True),
    # EMA days on the VIX the variance target reads. Ships at 0.0, meaning no
    # smoothing; ten days of it changes the target from the first tick.
    ("market_vol_vix_smooth", 10.0, True),
    # Gain on the QE STOCK channel, which reads `qe_pe_stock_gain * ln(ratio)`.
    # The economy ships `qe_assets_ratio` at exactly 1.0 and ln(1) is 0, so
    # the gain has nothing to scale until the ratio moves. A PAIR, like the
    # endogenous news dials above, and inert through pt-v19 for that reason.
    #
    # LIVE ON pt-v20 (0.8.5): the bank's own QE in pt-v20's burn-in (see
    # `qe_pe_gain`) leaves the ratio at 1.0116 when the probe opens, so the
    # term is 0.5 * ln(1.0116) on every tick. Volume moves on seven names
    # and one name's low by a cent; the print rounds the rest away.
    #
    # INERT AGAIN since pt-v20's graded arm (2026-09-26), measured: its
    # burn-in at seed 42 leaves the bank's QE inactive when the probe opens
    # (see `qe_pe_gain`), and the gain moves nothing. Was (0.5, True).
    ("qe_pe_stock_gain", 0.5, False),
    # How much of a VIX jump survives into the next day. A PAIR with
    # `vix_jump_intensity`: with the intensity at its shipped 0.0 there is no
    # jump to decay, so the ratio has nothing to act on.
    ("vix_decay_ratio", 0.3, True),  # was False; the burn-in reaches it (see above)
    # The jump arrival rate. Non-zero means the mechanism draws, which is why
    # it is in ECONOMY_STREAM_MOVERS below.
    # RE-VALUED at the 0.8.0 vector adoption. Ships 0.0; 0.5 no longer
    # reaches the market on this vector and 2.0 does, so the probe needs the
    # larger step to say anything.
    ("vix_jump_intensity", 2.0, True),
    # The size of a jump once one arrives. The other half of the pair: with
    # the intensity at 0.0 there is no arrival to scale.
    ("vix_jump_scale", 1.0, False),
    # The VIX-dynamics dials, fitted to the tape. The three
    # form dials move on the probe because the default runs the identity:
    # the down side's level factor reads the VIX on a falling session, and
    # the up side's exponent and level factor enter the zero-mean
    # correction `expected_return_spike_at_level` on EVERY session, up or
    # down. Each is perturbed away from the value at which the branch is
    # not taken.
    ("vix_return_level_exponent", 0.5, True),
    ("vix_return_exponent_up", 0.6, True),
    # RE-VALUED at the 0.8.0 vector adoption, NOT re-flagged. pt-v19 now
    # ships -1.0, so the old perturbation of -1.0 was the shipped
    # value itself: a row that perturbs nothing and can never fail. -0.5 moves; so do 0.0 and -2.0.
    ("vix_return_level_exponent_up", -0.5, True),
    # The innovation pair: either one non-zero selects the level-scaled
    # noise over the shipped 0.15 points, so each moves alone.
    ("vix_innovation_sigma", 0.03, True),
    ("vix_innovation_return_sigma", 0.02, True),
    # The event's size unit: with both intensities at 0.0 there is no
    # arrival to size, so alone it is inert, like `vix_jump_scale`.
    ("vix_jump_level_scale", 1.0, False),
    # The return-driven arrival rate: non-zero takes the arrival draw, which
    # is why it is in ECONOMY_STREAM_MOVERS below with `vix_jump_intensity`.
    # RE-VALUED at the 0.8.0 vector adoption. pt-v19 ships 6.199 and 6.0 is
    # close enough to it to move nothing; 0.0 moves and 12.0 does not, so
    # the dial reads as a switch on this vector rather than as a rate.
    ("vix_jump_return_intensity", 0.0, True),
    # The two per-component states of the VIX-dynamics fit and the
    # idiosyncratic-rate switch. The sector state moves on the first tick
    # (either dial switches it on and the sector draw's sigma is the
    # state's); the excitation moves only if a name jumps inside the
    # probe and the decay is unread until it does; the switch moves the
    # idiosyncratic arrival threshold, which a three-session probe reaches
    # only if a uniform lands between the two rates.
    ("sector_vol_alpha", 0.06, True),
    # MEASURED False: the state is a ratio with fixed point 1.0, and with
    # no shock share (alpha 0.0) beta alone leaves it at 1.0 forever --
    # the draw is then the stateless one to the bit.
    # LIVE at the 0.8.0 vector adoption. Its old reason -- inert while
    # `sector_vol_alpha` is also 0.0 -- was true and pt-v19 now ships alpha
    # at 0.067, so the sector variance state is read and beta with it.
    ("sector_vol_beta", 0.9, True),
    # The per-name idiosyncratic variance state (0.8.5, vol-clustering),
    # off on every preset. The shock share is LIVE: from the first close the
    # ratio moves with each name's own noise and the next session's own draw
    # reads it. The persistence is MEASURED False for the reason
    # `sector_vol_beta` once was: the ratio's fixed point is 1.0, and with no
    # shock share and no jump bump beta alone leaves it there, so every
    # draw is multiplied by 1.0. The jump bump is LIVE: the re-centring
    # term -c lambda moves every name's ratio at the first close, jump or
    # not.
    ("idio_vol_alpha", 0.2, True),
    ("idio_vol_beta", 0.5, False),
    ("idio_vol_jump_bump", 1.0, True),
    # RE-VALUED at the 0.8.0 vector adoption. pt-v19 now ships 2.0, so this
    # row perturbed to the SHIPPED value: the fingerprint never became
    # `custom-` and the row could not fail. Measured at 0.0, 1.0 and 4.0,
    # across and around the shipped value, it moves nothing on this probe,
    # because the excitation state is only read after a jump has ARRIVED and
    # three sessions on this roster deliver none. `jump_idio_vix_decoupled` is
    # live in the same block because it changes the arrival RATE instead.
    ("jump_idio_excitation", 4.0, False),
    ("jump_idio_excitation_decay", 0.7, False),
    # MEASURED True, not the guess: under the identity the read-back's
    # idiosyncratic-jump term prices the unscaled rate from the first
    # close, so the VIX moves on day one whether or not a name jumps.
    # RE-VALUED at the 0.8.0 vector adoption, NOT re-flagged. pt-v19 now
    # ships 1.0, so the old perturbation of 1.0 was the shipped
    # value itself: a row that perturbs nothing and can never fail. 0.0 moves (it is the switch's off position); 0.5 does not.
    # RE-VALUED AGAIN 2026-09-20: the recomposed pt-v19 ships 0.0, so the
    # perturbation is 1.0 -- and it MOVES the market with the excitation
    # block off, which is what puts the dial in provenance.POST_BASELINE
    # rather than OUT_OF_SCOPE.
    ("jump_idio_vix_decoupled", 1.0, True),
    # An upper bound on the VIX state, shipped at 80.0. INERT at 40.0 for a
    # reason the probe's own range gives rather than a dead wire: the VIX
    # reads 14.8477, 15.0094 and 15.0644 over the three days, so a bound at
    # 40 is never approached and the clamp is never evaluated. Measured on
    # this build, and the counter-measurement is what makes the verdict a
    # statement about the probe: at a bound of 14.0 the same three days move
    # nine columns and 4.819e-3 of a price at the widest name, and at 10.0
    # they move nine columns and 2.410e-3. The dial is wired; the probe is
    # calm.
    ("vix_ceiling", 40.0, False),
    # A constant added to the VIX target, shipped at 0.0. INERT UNDER THE
    # IDENTITY, and superseded by it rather than merely gated: the offset was
    # a number FITTED to cancel the standing excursion an asymmetric gain
    # injects over a zero-mean return, and pt-v19 subtracts that excursion's
    # own closed form instead, sized each day off the index's conditional
    # sigma (`economy/daily.rs`, `expected_return_spike`). The branch that
    # adds the dial is guarded on `!identity_level` and is not taken; it is
    # the dial's only read site. Its old measurement stands for the presets
    # that do read it: on pt-v18 at 0.5 it moves seven columns and 2.028e-3
    # of a price at the widest name. Neither dial takes a draw, so
    # `draws_consumed` is unmoved for both and neither belongs in
    # ECONOMY_STREAM_MOVERS below.
    ("vix_target_offset", 0.5, False),
    # -- forced flow ---------------------------------------------------------
    # Gated twice, which is why all five read inert here. `forced_flow_gain`
    # ships at 0.0, so the mechanism is off; and `forced_flow_threshold`
    # ships at 40.0, which the probe's three sessions never reach even with
    # the gain on. Measured: the gain alone moves nothing at 0.5, 5.0 or
    # 50.0, and gain 5.0 with the threshold at 0.5 moves the market. So this
    # is a PAIR that needs both halves, like the endogenous news dials above,
    # and it is exercised where the threshold can bind rather than here.
    ("forced_flow_gain", 0.5, False),
    ("forced_flow_threshold", 15.0, False),
    ("forced_flow_reservoir", 0.3, False),
    ("forced_flow_replenish", 0.2, False),
    ("forced_flow_beta_exponent", 1.5, False),
]


#: Parameters whose perturbation legitimately changes the draw SCHEDULE, so
#: the §5.2 guard below skips them. Three qualify. The VIX jump's arrival test
#: draws from the shared `economy` stream once a day whenever the intensity
#: is non-zero, so turning it on consumes three extra draws over the probe's
#: three days whether or not a jump ever fires. `macro_burn_in_days` runs
#: the economy for that many days before day zero, so it consumes a
#: burn-in's worth of economy draws; there the count IS the mechanism, and a
#: version that drew nothing would not have advanced anything.
#:
#: This is not a violation today, because every shipped preset carries
#: `vix_jump_intensity` at 0.0 and therefore draws nothing extra. It is a
#: constraint on the future: a preset that turns the jump on re-aligns the
#: economy stream, so its trajectories differ from every earlier preset
#: through the RNG as well as through the mechanism. Giving the arrival test
#: its own stream would remove that coupling.
#:
#: `phase_target_range_draw` is the third, and the reason is written out
#: because this set is where an inconvenience would hide if anyone let it.
#:
#: At 0.0 the dial takes NO draw. The site at `daily.rs:310` sits inside
#: `if inputs.phase_target_range_draw != 0.0`, so every preset written
#: before the dial is bit-identical to itself and all three known-answer
#: digests reproduce unmoved on this branch. Nothing is exempted for the
#: shipped default; the exemption covers the dial turned ON.
#:
#: Above 0.0 the draw IS the mechanism. The dial draws a phase's growth
#: target from the range the phase table already declares, so it needs a
#: number, and a version that drew nothing would not have drawn anything.
#: That is the same shape as `macro_burn_in_days` above, where the count is
#: the mechanism rather than a side effect of it.
#:
#: What was REFUSED, so a later reader can see the alternative was weighed.
#: `daily.rs:287` already takes a uniform on every phase-change day in every
#: phase and discards it for four phases in five, and reusing it would have
#: kept the schedule identical. It was refused because the sign is not
#: neutral: as drawn, a larger uniform gives a deeper entry shock and a
#: SHALLOWER target, so the two oppose and damp the spread this dial exists
#: to create, while `1.0 - u` aligns and amplifies them. Choosing between
#: those on the strength of which one satisfies this test would be choosing
#: a mechanism to make a test pass. It remains open on modelling grounds.
#:
#: The displacement is measured rather than assumed harmless: a
#: displacement-only null, the dial off with the stream advanced by two
#: draws at the same point, is run beside the treated arm so the reported
#: effect is separated from the position shift.
#: `cycle_stationary_opening` is the fourth, and it moves the schedule in
#: TWO places, both of which are the mechanism.
#:
#: At 0.0 it takes no draw at all: `Engine::draw_stationary_opening`
#: returns before touching the generator, so every preset written before
#: the dial is bit-identical to itself and the committed known-answer
#: digests reproduce unmoved. Nothing is exempted for the shipped default.
#:
#: Above 0.0 the two uniforms ARE the draw -- a phase and an age drawn from
#: a distribution need two numbers, and a version that drew nothing would
#: not have drawn anything. Same shape as the two above.
#:
#: The second place is not a construction draw and is worth writing out.
#: `check_cycle_transition` returns BEFORE drawing while a phase is younger
#: than its minimum duration, so a run opening at age zero rolls no exit
#: for its first 180 days, and one opening at a drawn age past the minimum
#: rolls one every day. The count therefore differs for the whole run and
#: not only at construction -- and it differs because the phase's exit is
#: being rolled, which is the thing this dial exists to make true on day
#: one. Measured: +1 a day on a seed whose drawn expansion opens at 228
#: days, nothing on seeds whose drawn phase opens below its minimum.
#: WHICH DIALS REACH THE ECONOMY STREAM, measured across the whole settable
#: surface at 0.7.0 rather than listed from memory. Not an exemption: the
#: market stream is asserted unmoved for every one of these too, and the
#: sweep that produced this list found NO dial that moves it.
#:
#: The four above -- `vix_jump_intensity`, `macro_burn_in_days`,
#: `phase_target_range_draw`, `cycle_stationary_opening` -- are here because
#: their draw IS their mechanism, which the notes above set out at length.
#:
#: `inflation_reversion` is the fifth and it arrived with the 0.7.0 default.
#: `macro_burn_in_days` at 755 puts 755 days of macro in front of every run,
#: and the macro chain has STATE-DEPENDENT draw sites: `update_central_bank`
#: draws at each meeting, the OPEC arm draws on a decision day. A dial that
#: changes the macro path therefore changes which of those fire, and the
#: count follows -- here by ONE draw over the probe. On pt-v16 it moved
#: nothing, because a run reached none of those sites in three sessions.
#:
#: That is the mechanism and not a leak. The market stream is where a paired
#: comparison needs its alignment and it is untouched -- measured across the
#: whole settable surface on this probe, and NO dial moves it -- while a
#: macro dial that did not change which macro draw sites fire would be a
#: macro dial that does nothing.
#:
#: This list is PROBE-SPECIFIC and derived with `run_market` rather than
#: reasoned about: three sessions on this roster. A longer probe reaches
#: more sites and would find more dials here, which is why the assertion
#: below names the site rather than asserting a count.
ECONOMY_STREAM_MOVERS = frozenset({
    # The central bank's stress cut (r13): the cut its companion start fires
    # in the burn-in moves the policy rate, and with it which
    # state-dependent macro sites fire (+34 draws, measured).
    "fed_stress_cut", "fed_stress_vix",
    # pt-v20's 2-year takes its own normal each session when its noise is
    # on: the draw IS the mechanism, as for the VIX jump below.
    "treasury_2y_noise",
    # pt-v20's earnings cycle takes a normal each session when its sigma is
    # on, the same shape again.
    "earnings_cycle_sigma",
    "vix_jump_intensity", "macro_burn_in_days", "phase_target_range_draw",
    "cycle_stationary_opening",
    # The opening's stand-in for the market's cycle hazard (sim/r17-b12):
    # it moves the phase the opening draws and the phase path the 755-day
    # burn-in lives through, and with them which state-dependent macro
    # sites fire there, as `cycle_stationary_opening` does.
    "cycle_equity_hazard_opening",
    # Core inflation's trend: its draws are on its own key (stream positions
    # identical at a negligible sd, tests/test_core_trend_process.py), but
    # its opening moves headline through the burn-in, and with it which
    # state-dependent macro sites fire, as the cycle openings above do.
    "core_trend_sd",
    # The return-driven arrival rate takes the same arrival draw as
    # `vix_jump_intensity` on every session it is non-zero, for the same
    # reason: the draw IS the mechanism.
    "vix_jump_return_intensity",
    # NINE ARRIVED WITH THE 0.8.0 VECTOR, and they arrived together, which is
    # what says this is the documented mechanism rather than a leak.
    #
    # MEASURED on this probe: each of the nine moves the economy stream by
    # EXACTLY +1 draw and the market stream by 0, against a baseline of 8,407
    # economy and 17,082 market draws. One extra state-dependent macro site
    # fires; nothing about the market's schedule moves, which is the invariant
    # a paired comparison actually needs.
    #
    # WHY NOW. The comment above gives the mechanism: 755 days of macro run in
    # front of every probe and the chain has state-dependent draw sites, so a
    # dial that changes the macro path changes which of them fire. The
    # composed vector changes the VIX trajectory, the VIX feeds the macro
    # state, and the path now sits beside ONE decision boundary that any of
    # these nine nudges across. That they all move it by the same single draw
    # is the evidence for one boundary rather than nine mechanisms: a leak
    # would not be uniform.
    #
    # None of them is a macro dial by intent. They reach the boundary through
    # the VIX (`vix_return_gain_up`, `usd_crisis_vix_threshold`), through the
    # market path that feeds it (`market_factor_sigma`, `price_hard_cap`, the
    # three jump dials) or through the OPEC arm's own decision day
    # (`oil_supply_response`, `oil_seasonality_target`).
    "market_factor_sigma", "usd_crisis_vix_threshold",
    "jump_intensity_idio",
    "vix_return_gain_up", "oil_seasonality_target",
    # The macro calendar (2026-09-23): it moves which days are release,
    # quarter and meeting days, so which state-dependent sites fire.
    "macro_calendar_days_per_year",
    # Unemployment's partial adjustment (2026-09-25): a macro dial by
    # intent. The rate it moves feeds the bank's meetings and the cycle's
    # transition roll through the 755-day burn-in, so which state-dependent
    # sites fire moves with it; the market stream stays put.
    "unemployment_adjustment_half_life",
    # Two of the macro anchors (2026-10-04), measured on this probe: Okun's
    # coefficient at 0.5 and the inventory reversion at 0.002 each move the
    # economy stream by +34 draws and the market stream by 0. Both change
    # the burn-in's macro path, so which state-dependent sites fire moves
    # with it. The natural pull, the natural rate and the pass-through move
    # prices on the probe and no draw count.
    "unemployment_okun_coefficient", "oil_inventory_reversion",
    # TWO RETURNED WITH pt-v20's GRADED ARM (2026-09-26), measured on this
    # probe: `oil_supply_response` 0.5 moves the economy stream by +34
    # draws and `oil_opec_symmetry` 0.5 by -2, the market stream by 0. The
    # arm's burn-in at seed 42 opens the probe with oil inventory at 73.7,
    # outside the 40-to-60 dead zone, and the OPEC arm's conditional draws
    # follow the path the two dials move. Both were here at 0.8.0 and left
    # with pt-v20's first composition.
    "oil_supply_response", "oil_opec_symmetry",
    # The oil law (pt-v22, 2026-10-09), measured on this probe: the reversion
    # at 0.0035 and the inventory level effect at 30 each move the economy
    # stream and not the market stream. Each moves the burn-in's oil price,
    # and the OPEC decision's conditional draws (economy/daily.rs: 0 on an
    # ordinary day, 1 to 3 on a decision day by the price band) follow the
    # band the price is in. The noise's scale at 1.4 moves no draw count.
    "oil_mean_reversion", "oil_inventory_level_gain",
    # The convenience premium (2026-10-09), measured on this probe at 2.0:
    # it moves the burn-in's oil price through its target, and the OPEC
    # decision's conditional draws follow the band, as the two above.
    "oil_convenience_yield",
    # Oil's long factor (2026-10-09): its draws are keyed and take nothing
    # from the economy stream, but the price it moves sets the OPEC
    # decision's band, and that decision's conditional draws follow. Its
    # pull at 0.001, beside the factor at 0.018, keeps the probe's burn-in
    # in the same OPEC bands, so it is not here.
    "oil_target_drift_sd",
    # The dollar as a level and inventory's noise (2026-10-09), measured on
    # this probe: each moves the burn-in's oil price across OPEC's bands.
    "oil_dollar_elasticity", "oil_inventory_noise_sd",
    # The dollar's measured persistence moves the burn-in's dollar, which
    # the oil drag reads, so OPEC's decisions follow the price band too.
    # Its noise at 0.43 keeps the probe's burn-in in the same bands.
    "usd_mean_reversion",
    # The risk-management cut (r13 macro-clock, 2026-09-26), measured on
    # this probe: `fed_growth_cut` 2.0 moves the economy stream by +34 draws
    # (9172 to 9206), the market stream by 0. It acts on the 755-day
    # burn-in's meetings, where it cuts earlier than the ladder, so the rate
    # path, the cycle's transition roll and the state-dependent sites that
    # read them follow.
    "fed_growth_cut",
    # THREE ARRIVED WITH THE FIFTH COMPOSITION (2026-09-23), and all three
    # through the drawn opening it switched on: at seed 42 the burn-in now
    # runs from an expansion past its minimum duration, where the cycle's
    # transition roll (`economy/cycle.rs`, `check_cycle_transition_for`, one
    # uniform a day once the minimum has elapsed) is taken every day. Each
    # was located by bisecting the burn-in length for the first session
    # whose economy draw count differs between the arms, and each is inert
    # on the economy stream with `cycle_stationary_opening` at 0.0, measured.
    #
    # `cycle_hazard_per_month` changes the roll's probability: at 0.5 the
    # expansion turns to peak late in the burn-in, and from burn-in day 731
    # the peak arm, inside its minimum duration, stops rolling.
    #
    # `cycle_us_calibration` changes the table the opening is drawn from and
    # the minimums the roll waits on: off, the run opens elsewhere in the
    # cycle, enters contraction early in the burn-in and, inside its
    # minimum, stops rolling from burn-in day 111.
    #
    # `fed_liftoff_rule` reaches a different site, the OPEC decision's
    # conditional second uniform (`economy/daily.rs`, 0 draws on an ordinary
    # day and 1 to 3 on a decision day by the price band). The lift-off's
    # rate path moves oil, and on burn-in day 378, the sixth 63-step OPEC
    # interval of the session calendar, oil sits at 95.96 (the raise band)
    # with the rule and 84.11 (the comfort band) without, so one arm takes
    # the second uniform and the other does not. It also needs the US table:
    # with `cycle_us_calibration` at 0.0 it moves no economy draw.
    "cycle_hazard_per_month", "cycle_us_calibration",
    # Two cycle switches (off on every preset), measured on this probe on
    # pt-v20. `cycle_hazard_compound` moves the economy stream by +34 draws:
    # the drawn opening's age and the burn-in's transition days move, and
    # with them which of the state-dependent sites fire, as the clock above
    # does. `phase_entry_shock_once` moves it by -94: each phase entry the
    # burn-in lives through takes its block's uniform once instead of twice,
    # which is the switch's own mechanism, and the growth it no longer
    # shocks moves which state-dependent sites fire after it.
    "cycle_hazard_compound", "phase_entry_shock_once",
    # SIX LEFT WITH pt-v20 (0.8.5), and all six still move the market:
    # `inflation_reversion`, `fed_liftoff_rule`, and four of the nine that
    # arrived with 0.8.0, `price_hard_cap`, `jump_mean_market`,
    # `jump_sigma_market` and `oil_supply_response`. Each reached the stream
    # by nudging pt-v19's burn-in across one state-dependent site. pt-v20's
    # burn-in at seed 42 runs a different path (a full turn of the cycle to
    # a trough and back, see `qe_pe_gain` in the table), and none of the six
    # moves the economy draw count at any burn-in length from 0 to 755 in
    # steps of 15, nor over the probe: measured. The jump sizes still move
    # the derived anchor (23.34 against 18.05 at `jump_sigma_market` 0.05)
    # and the lift-off still moves the rate from day 716, and no draw site's
    # firing follows either. The other five of the nine stay, and move the
    # stream by +4 to +56 draws on pt-v20 where each moved it by +1 on
    # pt-v19.
})


def test_the_perturbation_table_covers_the_whole_settable_surface():
    # Both sides sorted. `settable()` returns the core's DECLARATION order,
    # which was alphabetical by coincidence until `market_vol_gamma` was
    # declared beside its siblings rather than at its letter. Comparing a
    # sorted table against it then asked the table to match an order nothing
    # maintains, and reported the mismatch as a MISSING PARAMETER -- a
    # different and much more alarming fact than the one that was true.
    # This test is about coverage, so it compares sets in a stable order.
    assert sorted(name for name, _, _ in PERTURBATIONS) == \
        sorted(tradefloor.ModelParams.settable())


#: A SECOND dial a row has to move with the first, because the pair is a
#: universal invariant rather than a per-preset claim and therefore has no
#: hatch. Kept OUT of `PERTURBATIONS` so that table stays uniform 3-tuples:
#: `test_earnings_nominal_growth.py` unpacks it.
#:
#: A companion is the CONDITION the row is read under, so both arms carry
#: it: the test below builds its base from the companions alone and the
#: perturbed arm from the companions plus the dial, and the difference
#: between them is the dial's. Most entries are the default's own values
#: and change nothing there; they bite on a base that ships the path off
#: (the nominal-growth derivation perturbs pt-v18). Four are not the
#: default's values -- `vix_level_identity`'s, which switches the VIX law
#: off because the invariants refuse it without the identity, and, since
#: the fifth composition, `market_vol_vix_exponent`'s,
#: `phase_target_range_draw`'s and `vix_anchor_weight_level_below`'s knee,
#: which put the probe on the path the dial acts on -- and an entry like
#: that in the perturbed arm alone would move the market by itself and
#: pass the row whatever the dial did. Three rows
#: of the vix-law-levels family (the level law, its cap and its below
#: switch) did exactly that on the 0.45 anchor weight their companions
#: carried, a weight the default does not ship; measured against a base
#: carrying the same companions, none of the three moved. The companions
#: are the default's 0.375 now, and the three rows are re-valued.
COMPANIONS: dict[str, dict[str, float]] = {
    # The eve holds a decision only under fed_eve_decision, and the signal
    # carries the own reading's share under policy_anticipation_guidance.
    "policy_guidance_signal_sd": {"fed_eve_decision": 1.0, "policy_anticipation_guidance": 1.0},
    # Core differs from headline only where oil pays inflation, which the
    # symmetric pass-through does either side of 81 (the shipped branch pays
    # nothing between 50 and 80).
    "fed_core_inflation": {"oil_inflation_passthrough": 1.0},
    "core_trend_sd": {"core_trend_persistence": 0.993},
    "corporate_spread_noise_sd": {"corporate_spread_noise_half_life": 16.0},
    "treasury_term_premium_sd": {"treasury_term_premium_half_life": 49.0},
    # Both fades act past the onset and are refused without it.
    "market_vol_cycle_hold_fade": {"market_vol_cycle_hold_onset": 0.9},
    "market_vol_vix_hold_half_life": {"market_vol_cycle_hold_onset": 0.9},
    "treasury_core_inflation": {"oil_inflation_passthrough": 1.0},
    # The taper's end is read only with its start set, and refused without it.
    "treasury_zlb_taper_end": {"treasury_zlb_taper_start": 1.851},
    # The unmet put needs the put and the priced path it decays like.
    "treasury_zlb_path": {"fed_put_gain": 3.0, "fed_put_half_life": 126.0, "treasury_put_pricing": 1.0,
                          "treasury_path_pricing": 1.0, "treasury_path_half_life": 63.0},
    # The knee pulls at its half-life, and the pair is refused without it.
    "fair_value_relative_knee": {"fair_value_relative_half_life": 252.0},
    # The valuation is carried from the prehistory, and refused without one.
    "market_prehistory_valuation": {"market_prehistory_sessions": 21.0},
    # The live mark requires the close's re-mark (`ModelParams::invariants`).
    "rate_intraday_live": {"rate_close_remark": 1.0},
    # The path law's start fixes change the path law, which they require.
    "oil_path_law_zero_return": {"oil_forecast_path_law": 1.0},
    "oil_path_law_belief_start": {"oil_forecast_path_law": 1.0},
    # An index future settles on the price index, and the night walks the
    # futures: each is refused without the switch it reads.
    "futures_index_listed": {"index_level_listed": 1.0},
    "night_session_steps": {"index_level_listed": 1.0, "futures_index_listed": 1.0},
    "futures_impact_memory": {"index_level_listed": 1.0, "futures_index_listed": 1.0},
    "futures_impact_memory_half_life": {"index_level_listed": 1.0, "futures_index_listed": 1.0,
                                        "futures_impact_memory": 0.65},
    "basis_night_share": {"index_level_listed": 1.0, "futures_index_listed": 1.0, "night_session_steps": 10.0},
    # A VIX future is priced on the forecast, out to its sixth contract's
    # 126 sessions; the loading's dials are refused without the switch.
    "futures_vix_listed": {"forecast_horizon_sessions": 126.0},
    # The tail allowance scales the margin, which the coverage sets.
    "margin_scan_tail": {"margin_scan_coverage": 0.99},
    "margin_scan_option_tail": {"margin_scan_coverage": 0.99},
    "margin_option_minimum": {"margin_scan_coverage": 0.99},
    "margin_option_scan_range": {"margin_scan_coverage": 0.99},
    "margin_pretrade_check": {"margin_scan_coverage": 0.99},
    "margin_liquidation_worked": {"margin_scan_coverage": 0.99},
    "margin_deficit_liquidates": {"margin_scan_coverage": 0.99},
    # The premium per fixing prices the rate futures, listed by their switch.
    "rate_premium_per_fixing": {"futures_rates_listed": 1.0, "index_level_listed": 1.0,
                                "forecast_horizon_sessions": 252.0},
    # Credit's lagged term reads the priced gap, which the lag steps.
    "corporate_spread_equity_lag_gain": {"corporate_spread_equity_lag": 5.0},
    # The open prices the pre-open news only under a night split.
    "news_preopen_share": {"overnight_idio_share": 0.1},
    # The opening print prices the held-back growth only under a night split.
    "remark_growth_open_share": {"overnight_idio_share": 0.1},
    # The 10-year's lagged term reads the priced gap, which the lag steps.
    "treasury_equity_lag_gain": {"treasury_equity_lag": 21.0},
    # The convenience premium unwinds as inventory refills, which only the
    # inventory's reversion gives it; refused without it.
    "oil_convenience_yield": {"oil_inventory_reversion": 0.002},
    # The pull acts on the long factor, and is refused without it.
    "oil_target_drift_reversion": {"oil_target_drift_sd": 0.018},
    # The surface is on the price index; its companions are refused without
    # it, the earnings term without the forecast; the options and the
    # dealer's spread needs the options, and they the surface.
    "surface_ssvi": {"index_level_listed": 1.0},
    **{name: {"index_level_listed": 1.0, "surface_ssvi": 1.0}
       for name in ("surface_skew_physical", "surface_skew_physical_slope", "surface_skew_premium",
                    "surface_skew_premium_slope",
                    "surface_curvature", "surface_index_curvature", "surface_index_vertex",
                    "surface_index_tenor_exponent", "surface_index_tenor_strip", "surface_curvature_exponent",
                    "surface_term_premium_short",
                    "surface_term_premium_long")},
    "surface_earnings_weight": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                                "forecast_horizon_sessions": 21.0},
    # The skew noise moves the skewness the curvature's smile is fitted to;
    # its half-life is the noise's.
    "surface_skew_noise_sd": {"index_level_listed": 1.0, "surface_ssvi": 1.0, "surface_curvature": 1.0},
    "surface_skew_noise_half_life": {"index_level_listed": 1.0, "surface_ssvi": 1.0, "surface_curvature": 1.0,
                                     "surface_skew_noise_sd": 1.0},
    "options_index_listed": {"index_level_listed": 1.0, "surface_ssvi": 1.0},
    "option_dealer_spread": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                             "options_index_listed": 1.0},
    "options_index_forward_from_future": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                                          "options_index_listed": 1.0, "futures_index_listed": 1.0},
    "options_names_listed": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                             "forecast_horizon_sessions": 63.0},
    **{name: {"index_level_listed": 1.0, "surface_ssvi": 1.0, "forecast_horizon_sessions": 63.0,
              "options_names_listed": 1.0}
       for name in ("surface_name_premium", "surface_name_skew", "option_position_limit",
                    "option_name_inventory_slope", "option_name_inventory_half_life",
                    "option_name_spread_tenor_exponent")},
    "surface_name_earnings_premium": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                                      "forecast_horizon_sessions": 63.0, "options_names_listed": 1.0,
                                      "earnings_surprise_sigma": 3.5, "overnight_idio_share": 0.1},
    "surface_name_term_slope": {"index_level_listed": 1.0, "surface_ssvi": 1.0,
                                "forecast_horizon_sessions": 63.0, "options_names_listed": 1.0},
    **{name: {"index_level_listed": 1.0, "surface_ssvi": 1.0, "forecast_horizon_sessions": 63.0,
              "options_names_listed": 1.0}
       for name in ("option_name_spread_otm", "option_name_spread_itm")},
    "futures_vix_live_fast_share": {"forecast_horizon_sessions": 126.0, "futures_vix_listed": 1.0},
    "futures_vix_live_fast_half_life": {"forecast_horizon_sessions": 126.0, "futures_vix_listed": 1.0},
    "futures_vix_live_slow_half_life": {"forecast_horizon_sessions": 126.0, "futures_vix_listed": 1.0},
    "futures_vix_premium_response": {"forecast_horizon_sessions": 126.0, "futures_vix_listed": 1.0},
    # The slow level's nowcast needs the horizon and the level; its half-life
    # and centre need the gain.
    "forecast_vix_level_nowcast": {"forecast_horizon_sessions": 21.0, "vix_level_sigma": 0.0181,
                                   "vix_level_identity": 1.0,
                                   "forecast_vix_level_nowcast_half_life": 126.0},
    "forecast_vix_level_nowcast_half_life": {"forecast_horizon_sessions": 21.0, "vix_level_sigma": 0.0181,
                                             "vix_level_identity": 1.0,
                                             "forecast_vix_level_nowcast": 0.4},
    "forecast_vix_level_nowcast_centre": {"forecast_horizon_sessions": 21.0, "vix_level_sigma": 0.0181,
                                          "vix_level_identity": 1.0,
                                          "forecast_vix_level_nowcast": 0.4,
                                          "forecast_vix_level_nowcast_half_life": 126.0},
    # The stress cut's start at 15, where the probe's burn-in reads it (see
    # the rows), and the cut on for the two dials read only with it.
    "fed_stress_cut": {"fed_stress_vix": 15.0},
    "fed_stress_vix": {"fed_stress_cut": 0.25},
    "fed_stress_inflation_gap": {"fed_stress_cut": 0.25, "fed_stress_vix": 15.0},
    # `market_vol_vix_excursion` reads the VIX's distance above the level the
    # index's own variance implies, and off `vix_level_identity` there is no
    # such level, so `ModelParams.from_preset` refuses the pair -- with no
    # hatch, because no reading taken on that configuration means anything
    # (see `ModelParams::invariants`). The default runs the excursion, so
    # turning the identity off ALONE is the refused configuration and that row
    # can no longer be single-dial. It turns both off, which is the consistent
    # arm; the sectorbisect run measured the two within 0.0008 of each other
    # on `sector_excess_corr` with overlapping intervals, so the pairing costs
    # this probe nothing it was reading.
    "vix_level_identity": {"market_vol_vix_excursion": 0.0,
                           # ... and the VIX-law level, which the default
                           # carries since 2026-09-21 and which is refused
                           # off the identity for the same reason, and
                           # the loop gain, refused with the sigma at 0.0.
                           "vix_level_sigma": 0.0, "vix_level_loop_gain": 0.0,
                           # ... and the VIX's own anchor reversion, refused
                           # off the identity for the same reason: there is no
                           # derived anchor to revert to.
                           "vix_anchor_reversion": 0.0,
                           "vix_anchor_weight": 0.0,
                           "vix_anchor_memory": 0.0,
                           "vix_anchor_centre": 0.0,
                           "vix_anchor_weight_level": 0.0,
                           "vix_anchor_weight_level_cap": 0.0,
                           "vix_anchor_weight_level_knee": 0.0,
                           "vix_anchor_weight_level_below": 0.0,
                           "vix_anchor_weight_level_knee_fixed": 0.0},
    # `vix_level_sigma` multiplies `vix_implied_from_market`, which exists
    # only under the identity, so `ModelParams::invariants` refuses the
    # sigma with the identity off. The default runs the identity, so the
    # row above perturbs it alone; a base with the identity off (the
    # nominal-growth derivation perturbs pt-v18) carries the identity as
    # the companion, which is the configuration the dial is read on.
    "vix_level_sigma": {"vix_level_identity": 1.0},
    # The loop gain divides the VIX level's dispersion, so it is refused
    # while `vix_level_sigma` is 0.0 -- there is no level to correct -- and
    # the sigma is in turn refused off the identity. Both companions are the
    # DEFAULT's own shipped values, so the row above reads the gain alone on
    # pt-v19 exactly as it did before this entry existed; they only bite on a
    # base that ships the level off, which is the nominal-growth derivation's
    # pt-v18.
    "vix_level_loop_gain": {"vix_level_identity": 1.0,
                            "vix_level_sigma": 0.0181},
    # The anchor reversion pulls the VIX toward the DERIVED identity anchor,
    # which exists only under the identity: `ModelParams::invariants` refuses
    # the pair for the same reason it refuses the excursion switch. The
    # default runs the identity, so the row above reads the dial alone on
    # pt-v19; the companion only bites on a base that ships the identity off.
    "vix_anchor_reversion": {"vix_level_identity": 1.0},
    # The anchor weight blends the read-back with the derived anchor, and
    # both exist only under the identity.
    "vix_anchor_weight": {"vix_level_identity": 1.0},
    # The fear memory decays at its half-life, so the uptake is refused
    # without one; the half-life alone is unread, so both arms are the
    # default's. The memory moves the identity's target, so it is refused
    # without the identity, which the default ships and pt-v18 does not.
    "vix_fear_uptake": {"vix_fear_half_life": 20.0, "vix_level_identity": 1.0},
    # The memory is what the weight pulls against, so it is refused without one.
    # The weight is the default's 0.375 since the fifth composition (it was
    # 0.45, the route-1 cell's, while the default shipped none).
    "vix_anchor_memory": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375},
    # The centre and the level law shape the weight's pull, so each is
    # refused without one; the cap is refused without the level law.
    "vix_anchor_centre": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375},
    "vix_anchor_weight_level": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375},
    "vix_anchor_weight_level_cap": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375,
                                    "vix_anchor_weight_level": 1.0},
    "vix_anchor_weight_level_knee": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375,
                                     "vix_anchor_weight_level": 1.0},
    # ... and the knee at the reference itself, so the probe's VIX is below
    # it and the branch this switch opens is read (see the row).
    "vix_anchor_weight_level_below": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375,
                                      "vix_anchor_weight_level": 1.0,
                                      "vix_anchor_weight_level_knee": 0.0},
    "vix_anchor_weight_level_knee_fixed": {"vix_level_identity": 1.0, "vix_anchor_weight": 0.375,
                                           "vix_anchor_weight_level": 1.0},
    # The return memory's gain is refused without a half-life, and the
    # down share is read only with the memory on (crash-vol-state).
    "market_vol_leverage": {"market_vol_leverage_half_life": 40.0},
    "market_vol_leverage_down": {"market_vol_leverage": 3.0,
                                 "market_vol_leverage_half_life": 40.0},
    "market_vol_leverage_standardise": {"market_vol_leverage": 3.0,
                                        "market_vol_leverage_half_life": 40.0},
    # The fast return memory's gain is refused without its half-life.
    "market_vol_leverage_fast": {"market_vol_leverage_fast_half_life": 5.0},
    "market_vol_leverage_fast_up": {"market_vol_leverage_fast": 2.0,
                                    "market_vol_leverage_fast_half_life": 5.0},
    # The state's share of the day's t scale is read only with the scale on
    # (d1tail).
    "market_day_tail_state_share": {"market_day_tail_df": 7.0},
    # The cycle's expansion multiplier, half-life and VIX powers are read
    # only with its ratio on (bear-dynamics). The stormy-side power is read
    # only while the multiplier is at or over one, so its probe carries an
    # expansion multiplier over one; the calm-side power's probe keeps the
    # derived multiplier, which is under one outside a contraction.
    "market_vol_cycle_expansion": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_half_life": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_relative": {"market_vol_cycle_ratio": 2.0,
                                  "market_vol_cycle_expansion": 1.25},
    "market_vol_cycle_relative_calm": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_cap_relative": {"market_vol_cycle_ratio": 2.0,
                                      "market_vol_cycle_expansion": 2.0},
    # The bearcycle fix's pin switches, the trough's release and the
    # release half-life are read only with the ratio on.
    "market_vol_cycle_pin_neutral": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_pin_phase": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_trough_release": {"market_vol_cycle_ratio": 2.0},
    "market_vol_cycle_release_half_life": {"market_vol_cycle_ratio": 2.0},
    # The rally's release is refused without its scale, and both are read
    # only with the ratio on.
    "market_vol_cycle_recovery_release": {"market_vol_cycle_ratio": 2.0,
                                          "market_vol_cycle_recovery_scale": 0.1},
    "market_vol_cycle_recovery_scale": {"market_vol_cycle_ratio": 2.0},
    # The post-news drift splits the fast absorption profile, so each of its
    # two dials is refused without the profile's half-life (news-speed).
    "news_absorption_drift_share": {"news_absorption_half_life": 0.6},
    "news_absorption_drift_half_life": {"news_absorption_half_life": 0.6,
                                        "news_absorption_drift_share": 0.12},
    # The latent depth's shape dials are refused without the depth, and its
    # refill without both the depth and the shared book (order-book-depth).
    "book_depth_exponent": {"book_depth_coefficient": 0.5},
    "book_depth_reach": {"book_depth_coefficient": 0.5},
    "book_depth_nesting": {"book_depth_coefficient": 0.5},
    "book_refill_half_life": {"book_depth_coefficient": 0.5, "book_shared": 1.0},
    # The shared book goes off in its row, and the refill it would read is
    # refused without it, so the refill is off in both arms: 0.0 against
    # pt-v20's 27, as the depth companions above carry 0.5 against its 0.75.
    "book_shared": {"book_refill_half_life": 0.0},
    # The metaorder memory is refused without its fast half-life, and its
    # slow weight without the slow half-life (sqrt-impact). It also needs
    # the shared book and its depth, which pt-v20 ships and a base before
    # it does not (the earnings derivation sweeps on pt-v18).
    "impact_memory_coefficient": {"impact_memory_half_life": 120.0,
                                  "book_shared": 1.0,
                                  "book_depth_coefficient": 0.75},
    "impact_memory_slow_weight": {"impact_memory_slow_half_life": 15600.0},
    # The excursion reads the VIX's distance above the identity's read-back,
    # so it is refused off the identity; a no-op on the default.
    "market_vol_vix_excursion": {"vix_level_identity": 1.0},
    # Since the fifth composition this exponent is read ABOVE the anchor
    # only, and the probe's VIX stays below it. 0.0 on the calm exponent is
    # the branch that reads this one on both sides (see the row).
    "market_vol_vix_exponent": {"market_vol_vix_exponent_below": 0.0},
    # The dividend's companions are read only with a dividend.
    "dividend_growth_cutoff": {"dividend_payout_share": 1.0},
    "dividend_adjustment_speed": {"dividend_payout_share": 1.0},
    "dividend_yield_ceiling": {"dividend_payout_share": 1.0},
    "dividend_buyback_substitution": {"dividend_payout_share": 1.0},
    # The fixed opening the row's decomposition was measured on, where the
    # probe's first two days are phase-change days (see the row).
    "phase_target_range_draw": {"cycle_stationary_opening": 0.0},
    # The night's t is read under a split, and the calendar needs one; the
    # calendar's sizes are read under the calendar (earnings-gaps).
    "overnight_idio_df": {"overnight_idio_share": 0.2},
    "earnings_surprise_sigma": {"overnight_idio_share": 0.2},
    "earnings_surprise_df": {"overnight_idio_share": 0.2, "earnings_surprise_sigma": 3.0},
    "earnings_session_sigma": {"overnight_idio_share": 0.2, "earnings_surprise_sigma": 3.0},
    "earnings_followthrough_sigma": {"overnight_idio_share": 0.2,
                                     "earnings_surprise_sigma": 3.0},
    "earnings_volume_multiple": {"overnight_idio_share": 0.2, "earnings_surprise_sigma": 3.0},
    "earnings_cycle_report_share": {"overnight_idio_share": 0.2,
                                    "earnings_surprise_sigma": 3.0},
    # The published VIX's premium approaches its cap, so the gain is refused
    # without one; the cap alone is unread, so both arms are the default's.
    # The premium also reads the identity's read-back at the anchor memory's
    # rate, so it is refused without both. They are the default's own shipped
    # values (the memory needs its weight), so on the default only the cap
    # bites; they bite on a base that ships the identity off, which is the
    # nominal-growth derivation's pt-v18.
    "vix_stress_premium": {"vix_stress_premium_cap": 0.25,
                           "vix_level_identity": 1.0,
                           "vix_anchor_weight": 0.375,
                           "vix_anchor_memory": 1.0 / 18.0},
    # The Fed put's stock decays at its half-life, so the gain is refused
    # without one; the half-life alone is unread, so both arms are the
    # default's.
    "fed_put_gain": {"fed_put_half_life": 126.0},
    # The priced path's forecast decays at its half-life, so the pricing is
    # refused without one; the half-life alone is unread.
    "treasury_path_pricing": {"treasury_path_half_life": 63.0},
    # Credit's leverage gap is averaged at its half-life, so the gain is
    # refused without one; the half-life alone is unread, so both arms are
    # the default's.
    "corporate_spread_equity_gain": {"corporate_spread_equity_half_life": 126.0},
    # The cycle's hazard reads the same gap at the same half-life, so it is
    # refused without one.
    "cycle_equity_hazard": {"corporate_spread_equity_half_life": 126.0},
}


@pytest.mark.parametrize("name,value,moves", PERTURBATIONS,
                         ids=[p[0] for p in PERTURBATIONS])
def test_each_settable_parameter_moves_the_market_or_names_why_not(
        name, value, moves):
    """The stale-wheel counterproof, per parameter — and the CRN guard: the
    trajectory moves (or is inert for the documented reason) while the draw
    count NEVER does. A parameter that changed `draws_consumed` would have
    changed the draw schedule, which no preset member may (§5.2)."""
    # Perturb the DEFAULT preset, not a named one: `base` is the default
    # engine, so building the perturbation from any other preset compares
    # a preset change and a parameter change at once and calls the sum a
    # parameter effect. That is what happened at the pt-v3 era boundary --
    # six parameters documented as inert "failed" because the baseline had
    # moved underneath them.
    #
    # The same argument is why the base carries the row's COMPANIONS: a
    # companion that is not the default's value is a second parameter
    # change, and in the perturbed arm alone it would be read as the dial's.
    # Where every companion is the default's own value the base is the
    # default engine bit for bit.
    #
    # PINNED TO pt-v20 BY NAME at 0.10.0, when pt-v21 took the default. Every
    # row and reason below was measured on pt-v20, the default from 0.8.5,
    # and on pt-v21 a hundred and four of the dials are already off zero, so
    # many rows would perturb a dial to the value the base already carries.
    # Re-basing the table on pt-v21 needs new values for those rows and a
    # fresh reading of every reason; until then the table is pt-v20's, which
    # it describes exactly. Was the default engine (`None`).
    companions = COMPANIONS.get(name, {})
    base = market_state(run_market(
        tradefloor.ModelParams.from_preset_unchecked(TABLE_PRESET, **companions)
        if companions else TABLE_PRESET))
    #
    # `from_preset_unchecked`, and this is the case the hatch exists for.
    # EIGHT rows of this table move a dial pt-v19 DERIVES -- the cap off its
    # image, the level exponent off `p - 1`, `garch_beta` off the tape's
    # persistence identity, and the five dials those identities read -- so
    # `from_preset` refuses them, correctly: each is a vector whose cap or
    # memory follows from nothing. This comment and the `168ac8e` merge
    # message both said NINE until 2026-09-18, while enumerating 3 + 5; the
    # enumeration was right and the total was not. MEASURED at 38f2c43 by
    # calling `from_preset` on all 148 rows: garch_alpha, garch_beta,
    # garch_gamma, vix_return_gain, vix_return_exponent, vix_return_clamp,
    # vix_target_shock_cap, vix_return_level_exponent. The ninth would be
    # `vix_level_identity`, which the paragraph below accounts for
    # separately: it is refused on the UNIVERSAL invariant and not on a
    # pt-v19 claim, and carrying its `COMPANIONS` entry it breaks nothing.
    # The count is prose and is asserted nowhere executable -- the only
    # executable figure near it is `params.rs`'s
    # `assert_eq!(claims_of("pt-v19").len(), 3)`, which counts CLAIMS and is
    # correct -- so nothing here re-checks it and a reader should not treat
    # it as checked. What this test reads is not the model, it is whether
    # the dial REACHES the runtime at all, and for that a vector off its
    # identity is exactly the right probe. The waiver is here, in the open,
    # which is what the hatch asks for.
    #
    # The universal invariant is NOT waived and cannot be; the one row that
    # would have tripped it carries its companion dial instead.
    custom = tradefloor.ModelParams.from_preset_unchecked(
        TABLE_PRESET, **{name: value}, **companions)
    assert custom.fingerprint.startswith("custom-")
    perturbed = market_state(run_market(custom))

    # THE MARKET STREAM, for every parameter and with no exemptions. This is
    # the claim the CRN apparatus rests on, and measured across the whole
    # settable surface at 0.7.0 not one dial moves it -- including the four
    # that used to be exempted here, whose draws all land in the economy
    # stream. The exemption existed because the assertion was on the TOTAL;
    # on the stream that matters, nothing needs exempting.
    assert perturbed["draws_market"] == base["draws_market"], (
        f"{name} moved the MARKET draw schedule, which no preset member may")
    # The economy stream is DECLARED rather than exempted, and checked in
    # both directions, so a dial that starts or stops displacing the macro
    # path is a decision rather than a drift.
    moved_economy = perturbed["draws_economy"] != base["draws_economy"]
    assert moved_economy == (name in ECONOMY_STREAM_MOVERS), (
        f"{name}: economy stream moved={moved_economy}, declared="
        f"{name in ECONOMY_STREAM_MOVERS}. A dial reaches this stream by "
        "changing which state-dependent macro draw site fires; add it with "
        "the site it reaches, or find out why it stopped.")
    moved = any(perturbed[k] != base[k] for k in perturbed
                if k not in ("draws", "draws_market", "draws_economy"))
    assert moved == moves, (
        f"{name}={value}: expected moved={moves}, got {moved} — either a "
        "parameter is not wired through, or an inert reason above is stale"
    )


def test_the_slow_variance_component_acts_when_its_three_parts_agree():
    """The other half of the three inert rows above, measured.

    The market factor's variance carries two timescales from pt-v4: a fast
    one tracking the VIX-scaled target and a slow one carrying long-horizon
    clustering. The slow half is off in every shipped preset, and off means
    bit-identical rather than merely small -- the composed update branches
    on a zero weight instead of adding `0.0 * deviation`.

    So all three parts must be present for it to do anything. This is
    what makes the three inert rows above honest rather than a hole an
    optimiser could walk through.
    """
    base = market_state(run_market())
    # From the DEFAULT, so this measures the slow component and not the
    # distance to pt-v3 as well. See the note on CUSTOM below.
    both = tradefloor.ModelParams.from_preset(
        market_vol_slow_gain=0.1, market_vol_slow_weight=0.5)
    assert both.fingerprint.startswith("custom-")
    moved = market_state(run_market(both))
    assert moved["draws"] == base["draws"], "the slow component moved the draw schedule"
    assert any(moved[k] != base[k] for k in moved if k != "draws")


def test_universe_memory_acts_above_the_crisis_threshold():
    """The state that lets a crisis OUTLIVE itself, measured.

    Without it the crisis correlation blend is a lookup on today's VIX:
    the tick VIX falls back under the threshold and the whole
    cross-section decouples in the same tick, so a panic leaves the
    universe exactly as it found it. With it, remembered stress holds the
    blend up while it decays.

    Driven through a scenario that spikes VIX and then lets it fall,
    because that is the only shape in which the difference exists at all
    -- at a flat VIX there is nothing to remember.
    """
    import tradefloor.scenario as sc

    def final_prices(model=None):
        kwargs = {} if model is None else {"model": model}
        shock = sc.Scenario.vix_shock(calm=15.0, peak=45.0, at=3, over=5)
        engine = sc.run_scenario(shock, seed=42, universe=UNIVERSE, days=20,
                                 ticks_per_day=40, **kwargs)
        return struct.unpack("<%dd" % len(engine.tickers),
                             engine.column("price"))

    forgetful = final_prices(tradefloor.ModelParams.from_preset("pt-v3"))
    remembering = final_prices(tradefloor.ModelParams.from_preset(
        "pt-v3", universe_stress_decay=0.97, universe_stress_weight=1.0))
    assert forgetful != remembering, (
        "universe memory changed nothing across a VIX spike and decay; "
        "the state is not reaching the correlation blend"
    )


@pytest.mark.xfail(strict=True, reason=(
    "Four dials the fear-gap era added are declared in natural units, so "
    "their box-edge deviation is 400 to 3600 against a median of 1.0: "
    "market_vol_vix_smooth (0-60 days), vix_jump_scale, vix_jump_intensity "
    "and qe_pe_stock_gain. The finding is REAL -- a search including them "
    "would minimise the regulariser rather than the market, which is what "
    "this test exists to catch -- and nothing shipped is affected, because "
    "it is about the search rather than the engine. Fixing it means either a "
    "scale term in the SS6.3 deviation, which three published certificates "
    "depend on, or hard ranges narrowed to 10, which the atlas already "
    "reasons is past useful for VIX smoothing. That is a search-design "
    "decision, tracked as issue #109. STRICT on purpose: the day it is "
    "fixed this test passes, the strict marker turns that pass into a "
    "failure, and whoever sees it deletes the marker."))
def test_no_parameter_dominates_the_deviation_penalty():
    """A parameter whose box move costs 400x another's is a regulariser bug.

    The search minimises `L_real + lambda * sum_j dev_j^2`, and `deviation()`
    returns a LOG ratio for scale parameters and a RAW difference for bounded
    ones. Classify a level as bounded and the raw difference carries its
    magnitude straight into a squared penalty: `crisis_vix_threshold` ships
    at 25.5, so a move to its box edge read a deviation near 19 -- squared
    372, times a lambda of 10, roughly 3,700 against a realism loss of order
    one.

    The search that hit it spent its entire budget minimising the
    regulariser rather than the market, and nothing said so; the only clue
    was an objective three orders of magnitude larger than the shipped
    preset's. This asserts the penalties stay comparable, so the next
    mis-classified parameter fails here instead.
    """
    import sys, statistics
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "tools" / "calibration"))
    from calibrate import calibration_box, deviation
    from instrumentlib import shipped_values

    ship = shipped_values()
    costs = {}
    for name, value in ship.items():
        lo, hi = calibration_box(name, value)
        # The worse of the two edges: what a search can actually spend.
        worst = max(abs(deviation(name, lo, value)),
                    abs(deviation(name, hi, value))) ** 2
        if worst > 0:
            costs[name] = worst
    assert costs, "no parameter produced a measurable box deviation"
    median = statistics.median(costs.values())
    outliers = {n: c for n, c in costs.items() if c > 100 * median}
    assert not outliers, (
        f"these parameters cost more than 100x the median squared deviation "
        f"at their box edge, so the penalty is about them rather than about "
        f"the model: "
        + ", ".join(f"{n} {c:.1f} vs median {median:.3f}"
                    for n, c in sorted(outliers.items()))
    )


def test_the_horizon_axis_holds_out_seeds_as_well_as_the_horizon():
    """A validation axis that shares the training seeds validates nothing.

    `--holdout-days-seeds` used to default to `TRAIN_SEEDS`, so the
    `holdout_horizon` axis held out the HORIZON and not the paths. Any
    effect that was a property of those thirty seeds passed through it
    unchallenged.

    One did. A candidate was declared shippable on a 13% improvement in the
    504-day loss; measured on four seed blocks the gap read +0.1297 where it
    was found, then -0.0315, +0.0209 and +0.0233 -- reversing sign once and
    five times smaller everywhere else. The discovery sweep and its
    validation both used the training seeds, so re-measuring reproduced the
    same fluctuation exactly and reported it as confirmation.

    Asserted here so the default cannot drift back to something that
    confirms a number instead of testing an effect.
    """
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                           / "tools" / "calibration"))
    import instrumentlib as lib

    train = set(lib.TRAIN_SEEDS)
    confirm = set(lib.CONFIRM_SEEDS)
    assert not (train & confirm), (
        f"the confirmation block shares {sorted(train & confirm)} with the "
        "training seeds; an effect found on those seeds would confirm itself"
    )
    assert len(confirm) == len(train), (
        f"the confirmation block has {len(confirm)} seeds against the "
        f"training set's {len(train)}; it has to DETECT a difference, and "
        "less power than the set that found it cannot"
    )


def test_the_calibration_instrument_knows_every_settable_parameter():
    """A settable parameter with no calibration spec cannot be searched.

    `instrumentlib.PARAM_SPECS` is a THIRD hand-maintained registry of the
    settable surface, after `settable_names` and `carried_read_only_pairs`.
    When the surface grew and this one did not, nineteen parameters became
    silently unsearchable -- every jump parameter, both size curves, the
    volume process and all four crisis levers among them.

    The failure mode was not a warning. It was a `KeyError` inside
    `shipped_values()` that killed a 96-core search one minute after it
    started, on parameters a hand sweep had just shown carried free gains.
    Asserted here rather than left for the next search to rediscover.
    """
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                           / "tools" / "calibration"))
    from instrumentlib import PARAM_SPECS

    settable = set(tradefloor.ModelParams.settable())
    missing = sorted(settable - set(PARAM_SPECS))
    assert not missing, (
        f"settable but with no calibration spec, so no search can reach "
        f"them: {missing}"
    )
    orphaned = sorted(set(PARAM_SPECS) - settable)
    assert not orphaned, (
        f"specs for parameters that are no longer settable: {orphaned}"
    )


def test_the_crisis_threshold_acts_above_itself():
    """Where a crisis STARTS is now a calibration question, not a const.

    `crisis_vix_threshold` gates three mechanisms at once -- the
    sector-to-market correlation blend, the universe stress memory, and the
    economy's crisis premium -- and until pt-v4 it was carried read-only, so
    no search could reach the trigger point of any of them.

    Measured under a VIX shock that crosses both the shipped gate and a
    lowered one, because a probe below the gate cannot tell them apart:
    that is the whole reason this parameter reads inert in the table above.
    """
    import tradefloor.scenario as sc

    def prices(model):
        shock = sc.Scenario.vix_shock(calm=15.0, peak=40.0, at=3, over=6)
        engine = sc.run_scenario(shock, seed=42, universe=UNIVERSE, days=18,
                                 ticks_per_day=40, model=model)
        return struct.unpack("<%dd" % len(engine.tickers),
                             engine.column("price"))

    shipped = prices(tradefloor.ModelParams.from_preset("pt-v3"))
    earlier = prices(tradefloor.ModelParams.from_preset(
        "pt-v3", crisis_vix_threshold=18.0))
    assert shipped != earlier, (
        "lowering the crisis threshold changed nothing across a VIX spike "
        "that crosses both gates; the parameter is not reaching its call "
        "sites"
    )


def test_jumps_move_prices_when_intensity_is_on():
    """The model has no discontinuities without this.

    Prices diffuse; real markets gap. Nothing here ever surprised the market
    unless a caller injected news by hand, so excess kurtosis reads
    5.2 over 504-day windows against real markets' 7.1 to 22.

    Asserted three ways, because "the prices differ" alone would pass on a
    mechanism that merely perturbed the stream: the jump must move prices,
    a market-wide jump must move EVERY name (it is common), and a negative
    mean must push the cross-section DOWN rather than merely around.
    """
    def run(model=None, days=6):
        kwargs = {} if model is None else {"model": model}
        engine = tradefloor.Engine(seed=42, universe=UNIVERSE, **kwargs)
        for _ in range(days):
            engine.open_market()
            engine.run_session(9, 30, 3, 40)
            engine.close_market()
        return struct.unpack("<%dd" % len(engine.tickers), engine.column("price"))

    quiet = run(tradefloor.ModelParams.from_preset("pt-v3"))
    crashing = run(tradefloor.ModelParams.from_preset(
        "pt-v3", jump_intensity_market=1.0, jump_mean_market=-0.06,
        jump_sigma_market=0.01))

    moved = [i for i in range(len(quiet)) if quiet[i] != crashing[i]]
    assert len(moved) == len(quiet), (
        f"a market-wide jump moved {len(moved)} of {len(quiet)} names; it is "
        "common, so it must reach all of them"
    )
    # A negative mean must move the cross-section down on balance, not just
    # scatter it. Median rather than mean, so one name cannot carry it.
    down = sum(1 for i in range(len(quiet)) if crashing[i] < quiet[i])
    assert down > len(quiet) // 2, (
        f"only {down} of {len(quiet)} names fell under a jump with mean "
        "-0.06; the sign is not reaching the price"
    )


def test_jumps_are_inert_at_the_shipped_intensity():
    """Zero intensity must be bit-identical, not merely close.

    The jump draws happen EVERY day whether or not a jump fires -- a
    conditional schedule would make the stream position depend on the
    parameters. They land on their own RNG stream, so the market, economy and
    external streams are untouched and every shipped preset reproduces
    exactly. This is the assertion that guards that claim.
    """
    def prices(model):
        engine = tradefloor.Engine(seed=7, universe=UNIVERSE, model=model)
        engine.open_market()
        engine.run_session(9, 30, 3, 40)
        engine.close_market()
        return struct.unpack("<%dd" % len(engine.tickers), engine.column("price"))

    shipped = prices(tradefloor.ModelParams.from_preset("pt-v3"))
    explicit_zero = prices(tradefloor.ModelParams.from_preset(
        "pt-v3", jump_intensity_market=0.0, jump_intensity_idio=0.0,
        jump_sigma_market=0.0, jump_sigma_idio=0.0, jump_mean_market=0.0))
    assert shipped == explicit_zero


def test_peer_transfer_moves_a_name_the_news_never_named():
    """A company-tagged event must reach that company's sector peers.

    Before pt-v4 it could not: the news dispatch is an if/else-if chain whose
    sector arm requires `company_id is None`, so an earnings beat at one name
    moved exactly that name and nothing else. Sector co-movement existed, but
    only as exogenous shared shocks -- a per-tick sector factor draw and market
    beta -- never as contagion from a member.

    Asserted on a name OTHER than the announcer, because the announcer moves
    identically either way: it is matched by id, before sector is consulted.
    """
    universe = tradefloor.Universe.random(40, seed=3)
    announcer = universe.tickers()[0]

    def prices(model=None):
        kwargs = {} if model is None else {"model": model}
        engine = tradefloor.Engine(seed=42, universe=universe, **kwargs)
        engine.open_market()
        engine.run_session(
            9, 30, 3, 39,
            news=[tradefloor.News(ticker=announcer, price_impact=0.05)],
        )
        engine.close_market()
        return struct.unpack("<%dd" % len(engine.tickers),
                             engine.column("price"))

    isolated = prices(tradefloor.ModelParams.from_preset("pt-v3"))
    transferring = prices(tradefloor.ModelParams.from_preset(
        "pt-v3", news_peer_weight=0.2, news_peer_weight_down=0.5))

    moved = [i for i in range(1, len(isolated))
             if isolated[i] != transferring[i]]
    assert moved, (
        "a company-tagged event reached no other name in the roster; the "
        "information-transfer channel is not wired to the news dispatch"
    )
    assert isolated[0] == transferring[0], (
        "the announcer's own move changed with the peer weight; it must be "
        "matched by id before sector is consulted, so transfer cannot dilute it"
    )


def test_the_conditionally_inert_parameters_act_under_their_conditions():
    """The four flow/news parameters from the table above, shown live under
    the inputs they wait on — so 'inert without input' is measured, not
    assumed."""
    def run_with_inputs(model=None):
        kwargs = {} if model is None else {"model": model}
        engine = tradefloor.Engine(seed=42, universe=UNIVERSE, **kwargs)
        news = [tradefloor.News(sector="technology", price_impact=0.04),
                tradefloor.News(price_impact=0.02)]
        engine.open_market()
        engine.run_session(9, 30, 3, 39, news=news,
                           flow_per_tick={UNIVERSE.tickers()[0]: (200_000.0, 0.0)})
        engine.close_market()
        return market_state(engine)

    base = run_with_inputs()
    for name, value in [("order_flow_coefficient", 80.0),
                        ("informed_flow_fraction", 0.5),
                        ("news_sector_weight", 0.6),
                        ("news_market_weight", 0.4)]:
        # From the DEFAULT, for the reason the note on CUSTOM gives.
        custom = tradefloor.ModelParams.from_preset(**{name: value})
        moved = run_with_inputs(custom)
        assert moved["draws"] == base["draws"], name
        assert moved != base, f"{name} did not act even under its inputs"


def test_a_recomputed_half_life_still_halves_in_its_stated_days():
    fast = tradefloor.ModelParams.from_preset("pt-v1",
                                           mispricing_half_life_days=30.0)
    decayed = 1.0
    for _ in range(30):
        decayed *= fast.mispricing_phi
    assert abs(decayed - 0.5) < 1e-13
    compounded = 1.0
    for _ in range(390):
        compounded *= fast.s_phi_tick
    assert abs(compounded - fast.mispricing_phi) < 1e-12


# -- property 3: the fingerprint cannot lie ---------------------------------

def test_the_fingerprint_is_stable_distinct_and_honestly_shaped():
    a = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    b = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    c = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.13)
    assert a.fingerprint == b.fingerprint
    assert a.fingerprint != c.fingerprint
    assert a.fingerprint.startswith("custom-")
    assert len(a.fingerprint) == len("custom-") + 8
    assert a == b and a != c


def test_a_built_params_cannot_be_mutated():
    params = tradefloor.ModelParams.from_preset("pt-v1")
    with pytest.raises(AttributeError):
        params.garch_alpha = 0.5


def test_unknown_read_only_and_derived_names_are_refused():
    with pytest.raises(tradefloor.ValidationError, match="unknown model parameter"):
        tradefloor.ModelParams.from_preset("pt-v1", garch_alfa=0.1)
    with pytest.raises(tradefloor.ValidationError, match="not yet runtime-settable"):
        tradefloor.ModelParams.from_preset("pt-v1", oil_baseline=80.0)
    with pytest.raises(tradefloor.ValidationError, match="derived"):
        tradefloor.ModelParams.from_preset("pt-v1", mispricing_phi=0.9)
    with pytest.raises(tradefloor.ValidationError, match="finite"):
        tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=float("nan"))
    with pytest.raises(tradefloor.ValidationError, match="unknown model preset"):
        tradefloor.ModelParams.from_preset("pt-v999")
    with pytest.raises(tradefloor.ValidationError, match="model must be"):
        tradefloor.Engine(seed=1, universe=UNIVERSE, model=0.12)


def test_the_dict_round_trips_and_a_foreign_constant_is_refused():
    custom = tradefloor.ModelParams.from_preset("pt-v1", momentum_theta=0.4)
    d = custom.to_dict()
    assert d["name"] == custom.fingerprint
    rebuilt = tradefloor.ModelParams.from_dict(d)
    assert rebuilt == custom and rebuilt.fingerprint == custom.fingerprint

    # A dict claiming a different value for a coefficient this build cannot
    # set describes a model this build cannot run.
    foreign = dict(d)
    foreign["oil_baseline"] = 80.0
    with pytest.raises(tradefloor.ValidationError, match="oil_baseline"):
        tradefloor.ModelParams.from_dict(foreign)


def test_the_engine_reports_the_model_it_runs():
    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    engine = tradefloor.Engine(seed=1, universe=UNIVERSE, model=custom)
    assert engine.model_fingerprint == custom.fingerprint
    assert engine.model == custom
    assert engine.model_params["name"] == custom.fingerprint
    assert engine.model_params["garch_alpha"] == 0.12


def test_model_preset_keeps_its_kat_frozen_shape_and_gains_name():
    legacy = tradefloor.model_preset()
    assert sorted(legacy) == sorted(tradefloor.model_preset("pt-v1"))
    # The KAT hashes every value in this dict; its shape is load-bearing
    # until the next deliberate KAT bump. See the function's docstring.
    assert sorted(legacy) == [
        "crowd_lean_cap", "crowd_momentum_gain", "crowd_valuation_gain",
        "daily_shock_cap", "mispricing_cap", "mispricing_half_life_days",
        "mispricing_phi", "momentum_theta", "name",
    ]
    with pytest.raises(tradefloor.ValidationError, match="unknown model preset"):
        tradefloor.model_preset("pt-v999")


# -- property 4: the fingerprint travels ------------------------------------

def test_a_custom_preset_round_trips_through_a_manifest():
    """The §9 composition: a run under a custom model is captured, travels
    as JSON, and reproduces on the other side — under the recorded
    coefficients, to the recorded digest."""
    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12,
                                             market_factor_sigma=0.018)
    engine = run_market(custom)
    manifest = tradefloor.RunManifest.of(engine, seed=42, universe=UNIVERSE)
    assert manifest.fingerprints["model"] == custom.fingerprint
    assert manifest.model["name"] == custom.fingerprint

    loaded = tradefloor.RunManifest.from_json(manifest.to_json())
    rebuilt = loaded.reproduce()
    assert rebuilt.model_fingerprint == custom.fingerprint
    assert market_state(rebuilt) == market_state(engine)


def test_a_default_manifest_still_reproduces_and_names_its_preset():
    engine = run_market()
    manifest = tradefloor.RunManifest.of(engine, seed=42, universe=UNIVERSE)
    assert manifest.fingerprints["model"] == DEFAULT
    rebuilt = tradefloor.RunManifest.from_json(manifest.to_json()).reproduce()
    assert rebuilt.model_fingerprint == DEFAULT
    assert market_state(rebuilt) == market_state(engine)


def test_a_tampered_custom_model_dict_is_refused_before_replay():
    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    manifest = tradefloor.RunManifest.of(run_market(custom), seed=42,
                                      universe=UNIVERSE)
    payload = json.loads(manifest.to_json())
    payload["written_by"]["model"]["garch_alpha"] = 0.19
    with pytest.raises(tradefloor.ValidationError, match="no longer"):
        tradefloor.RunManifest.from_json(json.dumps(payload)).reproduce()


def test_a_checkpoint_of_a_custom_run_resumes_under_that_model():
    custom = tradefloor.ModelParams.from_preset("pt-v1", momentum_theta=0.4)
    engine = run_market(custom)
    mark = tradefloor.Checkpoint.of(engine, universe=UNIVERSE, seed=42)
    resumed = tradefloor.Checkpoint.from_json(mark.to_json()).resume()
    assert resumed.model_fingerprint == custom.fingerprint
    assert market_state(resumed) == market_state(engine)


def test_a_fork_of_a_custom_run_prices_under_the_parents_model():
    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    parent = run_market(custom, days=2)
    child = tradefloor.branch(parent, 1, universe=UNIVERSE, seed=42)[0]
    assert child.model_fingerprint == custom.fingerprint
    # One more day each: identical futures, which only holds if the child
    # runs the parent's coefficients. Columns only — `draws_consumed` is a
    # per-engine diagnostic counter, and a fork deliberately counts its own
    # draws from zero rather than inheriting the parent's total.
    for engine in (parent, child):
        engine.open_market()
        engine.run_session(9, 30, 3, 78)
        engine.close_market()
    parent_state = market_state(parent)
    child_state = market_state(child)
    del parent_state["draws"], child_state["draws"]
    assert child_state == parent_state


def test_the_scorecard_carries_the_model_fingerprint():
    class Idle:
        def act(self, obs):
            return {}

    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_alpha=0.12)
    small = tradefloor.Universe.random(4, seed=5)
    default = tradefloor.evaluate({"idle": Idle()}, seed=9, universe=small,
                               days=1, steps_per_day=2, ticks_per_step=10)
    assert default["idle"].model_fingerprint == DEFAULT
    scored = tradefloor.evaluate({"idle": Idle()}, seed=9, universe=small,
                              days=1, steps_per_day=2, ticks_per_step=10,
                              model=custom)
    assert scored["idle"].model_fingerprint == custom.fingerprint
    assert scored["idle"].as_dict()["model_fingerprint"] == custom.fingerprint


def test_replay_accepts_the_model_and_reproduces_the_custom_run():
    custom = tradefloor.ModelParams.from_preset("pt-v1", garch_beta=0.7)
    engine = run_market(custom)
    replayed = tradefloor.replay(engine.order_log, seed=42, universe=UNIVERSE,
                              model=custom)
    assert market_state(replayed) == market_state(engine)
    # And WITHOUT the model it replays the default market instead — the
    # reason the manifest must carry the coefficients.
    wrong = tradefloor.replay(engine.order_log, seed=42, universe=UNIVERSE)
    assert market_state(wrong) != market_state(engine)


# -- property 5: every runner passes the model through ----------------------
#
# Phase 1 threaded `model=` into Engine, evaluate, replay, Checkpoint and
# fork, and named the rest as follow-ups. These tests close the list. The
# failure mode they guard against is specific and silent: a caller who
# built a custom ModelParams and handed it to a runner that ignored it
# would get the shipped market back, labelled with their intent — a wrong
# answer that looks right. Every runner must therefore (a) run the model,
# shown by the trajectory moving against the default, and (b) say so,
# wherever its result carries provenance at all.

#: One perturbation, shared by the whole section. market_factor_sigma is
#: the loudest single lever (it scales the shared component of every
#: return), so any runner that quietly dropped the model fails fast.
#: Perturbed from the DEFAULT, not from pt-v1. The CRN guard below compares
#: this against a default run, and building it from a named preset compares
#: a preset change and a parameter change at once -- the mistake the note on
#: `test_each_settable_parameter_moves_the_market_or_names_why_not` sets out.
#: It was invisible until 0.7.0, when the default gained a construction
#: burn-in that pt-v1 does not run and the two arms' draw counts parted by
#: exactly the burn-in.
CUSTOM = tradefloor.ModelParams.from_preset(market_factor_sigma=0.03)

SMALL = tradefloor.Universe.random(6, seed=2)


class _Idle:
    def act(self, obs):
        return {}


class _BuyFirst:
    def __init__(self):
        self.done = False

    def act(self, obs):
        if self.done:
            return {}
        self.done = True
        ticker = obs.tickers[0]
        return {ticker: 0.01 * obs.avg_volume(ticker)}


def test_facts_measure_runs_the_model_and_names_it():
    """The seam the calibration search evaluates through: the panel at a
    candidate vector is measure(model=candidate), and the row it returns
    names the vector it measured."""
    kwargs = dict(seed=1, universe=SMALL, days=35)
    default = tradefloor.facts.measure(**kwargs)
    custom = tradefloor.facts.measure(**kwargs, model=CUSTOM)
    assert default["model_fingerprint"] == DEFAULT
    assert custom["model_fingerprint"] == CUSTOM.fingerprint
    # The statistics were measured on the custom market, not merely
    # relabelled: tripling the factor sigma moves pooled volatility.
    assert custom["annualised_vol_pct"] != default["annualised_vol_pct"]
    # And the shipped default is untouched by the parameter existing.
    assert tradefloor.facts.measure(**kwargs, model=DEFAULT) == default


def test_tca_analyse_runs_the_model_in_both_worlds():
    kwargs = dict(seed=5, universe=SMALL, days=1, steps_per_day=2,
                  ticks_per_step=10)
    default = tradefloor.tca.analyse(_BuyFirst(), **kwargs)
    custom = tradefloor.tca.analyse(_BuyFirst(), **kwargs, model=CUSTOM)
    assert default.model_fingerprint == DEFAULT
    assert custom.model_fingerprint == CUSTOM.fingerprint
    assert custom.as_dict()["model_fingerprint"] == CUSTOM.fingerprint
    # The custom model is a different market...
    assert custom.baseline_final != default.baseline_final
    # ...but BOTH of its worlds ran it, so the counterfactual is still
    # clean. This read "on one day nothing untraded can move under any
    # model" and asserted it unpinned while pt-v20 was the default. On
    # pt-v21 the close's macro step, which the trade's index move reaches,
    # re-marks the untouched names by about 0.003 bp here, the channel
    # `Execution.untouched_moved` documents; with the VIX and the corporate
    # yield pinned, as that docstring says, nothing untraded moves.
    pinned = tradefloor.Scenario().hold(vix=15.0, corporate_bond_yield=0.055)
    assert tradefloor.tca.analyse(_BuyFirst(), **kwargs, model=CUSTOM,
                                  scenario=pinned).untouched_moved() == []


def test_run_scenario_and_compare_run_the_model():
    scenario = tradefloor.Scenario(label="flat").hold(vix=15.0)
    kwargs = dict(seed=3, universe=SMALL, days=1, ticks_per_day=30)
    default = tradefloor.run_scenario(scenario, **kwargs)
    custom = tradefloor.run_scenario(scenario, **kwargs, model=CUSTOM)
    assert default.model_fingerprint == DEFAULT
    assert custom.model_fingerprint == CUSTOM.fingerprint
    assert custom.prices() != default.prices()

    from tradefloor.scenario import compare

    result = compare(
        tradefloor.Scenario.vix_shock(calm=15.0, peak=45.0, at=0, over=2),
        seed=3, universe=SMALL, days=3, model=CUSTOM)
    assert result["model_fingerprint"] == CUSTOM.fingerprint
    # The membership rule holds through the runner: a model changes what
    # the draws are multiplied into, never the schedule, so the comparison
    # stays exact under a custom model too.
    assert result["exact"] is True


def _direct(seed, model=None):
    """`run_many`'s own loop, run in this process, for one seed.

    Same construction and the same single session the runner performs, so its
    `draws_consumed` is the runner's row to the draw -- asserted below rather
    than assumed.
    """
    kwargs = {} if model is None else {"model": model}
    engine = tradefloor.Engine(seed=seed, universe=SMALL, **kwargs)
    engine.open_market()
    engine.run_session(9, 30, 3, 30)
    engine.close_market()
    return engine


def test_run_many_runs_the_model_and_stamps_every_row():
    kwargs = dict(universe=SMALL, days=1, ticks=30, collect="summary")
    default = tradefloor.run_many([1, 2], **kwargs)
    custom = tradefloor.run_many([1, 2], **kwargs, model=CUSTOM)
    for row in default:
        assert row["model_fingerprint"] == DEFAULT
    for before, after in zip(default, custom):
        assert after["model_fingerprint"] == CUSTOM.fingerprint
        assert after["prices"] != before["prices"]

    # The CRN guard, through the runner -- and PER STREAM, for the reason
    # `market_state` at the top of this file gives at length. The summary row
    # carries only the TOTAL, and the total mixes the market schedule, which
    # no preset member may move, with the 755-day burn-in's economy draws,
    # which a model that changes the macro path legitimately does move. Under
    # `vix_level_identity` a variance dial IS a macro dial: CUSTOM's
    # `market_factor_sigma` at 0.03 reaches the derived anchor through the
    # index's unconditional variance and takes it from 20.21 to 42.56, the
    # burn-in's VIX with it, and three more state-dependent macro draw sites
    # therefore fire. Measured: 9098/9099 against 9101, entirely in the
    # economy stream. This test read the total until 0.8.0 and asserted the
    # market claim on a number that had stopped being it; `market_state` was
    # given the same correction at 0.7.0 and the runner did not inherit it.
    #
    # The row has no per-stream field, so the comparison runs on engines
    # built the way the runner builds them -- checked against the runner's
    # own rows first, so this measures the runner rather than replacing it.
    for seed, before, after in zip([1, 2], default, custom):
        plain, perturbed = _direct(seed), _direct(seed, CUSTOM)
        assert plain.draws_consumed == before["draws_consumed"], (
            "the in-process loop stopped reproducing the runner's row, so "
            "the stream comparison below is no longer about run_many")
        assert perturbed.draws_consumed == after["draws_consumed"]
        assert (dict(perturbed.draws_by_stream())["market"]
                == dict(plain.draws_by_stream())["market"]), (
            "the model moved the MARKET draw schedule, which no preset "
            "member may")

    # The model survives the crossing into worker threads.
    threaded = tradefloor.run_many([1, 2], **kwargs, model=CUSTOM, workers=2)
    assert [r["prices"] for r in threaded] == [r["prices"] for r in custom]


def test_sweep_runs_the_model():
    import pyarrow as pa

    def closes(model=None):
        ((_, table),) = tradefloor.sweep([9], universe=SMALL, days=1,
                                      ticks_per_day=30, model=model)
        return pa.table(table).to_pydict()["close"]

    assert closes(CUSTOM) != closes()


def test_flow_impact_runs_the_model_in_both_worlds():
    flow = {SMALL[0].ticker: (50_000.0, 0.0)}
    kwargs = dict(seed=4, universe=SMALL, order_flow=flow, ticks=30)
    default = tradefloor.flow_impact(**kwargs)
    custom = tradefloor.flow_impact(**kwargs, model=CUSTOM)
    assert custom.baseline != default.baseline
    # One day, both worlds under the one model: nothing untraded moves,
    # where the close writes no price. CUSTOM is pt-v20, whose close
    # re-marks every name to the macro step the flow moved through the
    # index return (`macro_publication_repricing`), so the untraded names
    # end the day apart by their re-marks; with the re-mark off they do not.
    # tests/test_flow_impact.py measures the channel.
    quiet = tradefloor.ModelParams.from_preset(
        market_factor_sigma=0.03, macro_publication_repricing=0.0)
    assert tradefloor.flow_impact(
        **kwargs, model=quiet).untouched_moved() == []


def test_the_gym_env_runs_the_model_and_reports_it_at_reset():
    numpy = pytest.importorskip("numpy")
    from tradefloor.gym import TradingEnv

    kwargs = dict(universe=SMALL, seed=6, days=1, steps_per_day=1,
                  ticks_per_step=10)
    default = TradingEnv(**kwargs)
    _, info = default.reset()
    assert info["model_fingerprint"] == DEFAULT
    custom = TradingEnv(**kwargs, model=CUSTOM)
    _, info = custom.reset()
    assert info["model_fingerprint"] == CUSTOM.fingerprint
    assert custom.engine.model_fingerprint == CUSTOM.fingerprint
    hold = numpy.zeros(len(SMALL))
    obs_default = default.step(hold)[0]
    obs_custom = custom.step(hold)[0]
    # Same seed, different coefficients: the episode is a different market.
    assert not numpy.array_equal(obs_default, obs_custom)


def test_rank_runs_the_model_and_the_ranking_records_it():
    kwargs = dict(seeds=[1], universe=SMALL, days=1, steps_per_day=1,
                  ticks_per_step=10)
    default = tradefloor.rank(lambda: {"idle": _Idle()}, **kwargs)
    assert default.model_fingerprint == DEFAULT
    ranking = tradefloor.rank(lambda: {"idle": _Idle()}, **kwargs, model=CUSTOM)
    assert ranking.model_fingerprint == CUSTOM.fingerprint
    assert ranking.as_dict()["model_fingerprint"] == CUSTOM.fingerprint
    assert CUSTOM.fingerprint in ranking.report()


def test_a_state_snapshot_refuses_to_restore_across_models():
    """The low-level fork path, guarded like the high-level ones. branch()
    builds its engines from the parent's own model, but state_snapshot /
    restore_state are public, and a custom run's state restored onto a
    default-built engine would continue under pt-v1 with no symptom."""
    parent = tradefloor.Engine(seed=11, universe=SMALL, model=CUSTOM)
    parent.open_market()
    parent.run_session(9, 30, 3, 20)
    snapshot = parent.state_snapshot()
    assert snapshot["model_fingerprint"] == CUSTOM.fingerprint

    imposter = tradefloor.Engine(seed=11, universe=SMALL)
    with pytest.raises(tradefloor.ValidationError, match="across models"):
        imposter.restore_state(snapshot)

    # A snapshot without the fingerprint is refused by name rather than
    # trusted: every snapshot since 0.5 carries one, so a dict without it
    # was edited, and the check it exists for cannot be made.
    del snapshot["model_fingerprint"]
    twin = tradefloor.Engine(seed=11, universe=SMALL, model=CUSTOM)
    with pytest.raises(tradefloor.ValidationError, match="model_fingerprint"):
        twin.restore_state(snapshot)


def test_an_engine_batch_member_is_the_standalone_custom_engine():
    seeds = [7, 8]
    b = tradefloor.EngineBatch(seeds=seeds, universe=SMALL, model=CUSTOM)
    assert b.model_fingerprint == CUSTOM.fingerprint
    assert b.model == CUSTOM
    b.open_market()
    b.run_session(9, 30, 3, 30)
    rows = struct.unpack("<%dd" % (len(seeds) * len(SMALL)), b.prices())
    for i, seed in enumerate(seeds):
        alone = tradefloor.Engine(seed=seed, universe=SMALL, model=CUSTOM)
        alone.open_market()
        alone.run_session(9, 30, 3, 30)
        expected = struct.unpack("<%dd" % len(SMALL), alone.prices())
        assert rows[i * len(SMALL):(i + 1) * len(SMALL)] == expected, seed

    assert tradefloor.EngineBatch(seeds=seeds,
                               universe=SMALL).model_fingerprint == DEFAULT
    with pytest.raises(tradefloor.ValidationError, match="model must be"):
        tradefloor.EngineBatch(seeds=seeds, universe=SMALL, model=0.12)
