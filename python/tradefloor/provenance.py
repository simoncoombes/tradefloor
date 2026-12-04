"""Where every shipped dial value came from, as data rather than as prose.

# The defect this exists for

A dial whose justification is another mechanism's defect is indistinguishable,
at read time, from a dial derived off an identity. Both are a float in a
constructor with a paragraph beside it. One is a model; the other is a
compensator holding two errors in balance, and it stops working the moment
either error is fixed.

Four of those were found in one day: fear dials cancelling each other while
the channel they gate measures 0.64x-0.87x of real; a volatility floor that
deletes sector differentiation with a second dial to route it back in; a gain
recorded as "derived" that was the one point where two errors cancelled; and
an offset recorded as converged by a field named `converged_offset` whose
tolerance never fired.

The common cause is none of those values. **Nothing in the repository
required a dial to carry its derivation**, so no reader and no test could tell
the two kinds apart. This module is that requirement.

# The three kinds, and why `undetermined` passes

`derived`     an identity. Carries the algebra and, for each term, the line
              it is read from. `oil_supply_response = 1.0` is the value at
              which inventory is driftless: a stationarity condition, not a
              matter of degree.
`measured`    a tape or corpus figure. Carries the source, the date, the
              script, and a RESIDUAL OR STANDARD ERROR. An entry without one
              is refused at the schema level, because a figure shipped
              without an error bar is a chosen constant with more decimal
              places.
`undetermined` nobody knows. Carries what it would take to find out.

`undetermined` is a first-class PASSING state on purpose. If the only way to
go green is to claim a derivation, people will claim derivations, and a
claimed derivation is worse than an admitted gap: it is the same defect with
a paragraph in front of it.

# What a solve may claim

Where a value comes from a solve, the entry records the tolerance and whether
it was met. **A solve that did not converge produces NO entry** -- not a last
iterate under a name that asserts convergence. `converged_offset` is why: a
field name asserted a condition nothing checked, and the value it carried was
read as settled for hours.

# Scope

`REQUIRED_PRESETS` are the presets whose vectors a user actually runs: the
shipped default and any candidate for it. A dial needs an entry where one of
those sets it to something other than `BASELINE`'s value -- that is the set of
choices the project has made, as against the baseline it measures everything
from.

`UNPROVENANCED` is the committed list of those dials with no entry yet. It is
asserted as a SET in both directions, so a dial cannot be added without a
decision and provenance cannot be written without the list shrinking. The
list is the actual state of the shipped preset, and until 2026-09-05 nobody
had written it down.

# The hole a frozen baseline leaves, and `POST_BASELINE`

`pt-v1` is frozen and bit-reproducing, so a dial added to `ModelParams`
afterwards carries in `pt-v1` **whatever default its own author gave it**.
"Differs from `pt-v1`" then cannot see that value at all, however chosen it
is. The first version of this module said so about `garch_omega`: 2e-06 in
every preset, 18.4x short of its own identity, and out of scope because
nobody moved it.

That was a footnote while the dials it hid were old. It is not one now.
`vix_variance_premium` ships 0.252 in `pt-v1` because the dial did not exist
when `pt-v1` was written; the number is this era's measurement, and the
audit was blind to it.

**Name the failure for what it is: a guard reporting green because its
subject moved out of its scope.** Every test here passed on 2026-09-06 with
a tape measurement, an exponent whose shipped value is not the measured one,
and a live per-name floor all outside the question being asked -- and the
suite could not have said so, because the completeness assertion is over
`required_dials()` and `required_dials()` was the thing that had shrunk. A
green run meant "everything in scope is accounted for", and scope was
silently the wrong set. The lesson generalises past this module: when a
scope is computed rather than declared, ask what has left it since the
computation was written.

`POST_BASELINE` names such dials and puts them in scope at the value each
required preset actually ships, so an entry still goes stale the moment one
of them moves.

# The partition, which is what actually closes the crack

An entry table and a declared list still leave the question "what is in
scope" answered by a computation, and a computation can quietly stop
covering things. So the settable surface is asserted as a PARTITION:
**every settable dial is in exactly one of `moved_dials()`,
`POST_BASELINE`, or `OUT_OF_SCOPE`**, and a dial in none of them fails the
suite. A dial added tomorrow lands in none. That is the deliverable; the
classifications are what it costs.

# Which surface, and why `settable()` and not `to_dict()`

`ModelParams.to_dict()` returns 158 names and `ModelParams.settable()`
returns 129. **The partition is over the 129**, because the question is
"what did somebody choose" and the other 29 cannot be chosen: fifteen are
module constants exposed read-only through the by-name getter
(`inflation_target`, `phillips_curve_coeff`, `fiscal_multiplier` and so
on), twelve are the sector table's per-sector sigmas read through a
`strip_prefix` branch, and two -- `mispricing_phi` and `s_phi_tick` -- are
struct fields DERIVED from `mispricing_half_life_days` whose setter refuses
them by name. Every dial already in scope is inside the 129, so nothing was
lost by choosing it.

Those 29 are not thereby blessed. Fifteen of them are hardcoded numbers
somebody picked, and "no preset can move it" is a statement about the API,
not about the number. They are a different surface with a different
question, and this module does not pretend to ask it.

# What `OUT_OF_SCOPE` may and may not mean

It means **this dial cannot be a choice that needs justifying** -- it is
inert at the shipped value, or unread because a partner dial gates it. Each
entry names the gate, because "the docstring says it is bit-identical" is
the kind of evidence this module exists to distrust:
`market_beta_down_asym`'s docstring says 0.0 is what every preset ships and
both required presets ship 0.025.

**"Never read" is not an available reason, and the reason it is not is a
mistake made here.** `price_breaker_fraction` was classified dead because
nothing outside `params.rs` mentions it. It is not dead: its setter derives
`breaker_up` and `breaker_down` from it (`params.rs:4022`), the engine reads
those, and `the_breaker_band_is_derived_once_at_construction` pins the
behaviour. **A dial can reach the engine under another name**, so searching
for its own name in the consumer measures the wrong thing, and a negative
result from the wrong instrument is not evidence.

Two routes were then audited across all 129 settable dials rather than
argued about. Setter arms that write a field other than their own: exactly
**two**, `mispricing_half_life_days` and `price_breaker_fraction`, and
`tests/test_dial_provenance.py` pins that pair and refuses to let either be
declared out of scope. Dials copied into a differently named field at a
struct literal: **none**. So every other out-of-scope reason rests on a
gate that was read, not on a name that was searched for.

It does **not** mean "nobody has looked". A dial that is LIVE at its
shipped value and that no preset moves is a chosen constant, and it belongs
in `POST_BASELINE` with no entry -- which is to say in `UNPROVENANCED`,
whose whole purpose is to record an admitted gap. Filing a live constant
under out-of-scope would hide it, and hiding it is the failure this
partition was built to end.
"""

from __future__ import annotations

from typing import Any

from ._core import ModelParams, ValidationError

#: The preset every choice is measured against. pt-v1 is the baseline the
#: seed sds are frozen at and the preset the others were built from, so a
#: difference from it is a decision somebody took.
BASELINE = "pt-v1"

#: The presets whose dials must carry provenance: what ships, and what is
#: proposed to ship. A preset nobody runs is history, and history is not
#: made better by demanding derivations for it now. pt-v19 is the one
#: proposed to ship: composed 2026-09-10, recomposed 2026-09-20 on the
#: factorial (the market variance family and the idio jumps back to pt-v18),
#: and composed a fifth time on 2026-09-23 with twenty-three dials, the
#: design programme's candidate LMN-Q25A375. Fifteen of those dials left
#: OUT_OF_SCOPE and three left POST_BASELINE for entries below, and
#: `market_vol_vix_excursion` went the other way, back to pt-v1's 0.0.
#:
#: pt-v21, the default from 0.10.0, joined on 2026-10-05 with an entry for
#: each of the dials it moves off pt-v1.
#:
#: pt-v22 joined on 2026-10-27, before its grade, with an entry for each of
#: the dials it moves off pt-v1; its values come from the arm in
#: tools/presets/arms/pt-v22.txt.
REQUIRED_PRESETS = ("pt-v16", "pt-v18", "pt-v19", "pt-v20", "pt-v21", "pt-v22", "pt-v23")

KINDS = ("derived", "measured", "undetermined")

#: Fields each kind must carry. `value` and `presets` are required of every
#: entry: an entry that does not say WHICH value it justifies goes stale
#: silently when the dial moves, which is how pt-v18's published level
#: figures survived a coefficient change.
REQUIRED_FIELDS = {
    "derived": ("identity", "terms", "source"),
    "measured": ("source", "date", "script"),
    "undetermined": ("what_would_determine_it",),
}

#: A `measured` entry must carry at least one of these. See the module note:
#: an exponent shipped without an error bar is a chosen constant with more
#: decimal places.
MEASURED_ERROR_FIELDS = ("residual", "standard_error")

#: Dials in scope that no required preset moves, because the BASELINE
#: PREDATES THEM. See the module note: `pt-v1` is frozen, so the value it
#: carries for a dial added later is that dial author's default and not a
#: choice `pt-v1` made, and the difference-from-baseline rule is blind to it.
#:
#: Each entry says why the dial is here. Membership is asserted in
#: `tests/test_dial_provenance.py`: every name is a real dial, and a name a
#: required preset DOES move is refused, because that dial is already in
#: scope under the rule above and listing it here as well would hide that
#: somebody chose it.
#:
#: PARTIAL, ON PURPOSE, and the module note says how to derive the whole
#: set. These four are the dials pt-v19's charter, in the project's
#: unpublished design notes, names in its ledger that the
#: difference-from-baseline rule cannot reach.
#: `vix_level_identity` was the fifth until pt-v19 moved it to 1.0 on
#: 2026-09-10; it is in scope under the difference rule now and has its
#: entry in `DIAL_PROVENANCE`, which is the transition this list exists
#: to make visible rather than absorb. The same transition, three at once,
#: on 2026-09-23: `cycle_stationary_opening`,
#: `macro_calendar_days_per_year` and `macro_compound_days_per_year` left
#: when pt-v19's fifth composition moved all three off pt-v1.
POST_BASELINE = {
    "earnings_cycle_sigma":
        "added for pt-v20 (2026-09-24) with the aggregate earnings cycle: "
        "the level's own daily noise. Unread while `earnings_cycle_depth` "
        "is 0.0, as it ships through pt-v19; LIVE on pt-v20, where 0.0 is "
        "a choice (the phase path alone)",
    "jump_idio_vix_decoupled":
        "added at 0.8.0 for the idiosyncratic arrival rate under the "
        "identity; pt-v19 carried 1.0 from 2026-09-14 until the 2026-09-20 "
        "recomposition and every shipped preset leaves it at 0.0. LIVE on "
        "its own at 1.0 (test_model_params measures it moving the market "
        "with `jump_idio_excitation` at 0.0), so it is a choice at 0.0 and "
        "not an inert partner",
    "vix_variance_premium":
        "the measured variance risk premium. Read only while "
        "`vix_level_identity` is non-zero, so no preset has had to move it "
        "-- and 0.252 is a measurement, which is exactly the kind of number "
        "that must not be invisible because it arrived as a default",
    "garch_vix_exponent":
        "the exponent on the VIX ratio in a name's variance reference, "
        "which replaced an inline literal 2.0 at the value the literal "
        "carried. Read on the shipped path -- `garch_vix_coupling` is "
        "0.14219611 on pt-v16 onward, so `market/daily.rs` evaluates the "
        "reference every close of every name -- and it is the SHAPE of the "
        "one channel that carries a regime into a name's variance as a "
        "level rather than as a shock, so it is a live constant no preset "
        "has ever chosen",
    "idio_sigma_floor":
        "the per-name sigma floor, which replaced an inline literal at the "
        "value the literal carried. Ships at 1e-4 in every preset and binds "
        "on 61 to 90 per cent of name-days in nine of twelve sectors, so it "
        "is a live constraint that no preset has ever chosen",

    # ---- live at the shipped value and moved by no preset -------------
    # Everything below entered scope with the partition. Each one is READ
    # on the shipped path -- the read site is named -- and sits at a value
    # `pt-v1` carries because the dial did not exist when `pt-v1` was
    # written. That is a chosen constant by the charter's definition, so it
    # is in scope and it is in `UNPROVENANCED` until somebody derives or
    # measures it. None of them is being called wrong here; they are being
    # called unaccounted for, which they are.
    "garch_omega":
        "THE ONE WITH A MEASURED CONSEQUENCE. 2e-06 in every preset, read "
        "at rust/src/market/garch.rs:348. At pt-v16's persistence 0.836415 "
        "the steady-state idiosyncratic variance is 1.2226e-05, sigma "
        "0.00350, against `idio_sigma_floor`'s variance 1e-4, sigma "
        "0.01000 -- so the floor sits 8.2x ABOVE the process fixed point "
        "and the tick draws with the FLOOR for every sector, which is why "
        "the sector table's 0.008 to 0.025 spread does not reach the "
        "running model. Charter 2.6. Its partner "
        "`garch_omega_sector_scaled` ships 0.0 and is inert by branch, so "
        "the identity that would derive this value is not on the shipped "
        "path",
    "crash_amplifier_slope":
        "0.2, read at market/factors.rs:552 whenever the shock clears the "
        "threshold",
    "crash_amplifier_threshold":
        "2.0 baseline sigmas, the branch condition at market/factors.rs:551",
    "crisis_blend_ramp":
        "1.4, the divisor of the crisis spike at market/tick.rs:768",
    "crowd_lean_cap":
        "0.02, the clamp on the crowd's daily shock at mispricing.rs:178. "
        "Its own docstring calls it a guard; it is a guard with a number",
    "crowd_momentum_gain":
        "0.02, read at mispricing.rs:177",
    "crowd_valuation_gain":
        "0.006, read at mispricing.rs:177",
    "garch_ceiling_multiple":
        "5.0, the per-name variance ceiling at market/garch.rs:190. Its "
        "docstring says it was searched under bounds and measured as "
        "BINDING on clustering, so it is not a dormant guard",
    "garch_floor_multiple":
        "0.25, the per-name variance floor at market/garch.rs:191",
    "inflation_ceiling":
        "6.0 per cent, the clamp at economy/daily.rs:641. Its docstring "
        "records the series sitting ON this clamp once the reversion is "
        "loosened, against a real 9.0 in June 2022",
    "inflation_floor":
        "-1.0 per cent, the clamp at economy/daily.rs:640",
    "inflation_reversion":
        "0.55 of the gap per month, read at economy/daily.rs:577. The "
        "docstring records it as the hard-coded value promoted to a dial "
        "and names the miss it produces: monthly acf1 0.936 against a real "
        "0.978",
    "informed_flow_fraction":
        "0.35, the permanent share of order-flow impact at "
        "market/factors.rs:422",
    "market_vol_floor_multiple":
        "0.05, the market factor's variance floor at "
        "market/factor_vol.rs:363",
    "mispricing_cap":
        "0.9, the bound on |s| at market/tick.rs:1338",
    "mispricing_half_life_days":
        "60.0 trading days, and the one settable knob for the decay: it "
        "recomputes `mispricing_phi` and `s_phi_tick`, which the setter "
        "refuses directly",
    "news_market_weight":
        "0.3, read at market/factors.rs:408",
    "news_sector_weight":
        "0.5, read at market/factors.rs:406",
    "usd_crisis_vix_threshold":
        "25.5, the safe-haven gate at economy/daily.rs:983. A SEPARATE "
        "dial from `crisis_vix_threshold`, which the required presets move "
        "to 30.88325108, so the two gates have silently diverged",
    "volume_move_floor":
        "0.6, one of four tick-engine literals promoted to dials in 0.3.0 "
        "at the values they already had",
    "volume_move_noise":
        "0.2, promoted with it",
    "price_breaker_fraction":
        "0.25, the circuit-breaker half-band. LIVE, and it was briefly "
        "recorded here as dead: nothing outside params.rs names it, but "
        "the setter derives `breaker_up` and `breaker_down` from it "
        "(params.rs:4022) and the engine reads those, which "
        "`the_breaker_band_is_derived_once_at_construction` pins. The "
        "shipped value is the module constant "
        "`tick::PRICE_BREAKER_FRACTION` and no preset moves it",
}

#: Presets that RETURN a moved dial to the baseline value, on purpose and on
#: a measurement. Declared, because the difference rule is blind to a
#: return: the dial is in scope through the preset that moved it, and the
#: preset that moved it back reads as "leaves it at the pt-v1 value" -- the
#: one thing an entry is refused for claiming. Each name here puts that
#: preset in scope for the dial at the baseline value, so its entry can
#: record what was measured. `audit()` refuses a declaration whose preset
#: does not ship the baseline for the dial, or whose dial nobody moves.
RETURNED_TO_BASELINE = {
    "vix_decay_ratio": {
        "pt-v19": "pt-v16 moved it 1.0 -> 0.6 without provenance; pt-v19 "
                  "returns it to 1.0 as one of the four dials measured at "
                  "120 seeds against pt-v18, whose 0.6 is the paired control "
                  "(DIAL_PROVENANCE entry)",
        "pt-v20": "inherits pt-v19's return to 1.0 unchanged",
    },
}

#: Settable dials that cannot be a choice needing justification, and why.
#:
#: NOT "nobody has looked" -- that is what `UNPROVENANCED` is for. An entry
#: here claims the dial is INERT at the value every preset ships, or unread
#: because a partner gates it, or not read at all, and it names the gate so
#: the claim can be checked. Every reason below was read off the engine
#: rather than off the dial's own docstring, because a docstring is exactly
#: the evidence this module distrusts.
#:
#: A dial whose gate is another dial is only inert while that partner sits
#: where it sits. Move the partner and this entry becomes false -- which is
#: why each one names the partner rather than saying "inert".
OUT_OF_SCOPE = {
    # v23 step 3's switch (2026-11-28), inert on every shipped preset.
    "pinned_vix_variance_map":
        "inert at 0.0: a forced close on a pinned VIX takes the branch in "
        "`Engine::close_day` that calls `MarketVarianceState::close_day_forced`, "
        "as it stood, and `pinned_vix_mapped_variance` is not called; a free "
        "close never reads it. No state is added, snapshotted or hashed. At 0.0 "
        "it is also left out of the model's digest",
    "pinned_vix_variance_map_exponent":
        "unread while `pinned_vix_variance_map` is 0.0: only "
        "`Engine::pinned_vix_mapped_variance` reads it, behind the map's branch. "
        "At its default, 2.327, it is left out of the model's digest",
    # C4a round 2's two switches (2026-11-04), inert on every shipped preset.
    "maker_ladder_tick_spacing":
        "inert at 0.0: `fill_live_book` passes the legacy `level_step` 0.5 "
        "(a branch on `LiveBookOptions::ladder_tick_spacing`, which the tick "
        "and the agent book set from the dial), so the maker quotes the same "
        "ladder and nothing is snapshotted or hashed. On, the levels behind "
        "the touch sit one tick (one cent) apart; there is no width to set. "
        "At 0.0 it is also left out of the model's digest",
    # v23 round 1's fix 1 and fix 2 (2026-11-06), inert on every shipped preset.
    "fed_liftoff_gap":
        "inert at 0.0: `liftoff_unemployment_gap` returns the shipped 1.0 at "
        "every rate (a branch), so every meeting is bit-identical. Off zero, "
        "while the policy rate is at or under `ZLB_RATE`, the lift-off branch "
        "waits for unemployment at or under target plus the dial; above the "
        "bound nothing changes. Read only with `fed_liftoff_rule` set. At 0.0 "
        "it is also left out of the model's digest. Because 0.0 is off, a gap "
        "of exactly 0.0 can't be set (use +/-0.01)",
    "quote_spread_vix_slope":
        "inert at 0.0: `vix_spread_multiplier_with` returns the shipped "
        "`1 + max(0, (vix - 15) / 30)` itself (a branch), so every stock quote "
        "is bit-identical. Off zero it replaces the 1/30 in the stock quote's "
        "VIX term (settlement, agent book and displayed book); the rate "
        "indices and the option dealer keep 1/30. At 0.0 it is also left out "
        "of the model's digest",
    "volume_idio_scale_on_vol":
        "unread while `volume_idio_variance_gain` is 0.0, and inert at 0.0 on "
        "every preset that sets the gain: `idio_volume_multiplier` reads the "
        "variance ratio as it stood (a branch). On, the same gain and clamp "
        "read the volatility ratio, the square root of the variance ratio. At "
        "0.0 it is also left out of the model's digest",
    # What derivatives read. pt-v22 sets most of these and they have entries;
    # what is left here is inert on every shipped preset.
    # None of them writes anything a price reads, so off zero they leave every
    # price where it was as well.
    # The forecast's derived dials, read only by `Engine::compute_forecast`,
    # which runs only with `forecast_horizon_sessions` set.
    "forecast_vix_level_nowcast":
        "inert at 0.0: the forecast iterates the VIX's law at the slow level's"
        " mean, as it stood, and the average is neither kept, snapshotted nor "
        "hashed (a branch on the dial). Read only with "
        "`forecast_horizon_sessions` and `vix_level_sigma` set, which pt-v22 "
        "sets; refused without both. Off zero it is the forecast's nowcast of "
        "the VIX's slow level, a projection on held-out histories, and it "
        "changes only what the forecast publishes; at 0.0 it is left out of "
        "the model's digest",
    "forecast_vix_level_nowcast_half_life":
        "unread while `forecast_vix_level_nowcast` is 0.0; at 0.0 it is also "
        "left out of the model's digest",
    "forecast_vix_level_nowcast_centre":
        "unread while `forecast_vix_level_nowcast` is 0.0; at 0.0 it is also "
        "left out of the model's digest",
    # The VIX futures, inert on every shipped preset. A VIX
    # future reads the published and live VIX and the forecast and draws
    # nothing, so off zero it leaves every price and the VIX where they were.
    "futures_vix_listed":
        "inert at 0.0: `vix_futures_open`, `vix_futures_close_marks` and "
        "`vix_futures_session_step` in engine/vix_futures.rs return at once "
        "with the switch off, `Engine::contracts` lists no VIX future, "
        "`Engine::quote` returns None for one, and nothing is snapshotted or "
        "hashed; refused with `forecast_horizon_sessions` under 126; at 0.0 "
        "it is also left out of the model's digest",
    "futures_vix_live_fast_share":
        "unread while `futures_vix_listed` is 0.0, as every preset ships it: "
        "only `vix_futures_loading` reads it, and refused without the switch. "
        "A projection fitted on the model's held-out histories by "
        "tools/calibration/vix_futures_dials.py; at 0.0 it is also left out "
        "of the model's digest",
    "futures_vix_live_fast_half_life":
        "unread while `futures_vix_listed` is 0.0: only `vix_futures_loading` "
        "reads it, and at 0.0 its part is a branch; fitted with "
        "`futures_vix_live_fast_share`; at 0.0 it is also left out of the "
        "model's digest",
    "futures_vix_live_slow_half_life":
        "unread while `futures_vix_listed` is 0.0: only `vix_futures_loading` "
        "reads it, and at 0.0 its part is a branch; fitted with "
        "`futures_vix_live_fast_share`; at 0.0 it is also left out of the "
        "model's digest",
    "futures_vix_premium_response":
        "unread while `futures_vix_listed` is 0.0, and refused without it: "
        "only the VIX futures' premium reads it, and at 0.0 the frozen premium "
        "is a branch; the response it moves toward is measured once on CFE VX "
        "and frozen in `derivatives::VIX_FUTURE`; no draw and no state; at 0.0 "
        "it is also left out of the model's digest",
    # The index options, their surface and their dealer, inert on every
    # shipped preset (pt-v22 lists options on the names, not the index). An option and the surface read public
    # state, draw nothing and write only their own state, so off zero they
    # leave every price where it was as well.
    "options_index_listed":
        "inert at 0.0: `options_list_initial`, `options_session_step` and the "
        "listing in `options_open` in engine/options.rs return at once with the "
        "switch off, `Engine::contracts` lists no option, `Engine::chain` and "
        "`Engine::option_quote` return None, and no options book is "
        "snapshotted or hashed; refused without `surface_ssvi`; at 0.0 it is "
        "also left out of the model's digest",
    "surface_index_curvature":
        "inert at 0.0: the index surface takes the shared `surface_curvature`,"
        " as it stood (`index_curvature`). Read only with `surface_ssvi` set, "
        "which pt-v22 sets, and refused without it; at 0.0 it is also left out"
        " of the model's digest",
    "surface_index_vertex":
        "inert at 0.0: the index smile is SSVI's own, with SSVI's vertex "
        "(`surface_at`). Read only with `surface_ssvi` set, which pt-v22 sets,"
        " and refused without it; at 0.0 it is also left out of the model's "
        "digest",
    "surface_index_tenor_exponent":
        "inert at 0.0: the index smile scales with the tenor by the shared "
        "power law (`surface_curvature_exponent`), as it stood (`surface_at`)."
        " Read only with `surface_ssvi` set, which pt-v22 sets, and refused "
        "without it; at 0.0 it is also left out of the model's digest",
    "surface_index_tenor_strip":
        "unread while `surface_index_tenor_exponent` is 0.0, as every preset "
        "ships it, pt-v22 included: the term scaling is the shared power law "
        "and holds the at-the-money variance. Read only with `surface_ssvi` "
        "set and refused without it; at 0.0 it is also left out of the model's"
        " digest",
    "options_index_forward_from_future":
        "unread while `options_index_listed` is 0.0, as every preset ships "
        "it: only `expiry_context` in engine/options.rs reads it, and refused "
        "without the index options and the index futures; at 0.0 it is also "
        "left out of the model's digest",
    # Added beside pt-v22 and inert on every shipped preset, pt-v22 included:
    # the margin call's worked liquidation, the single-name scan's range, and
    # two terms of the names' surface.
    "surface_name_earnings_premium":
        "inert at 0.0: `name_events` in engine/name_options.rs prices the "
        "reports at `surface_earnings_weight` as before and "
        "`name_events_drawn` is not called; refused without "
        "`options_names_listed` and `earnings_surprise_sigma`; at 0.0 it is "
        "also left out of the model's digest",
    "surface_name_term_slope":
        "inert at 0.0: `name_surface_at` in engine/name_options.rs leaves "
        "`TermInputs::name_slope` at 0.0 and `term_shape` adds nothing; "
        "refused without `options_names_listed`; at 0.0 it is also left out "
        "of the model's digest",
    # The oil law, inert on every shipped preset: each a
    # branch to the standing arithmetic at 0.0.
    "oil_noise_sd":
        "inert at 0.0: `update_economy_daily` branches on `== 0.0` and draws "
        "the standing 2.0 a unit of volatility, the same draw either way; at "
        "0.0 it is also left out of the model's digest",
    "corporate_spread_equity_lag":
        "inert at 0.0 and read only with `corporate_spread_equity_gain` set: "
        "the spread's leverage term reads the gap itself, as it stood; the "
        "priced gap is neither stepped, snapshotted nor hashed; at 0.0 it is "
        "also left out of the model's digest",
    "remark_growth_open_share":
        "inert at 0.0: the close's macro re-mark prices the whole change the "
        "step makes to fair value, as it stood; read only with "
        "`macro_publication_repricing`, refused without a night split; no "
        "draw and no state carried between days; at 0.0 it is also left out "
        "of the model's digest",
    "news_session_release_share":
        "inert at 0.0: every session news event is priced from the session's "
        "first tick, as it stood; no draw of its own (the occurrence uniform "
        "decides the release minute) and no state carried between days, the "
        "day's release minutes being snapshotted and hashed only while it is "
        "set; at 0.0 it is also left out of the model's digest",
    "cycle_hazard_compound":
        "inert at 0.0: the cycle's per-day conversion is the monthly hazard "
        "over the month, as it stood (a branch in `economy/cycle.rs` "
        "`per_day`); refused unless `cycle_hazard_per_month` is 1.0; no draw "
        "and no state of its own; at 0.0 it is also left out of the model's "
        "digest",
    "phase_entry_shock_once":
        "inert at 0.0: the phase-entry growth shock's gate is the expression "
        "that stood (a branch in `economy/daily.rs`), firing on a phase's "
        "first two sessions; no draw of its own and no state; at 0.0 it is "
        "also left out of the model's digest",
    "book_settle_every_order":
        "inert at 0.0: each tick's settlement book keeps 32 orders a side, as "
        "it stood (a branch in `microstructure.rs` `settle_inner`); read only "
        "when agents' orders rest in the settlement book under `book_resting`; "
        "no draw and no state; at 0.0 it is also left out of the model's "
        "digest",
    "corporate_spread_equity_lag_gain":
        "inert at 0.0 and read only with `corporate_spread_equity_gain` set; "
        "refused without `corporate_spread_equity_lag`: the spread's leverage "
        "term is the lag's own (the priced gap in place of the gap), as it "
        "stood; no draw and no state of its own; at 0.0 it is also left out of "
        "the model's digest",
    "treasury_equity_lag":
        "inert at 0.0 and read only with `treasury_equity_lag_gain` set and "
        "credit's leverage gap carried: no priced gap on the 10-year is "
        "stepped, snapshotted or hashed; at 0.0 it is also left out of the "
        "model's digest",
    "treasury_equity_lag_gain":
        "inert at 0.0 and read only with credit's leverage gap carried; "
        "refused without `treasury_equity_lag`: the 10-year's anchor is the "
        "expression that stood; no draw; at 0.0 it is also left out of the "
        "model's digest",
    "market_vol_leverage_fast":
        "inert at 0.0: the fast return memory never moves and the variance is "
        "the arithmetic that stood (a branch in the close); its state is carried "
        "only with the dial set; at 0.0 it is also left out of the model's digest",
    "market_vol_leverage_fast_half_life":
        "unread while `market_vol_leverage_fast` is 0.0; at 0.0 it is also left "
        "out of the model's digest",
    "market_vol_leverage_fast_up":
        "unread while `market_vol_leverage_fast` is 0.0; at 0.0 the fast memory "
        "counts a day as the slower memory does, to the bit; at 0.0 it is also "
        "left out of the model's digest",
    "market_factor_reversal":
        "inert at 0.0: no name gives back any of yesterday's market factor, "
        "as it stood (a branch in the tick); no draw and no state of its own; "
        "at 0.0 it is also left out of the model's digest",
    "market_factor_reversal_vix_power":
        "inert at 0.0 and read only with `market_factor_reversal` set: the "
        "reversal's share is fixed, as it stood (a branch in the tick); no draw "
        "and no state; at 0.0 it is also left out of the model's digest",
    "market_factor_reversal_transient":
        "inert at 0.0 and read only with `market_factor_reversal` set: the "
        "whole reversal moves to the fair-value level, as it stood (a branch in "
        "the tick); no draw and no state; at 0.0 it is also left out of the "
        "model's digest",
    "fair_value_aggregate_half_life":
        "inert at 0.0: no reversion of the aggregate earnings level (a branch "
        "on `== 0.0`), the arithmetic that stood. pt-v22 holds the level "
        "(`fair_value_aggregate_jensen` 1.0), so on pt-v22 the level carries "
        "no pull back toward the roster's base earnings, against the tape's "
        "ln(CP/GDP) half-life of 7.77 years; at 0.0 it is also left out of the"
        " model's digest",
    "oil_forecast_cycle_growth":
        "inert at 0.0: oil's forecast steps growth in the believed phase held "
        "as it stood (a branch on `== 0.0`, and the close passes no growth "
        "to oil's block); it reads the forecast only, so the law moves no "
        "price at any value, and at 0.0 it is also left out of the model's "
        "digest",
    "oil_target_drift_reversion":
        "inert at 0.0: no pull on the oil target's long factor (a branch on "
        "the dial), the arithmetic that stood. Read only with "
        "`oil_target_drift_sd` set, which pt-v22 sets to 0.012, so on pt-v22 "
        "the long factor is a random walk kept off the price's clamps by "
        "nothing but the clamps; refused without it; at 0.0 it is also left "
        "out of the model's digest",
    # The VIX's fear memory, inert on every shipped preset.
    "vix_stress_premium_memory":
        "unread while `vix_stress_premium` is 0.0; at 0.0 the stress memory "
        "steps at `vix_anchor_memory`'s rate exactly (`vix_stress_memory_rate`), "
        "so every preset that ships the premium reproduces; at 0.0 it is also "
        "left out of the model's digest",
    "vix_fear_uptake":
        "inert at 0.0: `vix_close` takes the identity's target as the anchor "
        "makes it (a branch on the dial), the close and the forecast do not "
        "call `advance_vix_fear`, and nothing is snapshotted or hashed; at "
        "0.0 it is also left out of the model's digest",
    "vix_fear_half_life":
        "unread while `vix_fear_uptake` is 0.0, as every preset ships it: "
        "only `advance_vix_fear` reads it; at 0.0 it is also left out of the "
        "model's digest",
    # The thirteenth registration's bond timing (r13), inert on every
    # preset. When pt-v20 takes them they leave this table: the two switches
    # derived, the cut and its start and gap fitted to FRED's target rate
    # after VIX closes over 30 (1990-2025).
    "fed_stress_vix":
        "inert while `fed_stress_cut` is 0.0, as every preset ships it: the "
        "stress branch that reads it does not run",
    # CASH DIVIDENDS (0.8.5 realism work, sim/real-dividends). Inert on
    # every shipped preset; a candidate for a new registration, with the
    # graded arm as the fallback.
    "dividend_growth_cutoff":
        "unread while `dividend_payout_share` is 0.0: the revenue growth at "
        "or above which a profitable name pays no dividend. 0.30 is CHOSEN "
        "so that the roster's fast growers are the non-payers, as growth "
        "names are on the tape",
    "dividend_adjustment_speed":
        "unread while `dividend_payout_share` is 0.0: the annual Lintner "
        "speed of the declared amount toward its target. 0.4 is CALIBRATED "
        "to the dividend-growth row, not measured: it puts the sd of the "
        "index's annual dividend growth at 5.2 per cent against a real 7.1 "
        "(Shiller D, 1990-2023), with cuts in 14 per cent of years against "
        "a real 9 (dvgrid1, held-out seeds); 0.25 gives 4.0, near the "
        "band's floor. No real fit supplies it: Lintner fits of the S&P "
        "500's dividend on its earnings (Shiller, 1946-2023 and 1990-2023) "
        "give 0.11 to 0.13 a year (R2 0.25 to 0.30), and on its price the "
        "speed is about 0 (R2 0.00 to 0.01). The rule reads the price "
        "because the model's earnings are hidden state, and prices are far "
        "smoother than S&P earnings (EPS growth sd 42 to 50 per cent a year "
        "over 1990-2023), so a faster speed on the smoother input is what "
        "gives dividends their real variability",
    "dividend_yield_ceiling":
        "unread while `dividend_payout_share` is 0.0: a forced cut once a "
        "name's yield on its declaring close is this many times its target. "
        "A GUARD: without it a collapsed name paid 20 to 46 per cent a year "
        "(offline design, held-out seeds)",
    "earnings_surprise_df":
        "unread while `earnings_surprise_sigma` is 0.0; 0.0 is a normal "
        "surprise",
    "earnings_cycle_report_share":
        "inert at 0.0 as shipped: `Engine::carries_earnings_withheld` is "
        "false and `advance_macro_day` takes no share of the cycle's move "
        "out of any fair-value level. Refused without the calendar, since "
        "the share is given back at a name's report",
    "fed_put_threshold":
        "unread while `fed_put_gain` is 0.0 (0.8.5 realism work, "
        "bond-hedge-fed)",
    "market_beta_down_asym_lag_recentre":
        "inert at 0.0 as shipped: the recentring offset is not scaled on a "
        "lagged session, and the lagged tilt's mean (about -8 per cent a "
        "year of the market input on pt-v20) sits in `s` as a constant "
        "discount while `fair_value_market_share` is 0.0, or while "
        "`fair_value_market_linear` is 1.0 as pt-v20 ships it, which keeps "
        "the tilt and the recentring in `s` and makes only the plain market "
        "draw permanent (0.8.5, pt-v20 work: audit major 5, the long-horizon "
        "reversion)",
    # RETURNED TO 0.0 BY THE FIFTH COMPOSITION (2026-09-23). pt-v19 carried
    # the excursion form for two days with a derivation this table held;
    # the entry is in this file as of the composition commit (4d8f9cf) and
    # the argument is in `ModelParams::market_vol_vix_excursion`.
    "market_vol_vix_excursion":
        "inert at 0.0: engine.rs `close_market` branches on `== 0.0` and the "
        "factor's variance target measures the VIX against `self.vix_anchor`, "
        "the expression that stood at the call site, and "
        "`forced_vix_denominator` returns the free close's denominator. "
        "Every shipped preset is there since 2026-09-23. pt-v19 carried 1.0, "
        "the EXCURSION form (the loop's double count removed at its "
        "mechanism, a switch with no interior, measured on b4fix2 and "
        "b4fix4), from its third composition until its fifth returned it to "
        "pt-v1's 0.0 for the ANCHOR form of the VIX law, LAWC-D, where the "
        "anchor enters the VIX's own target through `vix_anchor_weight` "
        "(measured in the project's unpublished design notes). The two "
        "forms are alternatives, so the "
        "switch's value is the choice of form and the choice is recorded "
        "under the anchor dials' entries",
    # THE FIVE THE 2026-09-20 RECOMPOSITION RETURNED TO 0.0 (six, until
    # `market_vol_gamma` returned to pt-v19 on 2026-09-21). Each shipped a
    # non-zero value on pt-v19 for six days, with a derivation the project's
    # unpublished design notes still hold; the 2^6 factorial of 2026-09-20
    # measured the market variance family and the idio jump family away from
    # the tape and every shipped preset now leaves them where pt-v1 did.
    "market_vol_level_sigma":
        "inert at 0.0: market/factor_vol.rs:696 takes the `level == 1.0` "
        "branch, the level's normal (drawn unconditionally on "
        "stream::MARKET_VOL_LEVEL) is scaled by 0.0, and the multiplier is "
        "exactly 1.0 on every shipped preset since 2026-09-20",
    "market_vol_level_persistence":
        "unread while `market_vol_level_sigma` is 0.0: a level that never "
        "leaves 1.0 has no persistence to read",
    "jump_idio_excitation":
        "inert at 0.0: engine.rs:963 branches on `== 0.0` and the per-name "
        "excitation state is never written; every shipped preset ships 0.0 "
        "since 2026-09-20",
    "jump_idio_excitation_decay":
        "unread while `jump_idio_excitation` is 0.0 (engine.rs:963)",
    # The per-name idiosyncratic variance state (0.8.5, realism work
    # vol-clustering). Inert on every preset; a value is for a registration.
    "market_vol_leverage_down":
        "unread while `market_vol_leverage` is 0.0",
    "market_day_tail_df":
        "inert at 0.0 as shipped: `Engine::draw_market_day_scale` returns "
        "before any draw, the day's multiplier stays exactly 1.0 and "
        "`market_sigma_today` skips the product, so the session's market "
        "sigma is the bits it was and the snapshot and state hash omit it. "
        "Off zero each session's market variance is multiplied by "
        "(nu - 2) / chi-square(nu), a Student-t day at the state's variance. "
        "Target: the certification's tail row, index_tail_dn3_pct, 0.52 on "
        "R16A's thirteenth grade against [0.64, 2.34] and 0.81 on 60 "
        "held-out varying-roster seeds, and the index's one-year excess "
        "kurtosis, 0.9 against the tape's 1.46; the S&P 500's GJR-t fit "
        "1990-2025 reads nu = 6.9 (0.8.5 fourteenth-registration work, "
        "sim/r17-d1tail)",
    "market_day_tail_state_share":
        "unread while `market_day_tail_df` is 0.0; at 0.0 the variance "
        "state reads the day as if drawn at its own variance (0.8.5 "
        "fourteenth-registration work, sim/r17-d1tail)",
    "market_vol_cycle_relative_calm":
        "unread while `market_vol_cycle_ratio` is 0.0",
    "market_vol_cycle_trough_release":
        "unread while `market_vol_cycle_ratio` is 0.0",
    "market_vol_cycle_release_half_life":
        "unread while `market_vol_cycle_ratio` is 0.0",
    "jump_market_variance_share":
        "inert at 0.0: engine.rs branches on `!= 0.0` after the jumps "
        "mechanism's generated body, so nothing is added to the market "
        "factor's day accumulator and its GJR update is the shipped one. "
        "DERIVED 1.0 and shipped 0.0: the index GJR the shipped "
        "coefficients come from was fitted on the tape's TOTAL index "
        "returns, jumps in, so the whole of a market jump's log return "
        "belongs in the day's shock (derived in the project's unpublished "
        "design notes). Shipped at 0.0 because a derivation is not a "
        "measurement of the panel",
    "vix_anchor_reversion":
        "inert at 0.0: economy/daily.rs branches on `!= 0.0` after the VIX "
        "step's own sum, so the term is not added and the step is the three "
        "terms it always was. DERIVED 0.046081 and shipped 0.0: it is the "
        "kappa at which the linearised VIX-variance loop's slow pole equals "
        "the tape's own slow pole of log VIX, 0.9965, at "
        "`market_vol_vix_exponent` 1.83 and the shipped "
        "`vix_mean_reversion` 0.27, from the loop's linearised poles "
        "(the project's unpublished design notes, 2026-09-22). Shipped at 0.0 "
        "because the arm it was derived for was MEASURED and refused: on "
        "the level law the held-VIX index lever reads 4.61x against the "
        "design's own falsifier of 7x, below the shipped form's 4.90x. The "
        "derivation and the measurements are in "
        "`ModelParams::vix_anchor_reversion`",
    "vix_anchor_weight_level_below":
        "inert at 0.0: `economy::daily::anchor_weight_at_level` holds the "
        "level at the knee from below (`max(x, knee)`) when it is 0.0, so "
        "under the knee the weight is `vix_anchor_weight` itself. That is "
        "the law pt-v19 runs since its fifth composition switched the level "
        "law on (`vix_anchor_weight_level` 1.0); on every preset without the "
        "level law it is unread. 1.0 runs the law below the knee too, "
        "lowering the weight toward zero there, which was screened and "
        "refused in a screen recorded in the project's unpublished design "
        "notes. A probe, not adopted",
    "vix_anchor_weight_level_knee_fixed":
        "inert at 0.0: economy/daily.rs branches on `!= 0.0` and the knee "
        "reads `L * anchor` as it always has, which is the knee pt-v19's "
        "level law reads since its fifth composition; on every preset "
        "without the level law it is unread. 1.0 takes the slow regime level "
        "out of the knee, which the held map places at an absolute VIX "
        "(the project's unpublished design notes): it moves the "
        "turbulent rows toward the tape and changes no gate, and it was not "
        "in the adopted vector. A probe, not adopted",
    "crisis_epicentre_end_sessions":
        "unread while `crisis_epicentre_extra` is 0.0: with no episode ever "
        "entered there is no counter to end. 21 sessions is a month and is a "
        "CONVENTION rather than a measurement -- the tape's five episode "
        "windows are dated to the month, so the record fixes the order of "
        "magnitude and not the number; what would determine it is the "
        "distribution of gaps back under `crisis_vix_threshold` WITHIN those "
        "episodes at daily resolution, which the derivation does not carry. "
        "The hysteresis is what makes one crisis one episode: the tape's "
        "episodes are months long and the VIX crosses back under the threshold "
        "repeatedly inside each of them, so a shorter counter would redraw the "
        "epicentre mid-crisis and average three sectors across one episode",
    "garch_innovation_commensurate":
        "inert at 0.0: engine.rs `daily_innovation_column` branches on "
        "`== 0.0` and returns the `random_noise` attribution column the "
        "close has always been fed. DERIVED 1.0 and shipped 0.0. The "
        "defect it repairs: that column is `market_component * "
        "crash_amplifier + tilt_recentre + sector_component + "
        "idiosyncratic_noise`, so a name's GJR is fed three draws that are "
        "not its variance. Measured on the held roster (40 names, "
        "`Universe.random(40, seed=111)`, 504 days): of the column's mean "
        "square of 1.387 h, the market's and sector's draws together are "
        "0.810 h and the name's own only 0.473 h, because the tick draws "
        "a name's "
        "noise at `sqrt(max(h, idio_sigma_floor)) * idio_sigma_scale * "
        "cap_mult * volatility_multiplier / sqrt(390)` per tick. The shock "
        "coefficient therefore acts on the name's own variance at "
        "`(alpha + gamma P(neg)) kappa^2` = 0.0728 instead of 0.1511, the "
        "self-persistence is 0.863 where the dial vector says 0.9416 and "
        "the tape's names read 0.938, and the market re-excites the name "
        "at a gain of 0.72. At 1.0 the innovation is the name's own noise "
        "divided by the kappa the tick drew it with, which is the units "
        "the coefficients were fitted in. It ships at 0.0 because it is "
        "not a dial that can be taken alone: without "
        "`garch_omega_sector_scaled` 1.0 beside it the level collapses "
        "onto the clamp floor once the common noise leaves the "
        "innovation, and that pair is a box on the panel and not a "
        "derivation. MEASURED on 8 seeds of the held roster at 504 days, "
        "with the pair: fitted GJR persistence of the model's names "
        "0.8943 -> 0.9259 against the tape's 0.938, the variance state's "
        "log AR(1) 0.8770 -> 0.9166, and the innovation the recursion is "
        "fed 1.28 h -> 1.09 h. The dial alone reads 0.9004 and 0.8673, "
        "which is the collapse the pair exists to stop",
    "volume_move_jump_share":
        "inert at 1.0: market/tick.rs phase 3 branches on `== 1.0` and "
        "takes the move-from-open expression that stood there, so the "
        "volume scale reads the day's whole move, jumps included. "
        "UNDETERMINED rather than derived -- what would settle it is "
        "volume on jump days read off the tape, the share of a gap day's "
        "volume that the gap itself explains, and nobody has read it. "
        "1.0 is the arithmetic that was there and not a choice",
    "crisis_blend_variance_damp":
        "inert at 0.0: market/factors.rs:473 branches on `== 0.0`",
    "fair_value_book_floor":
        "inert at 0.0: the book floor is not applied to profitable "
        "companies, and the valuation is the reference implementation's",
    "forced_flow_gain":
        "inert at 0.0: market/tick.rs:962 branches on `!= 0.0`, so the "
        "whole forced-flow segment is absent",
    "forced_flow_beta_exponent":
        "unread while `forced_flow_gain` is 0.0; and inert at 0.0 in its "
        "own right (market/tick.rs:968)",
    "forced_flow_replenish":
        "unread while `forced_flow_gain` is 0.0 (engine.rs:1976 requires "
        "gain != 0 and reservoir > 0)",
    "forced_flow_reservoir":
        "unread while `forced_flow_gain` is 0.0, and 0.0 itself fails the "
        "`> 0.0` condition at engine.rs:1976",
    "forced_flow_threshold":
        "unread while `forced_flow_gain` is 0.0; the 40.0 is the VIX level "
        "the absent segment would wake at",
    "garch_beta_dispersion":
        "inert at 0.0: market/garch.rs:252 spreads persistence by this "
        "width, and a width of zero leaves every name on the common beta",
    "garch_cascade_components":
        "inert at 0.0: economy/daily.rs:204 takes the cascade path only at "
        "`>= 1.0`, so the single-component GJR recursion runs",
    "garch_cascade_ratio":
        "unread while `garch_cascade_components` is 0.0 -- its only read "
        "site, market/garch.rs:180, is inside the cascade",
    "garch_cascade_weight":
        "unread while `garch_cascade_components` is 0.0 -- its only read "
        "site, market/garch.rs:199, is inside the cascade",
    "garch_omega_sector_scaled":
        "inert at 0.0: market/garch.rs:347 branches on `== 0.0` and takes "
        "the constant `garch_omega`. See `garch_omega`'s entry -- this "
        "being inert is why that value is not derived on the shipped path",
    "idio_sigma_beta_exponent":
        "inert at 0.0: market/factors.rs:98 branches on `== 0.0`",
    "market_burn_in_sessions":
        "inert at 0.0: engine.rs `close_market` branches on `> 0.0` inside "
        "the level's own stationary-opening arm, so no state moves and "
        "`MarketVarianceState::warm_to_level` is never entered. It takes NO "
        "draw at any value -- the warm-up is a deterministic function of "
        "the level draw the close already makes -- so the branch cannot "
        "reach the schedule either. Registered unrun: a box registered in "
        "the project's unpublished design notes would give it a value, and "
        "until that box reports the 0.0 is the absence of a measurement "
        "rather than the result of one. What it would fix is MEASURED and "
        "is not in doubt: the two halves of a 504-session recording "
        "disagree at sigma 0.085 and agree at sigma 0",
    "market_vol_alpha_excursion":
        "inert at 0.0: market/factor_vol.rs `alpha_beta_at` branches on "
        "`k == 0.0` and returns the dialled pair unchanged. Measured and "
        "REFUTED as a mechanism by the `alphax2` box, which found the "
        "clustering response flat from 0.0 to 0.40; it stays in the tree at "
        "zero with the refutation beside it",
    "market_idio_down_suppress":
        "inert at 0.0: market/factors.rs branches on `== 0.0` after the "
        "draw and neither scale is applied, so no preset that predates the "
        "dial multiplies by a pair of ones. It takes NO draw at any value "
        "-- it reshapes a shock the tick has already taken -- so the branch "
        "cannot reach the schedule either. Registered unrun: a box "
        "registered in the project's unpublished design notes would give "
        "it a value, and until that box reports the 0.0 is the absence of "
        "a measurement rather than the result of one",
    "unemployment_natural_pull":
        "inert at 0.0: `update_economy_daily` in economy/daily.rs branches "
        "on `== 0.0` and pulls toward the natural rate at the literal 0.06; "
        "at 0.0 it is also left out of the model's digest",
    "unemployment_natural_rate":
        "inert at 0.0: `update_economy_daily` in economy/daily.rs branches "
        "on `== 0.0` and adds the long-term term to the literal 4.0; at 0.0 "
        "it is also left out of the model's digest",
    "overnight_variance_ratio":
        "inert at 0.0: the overnight move is this ratio of a session's "
        "variance (engine.rs:1856), and nothing moved a price between "
        "sessions before the dial existed",
    "phase_target_range_draw":
        "inert at 0.0: economy/daily.rs:479 branches on `!= 0.0` and takes "
        "the range's midpoint",
    "qe_pe_stock_gain":
        "inert at 0.0: it multiplies `ln(qe_assets_ratio)` into the target "
        "P/E, so zero contributes nothing",
    "regime_stress_points":
        "inert at 0.0: engine.rs:440 multiplies the phase intensity by "
        "this, so the business cycle reaches the market not at all",
    "size_effect_smoothness":
        "inert at 0.0: market/factors.rs:295 returns the step value by an "
        "early return, so the power law is never evaluated",
    "size_effect_exponent":
        "unread at the shipped `size_effect_smoothness` of 0.0. The guard "
        "is market/factors.rs:294-297 -- `let s = "
        "params.size_effect_smoothness; if s == 0.0 { return stepped; }` "
        "-- and the dial's only read, market/factors.rs:307, sits after "
        "that early return. The 0.15 is a fitted number the shipped "
        "configuration never evaluates",
    "spread_size_smoothness":
        "inert at 0.0: microstructure.rs:207 takes the stepped spread on "
        "`size_smoothness == 0.0`, reached from the params through "
        "market/tick.rs:1201",
    "spread_size_exponent":
        "unread at the shipped `spread_size_smoothness` of 0.0. Both dials "
        "DO reach the settlement path -- market/tick.rs:1201-1202 passes "
        "them from the params -- and the guard is microstructure.rs:207, "
        "`if size_smoothness == 0.0 || mcap_billions <= 0.0 { stepped }`, "
        "so the else branch holding this exponent is never evaluated. The "
        "0.455 is a fitted number the shipped configuration never reaches. "
        "Noted separately: engine.rs:2789's `book_for` hardcodes 0.0 and "
        "the module constant instead of reading the params, so a preset "
        "that smoothed the curve would get an unsmoothed inspection book; "
        "at the shipped 0.0 the two agree exactly",
    "trough_growth_floor":
        "inert at 0.0: economy/daily.rs:481 leaves the trough range at the "
        "shipped (-1.0, 0.5)",
    "universe_stress_weight":
        "inert at 0.0: market/tick.rs:760 branches on `== 0.0` and the "
        "blend reads today's VIX alone",
    "universe_stress_decay":
        "unread while `universe_stress_weight` is 0.0, and 0.0 itself "
        "multiplies the remembered stress to nothing (engine.rs:443)",
    "vix_jump_intensity":
        "inert at 0.0: economy/daily.rs:1128 branches on `!= 0.0`, so no "
        "exogenous fear event is ever drawn",
    "vix_jump_scale":
        "unread while `vix_jump_intensity` is 0.0, and 0.0 itself scales "
        "any jump to nothing (economy/daily.rs:1132)",
    # The seven VIX-dynamics dials, each derived from the tape in the
    # project's unpublished design notes and each shipped at the value where its
    # branch is not taken. They leave this bucket together with the preset
    # that turns them on.
    "vix_innovation_sigma":
        "inert at 0.0: economy/daily.rs takes the shipped `0.15 * "
        "volatility` scale by the same expression when it and "
        "`vix_innovation_return_sigma` are both 0.0; the draw is the same "
        "draw either way",
    # The two per-component states of the VIX-dynamics derivation and the
    # idiosyncratic-rate switch; each a branch at 0.0.
    "vix_target_offset":
        "inert at 0.0: a constant added to the VIX target, and the level "
        "identity retires it outright",
    "volume_idio_persistence":
        "inert at 0.0: engine.rs update_volume_idio skips the per-name "
        "volume STATE when both it and `volume_idio_sigma` are 0.0, so the "
        "state has no memory and no innovation. Its partner "
        "`volume_idio_variance_gain` is a separate, stateless channel "
        "(market/tick.rs volume_multiplier, a name's GARCH variance over "
        "its sector's base) that pt-v19 switches on; this dial stays 0.0 "
        "there and stays inert",
    "volume_idio_sigma":
        "unread while `volume_idio_persistence` is 0.0",
}

#: The provenance of each shipped dial value.
#:
#: PARTIAL, AND THE REST IS DECLARED. Twenty-six entries: twenty read off
#: the code or off the doc comment that already carried the derivation,
#: four (pt-v19's four dials) read off the measured record in the
#: project's unpublished design notes, and two (`vix_target_shock_cap` and
#: `crash_amplifier_conditional_sigma`, both charter bar B4) read off the
#: identity the code now derives them through --
#: rather than invented, so the schema is exercised by real data. The
#: other seventy-three names are in `UNPROVENANCED` and belong to the
#: workstreams that own them. Filling them in from here would be inventing
#: derivations, which is the failure this module exists to prevent.
DIAL_PROVENANCE: dict[str, dict[str, Any]] = {
    "margin_deficit_liquidates": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a margin call a close "
                    "makes while the account's equity is below zero is unmet whatever "
                    "the next open shows, so the open liquidates, as a broker "
                    "liquidates an account in deficit rather than wait for the market "
                    "to restore it (17 CFR 1.22(c): it covers the deficit from the "
                    "close)",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::margin_deficit_liquidates`",
        "date": "2026-10-30",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a margin call is decided "
                                "on the equity at the open, as it stood; read by `Portfolio`, not "
                                "the engine; at 0.0 it is also left out of the model's digest",
    },
    "margin_liquidation_worked": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a margin call's "
                    "liquidation sends each contract's sale again for what is left "
                    "while its book still takes some, as a broker works a market "
                    "order; a long option no book bids stays held",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::margin_liquidation_worked`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a margin call's "
                                "liquidation sends each contract's sale once, as it stood; read "
                                "by `Portfolio.settle_open`, not the engine; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "margin_option_scan_range": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.15, "pt-v23": 0.15},
        "what_would_determine_it": "pt-v22 ships 0.15. FINRA Rule 4210(g)(2)(F) takes a "
                                   "portfolio-margin account's theoretical gains and losses at ten "
                                   "equidistant valuation points over plus and minus 15% for any "
                                   "product that is, or is based on, an equity security "
                                   "(`ModelParams::margin_option_scan_range` doc; docs/MODEL.md). A "
                                   "rule's figure taken as written, not an estimate, and graded with "
                                   "pt-v22's whole vector (validation/pt-v22/).",
        "source": "rust/src/params.rs, `ModelParams::margin_option_scan_range`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the single-name scan "
                                "keeps its own size, at SPAN's seven points; read only with "
                                "`margin_scan_coverage` on; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "market_ladder_tick_spacing": {
        "kind": "derived",
        "presets": {"pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the market maker's quote "
                    "ladder in the stock settlement is spaced on the price tick, so a "
                    "step's walk no longer leaves the price a few basis points off "
                    "the model price to snap back on the next re-quote (the 65-minute "
                    "bounce); an agent's order walks the agent book as before, so the "
                    "cost an agent pays for size is unchanged",
        "terms": {"1.0": "on, as pt-v23 ships it"},
        "source": "rust/src/params.rs, `ModelParams::market_ladder_tick_spacing`; "
                  "validation/pt-v23/ (screened on the v23 working base, 128 paired "
                  "histories: the 65-minute return autocorrelation -0.0478 to "
                  "-0.0424, paired standard error 0.0009, and the bounce ratio "
                  "1.716 to 1.589, standard error 0.027, both further inside their "
                  "limits (a floor of -0.05 and a ceiling of 2.0); no graded row "
                  "counted)",
        "date": "2026-11-23",
        "inert_through_pt_v22": "inert at 0.0 as shipped through pt-v22: the maker's ladder is "
                                "spaced as it stood; read by the stock settlement; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "oil_forecast_path_law": {
        "kind": "derived",
        "presets": {"pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the published oil forecast "
                    "averages simulated paths of the economy (the cycle, the "
                    "volatility feedback, the central bank's meeting and the earnings "
                    "anticipation), oil's target's mean over them, in place of one "
                    "cycle growth figure; the paths draw from a generator of their "
                    "own, so the law moves nothing but what the forecast publishes; a "
                    "construction with no free parameter (the number of paths and the "
                    "hold are cost)",
        "terms": {"1.0": "on, as pt-v23 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_forecast_path_law`; "
                  "validation/pt-v23/ (screened with both start switches on the v23 "
                  "working base, 96 paired histories: the forecast's error at 126 "
                  "sessions fell from 1.519 to 0.131, paired standard error 0.076; "
                  "no forecast-bias test counted against its real-data floor)",
        "date": "2026-12-01",
        "inert_through_pt_v22": "inert at 0.0 as shipped through pt-v22: the forecast reads "
                                "`oil_forecast_cycle_growth`, as it stood; at 0.0 it is also left "
                                "out of the model's digest",
    },
    "oil_path_law_belief_start": {
        "kind": "derived",
        "presets": {"pt-v23": 1.0},
        "identity": "a switch whose identity is the value: each simulated path's "
                    "start (its true phase, its age and its growth less the published "
                    "figure) is drawn jointly from the long run's closes whose "
                    "believed phase is the close's own, instead of a phase drawn from "
                    "the belief with an age from that phase's stationary law; it "
                    "moves only what the forecast publishes",
        "terms": {"1.0": "on, as pt-v23 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_path_law_belief_start`; "
                  "validation/pt-v23/ (one of the oil forecast path law's two start "
                  "fixes, screened with it: the entry for `oil_forecast_path_law` "
                  "has the reading)",
        "date": "2026-12-01",
        "inert_through_pt_v22": "inert at 0.0 as shipped through pt-v22; refused without "
                                "`oil_forecast_path_law`; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "oil_path_law_zero_return": {
        "kind": "derived",
        "presets": {"pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the forecast's copy of the "
                    "market stands its companies at their close, so the long run "
                    "reads a market day return of zero, the economy alone as before "
                    "day zero, instead of every close of the long run reading the "
                    "first forecast close's day return; it moves only what the "
                    "forecast publishes",
        "terms": {"1.0": "on, as pt-v23 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_path_law_zero_return`; "
                  "validation/pt-v23/ (the other start fix, screened with the law: "
                  "the entry for `oil_forecast_path_law` has the reading)",
        "date": "2026-12-01",
        "inert_through_pt_v22": "inert at 0.0 as shipped through pt-v22; refused without "
                                "`oil_forecast_path_law`; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "pinned_vix_return": {
        "kind": "measured",
        "presets": {"pt-v22": 0.005375, "pt-v23": 0.005375},
        "estimate": 0.005375,
        "standard_error": 0.000249,
        "estimator": "least squares of the S&P 500's daily log return on the VIX's "
                     "daily change in points, 1990-2025, standard error by resampling "
                     "years; flat in the VIX's level (-0.517, -0.559, -0.523 and "
                     "-0.539 per cent a point under 20, 20-30, 30-40 and above 40), so "
                     "one slope",
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_return`",
        "date": "2026-10-27",
        "script": "a least-squares fit without intercept, per VIX point, of the "
                  "tape's same-day ^GSPC log return on the Cboe VIX's change, "
                  "1990-2025, by the day's VIX level and pooled; the standard error "
                  "from 1,000 resamples of years (seed 20261027), in the project's "
                  "unpublished design notes",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a pinned session's "
                                "market draws keep a zero mean, as they stood; read only on a "
                                "session whose VIX a caller pins; at 0.0 it is also left out of "
                                "the model's digest",
    },
    "treasury_2y_expected_path": {
        "kind": "derived",
        "presets": {"pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the 2-year yield's target "
                    "is the expected path of the policy rate plus a term premium, the "
                    "measured mean of ACM's monthly TP02 (43.3 bp, standard error "
                    "15.2) plus its measured slope on TP10 (0.452, standard error "
                    "0.012) times the 10-year's own term-premium state; only the "
                    "target moves, and it takes no draw",
        "terms": {"1.0": "on, as pt-v23 ships it"},
        "source": "rust/src/params.rs, `ModelParams::treasury_2y_expected_path`, "
                  "and `economy::daily::TWO_YEAR_TERM_PREMIUM_BETA`; "
                  "validation/pt-v23/ (screened on the v23 working base: the "
                  "rate-futures row RF4 moved from +18.0 to -17.7 bp, jackknife "
                  "standard error 0.85, toward the real -44.8; that first reading "
                  "was dropped on a cycle-turn row read at each arm's own entry "
                  "dates, and read again with the row's shared-entry reader, on the "
                  "same entries for both arms, it was kept; with the oil forecast "
                  "path law on the same base, RF4 moved from +17.9 to -17.6 bp, "
                  "standard error 0.7)",
        "date": "2026-11-29",
        "inert_through_pt_v22": "inert at 0.0 as shipped through pt-v22: the 2-year is the "
                                "formula of the policy rate and the 10-year, as it stood; at 0.0 "
                                "it is also left out of the model's digest",
    },
    "vix_ceiling": {
        "kind": "derived",
        "presets": {"pt-v19": 181.3295, "pt-v20": 181.3295,
                    "pt-v21": 181.3295, "pt-v22": 181.3295, "pt-v23": 181.3295},
        "identity": "a VIX already at C must come off it on a session at "
                    "the top of the graded range: `C - implied(C) >= F(C)`, "
                    "where `implied(C)` is the settled read-back the map "
                    "sustains with the VIX pinned at C and `F(C)` is the "
                    "target's fear term for that session. This is a LOWER "
                    "BOUND on admissible ceilings -- the left side is "
                    "monotone increasing in C and the right side is "
                    "non-increasing, so once met it stays met -- and it is "
                    "no longer a solve. Under the LEVEL-BLIND law b4fix7 "
                    "ran, `F` was the constant `vix_return_gain * "
                    "GRADED_ABS_R` = 17.0 * 6.39 = 108.63 and the smallest "
                    "admissible C was 181.3295, solved on b4fix7's settled "
                    "pin ladder (ten rosters, burn 250, 80 scored sessions, "
                    "pins 14 to 260, crisis blend OFF): `C - implied(C)` is "
                    "monotone, 107.653 at pin 180 and 122.350 at 200, "
                    "crossing at C* = 181.3295 with a residual of +/- 8.64. "
                    "Under the law pt-v19 SHIPS the fear term falls with "
                    "the level, `F(C) = 8.83 * 6.39 ** 1.4483 * C ** "
                    "-0.4483`, which at C = 181.3295 is 12.5920, and the "
                    "smallest admissible C collapses to 56 to 67. "
                    "181.3295 is therefore "
                    "b4fix7's solve CARRIED FORWARD and re-verified, not a "
                    "value the shipping law's condition picks out; see "
                    "`why_the_solve_was_not_retaken` below",
        "terms": {
            "vix_return_gain 8.83": "the tape's fear slope at the tape's "
                                    "memory. It "
                                    "enters as the target's fear term. The "
                                    "17.0 the identity's historical clause "
                                    "quotes is the value b4fix7 solved at "
                                    "and is no longer shipped",
            "GRADED_ABS_R 6.39": "the range the tape grades, "
                                 "economy/daily.rs, the constant "
                                 "`flattens_at` sweeps for charter bar "
                                 "B4",
            "vix_return_exponent 1.4483 and vix_return_level_exponent "
            "0.4483": "the two exponents of the down law. They are why the "
                      "fear term is a function of C rather than a constant, "
                      "and why it is 8.6 times SMALLER at the shipped "
                      "ceiling than the 108.63 the solve used",
            "vix_mean_reversion 0.27": "what the ceiling clamps is the "
                                       "STATE after `x + 0.27 (target - "
                                       "x)`. The reversion rate does not "
                                       "enter the condition above, whose "
                                       "fixed point is `implied(C) + F(C)` "
                                       "at any rate; it is recorded because "
                                       "it is what makes the graded range's "
                                       "image on the state from rest a "
                                       "fraction of the target's, and it "
                                       "moved from 0.10 with the gain",
            "implied(C)": "MEASURED, and the whole of the residual: the "
                          "settled read-back at a pin, 51.81 at pin 108 "
                          "and 77.65 at pin 200, whose spread across ten "
                          "rosters carried through the local slope is "
                          "+/- 8.64 on C*. The ladders before b4fix7 ran "
                          "a 40-session burn sized for a persistence of "
                          "0.97 where the factor's is 0.979 and read the "
                          "settled level 9 per cent low, which is how the "
                          "value this replaces (173.1087) came to sit "
                          "under its own condition",
            "vix_target_shock_cap 158.8524": "ORDERING WITHDRAWN 2026-09-14. "
                                             "This "
                                             "term used to read 'must stay "
                                             "above the ceiling or the cap "
                                             "binds first'. On pt-v19 the "
                                             "cap is 22.4771 points BELOW "
                                             "the ceiling and nothing "
                                             "breaks: the cap truncates an "
                                             "additive term of the TARGET "
                                             "and the ceiling truncates the "
                                             "STATE, so neither preempts the "
                                             "other at any value. A cap "
                                             "under the ceiling makes the "
                                             "ceiling less sticky, not "
                                             "more. The property that IS "
                                             "load-bearing -- the cap cannot "
                                             "bind where the clamp does "
                                             "not -- holds exactly, because "
                                             "the cap is the spike's "
                                             "supremum. See that entry's "
                                             "`ordering` field",
        },
        "solve": {
            "condition": "C - implied(C) >= F(C), a LOWER BOUND on the "
                         "ceiling, on the settled blend-off pin ladder",
            "as_solved": "F constant at 108.63, the level-blind law: "
                         "bracket pins 180 and 200, C* 181.3295, "
                         "tolerance 8.64",
            "as_it_ships": "F(C) = 8.83 * 6.39 ** 1.4483 * C ** -0.4483. "
                           "F(181.3295) = 12.5920, so the condition holds "
                           "for any settled read-back under 168.7375. The "
                           "closed-form map re-run with today's dials reads "
                           "implied(181.3295) = 71.88 / 70.15 / 75.89 on "
                           "the three b4fix3 rosters, and the largest "
                           "read-back the engine admits at that VIX -- the "
                           "factor variance pinned at its own 32x clamp -- "
                           "is 121.765 / 124.962 / 134.477. Both are under "
                           "168.74, the second as a bound rather than an "
                           "estimate",
            "bracket": "pins 180 and 200",
            "tolerance": 8.64,
            "met": True,
        },
        "why_the_solve_was_not_retaken": "The smallest C meeting the "
            "condition on the shipping law is 55.975 / 56.329 / 58.430 at a "
            "variance-level multiplier of 1.0 and 63.361 / 64.098 / 66.691 "
            "at 2.0 (closed-form map, blend off, three rosters). "
            "Adopting it WOULD restore the "
            "cap/ceiling ordering, and it is refused: the measured maximum "
            "VIX on this vector is 60.59 over twelve rosters at 504 days and "
            "b4fix9's gain-0 census read a highest VIX of 73.9 and a highest "
            "read-back of 93.2, so a ceiling at 56 to 67 sits INSIDE the "
            "record's own realised range and would clip. The `derived` kind "
            "on this entry rests on charter bar B3's argument that a bound "
            "which never binds cannot have been tuned; a ceiling that binds "
            "has no such defence, and a value chosen because it restores an "
            "ordering is the defect the campaign exists to prevent. What the "
            "arithmetic shows is that the condition stopped CHOOSING a "
            "value: it is a bound, 181.3295 satisfies it with about ten "
            "times the margin it had, and the tightness of the derivation is "
            "demoted rather than the value moved. The closed-form map used "
            "reproduces b4fix7's own solve as a control -- at the "
            "level-blind law and gain 17.0 it returns 180.183 / 177.887 / "
            "185.861 against the ladder's 181.3295 -- but carries b4fix3's "
            "roster constants, from a build without the slow variance level "
            "or the sector loading. A pin ladder on the shipped vector is "
            "what would sharpen the 56 to 67, and is a multi-seed run",
        "source": "the project's unpublished design notes, for the solve "
                  "on the settled pin ladder and for its re-derivation on "
                  "the shipping law; "
                  "rust/src/params.rs, ModelParams::pt_v19. The relations "
                  "the value rests on are asserted by "
                  "`economy::daily::a_graded_session_moves_the_state_"
                  "its_reversion_share_of_the_way_to_its_target`, "
                  "`a_vix_at_the_ceiling_is_held_there_iff_the_target_"
                  "is_at_or_above_it` and "
                  "`the_default_ceiling_is_pinned_to_its_solve_and_the_"
                  "cap_ordering_is_withdrawn`, on "
                  "`update_economy_daily` itself with a silent RNG. "
                  "All three were RED on pt-v19 from the composed "
                  "vector until 2026-09-14 and are GREEN now: the "
                  "module asserted a ONE-LAW, LEVEL-BLIND response "
                  "and the preset ships a two-law level-dependent "
                  "one, so the tests were stale and were rewritten "
                  "against the derived law. The "
                  "ceiling relation itself did not change: what "
                  "moved is the threshold read-back that pins a "
                  "state to the clamp, from -73.67 under the "
                  "level-blind law at a cap of 255 to 134.74 under "
                  "the shipped one, because the response at the "
                  "ceiling carries C^-0.4483 and the zero-mean "
                  "term is negative there",
        "clip_rate": {
            "at_gain_0": "0 of 30,240 seed-days on 120 rosters at 252 "
                         "sessions, highest VIX 73.9, highest read-back "
                         "93.2 (b4fix9 gain-0 census, ceiling 173.1; a "
                         "ceiling of 181.33 is above both). The 95 per "
                         "cent upper bound on a rate that reads zero in "
                         "30,240 is 1.2e-4 per seed-day",
            "at_173.1087_with_the_blend": "0 of 30,240, highest VIX 120.38 "
                                          "(b4fix6, b4fix7)",
            "at_108.63": "4 of 30,240 on 3 rosters. Decomposed per day: "
                         "on three of the four the read-back ALONE was "
                         "above the ceiling (146.17, 142.58, 114.10) "
                         "with sessions of -10.31, -4.10 and -9.73 per "
                         "cent; the fourth carried a read-back of 96.99 "
                         "and a -3.46 per cent session. The clamp was "
                         "binding on the identity's own level on "
                         "variance excursions of 8.5 to 30 times the "
                         "factor's base, with the fear channel a "
                         "passenger",
        },
        "what_the_condition_is_not": "sufficient for the state the VIX "
                                     "carries when it reaches a ceiling. "
                                     "`implied(C)` on the ladder is the "
                                     "settled level at a pin; on the "
                                     "days the state reached 108.63 the "
                                     "identity read 114 to 146, because "
                                     "the variance was at an excursion "
                                     "and not at its target. At any "
                                     "ceiling the read-back can exceed by "
                                     "108.63, a graded session holds a "
                                     "VIX on the clamp; with the factor "
                                     "at its 32x clamp that is a "
                                     "read-back of 176 to 190 and a "
                                     "ceiling near 300. What makes "
                                     "173.1087 inert on the record is "
                                     "that the STATE does not reach it, "
                                     "measured, and not the condition",
        "note": "CHARTER BAR B3, ruled 2026-09-12 (RULINGS R15): a bound "
                "that never binds on the record cannot have been tuned "
                "against any graded statistic, so inertness satisfies B3 "
                "and the entry stays `derived`, with the condition, the "
                "solve and the measured clip rate as its evidence. Two "
                "earlier values are withdrawn: 108.63, 'the image of the "
                "range the tape grades under the fear response', which "
                "read a term of the target as a bound on the state (fear "
                "alone, from rest, reaches 34 to 36); and 173.1087, the "
                "solve of this condition on a 40-session-burn ladder, "
                "which sat 8 under the settled crossing on the same map",
    },
    "vix_level_persistence": {
        "kind": "derived",
        "presets": {"pt-v19": 0.9979, "pt-v20": 0.9979, "pt-v21": 0.9979, "pt-v22": 0.9979, "pt-v23": 0.9979},
        "identity": "the year-to-year persistence of the tape's VIX regime, "
                    "as a daily AR(1): the lag-one autocorrelation of the 35 "
                    "yearly medians of log VIX (1990-2024) is 0.590, and "
                    "0.590^(1/252) = 0.99791 (half-life 331 sessions)",
        "terms": {"0.590": "lag-one autocorrelation of the yearly medians of "
                           "log ^VIX, 35 calendar years with over 200 "
                           "sessions; lag two 0.261",
                  "yearly median": "what a calm year and a crisis year "
                                   "differ in; the within-year movement is "
                                   "the fast pole's and the GJR triple's"},
        "source": "the yearly medians of log ^VIX, 1990 to 2024, derived "
                  "in the project's unpublished design notes; the two-pole "
                  "fit's 0.9965 is the whole-span "
                  "ACF's slow pole with the crisis decay inside it and was "
                  "measured on vixlevel1 to add within-year variance the "
                  "tape's calm years do not have",
        "date": "2026-09-21",
    },
    "vix_level_sigma": {
        "kind": "derived",
        "presets": {"pt-v19": 0.0181, "pt-v20": 0.0181, "pt-v21": 0.009, "pt-v22": 0.009, "pt-v23": 0.009},
        "pt_v21": "pt-v21 halves the VIX's slow level (0.0181 to 0.009) so the "
                  "leverage memory replaces return-blind volatility of "
                  "volatility instead of adding to it (docs/MODEL.md). The "
                  "identity above gives pt-v20's value; pt-v21's is a "
                  "recomposition graded with its vector",
        "identity": "the era spread the level must add to what the loop "
                    "makes on its own: sigma = sqrt((V* - V0) / A) * "
                    "sqrt(1 - 0.9979^2) = 0.0181, the innovation of a daily "
                    "AR(1) at `vix_level_persistence`",
        "terms": {
            "V* 0.0796": "0.282^2, the tape's yearly-median variance of log "
                         "VIX read by the arms' estimator on the tape's "
                         "process (90% set 0.0435 to 0.159)",
            "V0 0.0133": "what the LAW loop makes with the level off (the "
                         "OFF arm)",
            "A 0.8445": "the share of an AR(1)'s stationary variance a "
                        "year's mean keeps at 0.9979",
        },
        "source": "the project's unpublished design notes, derived on "
                  "LAWC-D; taken by pt-v19's fifth composition",
        "date": "2026-09-23",
        "note": "Not exact: the split `V* = V0 + T^2 A sigma^2` is linear on "
                "a convex loop. Derived on LAWC-D before the calm fix (anchor "
                "weight 0.375, exponent 2.5 below the anchor), and not "
                "re-derived on pt-v19's own loop. LAWC-D's box read the "
                "yearly-median sd at 0.275 against the 0.282 target",
        "superseded": "0.0173 from the ptv19gjr composition (2026-09-21) to "
                      "the fifth, DERIVED as the innovation giving the level "
                      "its stationary spread at `vix_level_persistence`: "
                      "0.2667 * sqrt(1 - 0.99791^2) = 0.01723, with 0.2667 "
                      "the sd of the yearly medians of log ^VIX over 35 "
                      "years (variance 0.0711). That spread was the VIX's "
                      "own, measured on the loop's OUTPUT; "
                      "`vix_level_loop_gain` divided the loop back out",
    },
    "garch_vix_exponent": {
        "kind": "undetermined",
        "presets": {"pt-v16": 2.0, "pt-v18": 2.0, "pt-v19": 2.0, "pt-v20": 2.0, "pt-v21": 2.0, "pt-v22": 2.0, "pt-v23": 2.0},
        "what_would_determine_it": "a box on the PAIR this dial belongs "
                                   "to, because the shipped 2.0 is the "
                                   "market factor's exponent borrowed for "
                                   "the roster and nothing measured it on "
                                   "the names. What the channel is: a "
                                   "name's GJR level `garch_omega` is one "
                                   "constant whose unconditional variance "
                                   "is 3.42e-5, under the clamp floor for "
                                   "eight of the twelve sectors and at most "
                                   "2.2x it for the other four, so the name "
                                   "rests on the floor and the shock rather "
                                   "than on the constant. The floor is "
                                   "`garch_floor_multiple` times "
                                   "`base * (1 - c + c (vix / anchor)^e)`. "
                                   "That reference is the only place a "
                                   "name's variance reads the VIX as a "
                                   "LEVEL. Everything else it gets from "
                                   "the regime arrives as a SHOCK: "
                                   "`close_day_with` feeds the recursion "
                                   "the day's `random_noise`, which "
                                   "`market/factors.rs` builds as "
                                   "`market_component * crash_amplifier + "
                                   "tilt_recentre + sector_component + "
                                   "idiosyncratic_noise`, so the market "
                                   "factor re-excites the name at a gain "
                                   "of `(alpha + gamma / 2) / (1 - beta)`. "
                                   "Measured on the held roster at a VIX "
                                   "of 5 against 65 (40 names, "
                                   "`Universe.random(40, seed=111)`, "
                                   "medians over 60 graded days): the "
                                   "reference moves 2.28x, a name's GARCH "
                                   "variance 5.41x, the variance the tick "
                                   "draws with 3.57x, and at coupling 0.0 "
                                   "the same three read 1.00x, 4.61x and "
                                   "3.16x. What the tape asks for instead "
                                   "is a law: its names scale like its "
                                   "index, realised volatility ~ "
                                   "`VIX^0.7088`, so a name's variance "
                                   "reference must go as `VIX^1.4176`. A "
                                   "blend is a law only at `c = 1`, so the "
                                   "value is a PAIR -- `garch_vix_coupling` "
                                   "1.0 with this dial at twice the tape's "
                                   "exponent -- and a box on that pair, "
                                   "carrying the VIX row at 252 and 504, "
                                   "is what would determine it. Nothing "
                                   "here is fitted to the lever row: "
                                   "0.7088 is the tape's own exponent",
    },

    "jump_idio_vix_decoupled": {
        "kind": "undetermined",
        "presets": {"pt-v16": 0.0, "pt-v18": 0.0, "pt-v19": 0.0, "pt-v20": 0.0, "pt-v21": 0.0, "pt-v22": 0.0, "pt-v23": 0.0},
        "what_would_determine_it": "a derivation of how the idiosyncratic "
                                   "jump arrival rate should couple to the "
                                   "VIX. The 2026-09-20 factorial's idio "
                                   "family, which carried this dial at 1.0 "
                                   "with the excitation on, moved no graded "
                                   "row beyond noise in 32 of 32 pairs at "
                                   "either horizon, so the panel "
                                   "cannot choose between 0.0 and 1.0 and "
                                   "the recomposition took pt-v18's 0.0",
    },

    "market_vol_gamma": {
        "sandwich_bread": "CORRECTED 2026-09-14, defect-15: these bars were computed with the EXPECTED information in the sandwich's bread where Bollerslev-Wooldridge uses the OBSERVED HESSIAN. `arch` reproduces every point estimate to the sixth decimal and none of these bars; substituting the Hessian into our own sandwich reproduces `arch` to under 2e-6 with every other line unchanged. The information-matrix equality that would make the two forms equivalent FAILS here and fails in the beta corner -- fifteen of sixteen elements of H - A within 0.4 se of zero, `(beta, beta)` at -4.44 -- so the expected form loses its justification and the Hessian form keeps its own. The year-block bootstrap agrees in direction. No shipped VALUE moves and the likelihood ratio 305 is untouched, so the GJR term's adoption is unaffected. ",
        "composed": "shipped on pt-v19 from 2026-09-14, left on 2026-09-20 with the market variance family, returned on 2026-09-21 with `market_vol_alpha` and `market_vol_beta` (ptv19gjr): the three are one fit",
        "kind": "measured",
        "date": "2026-09-07",
        "estimator": "GJR-GARCH(1,1) by Gaussian quasi-maximum "
                     "likelihood on the tape's index log returns, whole "
                     "span, fitted beside a symmetric GARCH(1,1) on the "
                     "same series and window by the same estimator, and "
                     "compared by likelihood ratio",
        "script": "the GARCH(1,1) quasi-maximum-likelihood estimator of "
                  "the project's unpublished design notes, extended "
                  "to the GJR form (the score recursion gains the term "
                  "`1[r < 0] r^2`), with a Bollerslev-Wooldridge sandwich "
                  "for the bars",
        # The GJR fit's OWN sandwich bar. This entry shipped for a day
        # with its point estimate pasted into the bar field, and then
        # with no bar at all while the symmetric fit's bars sat on the
        # other two coefficients of the same triple. The three bars
        # below are from one fit of the GJR form on the same 8,959
        # returns the symmetric fit used: Bollerslev-Wooldridge sandwich,
        # residual kurtosis E[z^4] 5.06. The likelihood ratio stays
        # beside it because it is the evidence the term is there at all.
        "estimate": 0.1556,
        # Was 0.0180 under the expected-information bread; see the
        # `sandwich_bread` note on this entry.
        "standard_error": 0.0236,
        # THE FITTED MODEL IS NOT THE APPLIED MODEL, recorded 2026-09-14
        # (defect-16).
        "applied_form": "FITTED with a FREE omega: `s2 = omega + (alpha + "
                        "gamma 1[r<0]) r^2 + beta s2`, four parameters, "
                        "omega 0.020241. APPLIED VARIANCE-TARGETED: "
                        "rust/src/market/factor_vol.rs `component_step` "
                        "sets `omega = (1 - alpha - beta - gamma/2) * "
                        "target_variance`. The `gamma/2` rebate this "
                        "entry's `source` already describes is one half of "
                        "that expression; the other half, unrecorded until "
                        "now, is that the WHOLE intercept is pinned to the "
                        "target rather than carried from the fit. THE GAP: "
                        "the fitted model's unconditional variance is "
                        "0.965629 against the tape's var(r) = 1.305298, "
                        "0.7398 of it; targeting sets that to one, an "
                        "intercept of 0.027361 against 0.020241, +1.461 "
                        "omega bars. Re-fitting the triple under the "
                        "constraint gives alpha 0.011047, gamma 0.170056, "
                        "beta 0.888355 -- this coefficient moves +0.014495, "
                        "the +0.80 bars the defect recorded against the "
                        "WITHDRAWN 0.0180 and +0.62 against the corrected "
                        "0.0236. The restriction is REJECTED (LR 7.058 on 1 "
                        "df, p 0.0079); the triple's location is not (joint "
                        "Wald 4.111 on 3 df, p 0.25); the constraint is "
                        "absorbed in persistence, 0.979038 -> 0.984431, "
                        "+1.142 of its 0.004724 bar. The likelihood ratio "
                        "305 on one degree of freedom that adopts the GJR "
                        "term at all is measured on the FREE-omega fits on "
                        "both sides and is untouched by any of this",
        "residual": {
            "kind": "likelihood ratio against the symmetric GARCH(1,1)",
            "statistic": 305.0,
            "degrees_of_freedom": 1,
            "nll_gjr": 3551.49,
            "nll_symmetric": 3703.97,
            "sandwich_correlations": "corr(alpha, gamma) +0.12, "
                                     "corr(gamma, beta) -0.21, "
                                     "corr(alpha, beta) -0.48",
        },
        "presets": {"pt-v19": 0.1556, "pt-v20": 0.1556, "pt-v21": 0.06, "pt-v22": 0.06, "pt-v23": 0.06},
        "pt_v21": "pt-v21's 0.06 moves the fast component's shock loading into "
                  "its carry at unchanged persistence (this 0.1556 to 0.06, "
                  "`market_vol_beta` 0.8946 to 0.9446, so alpha + beta + "
                  "gamma/2 stays 0.979), so the leverage memory can replace "
                  "return-blind volatility of volatility (docs/MODEL.md). A "
                  "recomposition, not a re-fit: the standard error above is "
                  "the GJR fit's bar for 0.1556",
        "identity": "the tape's leverage response, at a LIKELIHOOD RATIO "
                    "of 2 * 152.5 = 305 on one degree of freedom. Same "
                    "tape, same window, same estimator:\n"
                    "  GARCH(1,1) omega 0.0190 alpha 0.1059 beta 0.8787 "
                    "NLL 3703.97\n"
                    "  GJR(1,1)   omega 0.0202 alpha 0.0066 gamma 0.1556 "
                    "beta 0.8946 NLL 3551.49\n"
                    "The GARCH derivation in the project's unpublished "
                    "design notes: 'the real index's "
                    "variance responds to DOWN moves almost exclusively; "
                    "the symmetric 0.1059 is the pseudo-true symmetric "
                    "approximation of that.' This ships the fit rather "
                    "than the approximation, so `market_vol_alpha` and "
                    "`market_vol_beta` carry the GJR triple's values and "
                    "not the symmetric fit's -- the three are ONE "
                    "measurement and moving any of them alone would ship "
                    "a vector no fit produced",
        "source": "the GJR fit above, on the tape's index log returns. "
                  "The dial is applied at "
                  "rust/src/market/factor_vol.rs `component_step`, which "
                  "loads `alpha + gamma` on a down day and `alpha` on an "
                  "up one and gives back `gamma/2` through omega, so it "
                  "redistributes variance between the two states rather "
                  "than adding any; it passes 0.0 for the SLOW "
                  "component, which is where the fit does not reach",
        "note": "WHY IT WAS ADOPTED, having been recorded and declined. "
                "The GARCH derivation left it open because "
                "`market_vol_gamma` was outside its dial list. What made "
                "it necessary is the "
                "envelope's SHAPE panel -- the fourteen rows measured on "
                "the HELD roster, which is the protocol that certifies "
                "`excess_kurtosis`. With the symmetric fit that row read "
                "6.7284 at 504 days against a band floor of 7.1, 13 of "
                "14 in band; with the triple it reads 7.3005 and 14 of "
                "14 at both horizons. The symmetric approximation spreads "
                "a one-sided response evenly and discards most of the "
                "fourth moment with it. MEASURED, b4fix5. The registered "
                "risk -- that putting variance behind down moves would "
                "cost `index_tail_dn3_pct`, which counts down moves -- "
                "did not materialise: the tail improved, 1.8194 to "
                "1.3280 at 252. The GJR fourth-moment coefficient "
                "`3a^2 + 3ag + 1.5g^2 + 2ab + bg + b^2` is 0.9908, under "
                "one, so the finite fourth moment survives the asymmetry",
    },
    "market_vol_vix_exponent": {
        # THE FIFTH COMPOSITION (2026-09-23) REPLACED THE VALUE AND ITS KIND.
        # 4.9 was derived for the EXCURSION form's fixed point, and pt-v19
        # left that form the same day; the identity below it no longer
        # describes anything that ships, so it is kept in `superseded` and
        # the entry records what 4.0 is: a ladder reading, not a derivation.
        "kind": "undetermined",
        "presets": {"pt-v19": 4.0, "pt-v20": 4.0, "pt-v21": 4.0, "pt-v22": 4.0, "pt-v23": 4.0},
        "what_would_determine_it": (
            "the anchor form's own identity against the tape's crisis lever, "
            "the analogue of the excursion form's `e = 2 s / (2 - s)` below. "
            "FITTED: 4.0 is read off route 1's exponent ladder, where the "
            "held-VIX index lever lands near the tape's (10.34x against "
            "10.50x at 4.0), and route 1's blend result lists it under what "
            "is fitted (the project's unpublished design notes). Above the "
            "anchor only since the "
            "fifth composition: below it the target reads "
            "`market_vol_vix_exponent_below`. It is load-bearing -- the level "
            "law's knee, eta and cap were read off the engine's held map at "
            "4.0 -- so a derivation that moved it would move those too"),
        "superseded": (
            "4.9 from the third composition (2026-09-21) to the fifth, "
            "DERIVED: the exponent at which the excursion form's fixed point "
            "carries the tape's crisis lever. Under `target = base (1 - c + "
            "c (VIX / I)^e)` with the read-back `I ~ sqrt(v)`, a held VIX "
            "settles the variance at `v ~ VIX^(e / (1 + e/2))`; the tape's "
            "6.16x of volatility for 13x of VIX is `v ~ VIX^1.42`, so `e = "
            "2 s / (2 - s)` = 4.9 at s = 1.42 (6.16x the real crisis lever, "
            "annualised volatility above VIX 45 over below VIX 12 on the "
            "reference roster; 13x the lever protocol's held VIX 65 over "
            "held VIX 5; the read-back rising 3.0x at the square and 4.6x at "
            "4.9), derived in the project's unpublished design notes on "
            "2026-09-21. 2.0, the literal "
            "square, from pt-v1 to the 2026-09-21 composition"),
        "date": "2026-09-23",
    },
    "vix_level_loop_gain": {
        "kind": "derived",
        "presets": {"pt-v19": 1.79, "pt-v20": 1.79, "pt-v21": 1.79, "pt-v22": 1.79, "pt-v23": 1.79},
        "identity": "the running loop's transmission of the level into the "
                    "VIX at the derived spread. The transmission rises with "
                    "the spread, so the gain is the self-consistent solution "
                    "of `gain = T(sigma / gain)`, interpolated between two "
                    "measured cells on the LAW loop",
        "terms": {
            "1.75": "the transmission measured at the shipped spread",
            "1.78": "the transmission measured at 1.27 times it",
            "form": "engine.rs `vix_level_sigma_applied`: the innovation "
                    "and the stationary opening divided by the gain",
        },
        "source": "the project's unpublished design notes, derived on "
                  "LAWC-D; taken by pt-v19's fifth composition",
        "date": "2026-09-23",
        "note": "Checked on the box: LAWC-D's transmission reads 1.78 [1.69, "
                "1.88] against the 1.79 it was set to. Interpolated, not "
                "solved to a tolerance, so no `solve` is claimed. Derived "
                "before the calm fix and not re-derived on pt-v19's own loop",
        "superseded": "2.4684 from the third composition (2026-09-21) to "
                      "the fifth, DERIVED as `1 / (1 - h)` with `h = "
                      "ln(ratio) / ln 13` the read-back's held-VIX "
                      "elasticity on the excursion form: the read-back rose "
                      "4.60x for 13x of held VIX at `market_vol_vix_exponent` "
                      "4.9, so h = 0.595 (1.7486 at the square), derived "
                      "in the project's unpublished design notes on "
                      "2026-09-21. The "
                      "form it read no longer ships",
    },
    "crisis_epicentre_extra": {
        "kind": "derived",
        "presets": {"pt-v19": 1.93, "pt-v20": 1.93, "pt-v21": 1.93, "pt-v22": 1.93, "pt-v23": 1.93},
        "identity": "the median of the tape's three epicentre episodes: the "
                    "epicentre sector's episode volatility over the median "
                    "sector's, per-sector volatility being the median over the "
                    "roster's 39 real names of each name's episode volatility "
                    "over its own calm-day volatility (VIX under 12); 2.43 in "
                    "2008-09, 1.93 in 2011, 1.41 in 2020. The epicentre is the "
                    "sector furthest above the episode's median if 1.3x or more "
                    "above it, a rule stated before the numbers were read; "
                    "2000-02 and 2022 have none, so `none` carries 0.4 of the "
                    "draw and financial_services 0.6",
        "terms": {"episodes": "2000-09..2002-10, 2008-09..2009-04, 2011-08..2011-11, "
                              "2020-02..2020-05, 2022-01..2022-12 on ^VIX and the "
                              "roster's names via tools/shadow/data.py",
                  "applied multiples": "the dial is on a name's TOTAL volatility; "
                                       "the market component is untouched, so the "
                                       "pair on the non-market parts is solved from "
                                       "the tape's ratio and conservation of the "
                                       "roster's non-market variance: g_up 2.037 on "
                                       "the epicentre, g_down 0.802 on the rest, at "
                                       "the measured market share 0.3916 and "
                                       "financials' share 0.1019 (`crisis_epicentre_solve`)",
                  "weights": "`Sector::crisis_weight` in rust/src/sectors.rs; the "
                             "four engine sectors with no name on the tape carry "
                             "0.0 as undetermined"},
        "source": "the epicentre derivation of 2026-09-22 in the "
                  "project's unpublished design notes, on ^VIX and the "
                  "roster's names via tools/shadow/data.py; shipped "
                  "0.0 from the build on 2026-09-22 until the fourth "
                  "composition the same day",
        "date": "2026-09-22",
    },
    "market_vol_alpha": {
        "composed": "shipped on pt-v19 from 2026-09-14, returned to pt-v18's on 2026-09-20 by the 2^6 factorial, which measured the market variance family as one block, and returned to pt-v19 on 2026-09-21 when a later run measured the block's three parts apart: the cost the factorial saw was the factor level's, and this value with the slow pole and the regime level on the VIX law is the first vector to pass the whole gate",
        "sandwich_bread": "CORRECTED 2026-09-14, defect-15: these bars were computed with the EXPECTED information in the sandwich's bread where Bollerslev-Wooldridge uses the OBSERVED HESSIAN. `arch` reproduces every point estimate to the sixth decimal and none of these bars; substituting the Hessian into our own sandwich reproduces `arch` to under 2e-6 with every other line unchanged. The information-matrix equality that would make the two forms equivalent FAILS here and fails in the beta corner -- fifteen of sixteen elements of H - A within 0.4 se of zero, `(beta, beta)` at -4.44 -- so the expected form loses its justification and the Hessian form keeps its own. The year-block bootstrap agrees in direction. No shipped VALUE moves and the likelihood ratio 305 is untouched, so the GJR term's adoption is unaffected. ",
        "kind": "measured",
        "date": "2026-09-07",
        "estimator": "GJR-GARCH(1,1) by Gaussian quasi-maximum "
                     "likelihood on the tape's index log returns, whole "
                     "span, with a Bollerslev-Wooldridge sandwich "
                     "covariance; the symmetric GARCH(1,1) fit on the "
                     "same series is recorded beside it",
        "script": "the GARCH(1,1) quasi-maximum-likelihood estimator of "
                  "the project's unpublished design notes, in its "
                  "GJR form; numpy-only Gaussian QMLE, no scipy",
        # THE BAR IS THE GJR FIT'S, FOR THE GJR VALUE. This entry shipped
        # for a day carrying the symmetric fit's bar (0.0093, which
        # belongs to 0.1059) beside the GJR value 0.0066. The sandwich on
        # the GJR fit itself reads 0.0109, so the shipped alpha is 0.6
        # standard errors from zero: the tape's variance responds to
        # down moves through gamma and the symmetric-term alpha is not
        # distinguishable from nothing. That is a property of the tape
        # and is recorded rather than smoothed over.
        "estimate": 0.0066,
        # Was 0.0109 under the expected-information bread; OURS WAS THE
        # WIDER ONE here, 1.33x, so the correction tightens it.
        "standard_error": 0.0082,
        # THE FITTED MODEL IS NOT THE APPLIED MODEL, recorded 2026-09-14
        # (defect-16).
        "applied_form": "FITTED with a FREE omega: `s2 = omega + (alpha + "
                        "gamma 1[r<0]) r^2 + beta s2`, four parameters, "
                        "omega 0.020241. APPLIED VARIANCE-TARGETED: "
                        "rust/src/market/factor_vol.rs `component_step` "
                        "sets `omega = (1 - alpha - beta - gamma/2) * "
                        "target_variance`, so there is no omega dial and "
                        "the recursion's unconditional variance is the "
                        "engine's target by construction. THE GAP: the "
                        "fitted model's own unconditional variance is "
                        "omega/(1 - alpha - gamma/2 - beta) = 0.965629 "
                        "against the tape's var(r) = 1.305298, i.e. 0.7398 "
                        "of it; variance targeting sets that ratio to one, "
                        "which on this tape is an intercept of 0.027361, "
                        "+1.461 of omega's own corrected bar (0.00487). "
                        "Re-fitting the triple under the constraint gives "
                        "alpha 0.011047, gamma 0.170056, beta 0.888355 -- "
                        "this coefficient moves +0.004430, which is +0.41 "
                        "of the withdrawn expected-information bar and "
                        "+0.54 of the corrected one. The restriction is "
                        "REJECTED by the tape (likelihood ratio 7.058 on 1 "
                        "df, p 0.0079) but the triple's LOCATION is not "
                        "(joint Wald 4.111 on 3 df, p 0.25): the fit "
                        "absorbs the constraint by raising persistence "
                        "0.979038 -> 0.984431, +1.142 of its own 0.004724 "
                        "bar. Nothing is adopted from this -- the level the "
                        "constraint pins is the TAPE's and the engine's is "
                        "set independently by `market_factor_sigma`, so the "
                        "rejection does not transfer -- but the applied "
                        "model runs the factor's unconditional variance "
                        "1.352x, +16.3 per cent in volatility, above where "
                        "an intercept carried across as a fraction of the "
                        "target would put it, and nothing checks the two "
                        "against each other",
        "presets": {"pt-v16": 0.28035004, "pt-v18": 0.28035004,
                    "pt-v19": 0.0066, "pt-v20": 0.0066, "pt-v21": 0.0066, "pt-v22": 0.0066, "pt-v23": 0.0066},
        "identity": "GJR(1,1) by Gaussian QMLE on the tape's index over "
                    "the whole span: omega 0.0202, alpha 0.0066 "
                    "(sandwich se 0.0082), gamma 0.1556 (0.0236), beta "
                    "0.8946 (0.0181); corr(alpha, gamma) +0.12, "
                    "corr(alpha, beta) -0.48. The symmetric fit on the "
                    "same series reads alpha 0.1059 (0.0093), beta "
                    "0.8787 (0.0092), corr -0.88, and is the "
                    "pseudo-true symmetric approximation of this one",
        "source": "the GARCH derivation in the project's unpublished "
                  "design notes, which also sets out the estimator, its "
                  "window and its two residual treatments",
        "note": "A MEASUREMENT REPLACING A SEARCH OPTIMUM, which is "
                "charter bar B3: pt-v14's 0.28035004 carries no error "
                "bar at all. It is only transportable because "
                "`market_vol_vix_excursion` removes the loop's double "
                "count -- finding 4 -- and measured without it the same "
                "value moves the index tail the wrong way, 3.0677 to "
                "3.2271. The 0.65/0.35 mixture dilutes the pair to "
                "about (0.085, 0.895), which is finding 1 and is a "
                "KNOWN RESIDUAL left uncorrected, because inflating a "
                "measured coefficient to cancel a mixture is a constant "
                "compensating for a mechanism",
    },
    "market_vol_beta": {
        "composed": "shipped on pt-v19 from 2026-09-14, returned to pt-v18's on 2026-09-20 by the 2^6 factorial, which measured the market variance family as one block, and returned to pt-v19 on 2026-09-21 when a later run measured the block's three parts apart: the cost the factorial saw was the factor level's, and this value with the slow pole and the regime level on the VIX law is the first vector to pass the whole gate",
        "sandwich_bread": "CORRECTED 2026-09-14, defect-15: these bars were computed with the EXPECTED information in the sandwich's bread where Bollerslev-Wooldridge uses the OBSERVED HESSIAN. `arch` reproduces every point estimate to the sixth decimal and none of these bars; substituting the Hessian into our own sandwich reproduces `arch` to under 2e-6 with every other line unchanged. The information-matrix equality that would make the two forms equivalent FAILS here and fails in the beta corner -- fifteen of sixteen elements of H - A within 0.4 se of zero, `(beta, beta)` at -4.44 -- so the expected form loses its justification and the Hessian form keeps its own. The year-block bootstrap agrees in direction. No shipped VALUE moves and the likelihood ratio 305 is untouched, so the GJR term's adoption is unaffected. ",
        "kind": "measured",
        "date": "2026-09-07",
        "estimator": "GJR-GARCH(1,1) by Gaussian quasi-maximum "
                     "likelihood on the tape's index log returns, whole "
                     "span, with a Bollerslev-Wooldridge sandwich "
                     "covariance; the symmetric GARCH(1,1) fit on the "
                     "same series is recorded beside it",
        "script": "the GARCH(1,1) quasi-maximum-likelihood estimator of "
                  "the project's unpublished design notes, in its "
                  "GJR form; numpy-only Gaussian QMLE, no scipy",
        # As `market_vol_alpha`: the GJR fit's own bar for the GJR value.
        "estimate": 0.8946,
        # Was 0.0085 under the expected-information bread. This is the
        # 2.1x one and the corner where the information-matrix equality
        # fails, which is why it is the largest of the four.
        "standard_error": 0.0181,
        # THE FITTED MODEL IS NOT THE APPLIED MODEL, recorded 2026-09-14
        # (defect-16).
        "applied_form": "FITTED with a FREE omega: `s2 = omega + (alpha + "
                        "gamma 1[r<0]) r^2 + beta s2`, four parameters, "
                        "omega 0.020241. APPLIED VARIANCE-TARGETED: "
                        "rust/src/market/factor_vol.rs `component_step` "
                        "sets `omega = (1 - alpha - beta - gamma/2) * "
                        "target_variance`, so there is no omega dial and "
                        "the recursion's unconditional variance is the "
                        "engine's target by construction. THE GAP: the "
                        "fitted model's own unconditional variance is "
                        "0.965629 against the tape's var(r) = 1.305298, "
                        "0.7398 of it; variance targeting sets that ratio "
                        "to one, an intercept of 0.027361 against the "
                        "fitted 0.020241, +1.461 omega bars. Re-fitting the "
                        "triple under the constraint gives alpha 0.011047, "
                        "gamma 0.170056, beta 0.888355 -- this coefficient "
                        "moves -0.006285, which is the -0.74 bars the "
                        "defect recorded against the WITHDRAWN "
                        "expected-information bar of 0.0085 and -0.35 "
                        "against the corrected 0.0181. That halving is the "
                        "whole effect of defect-15 on this defect: the "
                        "absolute gap is unchanged and its significance is "
                        "not. The restriction is REJECTED (LR 7.058 on 1 "
                        "df, p 0.0079), the triple's location is not (joint "
                        "Wald 4.111 on 3 df, p 0.25), and the constraint is "
                        "paid for in persistence: `alpha + gamma/2 + beta` "
                        "0.979038 -> 0.984431, +1.142 of its own 0.004724 "
                        "bar, fast half-life 6.23 -> about 8 sessions. That "
                        "is the direction that would read at 504 days and "
                        "is the reason this is recorded rather than "
                        "adopted",
        "presets": {"pt-v16": 0.69244622, "pt-v18": 0.69244622,
                    "pt-v19": 0.8946, "pt-v20": 0.8946, "pt-v21": 0.9446, "pt-v22": 0.9446, "pt-v23": 0.9446},
        "pt_v21": "pt-v21's 0.9446 moves the fast component's shock loading "
                  "into its carry at unchanged persistence (`market_vol_gamma` "
                  "0.1556 to 0.06, this 0.8946 to 0.9446, so alpha + beta + "
                  "gamma/2 stays 0.979), so the leverage memory can replace "
                  "return-blind volatility of volatility (docs/MODEL.md). A "
                  "recomposition, not a re-fit: the standard error above is "
                  "the GJR fit's bar for 0.8946",
        "identity": "the same fit as `market_vol_alpha`: beta = 0.8946, "
                    "sandwich se 0.0181, corr(beta, omega) -0.91. The "
                    "GJR persistence `alpha + gamma/2 + beta` is 0.9790; "
                    "the symmetric fit's `alpha + beta` is 0.9846 +/- "
                    "0.0046 against the pt-v14 optima's 0.9728. The "
                    "fourth-moment condition `3a^2 + 2ab + b^2` is 0.993 "
                    "at the symmetric values against the old fast "
                    "component's 1.104, so the factor gains a finite "
                    "fourth moment it did not have",
        "source": "the GARCH derivation in the project's unpublished "
                  "design notes",
        "note": "The derivation's option B would have corrected this value for "
                "the loop, to 0.844, and that note REJECTED the "
                "correction because it depends on `c` (an unprovenanced "
                "dial) and on `s_f` (a roster property), and a value "
                "that depends on the roster belongs in the engine as an "
                "identity rather than in a preset. "
                "`market_vol_vix_excursion` makes the correction "
                "identically zero instead of estimating it: at "
                "`c s_f` = 0 the expression is `beta_tape` exactly. The "
                "dependency is removed, not approximated",
    },
    "crash_amplifier_conditional_sigma": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "the VIX loop's stability condition. Under "
                    "`vix_level_identity` the deterministic map is "
                    "`v -> implied(v)`, the state lives on "
                    "`[10, vix_ceiling]`, and the top of that interval is "
                    "absorbing exactly when `implied(v) >= v` near it, so "
                    "the condition is `(S) implied(v) < v` for every v in "
                    "`(crisis_vix_threshold, vix_ceiling]`. `implied(v)` "
                    "carries the crash amplifier's second moment "
                    "`E[z^2 A^2]` (`market::index_var::amplifier_moments`), "
                    "which at `a = m s` and `c = T / s` grows without bound "
                    "in the regime ratio `s = sqrt(v_f) / "
                    "market_factor_sigma` -- so the map is SUPERLINEAR and "
                    "(S) fails at the ceiling for a large enough excursion, "
                    "whatever any dial is set to. Normalising the shock by "
                    "the tick's own conditional sigma sets `a = m` and "
                    "`c = T`: `E[z^2 A^2]` becomes a constant of the dials, "
                    "the amplified factor block is linear in `v_f` exactly "
                    "as the unamplified one is, `implied(v)` is "
                    "asymptotically linear in `v`, and the map cannot cross "
                    "the diagonal however far the factor variance excurses. "
                    "The value is 1.0 because the dial is a SWITCH with no "
                    "interior: `factors.rs` branches at `== 0.0` and every "
                    "other value selects the same normaliser",
        "terms": {
            "crash_amplifier_slope 0.2": "`m`, unchanged by this and not "
                                         "derived by it. It is the dial "
                                         "whose loop gain B4 exposed, and "
                                         "what this changes is the "
                                         "denomination of its argument, not "
                                         "its size",
            "crash_amplifier_threshold 2.0": "`T`, likewise unchanged. Under "
                                             "the switch it is read in "
                                             "conditional sigmas, so the "
                                             "amplifier fires on the same "
                                             "few per cent of ticks in every "
                                             "regime instead of on a share "
                                             "that rises with the regime",
            "vix_level_identity 1.0": "what makes this a stability question "
                                      "at all. With the identity off the "
                                      "amplifier's moment is not in the "
                                      "VIX's target, the map has no gain "
                                      "through it, and the baseline "
                                      "normaliser costs nothing but the "
                                      "panel rows below",
            "market_vol_alpha 0.28035, market_vol_beta 0.69245":
                "the factor variance's own persistence, which supplies the "
                "excursions the superlinearity converts into a ceiling. NOT "
                "moved: the shipped 0.65/0.35 mixture's fourth-moment "
                "condition is 0.9870, under one, and its dispersion matches "
                "the tape's own GARCH (implied factor kurtosis 13 against "
                "11.3). Recalibrating them was remedy 2 and was declined "
                "because it makes the excursions rarer without making the "
                "map stable",
        },
        "source": "rust/src/params.rs, "
                  "ModelParams::crash_amplifier_conditional_sigma; the "
                  "condition and the closed form are "
                  "rust/src/market/index_var.rs "
                  "(`amplifier_moments`, `index_conditional_variance_terms`) "
                  "and the instrument is tools/calibration/pin_ladder.py. "
                  "The read-back is asserted against "
                  "`factors::calculate_live_factors` itself by "
                  "`the_conditional_normaliser_reproduces_the_index_the_"
                  "tick_builds`, which carries a negative control at 22x "
                  "base variance so a build whose read-back had not followed "
                  "the tick cannot pass it",
        "note": "WHAT IT COSTS, AND WHY THE OLD APPRAISAL DOES NOT SURVIVE. "
                "The alternative normaliser was built and measured on "
                "2026-08-22 and cost 0.03 of volatility clustering, 0.10 of "
                "excess kurtosis and 0.006 of correlation, for 'only the "
                "constancy of the firing rate'. Those figures were measured "
                "on a preset whose VIX could not see the amplifier at all, "
                "so the PRICE was measured and the PURCHASE was not: "
                "constancy buys the loop's stability, which was not on the "
                "ledger. The re-measurement on pt-v19 is in CHANGELOG.md. "
                "What is given up is real and is given up knowingly: with a "
                "constant normaliser the amplifier no longer turns a "
                "variance regime into a correlation regime, which is what "
                "real crises do -- the crisis blend, `sector_vix_coupling` "
                "and the jump coupling carry that, and none of them has an "
                "unbounded loop gain through the read-back. THE DIAL IS A "
                "SWITCH AND BELONGS IN A TWO-LEVEL SET: `atlas.SWITCH_DIALS` "
                "does not exist, so `atlas_survey.ZERO_SHIPPED_RANGES` "
                "carries it with the defect written down -- a Latin "
                "hypercube over [0, 1] never draws zero and would survey it "
                "permanently on",
    },
    "crisis_blend_gain": {
        "kind": "derived",
        "presets": {"pt-v16": 0.8275881, "pt-v18": 0.8275881, "pt-v19": 0.0, "pt-v20": 0.0,
                    "pt-v21": 0.0, "pt-v22": 0.0, "pt-v23": 0.0},
        "identity": "zero, the identity: the tape supports no loading lift. "
                    "Three measured facts, none needing the model. (1) The "
                    "tape's VIX has no crisis attractor: its conditional "
                    "drift by level is negative in every bin above 22.5 at "
                    "five and twenty days, the linear drift above 30 crosses "
                    "zero at 29.6, and crisis spells above 30.88 have a "
                    "median length of two sessions. (2) Its cross-sectional "
                    "correlation is a function of realised common "
                    "volatility, rho = -0.366 + 0.277 log(sigma_ann%), R^2 "
                    "0.69 on 158 21-day sub-windows of the forty-name "
                    "reference roster, and the VIX level adds nothing once "
                    "volatility is in (partial coefficient -0.35). (3) This "
                    "model's factor share of each name's variance already "
                    "gives that curve with no lift: thirty seeds on the held "
                    "roster read slope 0.283 with every populated bin within "
                    "0.03 of the tape's. A lift keyed on the VIX level feeds "
                    "the identity and the VIX target and gives the map a "
                    "stable fixed point at 33 to 36 the tape does not have; "
                    "free-running the shipped model's one-day drift was "
                    "+0.82 at a VIX of 32.5 to 35 against the tape's -0.35",
        "terms": {
            "the tape fit's slope 0.277": "year-block bootstrap sd 0.025 "
                                          "over 2,000 draws; the RESIDUAL "
                                          "of this derivation, which any "
                                          "lift large enough to move the "
                                          "model's slope by one sd exceeds",
            "the model's slope at gain 0": "0.283 on 690 sub-windows, thirty "
                                           "seeds, held roster, b4fix9; "
                                           "bins under 10 / 10-15 / 15-20 / "
                                           "20-30: 0.202 / 0.307 / 0.407 / "
                                           "0.485 against the tape's 0.210 "
                                           "/ 0.321 / 0.428 / 0.507",
            "pt-v16 and pt-v18 at 0.8275881": "pt-v13's search optimum, "
                                              "eight significant figures, "
                                              "no error bar; kept in those "
                                              "presets for bit-identity "
                                              "and not re-derived",
        },
        "source": "the crisis-blend derivation and the b4fix9 result in "
                  "the project's unpublished design notes; "
                  "rust/src/params.rs, ModelParams::pt_v19",
        "what_the_value_costs": "corr_persistence_acf1 on the held roster "
                                "at 504 days reads 0.1493 against a floor "
                                "of 0.19, and abs_return_acf1 and "
                                "vix_ar1_debiased worsen with it: three "
                                "persistence rows the old value was buying "
                                "by holding the model in a crisis regime "
                                "the tape refutes (years above 60 on 18 per "
                                "cent of runs against the tape's 5.7; a "
                                "highest VIX of 120 against 82.69; spells "
                                "with a p90 of 36 sessions against 13). "
                                "The deficit is monthly-scale volatility "
                                "and VIX persistence (VIX acf1 of 21-day "
                                "means 0.46 against the tape's 0.62) and is "
                                "derived on its own; adopted with the row "
                                "red on 2026-09-12",
        "what_the_value_buys": "the tape's VIX distribution on every "
                               "per-year statistic (runs above 60: 3.3 per "
                               "cent against 5.7; highest 73.9 against "
                               "82.69; days above 30.88 5.1 against 7.2 "
                               "per cent), crisis spells with median 2 and "
                               "p90 13 exactly the tape's, a drift with no "
                               "second attractor, index_tail_dn3_pct 0.624 "
                               "and 0.696 in band, excess_kurtosis on the "
                               "held roster at 504 days 8.1160 against a "
                               "floor of 7.1",
    },
    "vix_target_shock_cap": {
        "kind": "derived",
        "presets": {"pt-v16": 45.0, "pt-v18": 45.0, "pt-v19": 158.8524, "pt-v20": 158.8524,
                    "pt-v21": 158.8524, "pt-v22": 158.8524, "pt-v23": 158.8524},
        "identity": "the SUPREMUM of the return spike over the domain the "
                    "update admits, which is the image of `vix_return_clamp` "
                    "evaluated at the VIX floor: `vix_return_gain * clamp ** "
                    "vix_return_exponent * floor ** -vix_return_level_"
                    "exponent`. At pt-v19's law that is 8.83 * 15 ** 1.4483 "
                    "* 10 ** -0.4483 = 158.85236, the literal 158.8524 "
                    "rounding it at 3.9e-5. At the LEVEL-BLIND law pt-v16 "
                    "and pt-v18 ran, `vix_return_level_exponent` is 0 and "
                    "the same expression is the product 17.0 * 15.0 = 255.0. "
                    "The driving return is clamped one step before the spike "
                    "is formed (economy/daily.rs), so a cap AT the spike's "
                    "supremum cannot bind anywhere the clamp does not and "
                    "the pair carries one binding constraint between them "
                    "instead of two",
        "terms": {
            "vix_return_gain 8.83": "the spike's slope, unchanged by this "
                                    "derivation and not derived by it. The "
                                    "17.0 the pt-v16 and pt-v18 rows carry "
                                    "was read at the wrong memory",
            "vix_return_clamp 15.0": "the bound on the driving return, "
                                     "itself outside the 6.39 per cent the "
                                     "tape supplies a conditional median "
                                     "for, so neither dial shapes the "
                                     "response where the tape can grade it",
            "vix_return_exponent 1.4483": "the down law's curvature in the "
                                          "move. `rust/src/params.rs` writes "
                                          "pt-v19's cap as a LITERAL because "
                                          "`powf` is not available in a "
                                          "`const fn`; the identity is "
                                          "asserted in the test suite",
            "vix_return_level_exponent 0.4483": "the down law's fall with "
                                                "the level. It makes the "
                                                "spike DECREASING in the "
                                                "VIX, so the supremum is at "
                                                "the VIX floor and not at "
                                                "any level the state "
                                                "reaches",
            "the VIX floor 10.0": "a literal in the state clamp "
                                  "(economy/daily.rs, `new_state.vix = "
                                  "clamp(..., 10.0, vix_ceiling)`). The "
                                  "supremum argument rests on it: the state "
                                  "is at or above 10 from the second "
                                  "session on",
        },
        "binding": "the session at which the cap would truncate the spike is "
                   "`r_cap(x) = (cap * x ** g / gain) ** (1 / p)`, which is "
                   "15.0000 exactly at the VIX floor and rises to 17.0058 at "
                   "a VIX of 15, 18.8725 at 21, 23.0383 at 40, 36.7817 at "
                   "181.33 and 42.9846 at 300. `vix_return_clamp` at 15 "
                   "binds first everywhere above the floor, with equality "
                   "only at it. The cap also truncates the inflation and "
                   "shock adders, which the spike's supremum does not "
                   "cover -- true at 255.0 as well, and a property of the "
                   "`min` being taken over the sum",
        "ordering": "WITHDRAWN 2026-09-14. This "
                    "entry and `vix_ceiling` both used to assert that the "
                    "cap 'must stay above the ceiling or the cap binds "
                    "first'. On pt-v19 it does not -- 158.8524 against a "
                    "ceiling of 181.3295 -- and the claim has no mechanism "
                    "behind it: the cap truncates an ADDITIVE TERM of the "
                    "VIX target and the ceiling truncates the STATE after "
                    "the reversion step, so there is no expression in which "
                    "they are compared. A cap under the ceiling in fact "
                    "makes the ceiling LESS sticky, which is the direction "
                    "the ceiling's own derivation wants: a state at C is "
                    "held there iff `implied + min(cap, spike) >= C`, so the "
                    "read-back needed to pin the VIX to the ceiling goes "
                    "from -73.67 (none) at a cap of 255 to +22.48 at "
                    "158.8524. The ordering was a coincidence of the "
                    "level-blind law's numbers recorded as an invariant",
        "source": "rust/src/params.rs, ModelParams::vix_target_shock_cap, "
                  "section 'It was a shape parameter, and pt-v19 retires "
                  "it'; the project's unpublished design notes. The guard is "
                  "rust/src/economy/daily.rs, module `fear_response_shape`, "
                  "GREEN since 2026-09-14. It was RED on the shipped "
                  "preset because `the_default_cap_is_the_clamps_own_"
                  "image` compared the cap against the LEVEL-BLIND "
                  "spelling `gain * clamp ** p` = 445.9577 and asserted "
                  "`vix_return_exponent == 1.0`; five of the module's "
                  "six tests failed for the same reason, having been "
                  "written for a one-law response. The image under the "
                  "shipped law carries the level and is evaluated at the "
                  "VIX floor of 10, `gain * clamp ** p * floor ** -g` = "
                  "8.83 * 15 ** 1.4483 * 10 ** -0.4483 = 158.85236, which "
                  "is the spike's supremum over the whole domain the "
                  "update admits and is what the shipped 158.8524 rounds "
                  "up to. Rounding UP is what makes the cap strictly "
                  "inert: the session that would truncate is 15.0000025 "
                  "per cent against a clamp of 15. The rewritten module "
                  "asserts that identity, the cap's binding session at "
                  "seven levels, and the level dependence itself",
        "note": "WHY THE OLD VALUE WAS NOT A BOUNDARY CONDITION, which is "
                "the part a derivation alone does not say. At 45.0 against "
                "a gain of 17.0 the cap bound at 2.647 per cent of session "
                "return, so a -2.7 per cent session and a -6.4 per cent one "
                "produced identical fear -- a SHAPE parameter inside the "
                "graded range, and an undeclared one until "
                "`fear_response_shape` made every preset name it. The "
                "loop-gain run found what "
                "it was doing there: 'vix_target_shock_cap as a brake is "
                "compensating for a read-back that omits the crisis blend', "
                "the index realising 4.0-4.9x the variance V_t priced above "
                "`crisis_vix_threshold` against 1.2-1.4x below it. "
                "`market::index_var` now prices the crash amplifier and the "
                "crisis blend, so the fear arm has a mechanism balancing it "
                "above the threshold and the brake is not load-bearing. "
                "This is charter bar B4: no shipped preset had ever met it",
    },
    "oil_supply_response": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "the value at which supply equals demand in expectation, "
                    "so inventory_change is the noise term alone and "
                    "inventory is driftless",
        "terms": {
            "1.0": "the stationarity condition of the inventory process; "
                   "the 0.15 the term uses is the coefficient already there",
        },
        "source": "rust/src/params.rs, ModelParams::oil_supply_response, "
                  "section 'Why 1.0 is derived and not fitted'",
        "note": "not a matter of degree: the value that makes a random walk "
                "driftless is one value",
    },
    "buyback_payout_share": {
        # The code calls this "the one CHOSEN constant in this era" and
        # sources it to the US large-cap filing record. That is a MEASURED
        # claim, and it carries no residual -- the filing record's
        # across-firm dispersion is cited nowhere -- so it cannot be
        # recorded as measured under this schema. Recording it as
        # undetermined is not a demotion of the source; it is the schema
        # refusing to call a point estimate a measurement.
        "kind": "undetermined",
        "presets": {"pt-v18": 1.0 / 3.0, "pt-v19": 1.0 / 3.0, "pt-v20": 0.75,
                    "pt-v21": 0.9, "pt-v22": 0.9, "pt-v23": 0.9},
        "pt_v21": "pt-v21's 0.9 is the TOTAL payout: pt-v21 pays dividends "
                  "(`dividend_payout_share`) and sets "
                  "`dividend_buyback_substitution`, so a name's buyback share "
                  "is this less its dividend payout. Chosen in the project's "
                  "screens with the dividend dials and graded with pt-v21's "
                  "vector "
                  "(validation/pt-v21/programme/ptv21-registration-18.md); "
                  "like pt-v20's value it is a calibration, not a measurement "
                  "of buybacks",
        "what_would_determine_it": "the dispersion of net buyback yield "
                                   "across the US large-cap filing record "
                                   "the value is taken from. The point "
                                   "estimate is sourced and the spread is "
                                   "not, so there is no error bar to ship "
                                   "beside it and no way to say whether a "
                                   "third is distinguishable from a quarter",
        "declared_chosen_in_source": True,
        "source": "rust/src/params.rs, pt_v18, 'The one CHOSEN constant in "
                  "this era'",
        # pt-v20's value has a different source and a different kind of
        # claim, and the entry says so rather than letting the filing record
        # above stand behind it.
        "pt_v20": "0.75 is a CALIBRATION to the index's one-year drift, not "
                  "a measurement of buybacks. The earnings anticipation and "
                  "the rate sensitivity cost the drift about 0.7 and 0.8 "
                  "points a year; at a third no arm of grid ptv20e6 held "
                  "the level band's floor of 1.1, and the desk read 1.04 at "
                  "0.6 and 1.79 at 0.75 on H126 rate 3 (30 rosters). Grid "
                  "ptv20e7 then passed its 33 rows at 0.75, and the graded "
                  "arm keeps it (box ptv20vr9, B8 the long-run return 7.2 "
                  "against 6.25 plus or minus 2). At the model's median "
                  "earnings yield of 0.0555 it would be a buyback yield of "
                  "about 4.2 per cent, but the index's delivered yield (the "
                  "cap-weighted log rate of the buyback factor) is 2.0 per "
                  "cent on held-out seeds, decaying from 3.3 in year 2 to "
                  "0.8 in year 21; the shipped preset pays no dividends "
                  "(`dividend_payout_share`) "
                  "(validation/pt-v20/programme/ptv20-registration.md, "
                  "tenth and eleventh registrations and 'The graded arm')",
    },
    "sector_factor_sigma": {
        # A DERIVATION EXISTS AND IT IS NOT FOR THIS VALUE. ws-b derived
        # 0.01070690368 by inverting `excess = a + b*sigma^2` onto the real
        # windows' median 0.164, measured residual -0.0016, form tested on a
        # fourth point at -0.0037. pt-v16 and pt-v18 ship 0.008583053614.
        # Those are different numbers, and a residual attaches to the value
        # it was computed for.
        #
        # The design note adds a second reason not to promote it: it was
        # derived on a model whose sector volatility does not run, so
        # whether any value is needed is itself open.
        "kind": "undetermined",
        "presets": {"pt-v16": 0.008583053614, "pt-v18": 0.008583053614, "pt-v19": 0.008583053614, "pt-v20": 0.008583053614,
                    "pt-v21": 0.008583053614, "pt-v22": 0.008583053614, "pt-v23": 0.008583053614},
        "what_would_determine_it": "the same inversion run against the "
                                   "SHIPPED value, or the shipped value "
                                   "replaced by the derived one. A residual "
                                   "of -0.0016 is recorded for "
                                   "0.01070690368 and says nothing about "
                                   "0.008583053614",
        "source": "the project's unpublished design notes, the derived "
                  "pair; the arm is not the shipped value",
        "derivation_exists_for_another_value": 0.01070690368,
    },
    "garch_gamma": {
        # No admissible derived value EXISTS, which is a stronger statement
        # than "not yet derived" and is why this entry is worth writing.
        # Derived from the real leverage effect the GJR asymmetry is 0.6548,
        # which puts persistence at 1.0722 -- non-stationary, 1.28x the
        # largest admissible value, and worse on the omega identity
        # manifold at 1.039. Under either omega no stationary GJR asymmetry
        # reproduces the real -0.042.
        #
        # So the shipped 0.18318536187800277 is a search optimum, and the
        # thing that would derive it is currently proved not to exist.
        "kind": "undetermined",
        "presets": {"pt-v16": 0.18318536187800277,
                    "pt-v18": 0.18318536187800277,
                    "pt-v21": 0.18318536187800277, "pt-v22": 0.18318536187800277, "pt-v23": 0.18318536187800277},
        "what_would_determine_it": "a mechanism change that lets a "
                                   "STATIONARY asymmetry reach the real "
                                   "leverage effect of -0.042. Today the "
                                   "derived value is 0.6548 at a "
                                   "persistence of 1.0722, which "
                                   "`ModelParams.check_stationary` refuses, "
                                   "so no admissible derived value exists "
                                   "and the shipped figure cannot be "
                                   "reached by derivation",
        "source": "the leverage-effect solve in the project's unpublished "
                  "design notes",
        "no_admissible_derived_value": True,
    },
    "garch_beta": {
        # THE INVERSE DEFECT: a derivation the record HAS and the guard
        # could not see. The VIX-dynamics derivation in the project's
        # unpublished design notes derives this value and the module did not
        # carry it, so the dial sat in `UNPROVENANCED` as an admitted gap
        # that was not a gap. The audit that found it also found the
        # reverse case beside it -- see `vix_mean_reversion` -- which is the
        # argument for reading the record and the table against each other
        # rather than either alone.
        "kind": "derived",
        "presets": {"pt-v19": 0.7905, "pt-v20": 0.7905, "pt-v21": 0.7905, "pt-v22": 0.7905, "pt-v23": 0.7905},
        "identity": "`beta = rho - alpha - gamma / 2`: the GJR first-moment "
                    "persistence identity solved for beta at the SHIPPED "
                    "alpha and gamma, with rho the tape's own per-name "
                    "decay rate. 0.9416 - 0.059507211981547736 - "
                    "0.18318536187800277 / 2 = 0.7905 to four places. The "
                    "half in front of gamma is the asymmetry term's "
                    "unconditional share: the indicator is on for half the "
                    "shocks, so it contributes gamma/2 to persistence",
        "terms": {
            "rho": "0.9416, the six-window MEAN of the per-name |r| "
                   "autocorrelation decay rate, sd 0.024, half-life 11.5 "
                   "sessions [6.6, 20.6]; per window 0.9005, 0.9554, "
                   "0.9590, 0.9384 (the 2019-21 crisis window), 0.9669, "
                   "0.9293",
            "alpha": "`garch_alpha` 0.059507211981547736, which pt-v19 does "
                     "not move",
            "gamma": "`garch_gamma` 0.18318536187800277, which pt-v19 does "
                     "not move and which is itself `undetermined` above. "
                     "This derivation takes the shipped asymmetry as GIVEN "
                     "and solves only for the memory; it is not a claim "
                     "about gamma",
        },
        "source": "the VIX-dynamics derivation in the project's "
                  "unpublished design notes, on the tape's per-name decay "
                  "curve",
        "date": "2026-09-12",
        "script": "measurements/decay-curve-504.json: the reference "
                  "roster's per-name |r| autocorrelation, median across 40 "
                  "names, per 504 window, fitted over lags 2 to 60",
        "why_one_exponential": "MEASURED, and it is what makes a single "
                               "beta the right form. Over lags 2 to 60 the "
                               "non-crisis median curve is ONE exponential, "
                               "0.0727 x 0.9468^k (SSE 0.00028), against a "
                               "power law 0.106 k^-0.50 (0.00064) and a "
                               "two-exponential fit whose second component "
                               "lands at a half-life of 0.2 sessions -- "
                               "that is, a lag-one excess of 0.038 on top "
                               "of the exponential, not a second timescale. "
                               "So at the horizons the panel grades, the "
                               "tape's per-name memory is a single "
                               "timescale of 11-13 sessions, and the "
                               "\"hyperbolic\" reading of the decay-shape "
                               "gap is the log-log slope's weighting of "
                               "that one lag-one point",
        "bar": "ONE-SIDED ABOVE, and the bound is a moment condition rather "
               "than an estimator. The median curve gives 0.7957 and -1 sd "
               "gives 0.7661; the +1 sd value, 0.9660, has a GJR "
               "fourth-moment coefficient of 1.004 and is REFUSED. At the "
               "shipped point the coefficient is 0.957 (0.967 at the median "
               "curve) -- under one, and the fragile row is watched",
        "registered_predictions_falsified": "AND THE VALUE SURVIVES THEM, "
                    "which is the distinction this field exists to keep. "
                    "`vixdyn6` ran the three candidates on the composed "
                    "blend-off vector against four predictions registered "
                    "in the derivation before the run. Prediction 1 FALSIFIED: held "
                    "`abs_return_acf20` at 252 read 0.0076 against a "
                    "registered [0.012, 0.035] and a falsification line at "
                    "0.010, and `abs_return_acf1` missed below [0.06, 0.11] "
                    "at 0.053. Prediction 2 FALSIFIED IN THE WRONG "
                    "DIRECTION: `corr_persistence_acf1` at 504 fell to "
                    "0.069 from 0.128. Prediction 3 missed on size "
                    "(volatility +3 per cent against a registered +8 to "
                    "+12) and held on the kurtosis (7.96 to 7.46; tape 13.2 "
                    "+/- 1.3, in band). Prediction 4 HELD: every VIX row "
                    "stayed inside `mr27g0`'s IQR to the third digit, so "
                    "the two subsystems are not coupled through this dial. "
                    "What was refuted is the claim that putting the tape's "
                    "per-name memory into the engine would move the monthly "
                    "rows. The VALUE is that memory and the step to it is "
                    "arithmetic, and the derivation later traces the "
                    "surviving miss to the index's COMPOSITION -- a roster "
                    "of 40 with 5.3 effective names, carrying a non-factor "
                    "variance share a 500-name index does not have -- which "
                    "is not a dial",
        "note": "the cascade in `garch.rs` keeps alpha and gamma and raises "
                "beta per component, so this dial is the base memory and "
                "not the whole of it. 15.3 records that at pt-v19's "
                "per-name dials the cascade's fourth-moment coefficient "
                "passes one from its third component on (0.770, 0.959, "
                "1.032, 1.058, 1.066, 1.069) and its joint second-moment "
                "spectral radius is 1.010; that is FLAGGED there against "
                "`garch.rs` and is not a claim this entry makes about this "
                "value, which is admissible on its own",
    },
    "vix_return_gain_up": {
        # THE DOCSTRING'S 2:1 IS REFUTED AND THE SHIPPED PAIR IS SYMMETRIC.
        # The claim that the real up response is about half the down one
        # had no series, window or estimator attached; the tape gives
        # 2.070/2.440 = 0.848 at near-identical bucket sizes, so the up side
        # is about 85 per cent of the down.
        #
        # And the pair that ships is 17.0/17.0 -- a DIAL ratio of 1.000,
        # which every preset from pt-v9 carries. The design note's table
        # labels 0.40 as "shipped"; 25.0/10.0 is pt-v1 through pt-v8. So the
        # shipped dials sit on the far side of the tape figure from every
        # candidate discussed, not between them.
        #
        # NOT CLAIMED: that the shipped RESPONSE ratio is 1.000. The gains
        # feed a channel with a clamp and a target, so the dial ratio need
        # not be the response ratio, and nobody has measured the shipped
        # one.
        "kind": "undetermined",
        "presets": {"pt-v16": 17.0, "pt-v18": 17.0, "pt-v19": 0.049, "pt-v20": 0.049,
                    "pt-v21": 0.049, "pt-v22": 0.049, "pt-v23": 0.049},
        "what_would_determine_it": "the shipped pair's RESPONSE ratio at 2 "
                                   "per cent, measured the way the tape's "
                                   "0.848 was, and a value for this dial "
                                   "that reproduces it. The tape figure "
                                   "refutes the docstring's 0.5; it does "
                                   "not derive 17.0, and the shipped dial "
                                   "ratio of 1.000 has never been compared "
                                   "with it",
        "source": "a tape refutation recorded in the project's unpublished "
                  "design notes",
        "docstring_claim_refuted": "the real up response is about half the "
                                   "down one; the tape says 0.848",
    },
    "market_vol_slow_gain": {
        "kind": "undetermined",
        "presets": {"pt-v16": 0.05, "pt-v18": 0.05, "pt-v19": 0.05, "pt-v20": 0.05,
                    "pt-v21": 0.05, "pt-v22": 0.05, "pt-v23": 0.05},
        "what_would_determine_it": "a measured slow-component gain. ws-b "
                                   "withdrew this dial as undetermined "
                                   "rather than deriving it; 0.05 is a "
                                   "round number with no series behind it",
        "source": "the withdrawal recorded in the project's unpublished "
                  "design notes",
    },
    "market_vol_slow_persistence": {
        "composed": "shipped on pt-v19 from 2026-09-14, returned to pt-v18's on 2026-09-20 by the 2^6 factorial, which measured the market variance family as one block, and returned to pt-v19 on 2026-09-21 when a later run measured the block's three parts apart: the cost the factorial saw was the factor level's, and this value with the slow pole and the regime level on the VIX law is the first vector to pass the whole gate",
        # The factor's slow pole: the second derivation the record had and
        # this table could not see. Found by the same audit as `garch_beta`
        # above and added on the same day.
        "kind": "derived",
        "presets": {"pt-v19": 0.9913, "pt-v20": 0.9913, "pt-v21": 0.9913, "pt-v22": 0.9913, "pt-v23": 0.9913},
        "identity": "the SLOW POLE of the tape's own variance impulse "
                    "response, read off a two-component fit and carried "
                    "into the mixture as its persistence. One exponential "
                    "is REFUSED (SSE 0.079 against 0.005): the tape is fast "
                    "0.55 at 0.918 (half-life 8 sessions) plus slow 0.45 at "
                    "0.9924 (half-life 91), and the window bootstrap puts "
                    "the slow rho at 0.9913 [0.975, 1.000]. The VIX-side "
                    "measurement -- slow 0.64 at 0.990 "
                    "[0.975, 0.994] -- is the same component seen through "
                    "the VIX and sits inside that bar, which is the check "
                    "that the two estimators are reading one thing",
        "terms": {
            "estimator": "the coefficient of `log RV_{t+k+1..t+k+21}` on "
                         "`r_t` with `V0` controlled, pooled within the 35 "
                         "windows and taken relative to k = 0. Tape "
                         "retention 0.95 / 0.89 / 0.85 / 0.78 / 0.66 / 0.53 "
                         "/ 0.42 / 0.33 / 0.26 / 0.27 at k = 1, 2, 3, 5, "
                         "10, 20, 30, 40, 60, 80",
            "why not a likelihood": "a two-component QMLE of the engine's "
                                    "own recursion on the tape is NOT "
                                    "IDENTIFIED: every start runs the slow "
                                    "pole to the unit root (NLL 3475-3498 "
                                    "against the single GJR's 3536, all on "
                                    "the boundary), which is the known "
                                    "weakness of maximum likelihood for "
                                    "near-unit-root variance components. "
                                    "The impulse response is the estimator "
                                    "here BECAUSE the likelihood is not one",
            "market_vol_slow_weight": "0.35, UNMOVED, and this entry claims "
                                      "nothing about it. The same derivation "
                                      "gives 0.47 "
                                      "[0.19, 0.79] for the weight beside "
                                      "this pole and pt-v19 does not take "
                                      "it, so the weight stays in "
                                      "`UNPROVENANCED` where it belongs",
        },
        "source": "the VIX-dynamics derivation in the project's "
                  "unpublished design notes, on the tape's variance "
                  "impulse response",
        "date": "2026-09-12",
        "script": "`t22`, the impulse-response estimator described under "
                  "`terms` above, applied to forward realised variance",
        "moment_condition": "CHECKED AND NOT BINDING, which is the opposite "
                            "of `garch_beta`'s case and worth recording as "
                            "such. The mixture's second-moment spectral "
                            "radius with the GJR indicator reads 0.9841 at "
                            "the shipped weight 0.35 and this pole, against "
                            "0.9740 at pt-v18's 0.98; at the derived pair "
                            "0.9840. The condition binds only at the bar's "
                            "upper weight (0.79) and a pole of 0.99932, and "
                            "the fitted 6-parameter mixture (radius 1.0033) "
                            "is refused by it as the per-name +1 sd value "
                            "was. The binding constraint on this derivation "
                            "is therefore NOT the moment condition but the "
                            "identification of the slow pole itself, whose "
                            "bar reaches the unit root",
        "registered_predictions_falsified": "as for `garch_beta`, and "
                    "pointing one layer further down. `vixdyn7` ran the "
                    "pole against the predictions registered in 17.5. The "
                    "index's forward-RV retention at k = 40 read 0.29 on "
                    "the pole alone against a registered [0.28, 0.45] "
                    "(marginal; 0.27 on the pair, 0.22 at weight 0.64, "
                    "FALSIFIED there). Held `abs_return_acf20` at 252 read "
                    "0.009 against [0.012, 0.030], FALSIFIED. "
                    "`corr_persistence_acf1` at 504 rose on every arm but "
                    "cleared 0.10 only at weight 0.64, so that row is not a "
                    "factor-memory row either. The VIX's own slow component "
                    "FELL as the slow weight rose -- falsified in DIRECTION "
                    "-- because the slow component's target is damped by "
                    "`market_vol_slow_vix_damp` and carries less of the "
                    "excursion loop. It then derives why the dial cannot "
                    "reach the row: the mixture's closed-form impulse "
                    "response at the SHIPPED slow dials already reads 0.43 "
                    "at k = 40 and 0.28 at k = 60, LONGER than the tape's "
                    "0.33 and 0.26, while the realised index memory reads "
                    "0.25-0.29. The factor is not short of memory; the "
                    "INDEX is, because the factor carries about 55 per cent "
                    "of this roster's index variance and the other 45 per "
                    "cent is short-memory, so the index reads 0.55 x 0.43 "
                    "plus a small term. The value is the tape's pole; what "
                    "is refuted is that moving it buys the monthly rows",
        "note": "The derivation's own read, recorded so the next person does not have "
                "to find it: on the widened-plus-new tables the vector "
                "carrying this pole scores 40.8 at 252 and 46.5 at 504 "
                "against pt-v18's 39.5 and 43.0, the release bar of ahead "
                "at both horizons is NOT met, and the note does not propose "
                "its composed vector. pt-v19 ships the pole regardless. "
                "That is a derived value adopted against the score, which "
                "is the opposite direction from the compensator pattern in "
                "the module note above, and it is stated here rather than "
                "left for a reader to assume the score agreed",
    },
    "vix_variance_premium": {
        # The one MEASURED entry in the table, and the schema was built
        # around what it has to carry: a source, a date, a script, and an
        # error bar. The estimator is a choice and it is named, because
        # this quantity reads 1.076 pooled over one history and 1.252 per
        # calendar year, and the panel's own statistic is a per-window one.
        "kind": "measured",
        "presets": {"pt-v16": 0.252, "pt-v18": 0.252, "pt-v19": 0.252, "pt-v20": 0.252, "pt-v21": 0.252, "pt-v22": 0.252, "pt-v23": 0.252},
        "source": "^GSPC and ^VIX adjusted closes, 1990-01-03 to "
                  "2025-07-30, 8,959 aligned sessions with a return; "
                  "per-calendar-year estimator over 35 years",
        "date": "2026-09-05",
        "script": "a per-calendar-year ratio of the VIX's implied variance "
                  "to the realised variance that follows, in the "
                  "project's unpublished design notes",
        "residual": "the per-year IQR, 1.128 to 1.398 on the ratio, so "
                    "+/- 0.13 on pi. The rolling-252-session estimator "
                    "reads median 1.257, P10 1.049, P90 1.473",
        "estimator": "per calendar year, median of 35. Stated because the "
                     "pooled single-history figure is 1.076 and the "
                     "per-window one is 1.252, and the per-window "
                     "estimator is the like-for-like one for a certified "
                     "panel whose statistic runs on a 252-session window",
        "note": "equality is REFUTED rather than merely unsupported: 32 of "
                "35 calendar years and 92.5 per cent of rolling windows "
                "read above 1.0. The dial is not read at all while "
                "vix_level_identity is 0.0, so this value ships inert in "
                "every preset here -- and a default that is a refuted "
                "identity would be a chosen constant, which is why the "
                "measured value is the default and zero is not",
        "source_docstring": "rust/src/params.rs, "
                            "ModelParams::vix_variance_premium",
    },
    "vix_return_exponent": {
        # A MEASUREMENT EXISTS AND IT IS NOT OF THIS VALUE. The tape's down
        # side fits dVIX = 1.003 |r|^1.1996, R squared 0.9947 over eight
        # bucket medians on 8,960 sessions, standard error 0.0357 -- a 95
        # per cent interval of 1.112 to 1.287, and 1.132 count-weighted.
        # The shipped value is 1.0.
        #
        # 1.0 is the exponent at which the power form reduces to the linear
        # one, so the dial is inert and every preset before it is
        # bit-identical. That is a fact about the code and it is recorded
        # here; it is NOT a derivation of 1.0 as the right exponent, and
        # calling it one is precisely the move this module refuses. A
        # residual attaches to the value it was computed for, and 0.0357
        # was computed for 1.1996.
        #
        # RESOLVED AT 0.8.0, which is what this entry was waiting for. The
        # text above stands for pt-v16 and pt-v18, which still ship 1.0.
        # pt-v19 now ships 1.4483, an engine-shaped fit of the same law on
        # the same tape: the free down-side fit reads `|r|^p V^-g` with
        # p 1.1996 and g 0.49 +/- 0.12, and the standardised form the engine
        # runs takes `g = p - 1`, which puts the pair at 1.4483 / 0.4483.
        # The shipped value IS the
        # measured one, for the first time on this dial.
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "bucket-median regression of dVIX on |r| and the VIX "
                     "level, down sessions, whole span, refitted in the "
                     "engine's own standardised form so the exponent the "
                     "dial carries is the exponent that was fitted",
        "script": "an up-and-down bucket-median fit of the VIX response "
                  "on the tape, recorded with its residual in the same "
                  "derivation",
        "estimate": 1.4483,
        "standard_error": 0.12,
        "residual": {
            "kind": "F against the shipped level-blind form on the same "
                    "bucket medians",
            "statistic": 118.0,
            "note": "the level-blind form is REFUSED at F = 118, so the "
                    "level exponent is not an optional refinement of it",
        },
        "presets": {"pt-v19": 1.4483, "pt-v20": 1.4483, "pt-v21": 1.4483, "pt-v22": 1.4483, "pt-v23": 1.4483},
        "identity": "the down-side response is `gain * |r|^p * V^-g` with "
                    "`g = p - 1`, the one-parameter-fewer standardised "
                    "form; the free fit's g of 0.49 +/- 0.12 contains "
                    "p - 1 = 0.4483",
        "what_would_determine_it": "RESOLVED for pt-v19; for the earlier "
                                   "presets, the question asked on an arm whose "
                                   "index sd is near the tape's, which no "
                                   "arm in wsa16 or wsa17 was, with the "
                                   "shape residual read beside the "
                                   "per-bucket columns "
                                   "(pt-v19's charter). wsa17 could "
                                   "not resolve it: its verdict rests on "
                                   "one bucket holding 336 of 7,560 model "
                                   "sessions against 22 of 8,959 real "
                                   "ones, and dropping that bucket leaves "
                                   "six thousandths of a log unit between "
                                   "the two",
        "source": "the exponent fit of the joint-solve scope, in the "
                  "project's unpublished design notes",
        "derivation_exists_for_another_value": 1.1996,
        "inert_at_shipped_value": True,
        "ruling": "R4 -- ruled out of pt-v19 until the exponent is "
                  "measured properly, and the ruling stands",
    },
    # ======================================================================
    # THE 0.8.0 VECTOR. Eleven dials that shipped inert at 0.0 and are live
    # in pt-v19 from 2026-09-13. Every figure is read off the VIX-dynamics
    # derivation in the project's unpublished design notes, which is
    # also where each falsifier and each box are recorded. They were
    # measured BEFORE they were scored: no value below was chosen because it
    # cleared a band, which is the B3 defect this module refuses.
    # ======================================================================
    "vix_return_level_exponent": {
        "kind": "derived",
        "presets": {"pt-v19": 0.4483, "pt-v20": 0.4483, "pt-v21": 0.4483, "pt-v22": 0.4483, "pt-v23": 0.4483},
        "identity": "`p - 1` where p is `vix_return_exponent` 1.4483. The "
                    "engine runs the standardised form of the down-side "
                    "law, in which the level exponent is not free: fixing "
                    "it at `p - 1` is the one-parameter-fewer model, and "
                    "the free fit's g of 0.49 +/- 0.12 contains 0.4483",
        "terms": {"vix_return_exponent": "1.4483, the entry above"},
        "source": "the VIX-dynamics derivation, its down-side fit and "
                  "its derived vector",
        "date": "2026-09-13",
    },
    "vix_return_exponent_up": {
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "bucket-median regression on UP sessions, whole span, "
                     "the same estimator as the down side and fitted "
                     "separately because the tape's two sides are two laws",
        "script": "the up-and-down bucket-median fit of the VIX response "
                  "on the tape, the same one as `vix_return_exponent`",
        "estimate": 0.5433,
        "standard_error": 0.04,
        "residual": {
            "kind": "the free up-side fit this is shaped from",
            "p_up": 0.60,
            "note": "CONCAVE in the move, against the down side's convex "
                    "1.4483: the two sides are not one law with a sign",
        },
        "presets": {"pt-v19": 0.5433, "pt-v20": 0.5433, "pt-v21": 0.5433, "pt-v22": 0.5433, "pt-v23": 0.5433},
        "identity": "the up-side response is `gain * |r|^p_up * V^-g_up`",
    },
    "vix_return_level_exponent_up": {
        "kind": "derived",
        "presets": {"pt-v19": -1.0, "pt-v20": -1.0, "pt-v21": -1.0, "pt-v22": -1.0, "pt-v23": -1.0},
        "identity": "the RATIO form in the level: an up-side response "
                    "proportional to the VIX is `V^-g_up` with g_up = -1. "
                    "The free fit reads -0.85 +/- 0.12, which is 1.2 "
                    "standard errors from -1, so the ratio form is the "
                    "one-parameter-fewer model the tape does not refuse",
        "terms": {"free fit": "-0.85 +/- 0.12, the up-side bucket-median fit"},
        "source": "the VIX-dynamics derivation, its up-side fit and its "
                  "derived vector",
        "date": "2026-09-13",
    },
    "vix_innovation_return_sigma": {
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "Gaussian maximum likelihood on the within-window "
                     "residual of the fitted response law: the "
                     "return-coupled component of the VIX innovation",
        "script": "the form-controlled residual estimator of the same "
                  "derivation",
        "estimate": 0.0175,
        "standard_error": 0.0015,
        "residual": {
            "kind": "form-controlled residual sd, model against tape",
            "model": 0.032,
            "tape": 0.036,
            "note": "measured on the shipped vector at 120 rosters. The "
                    "companion `vix_innovation_sigma` DERIVES TO ZERO: the "
                    "VIX's own innovation is the variance forecast's, "
                    "which is why the tape's residual persists",
        },
        "presets": {"pt-v19": 0.0175, "pt-v20": 0.0175, "pt-v21": 0.0175, "pt-v22": 0.0175, "pt-v23": 0.0175},
        "identity": "the residual a level-aware law leaves, which a "
                    "level-blind law books as innovation and which the "
                    "`vix_dlog_innovation_sd` row reads",
    },
    "vix_jump_level_scale": {
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "cumulant inversion on the standardised residual of "
                     "the fitted response law: the jump size reproducing "
                     "the residual's third and fourth cumulants at the "
                     "derived arrival rate",
        "script": "the form-controlled residual estimator of the same "
                  "derivation, and its cumulant inversion",
        "estimate": 1.700,
        "standard_error": 0.35,
        "residual": {
            "kind": "the VIX daily excess kurtosis it is fitted to",
            "tape": 2.66,
            "note": "the model reaches 0.72 on the shipped vector, short "
                    "for the reason the derivation gives: the index's own "
                    "tail is thinner than the tape's and a convex response "
                    "caps the VIX fourth moment below it. The dial is not "
                    "what is short",
        },
        "presets": {"pt-v19": 1.700, "pt-v20": 1.7, "pt-v21": 1.7, "pt-v22": 1.7, "pt-v23": 1.7},
        "identity": "the jump size in LEVEL units, which is what makes the "
                    "response scale-free; 0.0 selects the points of "
                    "`vix_jump_scale` instead",
    },
    "vix_jump_return_intensity": {
        "kind": "derived",
        "presets": {"pt-v19": 6.199, "pt-v20": 6.199, "pt-v21": 6.199, "pt-v22": 6.199, "pt-v23": 6.199},
        "identity": "the derived 2.24 arrivals a year spread over the "
                    "down-return distribution as `max(0, -r)`: a rate per "
                    "year per percentage point of down move, which "
                    "integrates back to 2.24/yr on the tape's own return "
                    "distribution",
        "terms": {"2.24/yr": "the arrival rate the cumulant inversion "
                             "behind `vix_jump_level_scale` implies",
                  "max(0, -r)": "the carrier, because the tape's VIX jumps "
                                "arrive on down sessions"},
        "source": "the VIX-dynamics derivation, its cumulant inversion "
                  "and its derived vector",
        "date": "2026-09-13",
    },
    "sector_vol_alpha": {
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "GARCH(1,1) by Gaussian quasi-maximum likelihood on "
                     "the sector factor daily return STANDARDISED by the "
                     "model's own VIX-coupled target, which is the ratio "
                     "form: the state multiplies the target rather than "
                     "adding a variance to it",
        "script": "a GARCH(1,1) fit of the sector factor returns, "
                  "standardised by the model's VIX-coupled target, in the "
                  "same derivation",
        "estimate": 0.067,
        "standard_error": 0.043,
        "residual": {
            "kind": "the persistence the pair implies, against the tape",
            "estimate": 0.904,
            "standard_error": 0.069,
            "note": "sd of the log scale 0.331. The ADDITIVE form of the "
                    "same state was measured on vixdyn8 and is worse at "
                    "504 by 2.68 against a paired error bar of 1.60",
        },
        "presets": {"pt-v19": 0.067, "pt-v20": 0.067, "pt-v21": 0.067, "pt-v22": 0.067, "pt-v23": 0.067},
        "identity": "the shock share of the sector variance state",
    },
    "sector_vol_beta": {
        "kind": "measured",
        "source": "the VIX-dynamics derivation in the project's unpublished design notes",
        "date": "2026-09-13",
        "estimator": "the same GARCH(1,1) fit as `sector_vol_alpha`, the "
                     "persistence coefficient of the same pair",
        "script": "the GARCH(1,1) fit of the sector factor returns behind "
                  "`sector_vol_alpha`",
        "estimate": 0.837,
        "standard_error": 0.111,
        "residual": {
            "kind": "alpha + beta against the tape's sector persistence",
            "estimate": 0.904,
            "standard_error": 0.069,
        },
        "presets": {"pt-v19": 0.837, "pt-v20": 0.837, "pt-v21": 0.837, "pt-v22": 0.837, "pt-v23": 0.837},
        "identity": "the carry-over of the sector variance state. The "
                    "state is a ratio with fixed point 1.0, so beta alone "
                    "with alpha at 0.0 leaves it there forever, which is "
                    "why the pair is jointly live and singly inert",
    },
    "macro_burn_in_days": {
        # THE SOURCE CLAIMS A MEASUREMENT AND SHIPS NO ERROR BAR. The
        # docstring reads "The length is measured -- 755 is the day the
        # last field enters one stationary standard deviation of its mean
        # and stays there", with unemployment at 119 days, inflation 419
        # and the ten-year 705. No script, no date, and no dispersion: the
        # day a field enters a band is a random variable, and one path's
        # value for it is one draw.
        #
        # Under this schema that is not a measurement, and the refusal is
        # the point. pt-v19's charter reaches the same place from the other
        # side: 755.0 is pt-v18's and is inherited, and ruling R2 fixes
        # that both halves of the opening ship together without fixing the
        # length.
        "kind": "undetermined",
        "presets": {"pt-v18": 755.0, "pt-v19": 755.0, "pt-v20": 755.0,
                    "pt-v21": 755.0, "pt-v22": 755.0, "pt-v23": 755.0},
        "what_would_determine_it": "the burn-in table re-run across the "
                                   "certified seed cohort, reporting the "
                                   "dispersion of the day each field "
                                   "enters and stays inside one stationary "
                                   "sd, and re-run on the STATIONARY "
                                   "OPENING rather than on pt-v18's "
                                   "expansion-at-age-zero start, since "
                                   "that is what pt-v19 ships and it moves "
                                   "the quantity being waited for",
        "source": "rust/src/params.rs, ModelParams::macro_burn_in_days, "
                  "section 'The length is measured'; pt-v19's charter "
                  "in the project's unpublished design notes",
        "source_claims_a_measurement_without_an_error_bar": True,
    },
    "market_beta_down_asym": {
        # The dial's own docstring reads "0.0 -- every shipped preset -- is
        # bit-identical", and pt-v16 and pt-v18 both ship 0.025. Verified
        # 2026-09-05. So the sentence that would BE the derivation is about
        # a value the default does not use.
        "kind": "undetermined",
        "presets": {"pt-v16": 0.025, "pt-v18": 0.025, "pt-v19": 0.025, "pt-v20": 0.025,
                    "pt-v21": 0.025, "pt-v22": 0.025, "pt-v23": 0.025},
        "what_would_determine_it": "a daily-scale measurement of what 0.025 "
                                   "does. The recorded argument for this "
                                   "dial says a per-tick tilt is CLT-washed "
                                   "over 390 ticks and contributes nothing "
                                   "at daily scale, which is an argument for "
                                   "0.0; the shipped value is 0.025 and no "
                                   "measurement of its daily effect is "
                                   "recorded either way",
        "source": "rust/src/params.rs, ModelParams::market_beta_down_asym",
        "docstring_disagrees_with_shipped_value": True,
    },

    # ---- the eight dials pt-v18 moves whose derivations were already
    # written, in `params.rs`'s doc comments, and were nowhere the audit
    # could see them. Transcribed 2026-09-07, one entry each, kind decided
    # off what the source actually establishes rather than off how long it
    # is: seven give an identity and its terms, and `cascade_symmetry`'s
    # own docstring declines the derivation in a section headed "What is
    # NOT derived here". Where a source is precise it is quoted; where a
    # derivation has an exception, the exception is in the entry, because
    # an entry that records only the identity overstates it.
    "market_beta_down_asym_lag": {
        "kind": "measured",
        "presets": {"pt-v18": 0.375, "pt-v19": 0.46, "pt-v20": 0.46,
                    "pt-v21": 0.46, "pt-v22": 0.46, "pt-v23": 0.46},
        "source": "the certified panel plus index drift, the fear gauge and "
                  "the VIX's own persistence, scored by `loss.rule_table` at "
                  "nineteen rows, on thirty seeds over roster 40 @ seed 111 "
                  "at both certified horizons. One dial moved on pt-v18 and "
                  "nothing else",
        "date": "2026-09-07",
        "script": "a one-dial arm against pt-v18, registered before the "
                  "run and recorded in the project's unpublished design "
                  "notes",
        "residual": "the argmin of a SEVEN-POINT GRID -- 0, 0.25, 0.375, "
                    "0.5, 0.625, 0.75, 1.0 -- so the value is located to the "
                    "grid and not below it. Its neighbours read S_252 47.74 "
                    "and 46.59 against 46.25 here, and S_504 37.44 and 40.09 "
                    "against 36.05, so the surface is flat to about a point "
                    "of S across +/- 0.125 and nothing finer was measured",
        "estimator": "median across thirty seeds per row, the model error "
                     "each row's own across-seed spread, `df_model` 29",
        "note": "BOTH horizons pick this point, so unlike `vix_mean_reversion` "
                "beside it there is no frontier and no ruling. Full on is "
                "worse than off at 504 (82.52 against 49.72). An eight-seed "
                "screen read the argmin as 0.5 and a ten-mechanism survey "
                "marginal read it as monotone toward 1.0; both were wrong, in "
                "opposite directions, which is why this entry cites a "
                "thirty-seed one-dial arm and not either of them",
        # THE BAR IS FOR pt-v18's 0.375 AND NOT FOR pt-v19's 0.46. pt-v19
        # shipped 0.375 on this measurement until its fifth composition
        # (2026-09-23), which ships 0.46 with the wire sampled on the live
        # session. Nothing above measured 0.46, so the entry names the value
        # its measurement is for and records the other as what it is.
        "estimate": 0.375,
        "fitted": "pt-v19's 0.46 is FITTED, not measured: f2sweep's value, "
                  "kept because the held-out lagged asymmetry row clears "
                  "under the live keying (`market_beta_down_asym_lag_live` "
                  "1.0; k 25 / 24 of 30 against 23 / 19 at 0.375), as "
                  "recorded in the project's unpublished design notes. The "
                  "ledger's rulings refuse "
                  "exactly this kind of value, and the tape identity has no "
                  "power at this keying: the tape's lagged asymmetry is flat "
                  "across lags two and three, so it "
                  "derives no window either. What would determine it is a "
                  "tape identity for the lag under the live keying",
    },
    "vix_mean_reversion": {
        # THE SECTION 7 PATTERN, NAMED, and the dial that found the hole in
        # this module's own guard. Until 2026-09-15 it was listed in
        # `UNPROVENANCED` WHILE carrying this entry: 45 entries plus 69
        # declared names, against 113 dials in scope, collapsing to a union
        # of 113. `audit()` computes `missing` from that union, so the
        # arithmetic balanced, every completeness assertion passed, and the
        # table was asserting two contradictory things about one dial with
        # nothing able to say so. `audit()["in_both"]` now refuses it by
        # name.
        #
        # WHY THIS IS `undetermined` AND NOT `measured`. Everything that was
        # supposed to derive 0.27 has been withdrawn or falsified:
        #
        #   R13, the 2026-09-07 ruling of 0.10 off the arm D frontier, is
        #   WITHDRAWN in place, and the
        #   frontier it ruled on -- 0.10, 0.12, 0.15 -- never contained the
        #   shipped value at all.
        #
        #   The VIX-dynamics derivation derived [0.27, 0.37] from three tape
        #   constraints and two are falsified on standing entries of the
        #   verdict ledger. Constraint 1, the
        #   fast decay, by V4: the slow weight reads 0.5472 at 0.27 and
        #   0.4739 at 0.10, both inside the tape's [0.47, 0.82] and 0.073
        #   apart against a half-width of 0.175, so the tape cannot separate
        #   the two rates at its own resolution. Constraint 2, the slow
        #   share, by V9: the read-back constant c_d is not arm-invariant --
        #   6.83 at 0.27 against about 7.95 at 0.10, an across-arm sd of
        #   0.574 where the derivation assumed 0.05 -- so every `mr x 5.07`
        #   in that item, including the figure that excluded 0.10, is
        #   computed at a constant that MOVES WITH THE RATE BEING EXCLUDED.
        #   Constraint 3, the up side's sign, is untouched.
        #
        #   The persistence derivation's sentence "the rate stays at 0.10"
        #   is withdrawn; what
        #   survives it is a FORM finding -- no value of the rate carries
        #   the clustering row.
        #
        # What is left is a score and a z, and the standing ruling says so
        # in its own words: "0.27 now stands on the SCORE and the z, not on
        # its derivation ... The dial is right and its argument needs
        # re-solving jointly." A score is why a value SHIPS; it is not a
        # derivation of the dial and it is not a tape reading of it. Filing
        # it `measured` would let the score stand in for the argument, which
        # is exactly the substitution the module note opens with, and it
        # would do so under a kind whose whole promise is a tape figure with
        # a bar. `undetermined` is a PASSING state so that this can be said
        # without anyone having to claim a derivation to go green.
        #
        # NOT CLAIMED: that 0.27 is wrong, or that 0.10 should come back.
        # sigmamr1 asked that question and answered it, the ruling stands,
        # and the readings are in `ruling` below. The gap is in the
        # ARGUMENT, not in the choice.
        "kind": "undetermined",
        "presets": {"pt-v16": 0.06, "pt-v18": 0.10, "pt-v19": 0.27, "pt-v20": 0.27,
                    "pt-v21": 0.27, "pt-v22": 0.27, "pt-v23": 0.27},
        "what_would_determine_it": "a JOINT re-solve of the three "
                                   "constraints of the VIX-dynamics derivation "
                                   "with the read-back constant c_d "
                                   "MEASURED at each rate instead of "
                                   "assumed invariant, so that "
                                   "`gain = g_tape/mr - c_d(mr)` is solved "
                                   "as the fixed point it is. V9 is both "
                                   "the measurement that showed c_d moves "
                                   "(6.83 at 0.27 against about 7.95 at "
                                   "0.10) and the estimator for the "
                                   "re-solve. Until it is done neither this "
                                   "dial nor its partner `vix_return_gain` "
                                   "has a derivation, and neither can be "
                                   "determined alone: the derivation's own "
                                   "finding is that the pair (0.10, 17) and "
                                   "the pair (0.27, 8.83) are two points on "
                                   "ONE curve",
        "source": "the verdict ledger and the VIX-dynamics derivation in "
                  "the project's unpublished design notes: the ruling that "
                  "the rate stays at 0.27, and the withdrawals of R13 and "
                  "of the derivation of 0.27, all standing at 2026-09-15",
        "ruling": "RULED 2026-09-15 on box sigmamr1 (12 arms, 120 varying "
                  "rosters plus the 30 held, both horizons): the dial STAYS "
                  "at 0.27 and the suspension is withdrawn outright rather "
                  "than left standing. The ruling's readings, on the whole "
                  "objective against arm W0: MR10A and MR10C -2.23 at 252 "
                  "and -4.19 at 504, MR10B -2.52 and -4.57; on z, 0.27 sits "
                  "nearer the tape at +2.18 / +1.54 against 0.10's +3.30 / "
                  "+2.72, the ruler being `facts.REAL_VIX_AR1`'s centre "
                  "with its bootstrap median se of 0.0120, meaned across "
                  "rosters. THE CAVEAT TRAVELS WITH THE VALUE and is why "
                  "this entry is `undetermined` rather than `measured`",
        "ruling_evidence_in_this_tree": "the project's unpublished design "
                                        "notes retain the box's per-seed "
                                        "panels for 120 seeds across the "
                                        "twelve arms, its known answer and "
                                        "the per-arm held and varying "
                                        "directories, so the figures above "
                                        "are recomputable there. The box's "
                                        "registration and result NOTES "
                                        "were never committed anywhere, so "
                                        "the prose around them is not, and "
                                        "nothing in this entry is cited to "
                                        "them",
        "superseded": "this entry was `measured` until 2026-09-15 and its "
                      "source, date, script and residual were the arm D "
                      "frontier of 2026-09-07: three non-dominated points "
                      "on the pair (S_252, S_504) -- 0.10 at 28.69 / 29.78, "
                      "0.12 at 25.65 / 32.84, 0.15 at 23.87 / 42.79 -- "
                      "spread 4.8 points at 252 and 13.0 at 504, a partial "
                      "order rather than an error bar, measured by a "
                      "one-dial arm registered before the run, median across "
                      "thirty seeds per row with "
                      "`market_beta_down_asym_lag` pinned at 0.375, the "
                      "model error each row's own across-seed spread at "
                      "`df_model` 29. THAT "
                      "RECORD IS TRUE AND IT IS EVIDENCE ABOUT OTHER "
                      "VALUES: 0.27 was not on that frontier. It is kept "
                      "here as history and is no longer what the entry "
                      "rests on -- the same defect `sector_loading` had "
                      "below, found by the same audit",
        "history": "what the withdrawn ruling was made on, kept because it "
                   "says what the objective can and cannot see: 0.10 was "
                   "the only one of the three holding `vix_ar1_debiased` "
                   "inside two standard errors of its ruler at both "
                   "horizons (+0.7 and -2.0, against -2.7 and -6.8 at "
                   "0.15), and the only one where the two horizons scored "
                   "alike rather than one being bought at the other's "
                   "expense. pt-v16's 0.06 is DOMINATED -- 0.12 beats it at "
                   "both horizons -- so it was not going to survive "
                   "whatever the ruling said. Before the persistence row "
                   "joined the rule the eighteen-row objective wanted 0.15 "
                   "at 252 and 0.20 at 504; adding the row did not close "
                   "that disagreement, it reversed which end was which. "
                   "R13's three registered reasons to re-measure are NOT "
                   "withdrawn: they are what forced sigmamr1",
    },
    "vix_return_gain": {
        # THE PARTNER OF 0.27, AND IT SHARES ITS FATE. The VIX-dynamics
        # derivation prints DERIVED over this value and the sentence that
        # made it one is withdrawn: a standing ledger entry marks the
        # fear-response-shape note's claim that 8.83 is the pair
        # SOLVED at the tape's memory and withdraws the word "solved". V9
        # measured the read-back constant c_d at 6.83 at mr 0.27 against
        # about 7.95 at 0.10. The law is `gain = g_tape/mr - c_d`, so its
        # constant is IMPLICIT in the dial it is solved for, and what looked
        # like a derivation is a fixed point solved at one arm.
        #
        # WHAT IS NOT WITHDRAWN is the measurement of what the shipped pair
        # DOES; it is untouched by the mark, it is why the value ships, and
        # it is in `measured_at_the_pair` below. It is a reading of the
        # RESPONSE, jointly, at one point. It confirms the pair and it does
        # not locate this dial -- the derivation's own finding is that
        # `vix_return_gain` "was never independent of `vix_mean_reversion`,
        # and the pair (0.10, 17) was one point on the curve
        # `gain x mr = same-day response - read-back share` at the wrong
        # memory".
        #
        # So `undetermined`, for the same reason and by the same argument as
        # its partner. A derivation claimed from a confirmation at one point
        # on a curve is the defect in the module note's first paragraph with
        # the paragraph already written.
        "kind": "undetermined",
        "presets": {"pt-v16": 17.0, "pt-v18": 17.0, "pt-v19": 8.83, "pt-v20": 8.83,
                    "pt-v21": 8.83, "pt-v22": 8.83, "pt-v23": 8.83},
        "what_would_determine_it": "the same joint re-solve "
                                   "`vix_mean_reversion` names -- this dial "
                                   "is the other unknown in it. A tape "
                                   "measurement of c_d(mr) turns the pair "
                                   "from a fixed point solved at one arm "
                                   "into a solved curve, and then either "
                                   "determines 8.83 or moves it. NOT a "
                                   "further score comparison: the arms "
                                   "already prefer this value and that is "
                                   "not the missing thing",
        "source": "the VIX-dynamics derivation in the project's "
                  "unpublished design notes, and the verdict-ledger entry "
                  "there (standing 2026-09-15) that withdraws the word "
                  "\"solved\" from the fear-response-shape note",
        "measured_at_the_pair": "MEASURED, and explicitly untouched by the "
                                "mark. At `vix_mean_reversion` 0.27 with "
                                "this dial at 8.83 the realised same-day "
                                "response is the tape's: down slope -1.48 "
                                "[-1.69, -1.32] against the tape's -1.39 "
                                "[-1.66, -1.16]; conditional medians by "
                                "level in the 1-2 per cent bin 1.91 / 1.71 "
                                "/ 1.38 at V 17 / 20 / 29 against the "
                                "tape's 1.63 / 1.44 / 1.40, and in the 2-3 "
                                "bin 3.41 / 3.09 / 2.74 against 3.29 / 2.48 "
                                "/ 2.17; the up-side scale fitted on the "
                                "model reads 0.040 against the tape's "
                                "0.048. The dial that shipped at 17 is 8.8 "
                                "when the memory it was compensating for is "
                                "the tape's, and the response in points "
                                "does not move. That is a confirmation of "
                                "the PAIR at one arm, not a derivation of "
                                "this dial, and the difference is the whole "
                                "reason this entry is not `measured`",
        "partners": "`vix_mean_reversion` above is the other unknown. "
                    "`vix_target_shock_cap` 158.8524 is the image of the "
                    "clamp at this gain: its arithmetic stands and is "
                    "CONDITIONAL on 8.83, so a re-solve that moves this "
                    "dial moves that one with it",
    },

    # ---- the four dials pt-v19 moves off pt-v18, composed 2026-09-10 ------
    # All four MEASURED, on the record in the project's unpublished design
    # notes, and every
    # figure below is either read from a result note that names its box or
    # recomputed from that box's per-seed panels with the library's own
    # nineteen-row rule at fix/dn3-error-bar (`loss.scoring_rule`, blind on
    # nothing). Where the two routes differ -- the notes' script route puts
    # pt-v18 at 54.90 / 47.37 and the library at 56.00 / 48.59 on the same
    # 120 panels -- the library's figure is the one quoted and the note's
    # is given beside it. Golf scores, lower is better; "paired" means the
    # difference across the same seeds with a paired seed bootstrap (100
    # resamples of the seed index, the same index for both arms).
    #
    # Held-roster figures carry NO band verdict; the band verdicts are the
    # varying-roster certification's (`cert4b`), and they are stated as
    # such.
    "vix_level_identity": {
        "kind": "measured",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "source": "the nineteen-row scoring rule over ONE HUNDRED AND TWENTY "
                  "seeds (101-220) on roster 40 @ seed 111 at both certified "
                  "horizons, pt-v18 as the paired control in the same run; "
                  "composed with `vix_decay_ratio` 1.0 and `sector_loading` "
                  "0.8 as one cell of a 2 x 2 x 3 factorial and never "
                  "measured apart from them at 120 seeds. Band verdicts "
                  "from the varying-roster certification protocol "
                  "(`facts.LEVEL_PROTOCOL`, seeds 101-130, roster varying "
                  "with the seed), where the four-dial cell reads 18 of 18 "
                  "rows in band at BOTH horizons and pt-v18 reproduces its "
                  "published certification to four places in the same run",
        "date": "2026-09-09 (sectorcomp, resolve120); 2026-09-10 (cert4b)",
        "script": "a 120-seed paired run against pt-v18 on pin 3d6462a, "
                  "registered before the box; the composition chosen on a "
                  "thirty-seed run; certified on the varying-roster "
                  "protocol. All three are recorded in the project's "
                  "unpublished design notes",
        "residual": "A SWITCH, so there is no error bar on the value; the "
                    "residual is what it leaves and what it cannot be "
                    "separated from. The three-dial cell against pt-v18, "
                    "paired over 120 seeds: S_252 56.00 -> 32.58 (-23.42 "
                    "+/- 2.78, t -8.4) and S_504 48.59 -> 29.37 (-19.22 +/- "
                    "4.20, t -4.6); the notes' route reads 54.90 -> 32.90 "
                    "and 47.37 -> 30.05. Holding on the ninety seeds "
                    "(131-220) it was not selected on: -22.99 at 252. The "
                    "identity's OWN share is not separable: switched back "
                    "alone on the four-dial base at thirty seeds it costs "
                    "S_19 23.6 -> 50.8 / 23.5 -> 69.2 (volumescreen cell 3), "
                    "and the identity x decay interaction measures -14.7 on "
                    "S_504 (jointsolve-i, decided 2026-09-09), so this "
                    "dial and `vix_decay_ratio` are one regime with two "
                    "names. What it leaves: `vix_ar1_debiased` +1.77 se "
                    "HIGH at 252 and -2.35 se LOW at 504 on the four-dial "
                    "base -- opposite directions, so no VIX-side dial "
                    "centres both -- and `cross_sectional_corr` LOW by 1.1 "
                    "/ 5.2 tape se, of which the identity alone carries "
                    "-0.2 / -1.0",
        "estimator": "per-row medians across seeds (mean for the level row, "
                     "the pooled median for fear_gauge_dn3, the pooled rate "
                     "for the tail), model error the across-seed spread, "
                     "Welch against the tape row, `df_model` 119; paired "
                     "seed bootstrap for differences",
        "note": "what the switch does: the VIX targets the level the index's "
                "own conditional variance implies, so the anchor is DERIVED "
                "(19.53 on the certified roster against the dial's 15.98) "
                "and the mean VIX moves 16.8 -> 21.5. Alone on pt-v18 at "
                "the shipped decay 0.6 it makes the VIX too persistent (AR1 "
                "0.9867 against the 252 ruler 0.9299), "
                "which is why it ships only with the decay ratio beside it. "
                "In that regime `fear_gauge_dn3` centres: 5.8162 against "
                "5.73, z_tape +0.13 on the varying roster (cert4b), from "
                "pt-v18's 3.2473 (z -3.80). Charter bar B4 -- a fear "
                "response that RISES across the graded range -- is NOT met "
                "by this switch or by any dial",
        "stale": "THE BAND VERDICT ABOVE NO LONGER DESCRIBES THIS DIAL'S "
                 "REGIME, and the dial is not the reason. `cert4b` measured "
                 "a build whose index-variance read-back carried neither the "
                 "crash amplifier, nor the crisis blend, nor the downside "
                 "transmission tilt; all three are in `market::index_var` "
                 "now, so every pt-v19 trajectory has moved twice since and "
                 "the derived anchor with it (19.53 -> 23.72 on "
                 "Universe.random(40, seed=111)). Re-measured on "
                 "`facts.LEVEL_PROTOCOL` at the read-back as it stands, the "
                 "same vector reads 17 of 18 at 252 days: the miss is "
                 "`index_tail_dn3_pct` at 5.2590 against 0.47 to 1.96, and "
                 "it is carried by two of the thirty rosters (114 and 115), "
                 "which read 0.8680 pooled when dropped. The cause is a VIX "
                 "loop whose gain the read-back has newly exposed, not this "
                 "switch: see `market::index_var`'s module documentation and "
                 "`tools/calibration/pin_ladder.py`. `presets/pt-v19.json` "
                 "is deliberately left un-regenerated while this stands",
    },
    "vix_decay_ratio": {
        "kind": "measured",
        "presets": {"pt-v16": 0.6, "pt-v18": 0.6, "pt-v19": 1.0, "pt-v20": 1.0},
        "source": "the same 120-seed paired run and the same varying-roster "
                  "certification as `vix_level_identity` above: the two were "
                  "composed and measured together and are one regime. "
                  "pt-v19 RETURNS the dial to the pt-v1 value "
                  "(RETURNED_TO_BASELINE). pt-v16 moved it to 0.6 without "
                  "provenance and pt-v18 inherited that; what the record "
                  "says about 0.6 is that it is the paired CONTROL of this "
                  "measurement -- the regime the fear rows read wrong in "
                  "(fear_gauge_dn3 3.2473 against 5.73, z -3.80 on the "
                  "varying roster) -- and, with the identity on, the "
                  "dominated point of the two measured",
        "date": "2026-09-09 (sectorcomp, resolve120); 2026-09-10 (cert4b, "
                "crosscorr)",
        "script": "the same 120-seed paired run as `vix_level_identity`, "
                  "and a cross-correlation attribution of what it costs, "
                  "both in the project's unpublished design notes",
        "residual": "Measured at TWO LEVELS ONLY, 0.6 and 1.0, in the 2 x 2 "
                    "x 3 composition and at 120 seeds; nothing between them "
                    "was measured, so the value is located to an endpoint of "
                    "a two-point grid and not to an optimum. Switched back "
                    "to 0.6 alone on the four-dial base at thirty seeds it "
                    "reads S_19 23.6 -> 47.0 / 23.5 -> 63.7 (volumescreen "
                    "cell 2); it is the dial that carries the fear fix -- "
                    "turning it back costs `fear_gauge_dn1` nine points and "
                    "`fear_gauge_dn3` twelve -- and it is also the dial that "
                    "carries TWO THIRDS of the four-dial cell's "
                    "`cross_sectional_corr` cost at 504: switched back it "
                    "moves that row +0.0772 +/- 0.0106 at 252 and +0.1012 "
                    "+/- 0.0120 at 504 (+2.3 / +10.5 tape se), against the "
                    "loading's +0.7 / +2.2. That row is a floor on this "
                    "base: three dials move it 3-4 tape se with the sector "
                    "row held and every one pays `vix_ar1_debiased`, "
                    "`corr_persistence_acf1` and `excess_kurtosis` back by "
                    "as much at 120 seeds (stop condition X9 triggered). "
                    "At 1.0 the VIX sits at "
                    "its floor on 3.0 per cent of days (loopgain2, arm D)",
        "estimator": "as `vix_level_identity`",
        "note": "mechanism: the VIX reverts at the full rate rising and at "
                "`vix_decay_ratio` of it falling (economy/daily.rs). At 0.6 "
                "under the identity the asymmetry held the mean VIX above "
                "the derived anchor -- (VIX/anchor)^2 averaging 1.30 -- and "
                "fired the crisis blend on six per cent of days; at 1.0 the "
                "mean falls under the anchor (0.70) and the market factor's "
                "variance runs at 0.71 of base while a name's own stays at "
                "0.96, which is the whole of the cross-sectional cost",
    },
    "sector_loading": {
        # THE ENTRY DESCRIBED 0.8 AND THE PRESET SHIPS 0.60. Until
        # 2026-09-15 every measured field here was about a value pt-v19
        # stopped shipping on 2026-09-14: the source, the date, the script
        # and a residual that was the five-point grid around 0.8. `presets`
        # was correct, so `audit()` found no mismatch; the 0.60 story lived
        # in `superseded`, which no schema reads; and the entry passed with
        # its evidence pointing at another value. `vix_mean_reversion`
        # above is the same defect in the other direction -- both were
        # found by one read of the record against the table, and neither is
        # reachable by a schema rule (see the note in `validate_entry`).
        #
        # The VALUE is sound and that is the second half of the finding.
        # After R1 the derivation's target and the grading band are on ONE
        # basis, and the value was then measured directly on the composed
        # base rather than transferred. A stale entry over a sound value is
        # a documentation defect; it is recorded as loudly as a model one
        # because at read time the two are indistinguishable, which is the
        # sentence this module opens with.
        "kind": "measured",
        "presets": {"pt-v16": 0.58821442, "pt-v18": 0.58821442, "pt-v19": 0.60, "pt-v20": 0.6,
                    "pt-v21": 0.6, "pt-v22": 0.6, "pt-v23": 0.6},
        "source": "MEASURED ON THE COMPOSED BASE. transmit1 varied the "
                  "level and the loading in ONE box for the first time: two "
                  "ladders over `sector_loading` 0.55, 0.60, 0.65 and 0.70, "
                  "one at `market_vol_level_sigma` 0.0 and one at the "
                  "shipped 0.085, on 120 varying rosters (seeds 101-220) "
                  "plus the 30 held, both horizons, one 1260-session "
                  "recording per arm so the windows are windows of one "
                  "path. F3's rule returns the centring loading L* = 0.6168 "
                  "at 252 and 0.6271 at 504 with the level ON, against "
                  "0.5958 and 0.6056 with it off. THE TARGET AND THE RULER "
                  "ARE ONE BASIS after R1: the target is the whole-tape "
                  "centre of `sector_excess_corr`, 0.1178, and "
                  "`facts.RULED_BY_HORIZON` is `REAL_MARKETS_RULED`, whose "
                  "`sector_excess_corr` band is built by the same rule over "
                  "the same 1987-2025 32-name windows that centre is. The "
                  "objection that the dial was derived against one basis "
                  "and graded against another is answered by R1 and not by "
                  "this entry. pt-v16 and pt-v18 ship 0.58821442, set by an "
                  "earlier preset without provenance",
        "date": "2026-09-14 (transmit1, the measurement this entry rests "
                "on); 2026-09-13 (the sector-loading derivation it agrees "
                "with)",
        "script": "F3's rule, applied unchanged to the two ladders' "
                  "recordings, and the objective scored through "
                  "`facts.aggregate_value`, as recorded in the project's "
                  "unpublished design notes",
        "residual": "THE COMPOSITION CORRECTION, AND IT IS A TENTH OF WHAT "
                    "THE TAPE CAN SEE. Turning the level on moves L* by "
                    "+0.0210 at 252 and +0.0215 at 504 on the varying "
                    "median, +0.0080 and +0.0114 on the varying mean, "
                    "+0.0385 and +0.0402 on the held median. The tape's "
                    "centre for this row is 0.1178 +/- 0.0367, a 31 per "
                    "cent bar, which at a response exponent near 1.45 is a "
                    "loading known to about +/- 0.213. So the correction is "
                    "a tenth of the bar and 0.6168 is inside the band the "
                    "derivation already had. `defect-28` records that the "
                    "tape bar does NOT shrink by running more rosters, so "
                    "this is the answer rather than an interim one. The "
                    "objective agrees: on the whole-tape nineteen C065 "
                    "reads 13.2 at 252 and 9.7 at 504 against C060's 13.0 "
                    "and 9.2, so 0.60 is at the minimum of the ladder",
        "estimator": "median across rosters, which is the estimator "
                     "the whole-tape objective applies through `facts.aggregate_value`; "
                     "errors on the transmission statistic are a "
                     "delete-one-roster jackknife paired across windows. "
                     "The sector row's tape error is `facts.rule_row`'s "
                     "0.008954 at 252 (median of nine non-crisis windows)",
        "not_adopted": "0.6168, the measured centring loading itself. "
                       "Adopting it would move `sector_excess_corr` by "
                       "about 0.004, which is not a movement the tape can "
                       "resolve, and transmit1's own recommendation is that "
                       "0.60 STANDS and the record carry +0.021 as the "
                       "measured composition correction so nobody re-runs "
                       "the box to find out it is small. Whether to adopt "
                       "0.62 is a question THE TAPE CANNOT ANSWER, and this "
                       "field is where that is recorded rather than being "
                       "left to look like an oversight",
        "derivation_it_agrees_with": "the sector-loading derivation inverts "
                                     "`odds(E) = c L^p` onto the whole-tape "
                                     "centre from the reading the shipping "
                                     "arm produces at L = 0.8, giving L* = "
                                     "0.599 at 252 and 0.611 at 504, each "
                                     "+/- 0.12 from the target's error "
                                     "alone, judged as one number for both "
                                     "horizons at 0.60. Across three anchor "
                                     "bases the span is 0.565 to 0.678, "
                                     "which is smaller than the target's "
                                     "own bar. THE TRANSFER IT USED WAS "
                                     "REFUTED -- the fitted response "
                                     "exponent is 1.44 against a registered "
                                     "[1.5, 2.0] -- and transmit1 bypasses "
                                     "the transfer by measuring L* directly "
                                     "on the composed base, landing 0.6168 "
                                     "against the 0.6156 the registration "
                                     "derived beforehand, four thousandths "
                                     "apart. So the value is MEASURED and "
                                     "not transferred, and the derivation "
                                     "is what it agrees with rather than "
                                     "what it rests on",
        "what_the_move_from_0.8_cost": "it did not cost the weak row, it "
                                       "helped it. The exchange rate is "
                                       "-0.0105 of `cross_sectional_corr` "
                                       "per +0.1 of loading at 504, so "
                                       "moving 0.8 to 0.60 raised that row "
                                       "by about +0.021. This dial is not "
                                       "why `cross_sectional_corr` is low",
        "superseded": "pt-v19 SHIPPED 0.8 UNTIL 2026-09-14 and this whole "
                      "entry described that choice until 2026-09-15. The "
                      "0.8 record, kept because it was honest and because "
                      "it says what the surface looks like: chosen as the "
                      "third level of the 2 x 2 x 3 composition "
                      "(sectorcomp, thirty seeds, held roster 111, "
                      "2026-09-09) and located on a five-point grid of 0.7, "
                      "0.75, 0.8, 0.85, 0.9 on the four-dial base "
                      "(crosscorr screen, thirty seeds, 2026-09-10), where "
                      "S_19 at 0.75 reads -1.0 / +2.3 from 0.8 and at 0.85 "
                      "+0.4 / +2.3, inside one bootstrap sd of 5-8 per "
                      "cell, and 0.7 and 0.9 are +4 to +7 worse -- so the "
                      "surface is FLAT across 0.75-0.85 and 0.8 was the "
                      "centre of a plateau, not a resolved optimum. It "
                      "centred the row on the 2015-2025 forty-name centre "
                      "of 0.1640, and it was the whole-tape re-centring of "
                      "that target to 0.1178 that moved the value, not a "
                      "defect in the measurement. The scripts were the "
                      "factorial runner for the composition and a "
                      "cross-correlation screen (prediction X5), both in "
                      "the project's unpublished design notes. What the "
                      "record says of pt-v16 and pt-v18's "
                      "0.58821442 is the sectorcomp cell in pt-v18's own "
                      "regime (identity off, decay 0.6, thirty seeds): S_19 "
                      "32.5 / 34.2 at 0.588 against 32.9 / 31.8 at 0.7 and "
                      "43.6 / 42.5 at 0.8, flat between 0.588 and 0.7 and "
                      "worse at 0.5 and 0.85, so on pt-v18 that value sits "
                      "on a plateau whose floor is somewhere in 0.6-0.75 "
                      "and was not located. Also on the old basis, and kept for the "
                      "mechanism rather than the figure: on the composed "
                      "base the identity and the decay ratio take "
                      "`sector_excess_corr` from -3.5 to -6.7 tape se at "
                      "252 (0.1330 to 0.1040) and the loading is what puts "
                      "the row back on centre, which is why this dial is "
                      "moved at all. The se there is against the 2015-2025 "
                      "forty-name centre of 0.1640; against the whole-tape "
                      "0.1178 the same readings are a different number of "
                      "bars, so the SIZES do not transfer and the direction "
                      "does",
        "note": "mechanism: `L_i = sector_loading * (1 + slope * (beta_i - "
                "1))` loads a name onto its sector factor (market/factors.rs); "
                "`L^2 V_s / sigma^2` is the sector row and enters every "
                "pair's denominator, which is why raising it lowers the "
                "cross-sectional row at a fixed exchange rate. "
                "`sector_factor_sigma` is the same curve at the same rate "
                "(-0.0105 of row per +0.027 of sector between 0.0075 and "
                "0.0095) and was not moved",
    },
    "volume_idio_variance_gain": {
        "kind": "measured",
        "presets": {"pt-v19": 0.20, "pt-v20": 0.2, "pt-v21": 0.65, "pt-v22": 0.65, "pt-v23": 0.65},
        "pt_v21": "pt-v21's 0.65 reads the name's own clustering variance "
                  "(`idio_vol_alpha`, `idio_vol_beta`), which pt-v20 does not "
                  "run, so the measurement above at 0.2 does not carry over. "
                  "Chosen in the project's screens and graded with pt-v21's "
                  "vector "
                  "(validation/pt-v21/programme/ptv21-registration-18.md)",
        "source": "`volume_change_acf1` traced to a per-name "
                  "volume-variance channel every earlier "
                  "preset ships at 0.0 -- a name's volume following its OWN "
                  "GARCH variance over its sector's base, market/tick.rs "
                  "`volume_multiplier` -- and this dial found to centre the "
                  "row in a nine-dial screen (volumescreen, thirty seeds, "
                  "three-dial base); then measured at 120 seeds at two "
                  "levels, 0.20 (arm F) and 0.25 (arm E), against the "
                  "three-dial cell as the paired control (iterate5); the "
                  "four-dial vector reproduced on two later boxes at "
                  "max|delta| = 0 over every numeric field (gainsweep g17, "
                  "crosscorr-confirm centre) and certified on the varying "
                  "roster (cert4b)",
        "date": "2026-09-09 (volumescreen, iterate5); 2026-09-10 (cert4b)",
        "script": "a 120-seed paired run, arms E and F on pin 3d6462a, "
                  "registered before the box in the project's unpublished "
                  "design notes; the screen a nine-dial thirty-seed run; "
                  "the paired figures below "
                  "recomputed from the per-seed panels with "
                  "`loss.scoring_rule` at fix/dn3-error-bar on 2026-09-10",
        "residual": "Two levels at 120 seeds and a five-cell ridge at "
                    "thirty, so the value is located to a PLATEAU and not to "
                    "an optimum: 0.25 against 0.20 reads -0.12 +/- 1.28 "
                    "(t -0.1) at 252 and +1.97 +/- 1.14 (t +1.7) at 504; "
                    "the thirty-seed screen read 0.3 alone at S_19 13.1 +/- "
                    "5.4 / 17.0 +/- 8.5 against 23.6 / 23.5 at 0 (levels 0, "
                    "0.3, 1.0, 2.0 -- 1.0 overshoots the row by 15 tape se), "
                    "and its 4 x 3 composition with `volume_variance_gain` "
                    "put five cells from (0.15, 0.2) to (0.3, 0.028) inside "
                    "one sd of each other, recommending 0.2-0.3 with the "
                    "partner left at its shipped 0.028. 0.20 is the lower "
                    "of two doses the "
                    "objective cannot tell apart. What it buys, paired over "
                    "120 seeds "
                    "against the three-dial cell: S_252 32.58 -> 22.53 "
                    "(-10.05 +/- 1.34, t -7.5) and S_504 29.37 -> 25.54 "
                    "(-3.83 +/- 1.94, t -2.0); on the ninety seeds it was "
                    "not selected on, -11.50 at 252. The row itself: "
                    "-0.2869 -> -0.2653 at 252 (+0.0201 +/- 0.0018, +3.11 "
                    "tape se, centre -0.2550) and -0.2618 -> -0.2446 at 504 "
                    "(+0.0157 +/- 0.0011, +2.86 tape se, centre -0.2498). "
                    "What it pays: `volume_abs_return_corr` +0.0077 +/- "
                    "0.0020 at 252 and +0.0033 +/- 0.0016 at 504 -- +0.45 "
                    "and +0.30 of that row's tape se, inside the "
                    "registered bar of one; nothing else moves by more "
                    "than 0.15 tape se. THE ROSTER QUESTION, which the "
                    "registration named as the prediction most likely to "
                    "fail (Q4): on the VARYING roster "
                    "the row reads -0.2701 at 252, z -1.52 on the rule "
                    "against the registered bar of 1.5 (z_tape -2.35), and "
                    "-0.2508 at 504, z -0.14. The letter of Q4 fails at 252 "
                    "by 0.02 of z and holds at 504; its intent -- that the "
                    "dial was tuned to one roster -- does not hold, because "
                    "the paired gain over pt-v18 transfers: +0.0174 +/- "
                    "0.0042 (+2.70 tape se) on the varying roster against "
                    "+0.0145 (+2.25) on the held one, and the control reads "
                    "worse on the varying roster too (z -3.79 against "
                    "-3.9). Q5 holds: `volume_abs_return_corr` candidate "
                    "minus control -0.15 / +0.42 tape se. The registration "
                    "says a failed Q4 takes the dial out of the candidate; "
                    "that decision is open and this entry records the "
                    "numbers it would be made on",
        "estimator": "as `vix_level_identity`; on the varying roster the "
                     "rule's Welch z over thirty seeds",
        "note": "the dial is clamped: the multiplier is `clamp(1 + gain * "
                "(garch_i / base_sector - 1), 0.25, 4.0)` per tick, and its "
                "partners `volume_idio_persistence` and `volume_idio_sigma` "
                "stay at 0.0, so the per-name volume STATE remains "
                "memoryless (engine.rs update_volume_idio) and this is a "
                "stateless channel. Every other mover of the row in the "
                "nine-dial screen pays on `volume_abs_return_corr` by the "
                "same mechanism; this "
                "one is the cheapest on that row at equal row effect at "
                "every level measured, which is why it is the one that "
                "ships",
    },
    "market_beta_down_asym_recentre": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "`E[f 1{f<0}] = -s / sqrt(2 pi)` for `f ~ N(0, s^2)`. "
                    "Scaling one side of a zero-mean draw moves its mean, so "
                    "the tilt adds `a * beta * -s / sqrt(2 pi)` to every name "
                    "every tick, and at 1.0 the whole of it is returned as "
                    "`this * a * beta * s / sqrt(2 pi)`. Every quantity in "
                    "the form is known exactly where it is applied, so the "
                    "correction is arithmetic and not an estimate",
        "terms": {
            "s": "the CONDITIONAL per-tick sigma the factor was actually "
                 "drawn with, `shared.market_sigma_tick`, rather than "
                 "`market_factor_sigma` (market/factors.rs:574-583). That is "
                 "what makes the correction proof against the variance "
                 "process, the VIX coupling and a scenario that pins VIX: a "
                 "hotter tick injects more and gives back more, in the same "
                 "ratio",
            "a": "`market_beta_down_asym`, the tilt being corrected. The "
                 "correction is gated on BOTH dials being nonzero, so a "
                 "preset that sets this without the tilt is bit-identical",
            "beta": "per name, because this is not a correction but the "
                    "algebra of the line being corrected -- the injection "
                    "into name `i` IS `beta_i` times the form. Using 1.0 "
                    "would leave a residual proportional to `beta_i - 1`, a "
                    "cross-sectional bias as well as a mean one",
            "sqrt(2 pi)": "`SQRT_TWO_PI`, the constant of the half-normal "
                          "first moment; nothing here is fitted",
        },
        "source": "rust/src/params.rs, "
                  "ModelParams::market_beta_down_asym_recentre, sections "
                  "'Why the tilt injects a first moment at all' and 'What is "
                  "given back, exactly'; applied at "
                  "rust/src/market/factors.rs:574-583",
        "not_given_back": "THE CRASH AMPLIFIER, and an entry that omits this "
                          "overstates the derivation. The amplifier "
                          "multiplies the market channel above a threshold in "
                          "baseline sigmas and it is exactly the tail the "
                          "tilt scales, so the true injected mean is the form "
                          "above times `E[f 1{f<0} A] / E[f 1{f<0}]`. That "
                          "ratio has NO closed form; it was measured at 1.00 "
                          "to 1.38 across conditional sigmas and sits near "
                          "1.01 at the sigmas that occur. Correcting it would "
                          "need either a new bit-pinned transcendental or a "
                          "fitted constant, so the residual is left rather "
                          "than approximated: known, signed, and about one "
                          "per cent of the term. The offset is applied AFTER "
                          "the amplifier for the same reason -- added before "
                          "it, the offset would itself be amplified and "
                          "deliver the form times `E[A]`",
        "note": "the mean it returns was nobody's choice: it is the "
                "by-product of a correlation mechanism, and it cost the "
                "equal-weight index 7.9 percentage points a year at pt-v16. "
                "The volatility path's -1.670 acts THROUGH it rather than "
                "beside it, because a hotter conditional sigma injects "
                "proportionally more",
    },
    "oil_opec_symmetry": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "at 1.0 both branches of the OPEC rule use one "
                    "probability and one magnitude range, so the expected "
                    "impact is equal and opposite either side of the 80 "
                    "target and zero on net. The shipped pair does not "
                    "mirror: 0.6 at 3-to-6 below the target against 0.5 at "
                    "2-to-5 above it, an expected +2.700 against -1.750, so "
                    "the cut is 1.54 times the increase and the rule pushes "
                    "the oil price up",
        "terms": {
            "0.55": "the mean of the rule's own two probabilities, 0.6 and "
                    "0.5 (economy/daily.rs:860-864)",
            "2.5 to 5.5": "the mean of its own two magnitude ranges, 3-to-6 "
                          "and 2-to-5; the width of 3.0 is the one both "
                          "branches already carry, so no number is invented",
            "1.0": "the unique share at which the two branches coincide. "
                   "Below it the direction is only partly removed; the dial "
                   "is a share of the gap between the branches, not a level",
        },
        "source": "rust/src/params.rs, ModelParams::oil_opec_symmetry, "
                  "sections 'The asymmetry nobody chose' and 'Symmetrised "
                  "rather than picked'; the branch is "
                  "economy/daily.rs:860-864",
        "size_is_not_preserved_exactly": "the source calls this 'the unique "
                                         "symmetric rule which preserves the "
                                         "total intervention the rule "
                                         "performs', and that clause is off "
                                         "by 1.1 per cent. Averaging the "
                                         "probability and the magnitude "
                                         "SEPARATELY drops their cross term: "
                                         "0.6*4.5 + 0.5*3.5 is 4.450 before "
                                         "and 2*(0.55*4.0) is 4.400 after, so "
                                         "a symmetric rule preserving the "
                                         "total exactly would need "
                                         "`p*M = 2.225` and this one does "
                                         "not. What IS exact is the "
                                         "direction, which is what the dial "
                                         "is for; the conservation clause is "
                                         "approximate and is recorded here as "
                                         "approximate",
        "note": "worth about +0.95 of oil price per firing, and the rule "
                "fires every 90 days, so this is a small term. It is "
                "corrected because it is wrong rather than because it is "
                "large",
    },
    "oil_seasonality_target": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "the amplitude is SPLIT, `1 + g*a` on the reversion "
                    "target against `1 + (1-g)*a` on the price level, so the "
                    "total is conserved at every `g` and the level carries "
                    "none of the shape at exactly `g = 1.0`. A shape applied "
                    "to a LEVEL compounds, because the daily factors "
                    "multiply: their product is 5.119 over the 252 game-days "
                    "a certified year passes and 0.921 over a full 365, the "
                    "shape being near neutral over its own period while the "
                    "horizon slices it asymmetrically -- 162 days of the up "
                    "leg against 90 of the down",
        "terms": {
            "a = 0.03": "the amplitude the term already carries. This dial "
                        "is a share of it, so what changes is WHERE a shape "
                        "acts rather than how large it is",
            "g = 1.0": "the value at which the level's factor `1 + (1-g)*a` "
                       "is 1 exactly (economy/daily.rs:895-900). Past 1.0 "
                       "the level would carry the shape inverted, so the "
                       "endpoint is not a matter of degree",
        },
        "source": "rust/src/params.rs, ModelParams::oil_seasonality_target, "
                  "sections 'A shape applied to a level compounds' and 'The "
                  "target rather than the level, at the same amplitude'",
        "what_is_not_achieved": "neutrality over the window. The source's "
                                "requirement is that 'a seasonal shape has to "
                                "be neutral over the WINDOW as well as over "
                                "its own period', and on the target the shape "
                                "still integrates to +0.672 per cent of oil "
                                "over a certified year. So 1.0 is derived as "
                                "the value that takes the shape OFF THE "
                                "LEVEL, which is exact, and not as the value "
                                "that makes it neutral, which it approaches "
                                "-- +0.672 per cent against a level-side "
                                "product of 5.119",
        "note": "the defect is not the shape's size. Summing the term's own "
                "contribution to each day's change over year one gives "
                "+365.80 of oil price against a net change of +72.10, so it "
                "pushed about five times harder than the price moved: oil "
                "had no fixed point under it and sat on its 150.0 clamp from "
                "day 180 on every seed, with the inflation term, the meeting "
                "rule and the discount rate following it there",
    },
    "cycle_hazard_per_month": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "`weibull_hazard` returns `(shape/scale) * "
                    "pow(months/scale, shape-1)` and every scale in "
                    "`cycle_hazard_params` is in MONTHS -- 36 for an "
                    "expansion, 6 for a peak, 12 for a contraction -- so its "
                    "value is a rate per month, while it was compared "
                    "against a uniform once a day. "
                    "`months_in_current_phase` advances by exactly `1/30` a "
                    "day, so the month this engine keeps is 30 days and the "
                    "conversion is the monthly rate over 30. At 1.0 `per_day` "
                    "computes `monthly * (30 - 29)/30`, which is "
                    "`monthly / 30` to the last bit",
        "terms": {
            "30": "read off the engine's own clock and not chosen: "
                  "`months_in_current_phase` advances by `1.0/30.0` a day at "
                  "economy/daily.rs:1231, and `per_day` is "
                  "economy/cycle.rs:55-61",
            "the placement": "the conversion is applied LAST, after "
                             "`adjust_transition_probability` and after the "
                             "clamp, because every operand before it is a "
                             "rate per month: the hazard's own cap of 0.8, "
                             "the ladder's additions of 0.1 and 0.15, and the "
                             "clamp at 0.3. Converting earlier would leave "
                             "the ladder as a daily probability against a "
                             "base hazard near 0.0004 a day, so an inverted "
                             "curve would raise the transition rate by 250 "
                             "times where it now triples it. The 9.7 years "
                             "assumes this placement; dividing before the "
                             "clamp gives 9.59, the difference sitting "
                             "entirely in the two short phases",
        },
        "source": "rust/src/params.rs, ModelParams::cycle_hazard_per_month, "
                  "sections 'A rate per month drawn once a day' and 'The "
                  "whole ladder is in months'; the conversion is `per_day` at "
                  "rust/src/economy/cycle.rs:55-61",
        "the_conversion_is_linear_in_the_rate": "both readings treat the "
                                                "monthly figure as a "
                                                "PROBABILITY -- it is "
                                                "compared against a uniform "
                                                "directly and clamped at 0.3 "
                                                "-- and dividing by 30 is the "
                                                "exact conversion of a RATE, "
                                                "not of a probability. "
                                                "`1 - (1-p)^(1/30)` reads "
                                                "0.002812 against this "
                                                "reading's 0.0027 at an "
                                                "expansion's 0.081, and "
                                                "0.011819 against 0.01 at the "
                                                "clamp: 4.0 and 15.4 per cent "
                                                "high. That bears on neither "
                                                "clock, which is what this "
                                                "dial decides, and it is "
                                                "recorded because the "
                                                "identity above says 'to the "
                                                "last bit' about the "
                                                "arithmetic and not about the "
                                                "statistics",
        "note": "read once a day the cycle ran about thirty times too fast: a "
                "full cycle in 2.6 trading years against 9.7 read per month, "
                "and a 252-day run opening at the start of an expansion left "
                "it 63 per cent of the time against 3. Both figures are the "
                "hazard alone, and the ladder is scaled with the base because "
                "the conversion is applied after it, so the ratio of thirty "
                "is unaffected",
    },
    "jump_mean_compensated": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a jump arriving with probability `lambda` and mean `m` "
                    "contributes `lambda * m` to the expected return every "
                    "day whether it fires or not. Subtracting `lambda * m` is "
                    "the standard compensated-Poisson construction: it makes "
                    "the jump term a martingale, and because the compensator "
                    "is a DETERMINISTIC offset it moves the first moment and "
                    "leaves every central moment untouched. The skew and the "
                    "fat tail survive exactly, at the mean the calibration "
                    "chose, and the drift goes to zero -- so the mean does "
                    "not move at all: what was wrong was the missing "
                    "compensator and not the value",
        "terms": {
            "lambda": "the CONDITIONAL intensity, already scaled by the VIX "
                      "coupling, so the compensator tracks the arrival rate: "
                      "`jump_mean_compensated * (intensity_market * "
                      "jump_mean_market)` at rust/src/engine.rs:2110. The "
                      "investigation measured the realised drift at 1.084 "
                      "times the day-zero closed form, so a compensator on "
                      "the day-zero rate would have left that 8 per cent "
                      "behind",
            "m": "`jump_mean_market`, unmoved. It is negative so that crashes "
                 "are larger than rallies, which is a real property of index "
                 "returns and a legitimate thing to want",
        },
        "source": "rust/src/params.rs, ModelParams::jump_mean_compensated, "
                  "sections 'The mean is there for skew, and it also buys a "
                  "drift' and 'Compensated rather than re-derived'",
        "no_smaller_mean_exists": "the obvious repair -- solve for a mean "
                                  "that buys the skew without the drift -- is "
                                  "refused rather than skipped: for a "
                                  "compound Poisson jump the drift and the "
                                  "skew are both LINEAR in the mean, so "
                                  "trading one against the other is a matter "
                                  "of degree and any answer would be a fitted "
                                  "constant",
        "note": "the drift was never chosen; it was never visible. "
                "`jump_mean_market` was set once in the pt-v4 era by a search "
                "whose objective could not read a first moment and inherited "
                "unchanged through eleven presets, at -0.11769 per name per "
                "year at pt-v16's day-zero intensity and 2.6 percentage "
                "points of annual index level",
    },
    "earnings_nominal_growth": {
        "kind": "derived",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "price is `fair_value * exp(s)` with `s` a stationary "
                    "AR(2) around zero and `eps` fixed when an instrument is "
                    "built, so the only time variation in fair value is the "
                    "discount rate and the expected log change of the index "
                    "is ZERO in a stationary economy and negative in one "
                    "whose yields rise. At 1.0 `eps` and "
                    "`book_value_per_share` are multiplied by "
                    "`1 + this * (N_t/N_0 - 1)` with `N = gdp * cpi`, which "
                    "holds the earnings share of nominal output CONSTANT. "
                    "That is the only value read off the process rather than "
                    "chosen: below 1.0 the share falls every year and above "
                    "1.0 it rises for ever, both assertions about a quantity "
                    "this model does not carry",
        "terms": {
            "N_t / N_0": "nominal output against its value when the engine "
                         "was built (market/tick.rs:318-327). The multiplier "
                         "is 1.0 on day 0 by construction, so the opening "
                         "valuation, and the lazy initial `s` taken from it, "
                         "are unchanged",
            "both fields": "`eps` AND `book_value_per_share`, because the "
                           "valuation is then homogeneous of degree one in "
                           "nominal terms on both of its paths -- a "
                           "profitable company through `eps * target_pe` and "
                           "a loss-making one through "
                           "`book * LOSS_MAKING_PRICE_TO_BOOK`. Scaling only "
                           "earnings would make a loss-maker's fair value "
                           "fall in real terms every year",
            "the clock": "the economy compounds `gdp` by `gdp_growth/100/365` "
                         "and `cpi` by `inflation_rate/100/365` on every day "
                         "it advances, and it advances once per market day, "
                         "so a certified year of 252 sessions delivers "
                         "`252/365` of every annual rate. Measured on "
                         "`Universe.random(40, seed=111)` over 252 days at "
                         "pt-v18, seeds 1 to 6: a median of +4.353 per cent "
                         "per trading year against mean growth 3.353 and mean "
                         "inflation 2.931, and `(3.353 + 2.931) * 252/365` is "
                         "4.339, which is the clock stated as a number",
        },
        "source": "rust/src/params.rs, ModelParams::earnings_nominal_growth, "
                  "sections 'Why the model has no expected return without "
                  "this', 'What it scales, exactly', 'The clock, which is the "
                  "part that is easy to get wrong' and 'What it does NOT "
                  "claim'",
        "why_not_a_drift_in_s": "a premium placed in `s` gives a LEVEL and "
                                "not growth. Under a constant drift `c` per "
                                "step the stationary mean solves "
                                "`m = phi*m + c`, so what is injected is "
                                "`c/(1-phi)`, reached on the 60-day half-life "
                                "and followed by no growth at all. Simulated "
                                "at 3, 6 and 9 per cent a year it gave levels "
                                "of +0.010, +0.021 and +0.031 with "
                                "third-year growth of ZERO. An expected "
                                "return has to enter fair value",
        "what_it_does_not_claim": "a real price index earns 3 to 4 points a "
                                  "year ABOVE nominal output growth, through "
                                  "buybacks and the drift of the earnings "
                                  "share. The model has nothing to derive "
                                  "that from, so this term does not attempt "
                                  "it and the gap is reported rather than "
                                  "closed. The +4.353 is also a property of "
                                  "the opening expansion rather than of the "
                                  "model: on the same roster, seed 1, over "
                                  "1008 days the run leaves expansion and "
                                  "ends in a trough, and nominal output "
                                  "reaches 1.0685, which is 1.67 per cent a "
                                  "year",
    },
    "neutral_discount_rate": {
        "kind": "derived",
        "presets": {"pt-v18": 0.0482, "pt-v19": 0.0482, "pt-v20": 0.0482,
                    "pt-v21": 0.0482, "pt-v22": 0.0482, "pt-v23": 0.0482},
        "identity": "`compute_target_pe` compresses the multiple by "
                    "`(discount - neutral) * RATE_PE_SENSITIVITY * duration` "
                    "(fair_value.rs:189), so a name is valued exactly on its "
                    "sector anchor when the discount rate equals this dial. "
                    "The value that zeroes the day-zero term is therefore the "
                    "corporate yield the economy RESTS at under the arm that "
                    "ships with it, read off the process rather than chosen",
        "terms": {
            "0.0482": "the corner the dynamics reach. pt-v18 also ships "
                      "`macro_burn_in_days` at 755, so the year opens at the "
                      "corner rather than at the opening state's 0.0456, and "
                      "the dial is set to whichever of the two the arm "
                      "actually opens at",
            "0.04": "what it replaces -- the module constant "
                    "`fair_value::NEUTRAL_DISCOUNT_RATE`, carried by every "
                    "preset before pt-v18. The economy opens at 4.56 per cent "
                    "and settles at 4.82 and never visits 4.00, which is why "
                    "every profitable name opened about one per cent below "
                    "the price the generator drew for it",
            "the generator": "untouched, and it has to be: the multiple this "
                             "anchors is the same sector anchor the generator "
                             "draws its multiples around, so the two stay "
                             "consistent under any neutral rate and a roster "
                             "opens at fair value exactly when the engine's "
                             "discount rate equals this",
        },
        "source": "rust/src/params.rs, ModelParams::neutral_discount_rate, "
                  "sections 'A neutral point the economy never visits' and "
                  "'Read off the economy rather than chosen'",
        "the_identity_is_exact_and_the_term_is_not": "0.0482 is read off the "
                                                     "burn-in table, which is "
                                                     "the same source "
                                                     "`macro_burn_in_days` is "
                                                     "filed as undetermined "
                                                     "for: it records ONE "
                                                     "path and no dispersion. "
                                                     "The level a field rests "
                                                     "at is a random variable "
                                                     "as much as the day it "
                                                     "gets there is, so what "
                                                     "would close this is the "
                                                     "corner yield re-read "
                                                     "across the certified "
                                                     "seed cohort with its "
                                                     "spread beside it. The "
                                                     "identity does not "
                                                     "depend on the answer; "
                                                     "the shipped digit does",
        "note": "the defect it repairs is +0.0107 of day-zero mispricing at "
                "the opening and +0.014 at the corner, unwound over the year "
                "on a 60-day half-life. At the second sweep's measured "
                "-94.872 index points per unit of opening level that is 1.0 "
                "to 1.3 points of the first year, on every seed, and nothing "
                "in a stationary year. PROMOTED rather than renamed: the name "
                "was already on the carried read-only surface, and `to_pairs` "
                "merges that surface with the settable one and sorts, so "
                "moving it leaves every preset's pairs, fingerprint and "
                "coefficient digest untouched wherever the value has not "
                "moved",
    },
    "cascade_symmetry": {
        # THE SOURCE DECLINES THE DERIVATION, in a section headed "What is
        # NOT derived here, and is worth saying". It names the tilt, the
        # jump and the oil supply term as the ones that have a stationarity
        # condition or a closed form and puts this one on the other side of
        # that line. The mean-of-the-pair construction is a rule for picking
        # the numbers under the dial, not a value read off the process, and
        # the docstring says so in as many words. Recording it as derived
        # because the neighbouring entries are would be exactly the
        # inherited authority this module exists to refuse.
        "kind": "undetermined",
        "presets": {"pt-v18": 1.0, "pt-v19": 1.0, "pt-v20": 1.0,
                    "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "the ladder's expected contribution "
                                   "measured at 1.0 over the returns this "
                                   "engine actually produces. The drift "
                                   "argument runs over 'a symmetric "
                                   "distribution of daily returns', and this "
                                   "model deliberately does not have one -- "
                                   "`jump_mean_market` is negative so that "
                                   "crashes are larger than rallies -- so "
                                   "what an odd-symmetric ladder contributes "
                                   "HERE is a measurement nobody has taken. "
                                   "Behind that sits the open question the "
                                   "source leaves open: whether the "
                                   "ladders' bare literals should be "
                                   "parameters at all, since nothing "
                                   "recorded a reason for "
                                   "the difference between the two ladders "
                                   "and nothing could reach them",
        "declared_not_derived_in_source": True,
        "source": "rust/src/params.rs, ModelParams::cascade_symmetry, section "
                  "'What is NOT derived here, and is worth saying'; the "
                  "ladders are at rust/src/market/factors.rs:617-627",
        "what_the_rule_does_achieve": "the mean construction is exact here, "
                                      "unlike the OPEC rule it copies. "
                                      "Threshold 0.025 and tiers 0.007, "
                                      "0.0045, 0.0025 and 0.0005 give 0.0145 "
                                      "a side, against a shipped 0.017 down "
                                      "(four tiers, gate 0.02) and 0.012 up "
                                      "(three tiers, gate 0.03), so the "
                                      "pair's total intervention is 0.029 "
                                      "before and after and neither side is "
                                      "chosen. The GATES are deliberately "
                                      "left alone -- a stop-loss sits under "
                                      "every long, a buy-stop needs shorts to "
                                      "exist, so the upside keeps its "
                                      "`short_interest_ratio > 0.1` condition "
                                      "-- and that is finance rather than an "
                                      "accident. None of it derives 1.0; it "
                                      "conserves a size and removes a "
                                      "direction whose correct value nobody "
                                      "has measured",
    },
    # ---- pt-v19's FIFTH COMPOSITION (2026-09-23). Twenty-three dials, the
    # design programme's candidate LMN-Q25A375, recorded in the project's
    # unpublished design notes; eighteen of them arrive here, fifteen from OUT_OF_SCOPE
    # and three from POST_BASELINE, and four more moved existing entries
    # above (`market_vol_vix_exponent`, `vix_level_sigma`,
    # `vix_level_loop_gain`, `market_beta_down_asym_lag`). Kinds as the
    # record gives them: what was FITTED against a gate or CHOSEN inside a
    # window is `undetermined`, because a gate or a window is why a value
    # ships and not a measurement of the dial -- the anchor memory, the calm
    # exponent, the lag wire's form and the news drift's timescale here, and
    # the exponent and the lag above. Switches whose identity is the value
    # are `derived` and say so.
    "vix_anchor_weight": {
        "kind": "undetermined",
        "presets": {
            "pt-v19": 0.375,
            "pt-v20": 0.375,
            "pt-v21": 0.375,
            "pt-v22": 0.6, "pt-v23": 0.6,
        },
        "identity": "theta = (1 - a) k: the VIX's elasticity to realised "
                    "volatility is the anchor weight's complement times the "
                    "loop's transmission, the slow equilibrium of the memory "
                    "form. Solved for the tape's theta: a = 1 - 0.655 / 1.05 ="
                    " 0.376, shipped 0.375",
        "terms": {
            "theta 0.655 [0.61, 0.69]": "the tape's elasticity of log VIX on "
                                        "log realised volatility",
            "k 1.05": "0.578 / 0.55: the transmission measured on the Q20 arm,"
                      " whose weight is 0.45",
        },
        "what_would_determine_it": "pt-v22 ships 0.6, which the identity "
                                   "recorded here does not give: theta = (1 - "
                                   "a) k solved for the tape's theta gives "
                                   "0.376, and pt-v19 to pt-v21 ship 0.375. "
                                   "rust/src/params.rs "
                                   "(`ModelParams::vix_anchor_weight`) records"
                                   " a different identity, the slow-pole "
                                   "closed form, which gives 0.6099 at "
                                   "`market_vol_vix_exponent` 4.0 (the "
                                   "exponent pt-v22 carries from pt-v20); 0.6 "
                                   "is near it, but the repo does not record "
                                   "that 0.6 was set from it, and pt-v22 also "
                                   "moves `vix_anchor_memory` to 0.035. Under "
                                   "`vix_stress_premium_undo`, which pt-v22 "
                                   "turns on, the weight also sets the "
                                   "published VIX's stress premium. The value "
                                   "was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). Re-reading theta on "
                                   "pt-v22's vector, or solving the slow-pole "
                                   "form at pt-v22's own rates, with a "
                                   "tolerance or standard error, would "
                                   "determine it",
        "source": "the calm-regime derivation in the project's unpublished "
                  "design notes; LAW2's procedure (theta pins the weight) "
                  "re-applied on the new base, as the VIX-law levels "
                  "derivation pinned the earlier 0.45",
        "date": "2026-09-23",
        "note": "Measured theta on the LAW2C-based Q25A375 arm is 0.617, "
                "inside the tape's interval; theta was not re-read on pt-v19's"
                " own base. Not the slow-pole closed form in "
                "`ModelParams::vix_anchor_weight` (0.6099 at exponent 4.0), a "
                "different identity no preset ships",
        "pt_v22": "for pt-v22's 0.6 this entry is undetermined; the identity "
                  "and terms above justify pt-v19 to pt-v21's 0.375 only",
    },
    "vix_anchor_memory": {
        "kind": "undetermined",
        "presets": {
            "pt-v19": 0.05555555555555555,
            "pt-v20": 0.05555555555555555,
            "pt-v21": 0.05555555555555555,
            "pt-v22": 0.035, "pt-v23": 0.035,
        },
        "what_would_determine_it": "a tape reading of how long a deviation of "
                                   "the VIX from the level realised variance "
                                   "implies persists before it is pulled back."
                                   " FITTED: 1/18 was read off a ladder "
                                   "against the certification's VIX "
                                   "persistence gate in route 1 (the project's"
                                   " unpublished design notes). At 1/15 the "
                                   "504-session VIX row fails by one seed, so "
                                   "the value sits on an edge, not in a basin",
        "pt_v22": "pt-v22 ships 0.035. rust/src/params.rs "
                  "(`ModelParams::vix_stress_premium_memory`) names it as "
                  "pt-v22's VIX law slowing the anchor from 0.0556 to 0.035, "
                  "which also slows the stress premium. The ladder fit "
                  "recorded above is for 1/18; the repo records no estimate "
                  "for 0.035. The value was chosen in the project's screens "
                  "against the registered rows and is graded with pt-v22's "
                  "whole vector (validation/pt-v22/).",
    },
    "vix_anchor_centre": {
        "kind": "derived",
        "presets": {"pt-v19": 0.1515, "pt-v20": 0.1515, "pt-v21": 0.1515, "pt-v22": 0.1515, "pt-v23": 0.1515},
        "identity": "c = ln(1.252 / 1.076): the anchor pulls to `L * anchor "
                    "* exp(-c)`, the VIX's MEAN level (the pooled premium on "
                    "the pooled variance) rather than the per-window premium "
                    "applied to the mean variance",
        "terms": {
            "1.252": "the tape's per-window median of VIX over realised "
                     "volatility",
            "1.076": "the same relation pooled over the whole tape",
        },
        "source": "the VIX-law levels derivation in the project's "
                  "unpublished design notes: two tape measurements, no "
                  "model run chose it; the free-running zero-drift level "
                  "lands at 17.6 against the tape's 18.3",
        "date": "2026-09-23",
    },
    "vix_anchor_weight_level": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "eta in `1 - a(x) = (1 - a) (K / clamp(x, K, r K))^eta`: "
                    "the log-slope of the held read-back's gain g(x) between "
                    "VIX 18.5 and 30, so the loop's local gain `(1 - a(x)) "
                    "g(x)` is held at its knee value above the knee (the "
                    "tape's reversion toward its median is "
                    "level-independent)",
        "terms": {"1.06": "the measured log-slope on the engine's held-VIX "
                          "map, rounded to 1.0"},
        "source": "the VIX-law levels derivation in the project's "
                  "unpublished design notes: LAW's law, the knee at g = 1. "
                  "Read off the ENGINE's held map at "
                  "`market_vol_vix_exponent` 4.0, not off the tape",
        "date": "2026-09-23",
    },
    "vix_anchor_weight_level_knee": {
        "kind": "derived",
        "presets": {"pt-v19": 0.3888, "pt-v20": 0.3888, "pt-v21": 0.3888, "pt-v22": 0.3888, "pt-v23": 0.3888},
        "identity": "k' = k + ln((1 - a') / (1 - a)) / eta: the crisis side "
                    "of the weight, (1 - a)(K / x)^eta, held while the base "
                    "weight moves from 0.45 to a' = 0.375: 0.2609 + "
                    "ln(0.625 / 0.55) / 1.0 = 0.3888",
        "terms": {
            "k 0.2609": "ln(24.015 / 18.5), LAW's knee (where the held map's "
                        "gain crosses one) as a log offset below the anchor "
                        "(the VIX-law levels derivation)",
            "0.55, 0.625": "1 - 0.45, the base weight the knee was read "
                           "at; 1 - 0.375, pt-v19's",
        },
        "source": "the calm-regime derivation in the project's unpublished "
                  "design notes",
        "date": "2026-09-23",
    },
    "vix_anchor_weight_level_cap": {
        "kind": "derived",
        "presets": {"pt-v19": 2.2159, "pt-v20": 2.2159, "pt-v21": 2.2159, "pt-v22": 2.2159, "pt-v23": 2.2159},
        "identity": "r' = r (1 - a') / (1 - a): the cap held at the same VIX "
                    "as the knee moves, 1.95 * 0.625 / 0.55 = 2.2159",
        "terms": {"r 1.95": "36 / 18.5, where the held map's gain reaches 95 "
                            "per cent of its peak"},
        "source": "the calm-regime derivation in the project's unpublished "
                  "design notes",
        "date": "2026-09-23",
        "note": "The VIX-law levels derivation found LAW's cap inert at its "
                "settings; nobody has checked whether 2.2159 binds on pt-v19",
    },
    "market_vol_vix_exponent_below": {
        "kind": "undetermined",
        "presets": {"pt-v19": 2.5, "pt-v20": 2.5, "pt-v21": 2.5, "pt-v22": 2.5, "pt-v23": 2.5},
        "what_would_determine_it": "a single tape target where today there "
            "is a window. CHOSEN, not derived: below the anchor the tape's "
            "shared variance scales as VIX^2.25 [1.95, 2.57] and its calm "
            "share over its mid-VIX share is 0.45 [0.38, 0.50]; on the LAW2C "
            "base both hold for exponents of about 2 to 2.6, and 2.5 is the "
            "least change from 4.0 inside that window (the calm-regime "
            "derivation in the project's unpublished design notes). On the "
            "adopted vector the slope reads 1.94, "
            "just under the window, and the ratio 0.42, inside it",
    },
    "market_beta_down_asym_lag_live": {
        "kind": "undetermined",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "the diagnostic registered in the "
            "correlation-asymmetry repair (the project's unpublished design "
            "notes), which would rule on the form and is unrun. A FORM "
            "dial with two admissible values and no number to derive: 1.0 "
            "samples the down-day wire on the live session, and pt-v19 takes "
            "it because that is what shows the tape's same-day "
            "`corr_asymmetry` (k 25 of 30 against 19 without it). CHOSEN "
            "for the mechanism "
            "it shows, not derived",
    },
    "macro_compound_days_per_year": {
        "kind": "derived",
        "presets": {"pt-v19": 252.0, "pt-v20": 252.0, "pt-v21": 252.0, "pt-v22": 252.0, "pt-v23": 252.0},
        "identity": "the economy steps once per trading session, so a year "
                    "of compounding is 252 steps; at 365 a trading year "
                    "received 252/365 of its annual GDP and CPI growth",
        "terms": {"252": "sessions in a trading year"},
        "source": "rust/src/params.rs `ModelParams::macro_compound_days_per_"
                  "year`; the long-run drift and macro-cycle results in "
                  "the project's unpublished design notes: the long-run "
                  "index return 3.83 -> 4.92 per cent from this alone",
        "date": "2026-09-23",
    },
    "macro_calendar_days_per_year": {
        "kind": "derived",
        "presets": {"pt-v19": 252.0, "pt-v20": 252.0, "pt-v21": 252.0, "pt-v22": 252.0, "pt-v23": 252.0},
        "identity": "the session calendar: a 21-step month, a 63-step "
                    "quarter and every calendar-day span scaled by 252 / 365 "
                    "and rounded, because the economy steps once per session",
        "terms": {"252": "sessions in a trading year"},
        "source": "rust/src/params.rs `ModelParams::macro_calendar_days_per_"
                  "year`; the macro-cycle result in the project's "
                  "unpublished design notes",
        "date": "2026-09-23",
    },
    "cycle_us_calibration": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: 1.0 reads the "
                    "phase table derived from NBER recession dates and BEA "
                    "real GDP, 1990-2025, with the Weibull scales solved "
                    "from its duration means",
        "terms": {"the table": "rust/src/economy/state.rs "
                               "`us_phase_characteristics`, each number's "
                               "derivation in its docstring"},
        "source": "the macro-cycle result in the project's unpublished "
                  "design notes: 1.13 recessions a decade, 8.7 months "
                  "long, against the real 1.11 and 9.0",
        "date": "2026-09-23",
        "note": "Two choices inside the table, recorded as such by "
                "the macro-cycle result: the hazard cap raised from 0.3 to "
                "1.0, and the 5.5 / 3.5 contraction-to-trough split taken "
                "from the model's own occupancy",
    },
    "fed_liftoff_rule": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the ladder's own "
                    "cut branch mirrored (its 50 bp trigger and 25 bp steps), "
                    "so the rate lifts off zero on its Taylor rule instead "
                    "of waiting for inflation a point over target",
        "terms": {"2.61": "the model's mean fed funds rate with it, against "
                          "1.68 without and the real 2.88"},
        "source": "the macro-cycle result in the project's unpublished "
                  "design notes",
        "date": "2026-09-23",
    },
    "market_pe_buybacks": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: market_pe divides "
                    "by the same buyback-scaled earnings the valuation "
                    "already applies, so the multiple no longer rises by the "
                    "buyback yield a year",
        "terms": {"21.3": "market_pe in year 21 with it, against 28.1 "
                          "without"},
        "source": "the macro-cycle result in the project's unpublished "
                  "design notes",
        "date": "2026-09-23",
    },
    "cycle_stationary_opening": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: 1.0 draws day "
                    "zero's phase AND age from the cycle's own stationary "
                    "law, `P(i, a) = S_i(a + 1) / sum_j E[T_j]`, every term "
                    "the engine's own (`ModelParams::cycle_stationary_"
                    "opening`), instead of opening every run in expansion at "
                    "age zero",
        "terms": {"7.83 -> 7.35": "the certified index_drift_pct from the "
                                  "boom opening and from a drawn one, "
                                  "against a band centre of 7.37"},
        "source": "a standing ruling in the verdict ledger of the "
                  "project's unpublished design notes, recorded 2026-09-23: "
                  "certification runs open at a random point in the cycle, "
                  "because a bot may start trading in any phase. The law is "
                  "derived; turning it on is a choice",
        "date": "2026-09-23",
    },
    "news_absorption_half_life": {
        "kind": "derived",
        "presets": {"pt-v19": 0.6, "pt-v20": 0.6, "pt-v21": 0.6, "pt-v22": 0.6, "pt-v23": 0.6},
        "identity": "h solving A(1) = the share of an earnings move priced "
                    "one minute after the release, with A(n) = (1 - d)(1 - "
                    "2^(-n/h)) / (1 - 2^(-390/h)) + d (1 - 2^(-n/h_d)) / (1 "
                    "- 2^(-390/h_d)): 0.64 on the 2008-2020 share, 0.60 on "
                    "2016-2020's; 0.6 puts A(1) at 0.605",
        "terms": {"1.05 of 1.80, 0.76 of 1.11": "Christensen, Timmermann and "
                                                "Veliyev, arXiv 2601.08962, "
                                                "Table 7: per cent earned at "
                                                "one minute and by the "
                                                "close, 2008-2020 and "
                                                "2016-2020"},
        "source": "the news-speed derivation in the project's unpublished "
                  "design notes, from the published table cited under `terms`",
        "date": "2026-09-23",
        "note": "Set by the one-minute share, the first point a one-minute "
                "tick can express; the least-squares fit over 1 to 5 minutes "
                "(0.8) is printed and not used. The two samples bracket it; "
                "no error bar is carried",
    },
    "news_absorption_drift_share": {
        "kind": "derived",
        "presets": {"pt-v19": 0.12, "pt-v20": 0.12, "pt-v21": 0.12, "pt-v22": 0.12},
        "identity": "d = 1 - 1.58 / 1.80 = 0.122: the share of the move "
                    "that arrives after five minutes",
        "terms": {"1.58, 1.80": "per cent earned by five minutes and by the "
                                "close, 2008-2020 (Christensen, Timmermann "
                                "and Veliyev, Table 7)"},
        "source": "the news-speed derivation in the project's unpublished "
                  "design notes, from the published table cited under `terms`",
        "date": "2026-09-23",
    },
    "news_absorption_drift_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v19": 42.0, "pt-v20": 42.0, "pt-v21": 42.0, "pt-v22": 42.0},
        "what_would_determine_it": "an intraday event study that resolves "
            "the timescale of the drift after five minutes. CHOSEN: 42 ticks "
            "is a 60-minute mean life (60 ln 2 = 41.6), which lands 92 per "
            "cent of the drift in 2.5 hours; the 60 minutes is chosen to fit "
            "Patell and Wolfson (1984)'s disturbances lasting 'several "
            "hours', not measured (the news-speed derivation in the "
            "project's unpublished design notes)",
    },
    "news_quote_revision": {
        "kind": "derived",
        "presets": {"pt-v19": 1.0, "pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the maker "
                    "re-quotes by the tick's news term, so the traded tape "
                    "carries the absorption profile. With it the tape holds "
                    "0.615 of the move after one tick against the profile's "
                    "0.605; without it the book walk leaves 0.086, and the "
                    "tick-1 headline edge is +123 bp against +49",
        "terms": {"0.615, 0.086": "share of the event in the printed price "
                                  "after one tick, with and without"},
        "source": "the news-speed result in the project's unpublished "
                  "design notes; the edge script is published at "
                  "validation/pt-v20/programme/results/news-speed/edge.py",
        "date": "2026-09-23",
    },
    # pt-v20 (2026-09-24): the tape, the closing cross, the fair-value share,
    # the stationary opening and the stop ladder's scale. Rows, bands and
    # predictions registered before the grading box in
    # validation/pt-v20/programme/ptv20-registration.md; the desk runs
    # behind the figures below are in the project's unpublished design
    # notes, and the desk script is
    # validation/pt-v20/programme/results/ptv20/desk.py.
    "quote_model_weight": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a weight whose identity is the value: at 1.0 the "
                    "maker's book is centred on the efficient price (the "
                    "model price) every tick, which is what quotes that "
                    "track the efficient price means (Roll 1984), and the "
                    "print's noise around it is then the bid-ask bounce. At "
                    "0.0 the print chased the model price and the inventory "
                    "skew carried it past",
        "terms": {"-0.135 -> -0.03": "lag-one autocorrelation of 65-minute "
                                     "print returns, median name, certified "
                                     "roster, desk runs",
                  "5.8x -> 1.3-1.5x": "Roll spread over the quoted spread"},
        "source": "a mean-reversion edge study of pt-v19 on 2026-09-24, in "
                  "the project's unpublished design notes, and "
                  "validation/pt-v20/programme/ptv20-registration.md",
        "date": "2026-09-24",
    },
    "closing_auction": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a closing cross "
                    "clears at the efficient price, so the session's close "
                    "is the model price and the close-to-close return "
                    "carries no bid-ask bounce. Without it the 15:59 print "
                    "sat 14 bp (sd) off the model price on the certified "
                    "roster's large names and 45 bp on its small ones, the "
                    "intraday volume curve being at its peak there, and the "
                    "noise reverted the next day",
        "terms": {"+13 -> -1 bp": "daily Lo-MacKinlay one-day book on the "
                                  "roster's large names, with and without the "
                                  "cross (ptv20 desk r3, r4), against the "
                                  "certified forty's -1.7, whose closes are "
                                  "auction prices"},
        "source": "validation/pt-v20/programme/ptv20-registration.md",
        "date": "2026-09-24",
    },
    "fair_value_news_share": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "every stock- and sector-specific shock -- the "
                    "idiosyncratic and sector noise draws, the company's "
                    "own, peer and sector news, its own jump -- is news "
                    "about the company's value and not about how the market "
                    "prices it, so all of it moves fair value for good; the "
                    "mispricing keeps the market-wide part. The end point "
                    "of the dial is the statement, and it is not tuned: the "
                    "cross-sectional rows land on the real panel at it",
        "terms": {"0.59 -> 0.95": "60-session idiosyncratic variance ratio, "
                                  "median name (real 0.924; C5)",
                  "+0.40 -> 0.00": "rank IC of the value signal on "
                                   "published fundamentals against the next "
                                   "20 sessions (real +0.009; C6)",
                  "-0.17 -> -0.01": "12-1 month momentum rank IC (real "
                                    "+0.027; C7)"},
        "source": "a mean-reversion edge study of pt-v19 on 2026-09-24 and "
                  "the desk runs, in the project's unpublished design "
                  "notes; validation/pt-v20/programme/ptv20-registration.md",
        "date": "2026-09-24",
    },
    "opening_mispricing_sigma": {
        "kind": "measured",
        "presets": {"pt-v20": 0.016, "pt-v21": 0.016, "pt-v22": 0.016, "pt-v23": 0.016},
        "source": "two desk runs of the shipped vector, in the project's "
                  "unpublished design notes",
        "date": "2026-09-24",
        "script": "validation/pt-v20/programme/results/ptv20/desk.py, row "
                  "s_xsd_stationary",
        "estimator": "the cross-sectional sd of s after the cross-sectional "
                     "mean is taken out, averaged over sessions 250-2660, "
                     "certified roster, untraded, seeds 201-212, at the "
                     "shipped vector's tape, cross and fair-value share",
        "residual": "0.0155 to 0.0165 across cascade_gain 0.2 to 0.4 "
                    "(seeds 201-206), 0.012 at 0.1 (seeds 207-212); the "
                    "value moves the opening only, and C6's first-60 "
                    "reading is 0.00 to 0.015 across it",
    },
    "fair_value_market_share": {
        "kind": "undetermined",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "a tape estimate of the permanent share "
            "of a market-wide shock, with its error: the long-horizon "
            "variance ratio V1 reads it only jointly with the volatility "
            "ceiling and the earnings cycle. FITTED, at the end point: the "
            "grids ptv20vr1-vr4 tried 0.6, 0.75, 0.85 and 1.0; 0.85 failed "
            "B5 and B7 without a ceiling (box ptv20vr4), and 1.0 with "
            "`fair_value_market_linear` and a ceiling of 1.5 is the graded "
            "arm, passing all 40 rows on held-out seeds (ptv20vr9) with V1 "
            "at 0.80 (2y/1y, band 0.75 to 1.15) and 0.66 (5y/1y, band 0.55 "
            "to 1.20), where the leading arm without it read 0.70 and 0.42 "
            "(validation/pt-v20/programme/ptv20-registration.md, twelfth "
            "registration, V1 and 'The graded arm')",
        "superseded": "0.0 on every preset until 2026-09-26, recorded in "
                      "POST_BASELINE as a choice with a measured cost (B9) "
                      "left open",
    },
    "opening_market_sigma": {
        "kind": "undetermined",
        "presets": {"pt-v20": 0.001, "pt-v21": 0.001, "pt-v22": 0.001, "pt-v23": 0.001},
        "what_would_determine_it": "the estimator that set 0.1 (below), "
            "re-run on the graded arm's vector: the sd over sessions "
            "250-2660 of the cap-weighted s, certified roster, untraded. "
            "Not run. CHOSEN: with `fair_value_market_share` 1.0 the plain "
            "market draw is permanent and the market's own mispricing "
            "carries only the excess above the volatility ceiling, so its "
            "stationary spread is small; the grids carried the opening down "
            "with the transient share (0.04 at a share of 0.6, 0.025 at "
            "0.75, 0.015 at 0.85; boxes ptv20vr1-vr4), and 0.001 at 1.0 is "
            "the smallest opening that keeps the stationary form, where 0.0 "
            "would adopt the roster's day-zero premium",
        "superseded": {
            "value": 0.1,
            "kind": "measured",
            "source": "a desk run recorded in the project's unpublished "
                      "design notes, 2026-09-24",
            "estimator": "the stationary spread of the market's own "
                         "mispricing: the sd over sessions of the "
                         "cap-weighted s, certified roster, untraded, seeds "
                         "201-203, when every market shock sat in s",
            "residual": "0.148, 0.105 and 0.042 on the three seeds (mean "
                        "0.099)",
        },
    },
    # The agent-facing book (E4, feature/order-book-depth), taken by pt-v20.
    # Read only on an agent's path, so no untraded statistic moves with any
    # of them; tools/calibration/impact_curve.py measures what they buy.
    "book_depth_coefficient": {
        "kind": "measured",
        "presets": {"pt-v20": 0.75, "pt-v21": 0.75, "pt-v22": 0.75, "pt-v23": 0.75},
        "source": "tools/calibration/impact_curve.py (feature/order-book-depth; "
                  "pt-v20's run is recorded in the project's unpublished "
                  "design notes)",
        "date": "2026-09-24",
        "script": "tools/calibration/impact_curve.py --base pt-v20",
        "estimator": "the latent depth's scale at which the median average cost "
                     "of an immediate order of Q = f V, in the name's daily "
                     "sigma, meets two thirds of Toth et al.'s (2011) peak Y in "
                     "[0.5, 1]: fitted 0.469 sigma (Q/V)^0.495 from 1 per cent "
                     "of daily volume up, 3 seeds x 40 names",
        "residual": "average coefficient 0.469 against the band 0.33-0.67; "
                    "peak 0.672 against 0.5-1; matches Almgren et al. (2005) "
                    "at 10 and 30 per cent of daily volume",
    },
    "book_depth_exponent": {
        "kind": "derived",
        "presets": {"pt-v20": 0.5, "pt-v21": 0.5, "pt-v22": 0.5, "pt-v23": 0.5},
        "identity": "the square-root law's exponent: latent depth growing "
                    "linearly with distance gives a cost in sqrt(Q/V)",
        "terms": {"0.495": "fitted exponent of the average cost, pt-v20"},
        "source": "Toth et al., Physical Review X 1, 021006 (2011); "
                  "tools/calibration/impact_curve.py",
        "date": "2026-09-24",
    },
    "book_depth_reach": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "the latent book reaches a whole day's volume, so an order "
                    "up to 100 per cent of V walks it rather than being cut off",
        "terms": {"1.0": "one day's volume"},
        "source": "feature/order-book-depth hand-off (E4)",
        "date": "2026-09-24",
    },
    "book_shared": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: agents consume one "
                    "book, so one agent's fill is liquidity the next does not get",
        "terms": {"1.0": "on"},
        "source": "feature/order-book-depth hand-off (E4)",
        "date": "2026-09-24",
    },
    "book_resting": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: an agent's limit "
                    "order rests in the book with queue priority",
        "terms": {"1.0": "on"},
        "source": "feature/order-book-depth hand-off (E4)",
        "date": "2026-09-24",
    },
    "book_refill_half_life": {
        # DERIVED, not measured: 27 ticks was chosen inside the literature's
        # resilience range and the refill arm then measured what it gives,
        # which is a consequence of the value rather than an estimate of it.
        "kind": "derived",
        "presets": {"pt-v20": 27.0, "pt-v21": 27.0, "pt-v22": 27.0, "pt-v23": 27.0},
        "identity": "a refill half-life inside the resilience the literature "
                    "reports for large-cap US equities, minutes to an hour; "
                    "27 one-minute ticks. The refill arm of "
                    "tools/calibration/impact_curve.py measures what it gives: "
                    "at 10 per cent of V a second order pays 23.1 bp more at "
                    "k=0, 9.7 at 30 ticks and 1.6 at 130 (pt-v20 run)",
        "terms": {"27.0": "ticks, one tick a simulated minute"},
        "source": "feature/order-book-depth hand-off (E4); "
                  "tools/calibration/impact_curve.py (refill)",
        "date": "2026-09-24",
    },
    "fill_impact_coefficient": {
        "kind": "derived",
        "presets": {"pt-v20": 0.314, "pt-v21": 0.15, "pt-v22": 0.15, "pt-v23": 0.15},
        "pt_v21": "pt-v21's 0.15 sits beside the metaorder memory "
                  "(`impact_memory_coefficient` 0.65). Almgren et al.'s 0.314 "
                  "is a permanent term fitted beside its own temporary term, "
                  "and on pt-v21 the memory carries the temporary part, so the "
                  "linear gamma is smaller: with it a day's TWAP at 10% of "
                  "volume costs 0.82 of a block's cost (0.83 at 3%; "
                  "docs/MODEL.md). Chosen with the memory, not derived; graded "
                  "with pt-v21's vector",
        "identity": "Almgren, Thum, Hauptmann and Li (Risk 18(7), 2005)'s "
                    "permanent impact gamma: 0.314 sigma X / V, the linear "
                    "permanent law, attributed per agent",
        "terms": {"0.314": "gamma, US equity program trades"},
        "source": "Almgren et al. 2005; feature/order-book-depth hand-off (E4)",
        "date": "2026-09-24",
    },
    # Two dials pt-v20 FITTED on the co-tune grid (box
    # ptv20e4, 90 pooled 21-year histories;
    # validation/pt-v20/programme/ptv20-registration.md)
    # and graded by name on box ptv20g3. The ledger has no `fitted` kind, so
    # they are entered as measured: the estimator is the grid's selection
    # rule and the residual is what the grid read. The pt-v16 to pt-v19
    # value is the one those presets were certified with, carried as the
    # grid's paired control and unmeasured beyond that.
    "market_factor_sigma": {
        "kind": "measured",
        "presets": {
            "pt-v16": 0.007593024924589399,
            "pt-v18": 0.007593024924589399,
            "pt-v19": 0.007593024924589399,
            "pt-v20": 0.006454071,
            "pt-v21": 0.007099478,
            "pt-v22": 0.0067, "pt-v23": 0.0067,
        },
        "source": "validation/pt-v20/programme/ptv20-registration.md, the "
                  "co-tune grid; the grid's result is in the project's "
                  "unpublished design notes",
        "date": "2026-09-24",
        "script": "box ptv20e4: 17 arms of pt-v20 with the earnings cycle, "
                  "crossed with this dial at x1.0, x0.85 and x0.70 of "
                  "pt-v19's, 90 pooled histories",
        "estimator": "FITTED: the arm that passes every long-run row and B9's "
                     "annual spread with the most room, D35m85j50, takes 0.85 "
                     "of pt-v19's value",
        "estimate": 0.006454071,
        "residual": "without the 0.85 cut every earnings depth fails B3, 2.43 "
                    "to 2.49 bear markets a decade against a ceiling of 2.24; "
                    "at 0.85 with the half jump rate B3 reads 2.07; the 0.70 "
                    "cut fails B1 (2.6 per cent of sessions above VIX 30)",
        "pt_v22": "pt-v22's 0.0067 is about 0.88 of pt-v19's value, between "
                  "the grid's 0.85 and 1.0 points and on neither; the grid's "
                  "result above qualifies pt-v20's 0.006454071 (0.85). pt-v22 "
                  "sets it on pt-v20's base beside `market_vol_leverage` 2.25 "
                  "and `market_vol_gamma` 0.06. The repo records no estimate "
                  "for 0.0067. The value was chosen in the project's screens "
                  "against the registered rows and is graded with pt-v22's "
                  "whole vector (validation/pt-v22/).",
        "pt_v21": "pt-v21's 0.007099478 holds the index's volatility level "
                  "once the variance carries the cycle multiplier, the "
                  "leverage memory and the stress premium; chosen in the "
                  "project's screens and graded with pt-v21's vector "
                  "(validation/pt-v21/programme/ptv21-registration-18.md). The"
                  " grid above is pt-v20's",
    },
    "jump_intensity_market": {
        "kind": "measured",
        "presets": {"pt-v16": 0.0565753337, "pt-v18": 0.0565753337,
                    "pt-v19": 0.0565753337, "pt-v20": 0.02828766685,
                    "pt-v21": 0.005, "pt-v22": 0.005, "pt-v23": 0.005},
        "pt_v21": "pt-v21's 0.005 a day is the rarer, larger market jump (with "
                  "`jump_mean_market` -0.03 and `jump_sigma_market` 0.01), "
                  "chosen in the project's screens and graded with pt-v21's "
                  "vector "
                  "(validation/pt-v21/programme/ptv21-registration-18.md). The "
                  "grid above is pt-v20's",
        "source": "validation/pt-v20/programme/ptv20-registration.md, the "
                  "co-tune grid; the grid's result is in the project's "
                  "unpublished design notes",
        "date": "2026-09-24",
        "script": "box ptv20e4: the market jump "
                  "rate at x1.0 and x0.5 of pt-v19's, crossed with the grid's "
                  "other levers, 90 pooled histories",
        "estimator": "FITTED: the chosen arm D35m85j50 halves the rate",
        "residual": "B3 2.07 and B9's annual spread 16.78 at x0.5, against "
                    "2.14 and 15.89 on the same arm at x1.0 (D35m85); B1 6.0 "
                    "to 5.8 per cent",
    },
    "treasury_2y_noise": {
        "kind": "measured",
        "presets": {"pt-v20": 0.022, "pt-v21": 0.008, "pt-v22": 0.044, "pt-v23": 0.044},
        "source": "the tape's Treasury yields (FRED) and the desk curve runs, "
                  "in the project's unpublished design notes",
        "date": "2026-09-24",
        "script": "the desk's rates script: sd of the daily change of the "
                  "2-year, certified roster, seeds 204-209, 1008 sessions; the"
                  " tape's from FRED DGS2 2015-2025",
        "estimator": "the noise at which the model's 2-year daily change sd "
                     "meets the tape's 5.23 bp",
        "estimate": 0.022,
        "residual": "5.33 bp against 5.23 at 0.022; 5.73 at 0.028",
        "pt_v22": "pt-v22's 0.044 is twice pt-v20's 0.022, the value the "
                  "residual above qualifies. pt-v22 ships it beside "
                  "`treasury_2y_meeting_carry` 1.0, under which a meeting "
                  "keeps the 2-year's standing gap instead of resetting it, "
                  "and `policy_anticipation_half_life` 0.625. The repo records"
                  " no reading at 0.044. The value was chosen in the project's"
                  " screens against the registered rows and is graded with "
                  "pt-v22's whole vector (validation/pt-v22/).",
        "pt_v21": "pt-v21's 0.008: with the curve pricing the expected policy "
                  "path (`treasury_path_pricing`, `policy_anticipation`) the "
                  "2-year's formula moves on its own between meetings, so it "
                  "needs less noise of its own. Chosen in the project's "
                  "screens; row R1 reads 5.55 bp against the tape's 5.23 and "
                  "passes "
                  "(validation/pt-v21/programme/results/ptv21/criteria-c1-reg18.txt)."
                  " The measurement above is pt-v20's",
    },
    "treasury_10y_noise": {
        "kind": "measured",
        "presets": {"pt-v20": 0.038, "pt-v21": 0.038, "pt-v22": 0.049, "pt-v23": 0.04764},
        "source": "the tape (FRED DGS10) and the grading boxes ptv20vr4-vr9, "
                  "recorded in the project's unpublished design notes",
        "date": "2026-09-26",
        "script": "validation/pt-v20/programme/longrun/criteria.py, row R2: "
                  "the sd of the 10-year's daily change over the pooled long "
                  "run",
        "estimator": "the noise at which the model's 10-year daily change sd, "
                     "most of it meeting-day moves toward the policy target, "
                     "meets the tape's 5.41 bp, on the graded arm's vector. "
                     "One value was tried on that family: 0.025 read 4.16 to "
                     "4.25 bp on every arm of boxes ptv20vr4 to vr7 and failed"
                     " R2, and 0.038 was set once and carried through vr6 to "
                     "vr9. 0.03 through pt-v19 is the reference literal, "
                     "unmeasured",
        "estimate": 0.038,
        "residual": "5.12 bp against 5.41 at 0.038 on 90 held-out histories "
                    "(box ptv20vr9, arm K40g35h5); 5.15 and 5.16 on the arms "
                    "of vr6 to vr8",
        "pt_v22": "pt-v22's 0.049 is not the value the residual above "
                  "qualifies (0.038, on pt-v20's vector). pt-v22 ships it "
                  "beside `treasury_term_premium_sd` 0.03 and "
                  "`treasury_term_premium_half_life` 49. rust/src/params.rs "
                  "(`ModelParams::treasury_term_premium_sd`) says the term "
                  "premium's solve re-solved this dial to keep the daily sd, "
                  "but does not state the re-solved value, and pt-v22 ships "
                  "half the solve's term-premium sd. The repo records no "
                  "reading at 0.049. The value was chosen in the project's "
                  "screens against the registered rows and is graded with "
                  "pt-v22's whole vector (validation/pt-v22/).",
        "pt_v23": "pt-v23's 0.04764 is the dial's documented rule applied "
                  "to pt-v23's vector: the noise solved to hold the "
                  "10-year's daily change variance at the reference arm's "
                  "when the term premium (`treasury_term_premium_sd` 0.0468) "
                  "and the 2-year's expected path "
                  "(`treasury_2y_expected_path`) add theirs. Fitted on 64 "
                  "stored histories of the reference and of each step alone "
                  "(daily sd 5.98 bp on the reference): the term premium "
                  "adds 1.032 bp^2, the 2-year 0.391 bp^2 (standard error "
                  "0.152), and the variance rises 1.081 bp^2 per unit of "
                  "noise squared. The solve first reproduces the earlier "
                  "re-solve without the 2-year (0.04802), then gives 0.04764 "
                  "(delete-one-seed jackknife standard error 0.00020). On 16 "
                  "held-out histories the paired daily variance against the "
                  "reference differed by -0.117 bp^2 (standard error 0.359), "
                  "within two standard errors of zero. Graded with pt-v23's "
                  "whole vector (validation/pt-v23/).",
        "superseded": "0.025 (2026-09-24, desk rates script, seeds 204-209): "
                      "6.1 bp at 0.03 with the flight to quality on, against "
                      "5.41; 0.025 trimmed it",
    },
    "flight_to_quality_gain": {
        "kind": "measured",
        "presets": {"pt-v20": 0.008, "pt-v21": 0.013, "pt-v22": 0.0245, "pt-v23": 0.0245},
        "source": "the tape's yields and the desk curve runs, in the project's"
                  " unpublished design notes",
        "date": "2026-09-24",
        "script": "the desk's rates script: correlation of the roster index's "
                  "daily return with minus the 10-year's change",
        "estimator": "the gain at which that correlation meets the tape's "
                     "-0.16 (SPY against IEF, 2015-2025). 0.02 through pt-v19 "
                     "is the reference literal, which never fired",
        "estimate": 0.008,
        "residual": "-0.19 to -0.20 at 0.008 on seeds 204-209, -0.11 at 0.005,"
                    " -0.60 at 0.02",
        "pt_v22": "pt-v22's 0.0245 is not the value the residual above "
                  "qualifies (pt-v20's 0.008); on that fit's own base 0.02 "
                  "read -0.60 against the tape's -0.16, so the fit does not "
                  "support 0.0245 by itself. pt-v22 ships it beside "
                  "`flight_to_quality_reversal_cut` 0.8, which takes 0.8 of "
                  "the reversed move away over 4 per cent inflation, and "
                  "`treasury_haven_gain` 0.0147. rust/src/params.rs "
                  "(`ModelParams::treasury_haven_gain`) says that at a flight "
                  "to quality of 0.020 or more the haven should be 0.0 to "
                  "0.010, and that no such pair has been run; pt-v22 ships "
                  "0.0245 with 0.0147. The value was chosen in the project's "
                  "screens against the registered rows and is graded with "
                  "pt-v22's whole vector (validation/pt-v22/). No fit of this "
                  "value is recorded",
        "pt_v21": "pt-v21's 0.013 sits beside `treasury_haven_gain` 0.014 and "
                  "the curve's policy-path pricing, chosen in the project's "
                  "screens and graded with pt-v21's vector: row R3, the "
                  "stock-Treasury daily correlation, reads -0.319 against the "
                  "tape's -0.161 and passes "
                  "(validation/pt-v21/programme/results/ptv21/criteria-c1-reg18.txt)."
                  " The fit above is pt-v20's; no fit of this value alone is "
                  "recorded",
    },
    "flight_to_quality_day": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the yield the "
                    "step writes after the close is that session's close, so "
                    "the move it answers is that session's return. The "
                    "shipped rule read the previous session's closing minute "
                    "behind a 0.5 per cent gate that minute never crosses",
        "terms": {"+0.02 -> -0.20": "correlation of the index's daily return "
                                    "with minus the 10-year's change (tape "
                                    "-0.16)"},
        "source": "the pt-v20 desk runs in the project's unpublished design notes",
        "date": "2026-09-24",
    },
    "corporate_yield_daily": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the meeting "
                    "formula's own terms (the 10-year plus a spread of 2 bp a "
                    "VIX point times the cycle multiplier) applied to each "
                    "session's changes, so the level between meetings is the "
                    "formula's and the next meeting re-anchors it",
        "terms": {"+0.03 -> +0.22": "correlation of the index's daily return "
                                    "with minus the corporate yield's change "
                                    "(tape +0.27, SPY against LQD)"},
        "source": "the pt-v20 desk runs in the project's unpublished design notes",
        "date": "2026-09-24",
    },
    "earnings_cycle_depth": {
        "kind": "measured",
        "presets": {"pt-v20": 0.2, "pt-v21": 0.2, "pt-v22": 0.2, "pt-v23": 0.2},
        "source": "the grading boxes ptv20vr3b, vr4 and vr9 (the "
                  "project's unpublished design notes); the twelfth registration and "
                  "'The graded arm' in "
                  "validation/pt-v20/programme/ptv20-registration.md",
        "date": "2026-09-26",
        "script": "validation/pt-v20/programme/longrun/criteria.py, row "
                  "E1: the median fall "
                  "of aggregate earnings in a contraction over the pooled "
                  "long run, against Shiller's reported earnings around "
                  "the NBER recessions (median -0.17)",
        "estimator": "the depth at which E1 meets the real -0.170 once the "
                     "market's own shocks are permanent "
                     "(`fair_value_market_share` 1.0), so the cycle no "
                     "longer has to carry the index's yearly spread. E1 "
                     "reads -0.280 at 0.35, -0.173 at 0.2 and -0.132 at 0.15 "
                     "(box ptv20vr4), and B9 stays in band at 0.2 (18.1 "
                     "against 17.4 on ptv20vr9). The real figure is a median "
                     "over recessions whose falls run 2 to 54 per cent, and "
                     "no error bar is recorded for it",
        "residual": "-0.173 against -0.170 on 90 held-out histories (box "
                    "ptv20vr9, arm K40g35h5)",
        "superseded": {
            "value": 0.35,
            "date": "2026-09-24",
            "source": "box ptv20e4, row B9 at pt-v19's transient market "
                      "shocks: 16.8 against 17.4, standard error of the "
                      "depth 0.14",
        },
    },
    "earnings_cycle_upside": {
        "kind": "derived",
        "presets": {"pt-v20": 0.09, "pt-v21": 0.09, "pt-v22": 0.09, "pt-v23": 0.09},
        "identity": "upside = q / (1 - q), where q is the share of the cycle "
                    "spent in contraction and trough, so the pull toward "
                    "-depth there and +depth * upside elsewhere averages to "
                    "zero and the cycle moves earnings around the nominal-"
                    "output path without shifting it",
        "terms": {"q = 9 / 108": "contraction plus trough, 9.0 months of a "
                                 "108-month cycle, the US phase table's "
                                 "targets (rust/src/economy/state.rs, "
                                 "us_phase_characteristics; NBER 1990-2025)",
                  "9 / 99 = 0.0909": "rounded to 0.09"},
        "source": "rust/src/economy/state.rs, us_phase_characteristics",
    },
    "earnings_cycle_half_life": {
        # In scope from pt-v21, which moves it off pt-v1's 60; pt-v20 ships
        # pt-v1's value, so it is not listed. It sat in POST_BASELINE until then.
        "kind": "undetermined",
        "presets": {"pt-v21": 150.0, "pt-v22": 150.0, "pt-v23": 150.0},
        "pt_v21": "pt-v21's 150 sessions was chosen in the project's screens "
                  "beside the earnings anticipation's drift "
                  "(`earnings_anticipation_drift_share` 0.9, half-life 252) "
                  "and graded with pt-v21's vector "
                  "(validation/pt-v21/programme/ptv21-registration-18.md). The "
                  "lag of earnings behind the turning points that would "
                  "determine it is still unmeasured",
        "what_would_determine_it": "the lag of S&P earnings behind the NBER "
                                   "turning points in Shiller's monthly "
                                   "series, read as the half-life of a pull "
                                   "toward the phase's level. The co-tune "
                                   "grid held it at the default; the "
                                   "calibration box ptv20e1 found the market "
                                   "mispricing's half-life at 40 or 90 did "
                                   "not help B9, and this one was not "
                                   "searched. Unread on pt-v16 to pt-v19",
    },
    "earnings_cycle_sigma": {
        "kind": "undetermined",
        "presets": {"pt-v16": 0.0, "pt-v18": 0.0, "pt-v19": 0.0,
                    "pt-v20": 0.0, "pt-v21": 0.0, "pt-v22": 0.0, "pt-v23": 0.0},
        "what_would_determine_it": "the within-phase sd of twelve-month "
                                   "earnings growth in Shiller's series "
                                   "once the phase means are taken out. "
                                   "0.0 takes no draw, so the cycle moves "
                                   "earnings only through the phase path. "
                                   "Unread on pt-v16 to pt-v19",
    },
    "cascade_gain": {
        "kind": "measured",
        "presets": {"pt-v20": 0.1, "pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "source": "two desk runs in the project's unpublished design notes",
        "date": "2026-09-24",
        "script": "validation/pt-v20/programme/results/ptv20/desk.py, row "
                  "lm1_bps (computed by xsec.py beside it)",
        "estimator": "the daily Lo-MacKinlay one-day contrarian book on the "
                     "certified roster's closes, median over histories of "
                     "2660 sessions, against the certified forty's -1.74; "
                     "the reading moves about -8.5 bp a day per unit of gain "
                     "from about -0.7 at zero, so -1.74 puts the gain at "
                     "0.12",
        # The bar of the estimate: the desk median's se over six histories
        # (about 0.95 bp) over the slope. It is as large as the value, which
        # is the honest reading: the ladder's scale is not distinguishable
        # from zero on the daily row, and 0.1 keeps a tenth of the crash
        # continuation it carries rather than deleting a mechanism on a
        # reading that cannot tell the two apart.
        "standard_error": 0.11,
        "estimate": 0.12,
    },
    # pt-v20's graded arm (2026-09-26): the twelfth registration,
    # validation/pt-v20/programme/ptv20-registration.md, "The graded arm", with
    # the grids behind each value (ptv20e6-e8 for the valuation, ptv20vr1-vr9
    # for the market's long horizon, chosen on held-out seeds 201-230,
    # 501-530 and 801-830). The grade seeds had not been run on it when
    # these were written.
    "cycle_publication_lag": {
        "kind": "undetermined",
        "presets": {"pt-v20": 252.0, "pt-v21": 252.0, "pt-v22": 252.0, "pt-v23": 252.0},
        "what_would_determine_it": "the NBER's announcement delays over the "
            "post-war turns, as a distribution the one lag stands for; it "
            "announced the December 2007 peak on 1 December 2008 and the "
            "June 2009 trough on 20 September 2010. CHOSEN "
            "(2026-09-25): the phase is published about a year late, as the "
            "NBER dates a recession. With the phase in real time no arm of "
            "grid ptv20e8 passed C10 (out in peak and contraction beat "
            "holding by +0.2 to +1.3 points a year); read 252 sessions late, "
            "every arm did (validation/pt-v20/programme/ptv20-registration.md, "
            "eleventh registration)",
    },
    "gdp_publication_lag": {
        "kind": "undetermined",
        "presets": {"pt-v20": 21.0, "pt-v21": 21.0, "pt-v22": 21.0, "pt-v23": 21.0},
        "what_would_determine_it": "the BEA's release calendar read as "
            "sessions after each quarter's end. CHOSEN "
            "(2026-09-25): a quarterly figure, the quarter's mean, released "
            "21 sessions after the quarter, about the advance estimate's "
            "month. The daily figure stepped about -3 points at the first "
            "close of a contraction, and a rule out for 63 sessions after "
            "that drop beat holding in 88 of 90 histories; simulated offline "
            "on grid ptv20e8, the quarterly release takes the GDP rules to "
            "ahead in at most 36 per cent (twelfth registration, "
            "validation/pt-v20/programme/ptv20-registration.md)",
    },
    "unemployment_adjustment_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v20": 84.0, "pt-v21": 84.0, "pt-v22": 84.0, "pt-v23": 84.0},
        "what_would_determine_it": "a fit of the partial adjustment's "
            "half-life to FRED UNRATE's monthly path over the NBER "
            "recessions, with its error. FITTED to two recessions, "
            "not estimated: 84 sessions matches 2001 (4.3 to 5.5 per cent) "
            "and 2007-09 (5.0 to 9.5), where the first month rose 0.1 to 0.3 "
            "points; the model's first monthly rise of a contraction goes "
            "from about 1.2 points to 0.16, 15 per cent of the rise comes in "
            "the first 63 sessions, and on desk seeds 201-212 the "
            "largest-rise rule goes from ahead in 7 of 12 to 0 of 12 "
            "(twelfth registration, "
            "validation/pt-v20/programme/ptv20-registration.md)",
    },
    "fear_greed_published_inputs": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the real index is "
                    "built from market data and knows no recession dating, "
                    "so what it may read of the economy is what has been "
                    "published. Off, its target read the true phase and "
                    "growth and fell 34.6 points in the five sessions "
                    "entering a contraction, 7.9 times a normal spread",
        "terms": {"84 of 90 -> 1 of 12": "histories where a rule out for 63 "
                                         "sessions after a five-session fall "
                                         "above 20 points beats holding: "
                                         "grid ptv20e8 with the switch off; "
                                         "desk seeds 201-212 with it on and "
                                         "both publication lags set"},
        "source": "validation/pt-v20/programme/ptv20-registration.md, "
                  "twelfth registration",
        "date": "2026-09-25",
    },
    "macro_publication_repricing": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a decision "
                    "readable after the close is priced when it is "
                    "published, as event studies find the S&P 500's whole "
                    "response to an FOMC statement inside about 30 minutes "
                    "(Gurkaynak, Sack and Swanson 2005; Bernanke and "
                    "Kuttner 2005); the drift around a decision comes "
                    "before it, not after (Lucca and Moench 2015)",
        "terms": {"-62.2 / +162.9 bp -> +0.6 / +3.9": "the index's first "
                      "65-minute bar after a published hike and cut, less "
                      "all days, off and on (box ratenews1, seeds 601-630)",
                  "+1.90 -> -0.28 points a year": "the audit's rate-news "
                      "agent over holding, ahead in 30 of 30 and 7 of 30"},
        "source": "pt-v20 audit, finding 3; validation/pt-v20/programme/"
                  "ptv20-registration.md, twelfth registration, row R7",
        "date": "2026-09-25",
    },
    "earnings_anticipation_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v20": 126.0, "pt-v21": 126.0, "pt-v22": 126.0, "pt-v23": 126.0},
        "what_would_determine_it": "a tape estimate of the horizon over "
            "which the market prices the earnings cycle's expected path. "
            "FITTED on grids ptv20e6 to e8 over 0, 42, 63, 84, 126, 168, "
            "189, 252 and 504 sessions: without it the price trough does "
            "not lead the earnings trough (L1 fails), at 252 and longer the "
            "driven 2020 fall is too shallow (F1), and 126 with a rate "
            "sensitivity of 3 and a buyback share of 0.75 passed all 33 "
            "rows of grid e7. On the graded arm L1 reads +20 sessions "
            "against the real +68 (box ptv20vr9) "
            "(validation/pt-v20/programme/ptv20-registration.md, "
            "eighth to eleventh registrations)",
    },
    "rate_pe_sensitivity": {
        "kind": "undetermined",
        "presets": {"pt-v20": 3.0, "pt-v21": 3.0, "pt-v22": 3.0, "pt-v23": 3.0},
        "what_would_determine_it": "a regression of the market P/E on the "
            "corporate yield with its error. The one reading is 2022: the "
            "S&P 500's trailing P/E fell 4.9 to 5.5 per cent per 100 bp of "
            "Baa (row R6, -5.2), where the constant 1.5 gives about 2 per "
            "cent of fair value at the median duration and read -1.17 on "
            "the driven 2022 path. FITTED below that reading: 4 read -4.69 "
            "but failed B3 on grid ptv20e6, and at 3 the arm with H126 and "
            "buybacks 0.75 passed all 33 rows of grid e7; the graded arm reads R6 at -4.02 against a band of "
            "-10.4 to -2.6 (box ptv20vr9). It costs the one-year drift "
            "about 0.8 points a year at 3 (a scenario-size study in the "
            "project's unpublished design notes; "
            "validation/pt-v20/programme/ptv20-registration.md, eighth to "
            "eleventh registrations)",
        "superseded": "1.5 on every preset through pt-v19, the constant "
                      "that stood before it was a dial, which no record "
                      "derives",
    },
    "fair_value_market_linear": {
        "kind": "derived",
        "presets": {"pt-v20": 1.0, "pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the plain loading "
                    "on the market draw, beta F, has zero mean in every "
                    "regime and is news about value, so it is the part made "
                    "permanent. The down-tick tilt, the lagged wire, the "
                    "crisis injection, the crash amplifier and the "
                    "recentring are not zero-mean at a high VIX (the "
                    "amplifier fires on a threshold in baseline sigmas), so "
                    "made permanent they are a drift that runs while fear "
                    "lasts; in s they are a discount that reverts",
        "terms": {"about -0.45": "the cap-weighted fair-value level's fall "
                                 "in the hundred sessions after the VIX "
                                 "peak on the driven 2020 path at a market "
                                 "share of 1.0 without the switch (desk, "
                                 "seed 101)"},
        "source": "rust/src/params.rs, ModelParams::fair_value_market_linear; "
                  "engine commit 2b6a93c (fix/ptv20-vr)",
        "date": "2026-09-25",
    },
    "fair_value_market_vol_cap": {
        "kind": "undetermined",
        "presets": {"pt-v20": 1.5, "pt-v21": 1.5, "pt-v22": 1.5, "pt-v23": 1.5},
        "what_would_determine_it": "the market volatility above which real "
            "index shocks stop being permanent, from a regime-switching "
            "estimate of the variance ratio with its error. The form follows "
            "the evidence that mean reversion concentrates in turbulent "
            "periods (Poterba and Summers 1988; Kim, Nelson and Startz 1991; "
            "Spierdijk, Bikker and van den Hoek 2012); the level is FITTED: "
            "on the driven 2020 path the trough's lead over earnings reads "
            "+3.0 sessions at ceilings of 1 and 1.5 against -5.5 without "
            "(desk, seeds 101-116), and a ceiling of 2 took B7, the index "
            "volatility, to 27.9 against 18.1 (box ptv20vr4) where 1.5 "
            "reads 20.6",
    },
    "fair_value_vix_discount": {
        "kind": "undetermined",
        "presets": {"pt-v20": 0.35, "pt-v21": 0.35, "pt-v22": 0.3, "pt-v23": 0.3},
        "what_would_determine_it": "a tape estimate of the volatility "
                                   "feedback's elasticity, the price response "
                                   "to expected volatility above the knee "
                                   "(French, Schwert and Stambaugh 1987; "
                                   "Campbell and Hentschel 1992 give the sign "
                                   "and the mechanism, not this number). "
                                   "FITTED on held-out grids ptv20vr6-vr9 over"
                                   " 0.1 to 0.35: without it the driven 2020 "
                                   "fast crash is 0.192 in 41 sessions and "
                                   "fails F1 (real 0.339 in 23); the graded "
                                   "arm reads 0.266 in 35.5 and passes all 40 "
                                   "rows (box ptv20vr9, arm K40g35h5), where "
                                   "K40g30h3 at 0.3 passed as well",
        "pt_v22": "pt-v22 ships 0.3. The fit recorded above is pt-v20's, on "
                  "held-out grids over 0.1 to 0.35, where the graded arm took "
                  "0.35 and an arm at 0.3 passed as well. The repo records no "
                  "estimate for pt-v22's value. The value was chosen in the "
                  "project's screens against the registered rows and is graded"
                  " with pt-v22's whole vector (validation/pt-v22/).",
    },
    "fair_value_vix_knee": {
        "kind": "undetermined",
        "presets": {"pt-v20": 40.0, "pt-v21": 40.0, "pt-v22": 40.0, "pt-v23": 40.0},
        "what_would_determine_it": "the VIX level at which the feedback "
            "starts, from the same estimate. FITTED: at a knee of 30 or 35 "
            "every smoothed arm tried put the sessions under -5 per cent past twice "
            "the tape's 6.2 a decade (B5, 12.6 to 14.1; boxes ptv20vr8 and "
            "vr9), and at 40 the two arms read 11.7 and 11.5",
    },
    "fair_value_vix_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v20": 5.0, "pt-v21": 5.0, "pt-v22": 5.0, "pt-v23": 5.0},
        "what_would_determine_it": "how fast the market prices a change "
            "in the volatility regime, from a tape estimate. FITTED: read "
            "unsmoothed, the discount's whole daily change landed with the "
            "VIX's move and took the sessions under -5 per cent from 10.6 "
            "to 18 to 25 a decade and the 2008 replay's worst month to 109 "
            "to 137 against 84 (grids ptv20vr6-vr7); at 3 and 5 sessions "
            "on the knee of 30 B5 read 14.1 and 12.7 at a gain of 0.25 "
            "(ptv20vr8), and the graded arm at 5 reads 11.5 (ptv20vr9)",
    },
    "buyback_yield_cap": {
        "kind": "undetermined",
        "presets": {"pt-v20": 0.15, "pt-v21": 0.15, "pt-v22": 0.15, "pt-v23": 0.15},
        "what_would_determine_it": "nothing on the tape: a GUARD, not a "
            "claim about markets. The buyback term compounds the yield at "
            "today's price over every elapsed year, so a name near the "
            "0.01 price floor read a yield in the hundreds and the close's "
            "re-mark diverged (a name from 0.10 to 38,220 in one close, the "
            "index 86-fold, seed 821, session 4851, grid ptv20vr6; 1 of 90 "
            "held-out histories without the feedback too). At 0.15 the same "
            "session moves the index 1 per cent. CHOSEN: at pt-v20's "
            "buyback share of 0.75 it binds only on a profitable name "
            "priced under 5 times earnings",
    },

    # pt-v21, the default from 0.10.0. Each dial below was out of scope
    # (inert at its pt-v1 value on every earlier preset) until pt-v21
    # moved it; `inert_through_pt_v20` keeps the reason it was.
    "book_arrival_shuffle": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: each step's "
                    "arrival order at the shared book is a seeded shuffle, so "
                    "no label buys priority: exchanges rank orders by price "
                    "and then time, never by identity (Nasdaq Rule 4757), and "
                    "agent-based toolkits reshuffle the activation order "
                    "every step (Axtell 2001)",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::book_arrival_shuffle`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: `World.run` "
                                "executes a cohort in sorted label order, so "
                                "on a live book the same label takes the "
                                "levels and the queue first on every step. "
                                "Read only by a cohort of two or more agents; "
                                "a single agent, `evaluate` and an untraded "
                                "market never read it (0.8.5, arrival-order "
                                "work: the later of two identical 10%-of-ADV "
                                "buyers paid about 23 bp more on 30 of 30 "
                                "held-out seeds on pt-v20)",
    },
    "book_cross_at_limit": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a resting order "
                    "the book leaves crossed trades at its own limit, as a "
                    "continuous book fills a standing order at its price and "
                    "gives any improvement to the arriving order (Nasdaq Rule "
                    "4757, NYSE Pillar 7.36-7.37)",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::book_cross_at_limit`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: a resting order the "
                                "book leaves crossed during the session "
                                "trades at the ladder's prices, as it stood. "
                                "Read only when an agent's resting order is "
                                "crossed: at 1.0 it trades at its own limit "
                                "and the improvement is the arriving "
                                "re-quote's (price-time priority, Nasdaq Rule "
                                "4757). Target: row G-rt's wash, where "
                                "resting asks at the touch sold at the "
                                "maker's higher bid after the group's own "
                                "taker buys lifted it, +19 bp on the two wash "
                                "legs alone on a held-out trip seed (R16A; "
                                "0.8.5 fourteenth-round work, sim/r17-wash)",
    },
    "book_depth_nesting": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "1.0 is the identity: the maker's ladder is the displayed "
                    "front of the latent book (Toth et al. 2011; Bouchaud, "
                    "Bonart, Donier and Gould 2018, ch. 19), so the depth "
                    "within a distance of the touch is the larger of the "
                    "ladder's and the law's, not their sum; 1.0 counts the "
                    "whole ladder",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::book_depth_nesting`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`append_latent_depth` places the latent pool "
                                "beside the maker's ladder exactly as before, "
                                "and the dial is read nowhere else. Read only "
                                "in the book an agent meets, so no untraded "
                                "statistic moves. At 1.0 the latent curve "
                                "counts the ladder's shares as its own front "
                                "(the ladder is the displayed part of the "
                                "latent book, Toth et al. 2011), so a block "
                                "of 3 to 10 per cent of daily volume pays the "
                                "law past the ladder rather than the ladder's "
                                "and the law's depth summed; for a new "
                                "registration (0.8.5 realism work, "
                                "sim/r15-impact3: row Q9, a day TWAP over a "
                                "block at 3 per cent of daily volume, 0.83 on "
                                "N4 against a band of 0.5 to 0.8). At 1.0 on "
                                "N4 (boxes r15imp1 and r15imp2, held-out "
                                "seeds 2501-2530 x 12 names): Q9 0.676, Q8 "
                                "0.641, Q1-Q7 unmoved, C9 0.456 / 0.469, best "
                                "round trip -0.91 bp, all 40 registered rows "
                                "pass",
    },
    "buyback_accrual": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the buyback term "
                    "is accrued state, a running log share-count reduction "
                    "fixed within a session, so fair value's elasticity to "
                    "today's price is zero and relabelling the calendar "
                    "origin moves no price",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::buyback_accrual`; graded "
                  "with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`market::tick::buyback_factor` returns "
                                "`buyback_scale`, the term that stood, and "
                                "the close accrues nothing. At 1.0 each name "
                                "carries a log share-count reduction the "
                                "close adds `min(payout * E * exp(L) / P, "
                                "cap) / 252` to, and fair value reads exp(L), "
                                "so it no longer moves against today's price "
                                "with a gain that grows with the elapsed "
                                "years (d ln FV / d ln P -0.29 by year 10 and "
                                "-0.49 by year 40 on pt-v20; a period-2 "
                                "oscillation from about year 30 of a 100-year "
                                "run) and relabelling the calendar origin no "
                                "longer moves prices. Snapshotted and hashed "
                                "only while it and `buyback_payout_share` are "
                                "both set (0.8.5, thirteenth registration "
                                "work: the long-run audit, boxes "
                                "r13bb2-r13bb3)",
    },
    "corporate_spread_cycle": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.75, "pt-v22": 0.75, "pt-v23": 0.75},
        "what_would_determine_it": "pt-v21 ships 0.75. Off zero the spread "
                                   "prices a blend toward the multiplier's "
                                   "occupancy mean and the daily move carries "
                                   "the formula's whole change (0.8.5, r13 "
                                   "audit: the first meeting after a turn "
                                   "re-anchored the spread by 111 bp on "
                                   "average). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::corporate_spread_cycle`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 while `cycle_nowcast_accuracy` "
                                "is also 0.0, as every preset ships them: the "
                                "meeting and the daily VIX term read the true "
                                "phase's multiplier as they did "
                                "(`PolicyOptions::spread_multiplier` and "
                                "`YieldDials::spread_multiplier` are None). "
                                "Off zero the spread prices a blend toward "
                                "the multiplier's occupancy mean and the "
                                "daily move carries the formula's whole "
                                "change (0.8.5, r13 audit: the first meeting "
                                "after a turn re-anchored the spread by 111 "
                                "bp on average)",
    },
    "corporate_spread_equity_gain": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.8, "pt-v22": 1.8, "pt-v23": 1.8},
        "what_would_determine_it": "pt-v21 ships 1.8. Target: the monthly "
                                   "stock-IG correlation, +0.47 for SPY and "
                                   "LQD 2015-2025, against 0.15 on the r14 "
                                   "screen's N4 arm (0.8.5 realism work, "
                                   "bondcorr). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::corporate_spread_equity_gain`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: no leverage gap is "
                                "written and the spread reads the VIX alone. "
                                "Off zero the spread's base gains the gain "
                                "times the index's log fall below its own "
                                "slow average (a structural credit model's "
                                "leverage), times the cycle multiplier, at "
                                "the close, the meeting and the live mark. "
                                "Target: the monthly stock-IG correlation, "
                                "+0.47 for SPY and LQD 2015-2025, against "
                                "0.15 on the r14 screen's N4 arm (0.8.5 "
                                "realism work, bondcorr)",
    },
    "corporate_spread_equity_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 126.0, "pt-v22": 126.0, "pt-v23": 126.0},
        "what_would_determine_it": "set with `corporate_spread_equity_gain`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 126, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::corporate_spread_equity_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `corporate_spread_equity_gain` "
                                "is 0.0 (0.8.5 realism work, bondcorr)",
    },
    "corporate_spread_vix_cut": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v21 ships 1. Target: the stock-IG "
                                   "correlation, +0.27 daily and +0.47 "
                                   "monthly for SPY and LQD 2015-2025, and "
                                   "the Baa spread's daily change sd, 3.1 bp "
                                   "on FRED BAA10Y 1990-2026; the spread's "
                                   "VIX-borne move reverses as the VIX "
                                   "reverts, so the daily reading runs high "
                                   "and the monthly low (0.8.5 realism work, "
                                   "bondcorr). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::corporate_spread_vix_cut`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the corporate "
                                "spread is the meeting formula's 2 bp a VIX "
                                "point times the cycle multiplier, which the "
                                "close's daily move tracks. Off zero the "
                                "slope is cut by this share at the meeting, "
                                "the close and a pinned VIX's credit leg. "
                                "Target: the stock-IG correlation, +0.27 "
                                "daily and +0.47 monthly for SPY and LQD "
                                "2015-2025, and the Baa spread's daily change "
                                "sd, 3.1 bp on FRED BAA10Y 1990-2026; the "
                                "spread's VIX-borne move reverses as the VIX "
                                "reverts, so the daily reading runs high and "
                                "the monthly low (0.8.5 realism work, "
                                "bondcorr)",
    },
    "cycle_equity_hazard": {
        "kind": "undetermined",
        "presets": {"pt-v21": 5.0, "pt-v22": 5.0, "pt-v23": 5.0},
        "what_would_determine_it": "pt-v21 ships 5. Target: B12, the share of "
                                   "20 per cent bears with a true contraction "
                                   "between the peak and the trough plus 63 "
                                   "sessions, 0.48 on R17T over 180 held-out "
                                   "histories against 7 of 11 post-war S&P "
                                   "500 bears (0.64), band [0.45, 0.85] "
                                   "(0.8.5 fourteenth-registration work, "
                                   "sim/r17-b12). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::cycle_equity_hazard`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`adjust_transition_probability` "
                                "(economy/cycle.rs) branches on `== 0.0` "
                                "before reading the gap, so the cycle's "
                                "ladder is the one that stood, and the gap is "
                                "not run unless "
                                "`corporate_spread_equity_gain` runs it. Off "
                                "zero, in an expansion and at a peak, the "
                                "monthly hazard gains the dial times the "
                                "index's log fall below its slow average past "
                                "`cycle_equity_hazard_knee`. Target: B12, the "
                                "share of 20 per cent bears with a true "
                                "contraction between the peak and the trough "
                                "plus 63 sessions, 0.48 on R17T over 180 "
                                "held-out histories against 7 of 11 post-war "
                                "S&P 500 bears (0.64), band [0.45, 0.85] "
                                "(0.8.5 fourteenth-registration work, "
                                "sim/r17-b12)",
    },
    "cycle_equity_hazard_knee": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "what_would_determine_it": "set with `cycle_equity_hazard`, whose "
                                   "entry gives the target; pt-v21 ships 0.1, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::cycle_equity_hazard_knee`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `cycle_equity_hazard` is 0.0 "
                                "(0.8.5 fourteenth-registration work, "
                                "sim/r17-b12)",
    },
    "cycle_equity_hazard_opening": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.011, "pt-v22": 0.011, "pt-v23": 0.011},
        "what_would_determine_it": "pt-v21 ships 0.011. Target: PH5's "
                                   "volatility clause, year 0 against years "
                                   "1-7, which the extra recessions of "
                                   "`cycle_equity_hazard` push apart (0.8.5 "
                                   "fourteenth-registration work, "
                                   "sim/r17-b12). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::cycle_equity_hazard_opening`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the engine reads it "
                                "only while the economy runs alone before day "
                                "zero (the stationary opening's law and the "
                                "macro burn-in), and the ladder and the "
                                "hazard-only law branch on `== 0.0`, so the "
                                "opening is the one that stood. Off zero it "
                                "adds monthly hazard in an expansion and at a "
                                "peak there, as the stand-in for the market's "
                                "average contribution under "
                                "`cycle_equity_hazard`, which has no index to "
                                "read before day zero. Target: PH5's "
                                "volatility clause, year 0 against years 1-7, "
                                "which the extra recessions of "
                                "`cycle_equity_hazard` push apart (0.8.5 "
                                "fourteenth-registration work, sim/r17-b12)",
    },
    "cycle_nowcast_accuracy": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.4, "pt-v22": 0.4, "pt-v23": 0.4},
        "what_would_determine_it": "pt-v21 ships 0.4. Off zero the market "
                                   "prices a filtered belief over the phase "
                                   "in place of the true phase (0.8.5, r13 "
                                   "audit: the true phase re-marked the index "
                                   "by about 4 per cent at every turn's "
                                   "close). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::cycle_nowcast_accuracy`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::refresh_earnings_anticipation` "
                                "reads the true phase's `g`, "
                                "`update_cycle_nowcast` is never called, "
                                "stream::CYCLE_NOWCAST is never drawn, and "
                                "the belief is neither snapshotted nor "
                                "hashed. Off zero the market prices a "
                                "filtered belief over the phase in place of "
                                "the true phase (0.8.5, r13 audit: the true "
                                "phase re-marked the index by about 4 per "
                                "cent at every turn's close)",
    },
    "cycle_publication_lag_draw": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: each turn draws "
                    "its own publication lag, as the NBER announced peaks 4 "
                    "to 12 months after them, 1980-2020, so the published "
                    "phase is not the true phase shifted by a fixed clock",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::cycle_publication_lag_draw`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::published_cycle_phase` and "
                                "`record_cycle_phase` read the fixed "
                                "`cycle_publication_lag` as they did, and the "
                                "schedule is neither kept, snapshotted nor "
                                "hashed. At 1.0 each turn draws its own lag, "
                                "statelessly off the root seed (0.8.5, r13 "
                                "macro-clock audit: a fixed 252-session lag "
                                "made the published phase the true phase "
                                "shifted, a clock)",
    },
    "dividend_buyback_substitution": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a dividend "
                    "substitutes for buybacks within one total payout "
                    "(Grullon and Michaely 2002), so `buyback_payout_share` "
                    "reads as the total payout",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::dividend_buyback_substitution`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `dividend_payout_share` is 0.0: "
                                "at 1 a name's buyback share is "
                                "`buyback_payout_share` less its dividend "
                                "payout, so the former reads as the total "
                                "payout (Grullon and Michaely 2002, JF "
                                "57(4)); without it dividends on top of "
                                "buybacks gave a D/P-quintile total-return "
                                "spread of +4.1 to +4.4 points a year against "
                                "a real +0.9 (Ken French D/P portfolios, "
                                "1927-2025)",
    },
    "dividend_payout_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.2, "pt-v22": 1.2, "pt-v23": 1.2},
        "what_would_determine_it": "pt-v21 ships 1.2. Off zero it scales "
                                   "`Sector::dividend_payout` (payers' yield "
                                   "times the anchor P/E, measured on the "
                                   "forty-name tape 2015-2025 and Damodaran's "
                                   "sector yields, January 2026). US large "
                                   "caps paid 1.8 per cent a year in "
                                   "dividends and 0.80 of earnings in "
                                   "dividends and buybacks together over "
                                   "2001-2025 (Damodaran, S&P 500 implied "
                                   "premium file); without dividends pt-v20's "
                                   "equity premium over bills is 4.3 points a "
                                   "year on held-out seeds against a real 6.6 "
                                   "(Ken French Mkt-RF, log, 1926-2025). The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::dividend_payout_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::apply_dividends` returns before "
                                "touching anything, no name carries a "
                                "`DividendState`, and "
                                "`market::dividends::with_accrual` returns "
                                "fair value bit for bit. Off zero it scales "
                                "`Sector::dividend_payout` (payers' yield "
                                "times the anchor P/E, measured on the "
                                "forty-name tape 2015-2025 and Damodaran's "
                                "sector yields, January 2026). US large caps "
                                "paid 1.8 per cent a year in dividends and "
                                "0.80 of earnings in dividends and buybacks "
                                "together over 2001-2025 (Damodaran, S&P 500 "
                                "implied premium file); without dividends "
                                "pt-v20's equity premium over bills is 4.3 "
                                "points a year on held-out seeds against a "
                                "real 6.6 (Ken French Mkt-RF, log, 1926-2025)",
    },
    "earnings_anticipation_drift_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 252.0, "pt-v22": 252.0, "pt-v23": 252.0},
        "what_would_determine_it": "set with "
                                   "`earnings_anticipation_drift_share`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 252, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_anticipation_drift_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while "
                                "`earnings_anticipation_drift_share` is 0.0, "
                                "as every preset ships it (0.8.5, r13 "
                                "macro-clock)",
    },
    "earnings_anticipation_drift_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.9, "pt-v22": 0.9, "pt-v23": 0.9},
        "what_would_determine_it": "pt-v21 ships 0.9. Off zero the valuation "
                                   "leaves out that share of the anticipated "
                                   "level's expected drift `rho (A - e)`, "
                                   "accumulated in `D` (0.8.5, r13 "
                                   "macro-clock audit: the drift made the "
                                   "published phase a timing signal, 2x in "
                                   "peak or contraction beating holding in "
                                   "0.97 of 90 histories). The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_anticipation_drift_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::refresh_earnings_anticipation` "
                                "writes `A - e` as it did, "
                                "`advance_anticipation_drift` returns without "
                                "reading anything, and `D` is neither "
                                "snapshotted nor hashed. Off zero the "
                                "valuation leaves out that share of the "
                                "anticipated level's expected drift `rho (A - "
                                "e)`, accumulated in `D` (0.8.5, r13 "
                                "macro-clock audit: the drift made the "
                                "published phase a timing signal, 2x in peak "
                                "or contraction beating holding in 0.97 of 90 "
                                "histories)",
    },
    "earnings_followthrough_sigma": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.1, "pt-v22": 1.1, "pt-v23": 1.1},
        "what_would_determine_it": "set with `earnings_surprise_sigma`, whose "
                                   "entry gives the target; pt-v21 ships 1.1, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_followthrough_sigma`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `earnings_surprise_sigma` is "
                                "0.0 (no reaction session exists)",
    },
    "earnings_session_sigma": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.9, "pt-v22": 1.9, "pt-v23": 1.9},
        "what_would_determine_it": "set with `earnings_surprise_sigma`, whose "
                                   "entry gives the target; pt-v21 ships 1.9, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::earnings_session_sigma`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `earnings_surprise_sigma` is "
                                "0.0 (no reaction session exists)",
    },
    "earnings_surprise_sigma": {
        "kind": "undetermined",
        "presets": {"pt-v21": 3.5, "pt-v22": 3.5, "pt-v23": 3.5},
        "what_would_determine_it": "pt-v21 ships 3.5, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_surprise_sigma`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the calendar's "
                                "master switch. `Engine::carries_earnings` is "
                                "false, no report is priced, "
                                "`earnings_calendar()` lists nothing, and the "
                                "key is neither snapshotted nor hashed. "
                                "Refused without a night share, since the "
                                "opening print that realises the surprise is "
                                "the split's",
    },
    "earnings_volume_multiple": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.2, "pt-v22": 1.2, "pt-v23": 1.2},
        "what_would_determine_it": "set with `earnings_surprise_sigma`, whose "
                                   "entry gives the target; pt-v21 ships 1.2, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_volume_multiple`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `earnings_surprise_sigma` is "
                                "0.0: `Engine::earnings_volume_column` is "
                                "empty and the tick reads no multiple; 0.0 "
                                "and 1.0 are both no multiple",
    },
    "fair_value_market_excess_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.5, "pt-v22": 0.5, "pt-v23": 0.5},
        "what_would_determine_it": "pt-v21 ships 0.5. Target: the index's "
                                   "path after a VIX spike, +1.96/+4.81/+7.61 "
                                   "per cent at 21/63/126 sessions over the "
                                   "drift on the r15 screen's R15F against "
                                   "-1.44/-0.50/+2.75 on the S&P 500 "
                                   "1990-2025, and the C10 rules that lever "
                                   "up after a spike (0.8.5 "
                                   "thirteenth-registration work, "
                                   "sim/r16-spike). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_market_excess_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`market::tick::market_permanent_share` "
                                "branches on `== 0.0` and returns the "
                                "ceiling's share as it stood. Off zero it "
                                "puts back that share of what "
                                "`fair_value_market_vol_cap` takes off the "
                                "market's permanent share above the ceiling, "
                                "so a fear regime's market moves are not "
                                "almost wholly transient. Target: the index's "
                                "path after a VIX spike, +1.96/+4.81/+7.61 "
                                "per cent at 21/63/126 sessions over the "
                                "drift on the r15 screen's R15F against "
                                "-1.44/-0.50/+2.75 on the S&P 500 1990-2025, "
                                "and the C10 rules that lever up after a "
                                "spike (0.8.5 thirteenth-registration work, "
                                "sim/r16-spike)",
    },
    "fair_value_relative_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 63.0, "pt-v22": 63.0, "pt-v23": 63.0},
        "what_would_determine_it": "set with `fair_value_relative_knee`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 63, chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_relative_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `fair_value_relative_knee` is "
                                "0.0; with the knee set it is the pull's "
                                "half-life in sessions and must be positive "
                                "(0.8.5 fourteenth-registration work, "
                                "sim/r17-floor)",
    },
    "fair_value_relative_knee": {
        "kind": "undetermined",
        "presets": {"pt-v21": 4.0, "pt-v22": 4.0, "pt-v23": 4.0},
        "what_would_determine_it": "pt-v21 ships 4. Target: H1-100y's floor "
                                   "clause (0 floor share per decade; the "
                                   "thirteenth grade had one name at the "
                                   "floor for 277 sessions in decade 60-70), "
                                   "with no crossing on a 21-year history so "
                                   "no other row moves (0.8.5 "
                                   "fourteenth-registration work, "
                                   "sim/r17-floor). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_relative_knee`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the close branches "
                                "on `== 0.0` and pulls nothing. Off zero, a "
                                "name whose fair-value level `v` sits more "
                                "than this many log units below the roster's "
                                "equal-weighted mean is pulled back toward "
                                "the knee at `fair_value_relative_half_life`, "
                                "so a name cannot walk to the 0.01 price "
                                "floor over a century and sit there. Target: "
                                "H1-100y's floor clause (0 floor share per "
                                "decade; the thirteenth grade had one name at "
                                "the floor for 277 sessions in decade 60-70), "
                                "with no crossing on a 21-year history so no "
                                "other row moves (0.8.5 "
                                "fourteenth-registration work, sim/r17-floor)",
    },
    "fair_value_vix_release_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 504.0, "pt-v22": 504.0, "pt-v23": 504.0},
        "what_would_determine_it": "pt-v21 ships 504. Target: the discount's "
                                   "give-back after a VIX spike, +2.5/+3.8 "
                                   "per cent at 63/126 sessions on the r15 "
                                   "screen's R15F (desk decomposition) "
                                   "against the S&P 500's whole excess of "
                                   "-0.5/+2.75 after the same events "
                                   "1990-2025, and the audit's xfb lever rule "
                                   "(0.8.5 thirteenth-registration work, "
                                   "sim/r16-spike). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_vix_release_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the close branches "
                                "on `== 0.0` and pulls the volatility "
                                "feedback's exposure at "
                                "`fair_value_vix_half_life` both ways, as it "
                                "stood. Off zero, a fall toward a lower "
                                "target is pulled at this half-life, so the "
                                "discount outlasts the VIX's own fall. "
                                "Target: the discount's give-back after a VIX "
                                "spike, +2.5/+3.8 per cent at 63/126 sessions "
                                "on the r15 screen's R15F (desk "
                                "decomposition) against the S&P 500's whole "
                                "excess of -0.5/+2.75 after the same events "
                                "1990-2025, and the audit's xfb lever rule "
                                "(0.8.5 thirteenth-registration work, "
                                "sim/r16-spike)",
    },
    "fed_drawdown_hold": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.12, "pt-v22": 0.12, "pt-v23": 0.12},
        "what_would_determine_it": "pt-v21 ships 0.12. Target: F-bear, as "
                                   "0.43 to 0.47 of R19V's held-out 20 per "
                                   "cent bears saw a rise between peak and "
                                   "trough (0.8.5 fifteenth-round work, "
                                   "sim/r20-fedbear). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_drawdown_hold`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: only the stress "
                                "hold's VIX clock holds a rise. Off zero a "
                                "meeting also holds any rise, and the put "
                                "gives nothing back, while credit's leverage "
                                "gap (the index's log fall below its slow "
                                "average) is at or over the dial, with "
                                "inflation under target plus "
                                "`fed_stress_inflation_gap`. Target: F-bear, "
                                "as 0.43 to 0.47 of R19V's held-out 20 per "
                                "cent bears saw a rise between peak and "
                                "trough (0.8.5 fifteenth-round work, "
                                "sim/r20-fedbear)",
    },
    "fed_growth_cut": {
        "kind": "undetermined",
        "presets": {"pt-v21": 2.0, "pt-v22": 2.0, "pt-v23": 2.0},
        "what_would_determine_it": "pt-v21 ships 2. Off zero the bank cuts 25 "
                                   "bp when true growth is under the dial "
                                   "(0.8.5, r13 macro-clock audit: the first "
                                   "cut came a median 105 sessions after a "
                                   "contraction began, at the trough). The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_growth_cut`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the risk-management "
                                "branch of `update_central_bank_with` is "
                                "guarded on the dial being non-zero, so the "
                                "ladder is the one that stood. Off zero the "
                                "bank cuts 25 bp when true growth is under "
                                "the dial (0.8.5, r13 macro-clock audit: the "
                                "first cut came a median 105 sessions after a "
                                "contraction began, at the trough)",
    },
    "fed_put_carry": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v21 ships 1. Target: F-bear, whose "
                                   "median policy change from peak to trough "
                                   "sat on the -0.50 atom on R19V's held-out "
                                   "histories (0.8.5 fifteenth-round work, "
                                   "sim/r20-fedbear). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_put_carry`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the meeting "
                                "restarts the Fed put's clock at zero, and it "
                                "is read only with `fed_put_gain` set. Off "
                                "zero the clock restarts at that share of the "
                                "intermeeting fall the meeting's cut did not "
                                "answer, so a bear that falls under the put's "
                                "quarter-point rounding between each pair of "
                                "meetings is still answered. Target: F-bear, "
                                "whose median policy change from peak to "
                                "trough sat on the -0.50 atom on R19V's "
                                "held-out histories (0.8.5 fifteenth-round "
                                "work, sim/r20-fedbear)",
    },
    "fed_put_emergency_vix": {
        "kind": "undetermined",
        "presets": {"pt-v21": 50.0, "pt-v22": 50.0, "pt-v23": 50.0},
        "what_would_determine_it": "set with `fed_put_gain`, whose entry "
                                   "gives the target; pt-v21 ships 50, chosen "
                                   "in the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_put_emergency_vix`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `fed_put_gain` is 0.0 (0.8.5 "
                                "realism work, bond-hedge-fed)",
    },
    "fed_put_gain": {
        "kind": "undetermined",
        "presets": {"pt-v21": 3.0, "pt-v22": 2.5, "pt-v23": 2.5},
        "what_would_determine_it": "pt-v21 ships 3. Target: the policy rate's "
                                   "change over the 63 sessions after a VIX "
                                   "close at or above 30 (rate at least 0.5, "
                                   "CPI inflation under 4), -0.41pp on the S&P"
                                   " 500 and VIX tape with FRED DFF 1990-2025 "
                                   "(calendar-year bootstrap SE 0.14), against"
                                   " pt-v20's -0.03 on held-out seeds; no FOMC"
                                   " target change at a VIX of 30 or more with"
                                   " CPI inflation under 4 was a hike (0 of 9,"
                                   " FRED DFEDTAR and DFEDTARU; 0 of 14 at any"
                                   " inflation) against 52 per cent on pt-v20 "
                                   "on the same filter (0.8.5 realism work, "
                                   "bond-hedge-fed). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_put_gain`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 2.5, against the same target as pt-v21's 3 "
                  "(the policy rate's -0.41pp, calendar-year bootstrap SE "
                  "0.14, over the 63 sessions after a VIX close at or above "
                  "30). rust/src/params.rs cites Cieslak and Vissing-Jorgensen"
                  " (2021): about 30bp of cut per 10 per cent intermeeting "
                  "fall, a gain of about 3. The repo records no estimate for "
                  "2.5. The value was chosen in the project's screens against "
                  "the registered rows and is graded with pt-v22's whole "
                  "vector (validation/pt-v22/). A fit of the dial on held-out "
                  "histories, with a standard error, would determine it",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the close writes no "
                                "intermeeting return, the ladder decides every"
                                " meeting and the curve reads the policy rate "
                                "as it stands. Off zero the bank cuts at a "
                                "meeting by the gain times the index's log "
                                "fall since the last one (inflation under 4), "
                                "holds any hike at a VIX of 30 or more, and "
                                "gives the cut back at calm meetings as the "
                                "put's stock decays. Target: the policy rate's"
                                " change over the 63 sessions after a VIX "
                                "close at or above 30 (rate at least 0.5, CPI "
                                "inflation under 4), -0.41pp on the S&P 500 "
                                "and VIX tape with FRED DFF 1990-2025 "
                                "(calendar-year bootstrap SE 0.14), against "
                                "pt-v20's -0.03 on held-out seeds; no FOMC "
                                "target change at a VIX of 30 or more with CPI"
                                " inflation under 4 was a hike (0 of 9, FRED "
                                "DFEDTAR and DFEDTARU; 0 of 14 at any "
                                "inflation) against 52 per cent on pt-v20 on "
                                "the same filter (0.8.5 realism work, "
                                "bond-hedge-fed)",
    },
    "fed_put_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 126.0, "pt-v22": 126.0, "pt-v23": 126.0},
        "what_would_determine_it": "set with `fed_put_gain`, whose entry "
                                   "gives the target; pt-v21 ships 126, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_put_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `fed_put_gain` is 0.0 (0.8.5 "
                                "realism work, bond-hedge-fed)",
    },
    "fed_stress_cut": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "what_would_determine_it": "pt-v21 ships 0.1. Off zero a meeting "
                                   "after a VIX at or over `fed_stress_vix` "
                                   "cuts (0.8.5, r13 audit: P(cut within 42 "
                                   "sessions | VIX 30-40) 0.29 with P(hike) "
                                   "0.25, against 0.53 and 0.01 on FRED's "
                                   "target rate 1990-2025). The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_stress_cut`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`update_central_bank_with` skips the stress "
                                "branch and `Engine::advance_day_with` never "
                                "updates the stress level, which is neither "
                                "snapshotted nor hashed. Off zero a meeting "
                                "after a VIX at or over `fed_stress_vix` cuts "
                                "(0.8.5, r13 audit: P(cut within 42 sessions "
                                "| VIX 30-40) 0.29 with P(hike) 0.25, against "
                                "0.53 and 0.01 on FRED's target rate "
                                "1990-2025)",
    },
    "fed_stress_hold": {
        "kind": "undetermined",
        "presets": {"pt-v21": 42.0, "pt-v22": 42.0, "pt-v23": 42.0},
        "what_would_determine_it": "pt-v21 ships 42. Target: P(a hike within "
                                   "42 sessions | VIX 30+) 0.07 on FRED "
                                   "DFEDTAR/DFEDTARU against VIXCLS 1990-2025 "
                                   "(about 0.01 with CPI under 4), against "
                                   "0.19 on r14's N4 arm (sim/r15-postcut). "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_stress_hold`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the bank may raise "
                                "the rate at any meeting the ladder asks. Off "
                                "zero no rise, and no put give-back, for that "
                                "many sessions after a close with the "
                                "published VIX at or over `fed_stress_vix`, "
                                "while inflation is under target plus "
                                "`fed_stress_inflation_gap`. Target: P(a hike "
                                "within 42 sessions | VIX 30+) 0.07 on FRED "
                                "DFEDTAR/DFEDTARU against VIXCLS 1990-2025 "
                                "(about 0.01 with CPI under 4), against 0.19 "
                                "on r14's N4 arm (sim/r15-postcut)",
    },
    "fed_stress_inflation_gap": {
        "kind": "undetermined",
        "presets": {"pt-v21": 2.0, "pt-v22": 2.0, "pt-v23": 2.0},
        "what_would_determine_it": "set with `fed_stress_cut`, whose entry "
                                   "gives the target; pt-v21 ships 2, chosen "
                                   "in the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::fed_stress_inflation_gap`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert while `fed_stress_cut` is 0.0, as "
                                "every preset ships it: the stress branch "
                                "that reads it does not run",
    },
    "idio_vol_alpha": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.25, "pt-v22": 0.25, "pt-v23": 0.25},
        "what_would_determine_it": "pt-v21 ships 0.25, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::idio_vol_alpha`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 with `idio_vol_beta` and "
                                "`idio_vol_jump_bump` 0.0: "
                                "`Engine::idio_state_on` is false, no state "
                                "is read or written, the tick receives an "
                                "empty ratio slice and the snapshot and state "
                                "hash omit the state. The reference panel's "
                                "idiosyncratic |e| lag-1 ACF (0.088) and "
                                "aftershock (1.29) are the targets a "
                                "registration would fit it to",
    },
    "idio_vol_beta": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.5, "pt-v22": 0.5, "pt-v23": 0.5},
        "what_would_determine_it": "pt-v21 ships 0.5, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::idio_vol_beta`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 with `idio_vol_alpha` and "
                                "`idio_vol_jump_bump` 0.0 (see that entry); "
                                "off zero with both of those still 0.0 the "
                                "state runs but the ratio stays at exactly "
                                "one, so nothing moves. With "
                                "`idio_vol_jump_bump` on, beta carries each "
                                "jump's bump into later sessions",
    },
    "idio_vol_jump_bump": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v21 ships 1, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::idio_vol_jump_bump`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 with `idio_vol_alpha` and "
                                "`idio_vol_beta` 0.0 (see that entry); off "
                                "zero it moves the ratio the session after an "
                                "own jump, re-centred on the jump rate so the "
                                "ratio's mean stays one",
    },
    "impact_memory_coefficient": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.65, "pt-v22": 0.65, "pt-v23": 0.65},
        "what_would_determine_it": "pt-v21 ships 0.65, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::impact_memory_coefficient`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::plan_memory` is never called and "
                                "the latent depth is not shifted, so an "
                                "agent's temporary impact stays off the tape "
                                "and only `fill_impact_coefficient`'s linear "
                                "gamma reaches `s`. The square-root law of "
                                "impact on the tape, fitted on held-out seeds "
                                "against the metaorder rows Q1-Q9 "
                                "(`tools/calibration/metaorder_curve.py`; "
                                "0.8.5 realism work, sqrt-impact); for a new "
                                "registration. After the house-flow fix, "
                                "confirmed on seeds 2401-2430 x 12 names (box "
                                "sqfix2): 0.65 with half-life 12, slow "
                                "half-life 780, slow weight 0.1, crossover "
                                "0.001 and fill_impact_coefficient 0.15, "
                                "where Q1-Q7 pass, a day TWAP costs 0.82 of a "
                                "block at 10% and 0.83 at 3% (Q8, Q9 read 0.8 "
                                "as their ceiling), C9 is unchanged and no "
                                "round trip, wash included, pays",
    },
    "impact_memory_crossover": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.001, "pt-v22": 0.001, "pt-v23": 0.001},
        "what_would_determine_it": "set with `impact_memory_coefficient`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 0.001, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::impact_memory_crossover`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `impact_memory_coefficient` is "
                                "0.0 as shipped, so inert: the linear regime "
                                "below m* of daily volume (Bucci, Benzaquen, "
                                "Lillo and Bouchaud, PRL 122, 108302, 2019)",
    },
    "impact_memory_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 12.0, "pt-v22": 12.0, "pt-v23": 12.0},
        "what_would_determine_it": "set with `impact_memory_coefficient`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 12, chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::impact_memory_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `impact_memory_coefficient` is "
                                "0.0 as shipped, so inert: the memory's fast "
                                "half-life in open ticks",
    },
    "impact_memory_refill": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a resting order "
                    "filled against the metaorder memory's lean is new depth "
                    "on the side the lean consumed and takes its size off the "
                    "memory, never past zero (Obizhaeva and Wang 2013; "
                    "Alfonsi, Fruth and Schied 2010)",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::impact_memory_refill`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::refill_memory` is never called, so "
                                "only taker flow against the house moves the "
                                "metaorder memory, and it is unread while "
                                "`impact_memory_coefficient` is 0.0. Read "
                                "only when an agent's RESTING order fills "
                                "against the memory's lean (by the market's "
                                "flow, or crossed during the session): at 1.0 "
                                "it takes its size off the memory, never past "
                                "zero, as new depth on the side the lean "
                                "consumed (Obizhaeva and Wang 2013; Alfonsi, "
                                "Fruth and Schied 2010). Target: row G-rt's "
                                "wash on names quoted a cent wide, +0.51 bp "
                                "on the thirteenth grade (R16A, trip seed "
                                "15532, name 19) and up to +18 bp on held-out "
                                "trip seeds (0.8.5 fourteenth-round work, "
                                "sim/r17-wash)",
    },
    "impact_memory_slow_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 780.0, "pt-v22": 780.0, "pt-v23": 1560.0},
        "what_would_determine_it": "set with `impact_memory_coefficient`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 780, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::impact_memory_slow_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `impact_memory_coefficient` is "
                                "0.0 as shipped, so inert: the memory's slow "
                                "half-life in open ticks, 0.0 none",
        "pt_v23": "pt-v23 ships 1560, twice pt-v22's 780. It was screened "
                  "alone against pt-v22 on 24 fresh paired histories and "
                  "kept: Q4, a half-day order's price displacement at the "
                  "close over its peak, moved from 0.556 to 0.585 (paired "
                  "standard error 0.002) toward the real 0.66, inside its "
                  "band of 0.55 to 0.8, and no graded row counted against "
                  "it. That is a screen's reading, not an estimate of the "
                  "dial with an error bar, so what would determine it is "
                  "unchanged. Graded with pt-v23's whole vector "
                  "(validation/pt-v23/).",
    },
    "impact_memory_slow_weight": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "what_would_determine_it": "set with `impact_memory_coefficient`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 0.1, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::impact_memory_slow_weight`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `impact_memory_coefficient` is "
                                "0.0 as shipped, so inert, and refused off "
                                "zero without `impact_memory_slow_half_life`: "
                                "the slow part's weight",
    },
    "macro_pins_hold": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a field a caller "
                    "pins holds at its pinned value through that night's "
                    "close, so a held field is never moved by the close's own "
                    "step and written back the next morning",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::macro_pins_hold`; graded "
                  "with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::mark_macro_pins_today` keeps no "
                                "mark beyond the VIX and corporate ones "
                                "`corporate_yield_daily` reads, so "
                                "`advance_day_with` clones nothing and "
                                "restores nothing, `PolicyOptions::hold_rate` "
                                "is false and `YieldDials` pins neither "
                                "treasury. Read only on a session a caller "
                                "pinned a macro field (0.8.5, r13 "
                                "scenario-frontrun: a held contraction "
                                "flipped to trough at the close 2-3 times a "
                                "seed under recession.yml, and a permanent "
                                "10-year moved 0.66-1.03 pp close to close)",
    },
    "market_beta_normalise": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "1.0 is the identity: the roster's cap-weighted beta is "
                    "one, as a real index's constituents' betas measured "
                    "against it average one by definition, so the market "
                    "factor is the systematic part of the roster's own index",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::market_beta_normalise`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::with_params_from_opening` branches "
                                "on `== 0.0` before any sum, so every name "
                                "keeps the instrument's beta bit for bit. Off "
                                "zero each public name's beta is divided by "
                                "B^d at construction, B the roster's "
                                "cap-weighted beta at the opening caps, so at "
                                "1.0 the market factor is the systematic part "
                                "of the roster's own index. Target: the "
                                "certification's tail row, "
                                "index_tail_dn3_pct, 0.62 and 0.67 on R17A "
                                "over 360 held-out varying-roster seeds per "
                                "set against [0.64, 2.34], while roster 111 "
                                "(cap-weighted beta 1.06, a random roster's "
                                "median 0.97) reads the tape's -3 per cent "
                                "rate on the long run (0.8.5 "
                                "fourteenth-registration work, sim/r17-tails)",
    },
    "market_prehistory_sessions": {
        "kind": "undetermined",
        "presets": {"pt-v21": 504.0, "pt-v22": 504.0, "pt-v23": 504.0},
        "what_would_determine_it": "pt-v21 ships 504. Target: PH5's "
                                   "volatility clause, whose year 0 read "
                                   "about 0.004 hotter than years 1-7 over "
                                   "1350 held-out histories because a run "
                                   "opening in an expansion started at the "
                                   "phase-free baseline (0.8.5 "
                                   "fourteenth-registration work, "
                                   "sim/r18-opening). The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_prehistory_sessions`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the constructor "
                                "branches on `> 0.0`, so no copy is made or "
                                "run and every volatility state opens at the "
                                "constructor's baseline, as it stood. Off "
                                "zero, a copy of the opening engine lives the "
                                "last this many sessions of the macro burn-in "
                                "on the economy's recorded phases, on "
                                "generators of its own, and the run opens "
                                "with the copy's volatility state (factor "
                                "variance and its return memory, the VIX and "
                                "its slow level, the anchor's and stress "
                                "premium's memories, the cycle's volatility "
                                "multiplier, each sector's and name's "
                                "variance). Target: PH5's volatility clause, "
                                "whose year 0 read about 0.004 hotter than "
                                "years 1-7 over 1350 held-out histories "
                                "because a run opening in an expansion "
                                "started at the phase-free baseline (0.8.5 "
                                "fourteenth-registration work, "
                                "sim/r18-opening)",
    },
    "market_prehistory_valuation": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the run opens with "
                    "the valuation state the market's prehistory left, beside "
                    "its volatility state, booked into the fair-value levels "
                    "so no opening price moves",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_prehistory_valuation`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the constructor "
                                "branches on `!= 0.0`, so nothing but the "
                                "volatility state is carried from the "
                                "market's prehistory and every valuation "
                                "state opens as it stood. Off zero (a switch, "
                                "and only with `market_prehistory_sessions` "
                                "set) the run opens with the copy's "
                                "mispricing per name, VIX feedback exposure, "
                                "anticipation drift, earnings cycle, credit's "
                                "leverage gap and the Fed put's owed cut, "
                                "with the corporate yield and the curve moved "
                                "by what the gap and the owed cut change, all "
                                "booked into the names' fair-value levels by "
                                "the opening's split so no opening price "
                                "moves. Target: PH5's return clause, whose "
                                "year 0 read 1.95 points below year 1 over "
                                "1350 held-out histories because those states "
                                "opened where a market that never traded "
                                "leaves them (0.8.5 fourteenth-registration "
                                "work, sim/r18-valopen)",
    },
    "market_vol_cycle_cap_relative": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "1.0 is the identity: at 1 the fair-value cap's ceiling "
                    "scales with the cycle multiplier, so only volatility "
                    "above the phase's own normal counts as turbulence",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_cap_relative`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_cycle_expansion": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.82, "pt-v22": 0.82, "pt-v23": 0.82},
        "what_would_determine_it": "set with `market_vol_cycle_ratio`, whose "
                                   "entry gives the target; pt-v21 ships "
                                   "0.82, chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_expansion`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_cycle_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 10.0, "pt-v22": 10.0, "pt-v23": 10.0},
        "what_would_determine_it": "set with `market_vol_cycle_ratio`, whose "
                                   "entry gives the target; pt-v21 ships 10, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_cycle_pin_neutral": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a session whose "
                    "VIX a caller pinned already carries the regime the pin "
                    "states, so the cycle multiplier is not applied on top of "
                    "it",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_pin_neutral`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_cycle_pin_phase": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a session whose "
                    "cycle phase a caller pinned brings its own transmission, "
                    "so the cycle multiplier is not applied on top of it",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_pin_phase`; graded with "
                  "pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_cycle_ratio": {
        "kind": "undetermined",
        "presets": {"pt-v21": 2.4705882352941178, "pt-v22": 2.4705882352941178, "pt-v23": 2.4705882352941178},
        "what_would_determine_it": "pt-v21 ships 2.47059, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::market_vol_cycle_ratio`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::close_market` branches on `== 0.0` "
                                "before the cycle multiplier, which is never "
                                "stepped, and the snapshot and state hash "
                                "omit it. The business cycle in the market "
                                "factor's volatility (0.8.5 realism work, "
                                "bear-dynamics design: index volatility in a "
                                "true contraction over the rest reads 1.27 on "
                                "held-out pt-v20 histories against the S&P "
                                "500's 1.66 to 2.24 by NBER recession month)",
    },
    "market_vol_cycle_recovery_release": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.45, "pt-v22": 0.45, "pt-v23": 0.45},
        "what_would_determine_it": "pt-v21 ships 0.45. Target: VC4f (ACF1 of "
                                   "log monthly realised vol) without C10c's "
                                   "published contraction-and-trough lever "
                                   "(0.8.5 fifteenth-round work, "
                                   "sim/r20-mktrelease). The value was chosen "
                                   "in the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_recovery_release`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped, and unread while "
                                "`market_vol_cycle_ratio` is 0.0: a "
                                "contraction and a trough keep their "
                                "multiplier. Off zero the index's rally off "
                                "its low over the last 252 sessions gives "
                                "back that share of the excess, so the storm "
                                "eases as the market climbs and not on the "
                                "cycle's phase, which a rule reading the "
                                "published phase can time. Target: VC4f (ACF1 "
                                "of log monthly realised vol) without C10c's "
                                "published contraction-and-trough lever "
                                "(0.8.5 fifteenth-round work, "
                                "sim/r20-mktrelease)",
    },
    "market_vol_cycle_recovery_scale": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "what_would_determine_it": "set with "
                                   "`market_vol_cycle_recovery_release`, "
                                   "whose entry gives the target; pt-v21 "
                                   "ships 0.1, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_recovery_scale`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while "
                                "`market_vol_cycle_recovery_release` is 0.0",
    },
    "market_vol_cycle_relative": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.75, "pt-v22": 0.75, "pt-v23": 0.75},
        "what_would_determine_it": "set with `market_vol_cycle_ratio`, whose "
                                   "entry gives the target; pt-v21 ships "
                                   "0.75, chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_relative`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_cycle_ratio` is 0.0",
    },
    "market_vol_leverage": {
        "kind": "undetermined",
        "presets": {"pt-v21": 2.5, "pt-v22": 2.25, "pt-v23": 2.25},
        "what_would_determine_it": "pt-v21 ships 2.5, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::market_vol_leverage`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 2.25 with `market_vol_leverage_half_life` 15 "
                  "and `market_vol_leverage_standardise` 1.0, as pt-v21 has "
                  "them. rust/src/params.rs records one measurement, at a gain"
                  " of 3 on a 40-session half-life, which was not ready for a "
                  "preset (B5 15.3 against a ceiling of 12.4, and C10 "
                  "failing). The repo records no estimate for 2.25. The value "
                  "was chosen in the project's screens against the registered "
                  "rows and is graded with pt-v22's whole vector "
                  "(validation/pt-v22/). A fit of the dial on held-out "
                  "histories, with a standard error, would determine it",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`MarketVarianceState::close_day_scaled` "
                                "branches on `!= 0.0` before its return-memory"
                                " path, the memory is never written, and the "
                                "snapshot and state hash omit it. A return "
                                "memory on the market factor's variance (0.8.5"
                                " realism work, crash-vol-state design, stage "
                                "2)",
    },
    "market_vol_leverage_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 15.0, "pt-v22": 15.0, "pt-v23": 15.0},
        "what_would_determine_it": "set with `market_vol_leverage`, whose "
                                   "entry gives the target; pt-v21 ships 15, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_leverage_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_leverage` is 0.0",
    },
    "market_vol_leverage_standardise": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "1.0 is the identity: the return memory counts a day in "
                    "its own z-score, so the multiplier's mean is one in a "
                    "storm as in a calm and a fall raises the next session's "
                    "variance by its surprise, not its size (docs/MODEL.md)",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_leverage_standardise`; graded "
                  "with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `market_vol_leverage` is 0.0; "
                                "at 0.0 the return memory counts a day in the "
                                "baseline sd, the form that stood (0.8.5 "
                                "thirteenth-registration work, "
                                "sim/r15-volstate)",
    },
    "market_vol_slow_gamma": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.05, "pt-v22": 0.05, "pt-v23": 0.05},
        "what_would_determine_it": "pt-v21 ships 0.05, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::market_vol_slow_gamma`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`market::factor_vol::slow_step` branches on "
                                "`== 0.0` and makes the symmetric call the "
                                "close always made. GJR asymmetry on the slow "
                                "variance component, persistence kept (0.8.5 "
                                "realism work, crash-vol-state design: the "
                                "index leverage sum reads -0.53 against the "
                                "tape's -1.35 on held-out pt-v20 histories)",
    },
    "market_vol_vix_smooth": {
        "kind": "undetermined",
        "presets": {"pt-v21": 3.0, "pt-v22": 3.0, "pt-v23": 3.0},
        "what_would_determine_it": "pt-v21 ships 3, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::market_vol_vix_smooth`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: market/factor_vol.rs:536 "
                                "branches on `== 0.0` and reads the raw print",
    },
    "oil_inflation_passthrough": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v21 ships 1, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::oil_inflation_passthrough`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: `update_economy_daily` in "
                                "economy/daily.rs branches on `!= 0.0` and "
                                "otherwise takes the shipped three-way "
                                "branch; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "oil_inventory_reversion": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.002, "pt-v22": 0.002, "pt-v23": 0.002},
        "what_would_determine_it": "pt-v21 ships 0.002, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::oil_inventory_reversion`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: `update_economy_daily` in "
                                "economy/daily.rs branches on `== 0.0` and "
                                "integrates inventory as the shipped step "
                                "does; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "order_flow_depth_law": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: injected flow "
                    "divides by a name's depth once: Cont, Kukanov and "
                    "Stoikov (2014) find price change linear in order-flow "
                    "imbalance over depth, so at equal participation the move "
                    "does not depend on depth",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::order_flow_depth_law`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: `calculate_live_factors` in "
                                "market/factors.rs branches on `== 0.0` and "
                                "divides by depth twice, as the shipped law "
                                "does; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "order_flow_impact_law": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the impact "
                    "multiplier is linear in a tick's participation up to a "
                    "knee at ten times the name's minute volume and a square "
                    "root above it, in place of the clamped linear law",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::order_flow_impact_law`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: `order_imbalance_with` in "
                                "market/factors.rs branches on `== 0.0` and "
                                "takes the shipped law",
    },
    "overnight_idio_df": {
        "kind": "undetermined",
        "presets": {"pt-v21": 4.0, "pt-v22": 4.0, "pt-v23": 4.0},
        "what_would_determine_it": "pt-v21 ships 4, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::overnight_idio_df`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while neither night share is set: the "
                                "chi-square draws (`Site::OvernightIdioChi2`) "
                                "are taken only under a split with this dial "
                                "off zero, and 0.0 is a normal night",
    },
    "overnight_idio_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.1, "pt-v22": 0.1, "pt-v23": 0.1},
        "what_would_determine_it": "pt-v21 ships 0.1, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::overnight_idio_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the same gate as "
                                "`overnight_market_share`, and `market::tick` "
                                "branches on `== 0.0` for the session's "
                                "sector and own draws. The real forty's "
                                "median idiosyncratic night share is 0.31 "
                                "(0.8.5, earnings-gaps)",
    },
    "overnight_market_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.55, "pt-v22": 0.55, "pt-v23": 0.55},
        "what_would_determine_it": "pt-v21 ships 0.55, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::overnight_market_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::night_split_on` is false and "
                                "`apply_overnight` takes the shipped branch, "
                                "and `market::tick` branches on `== 0.0` and "
                                "draws the session's market factor at the "
                                "whole day's scale. Splits the day's market "
                                "variance between the night and the session "
                                "rather than adding to it (0.8.5, "
                                "earnings-gaps: real forty-name index night "
                                "share 0.461)",
    },
    "pinned_vix_calm_knee": {
        "kind": "undetermined",
        "presets": {"pt-v21": 17.6, "pt-v22": 17.6, "pt-v23": 17.6},
        "what_would_determine_it": "pt-v21 ships 17.6. Target: the real "
                                   "median VIX 17.6 (1990-2025). The value "
                                   "was chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_calm_knee`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`market::tick::pinned_vix_excess` returns "
                                "the knee's excess bit for bit. Read only "
                                "with `pinned_vix_calm_share` and "
                                "`pinned_vix_feedback` on and a VIX pinned "
                                "that session (0.8.5, r17 sf1: SF1, a forced "
                                "VIX priced the day it is published, read "
                                "0.82 on held-out seeds and 0.33 on the "
                                "thirteenth grade's, because a x2.5 pin from "
                                "a VIX under 16 stayed under the knee of 40 "
                                "and moved no price, 11 of 30 held-out seeds "
                                "and 15 of 30 on 20201-20230). Target: the "
                                "real median VIX 17.6 (1990-2025)",
    },
    "pinned_vix_calm_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.2, "pt-v22": 0.2, "pt-v23": 0.2},
        "what_would_determine_it": "pt-v21 ships 0.2. Target: the S&P 500's "
                                   "same-day log return on a one-day VIX "
                                   "spike from under 20, -0.05 per log point "
                                   "(1990-2025). The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_calm_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`market::tick::pinned_vix_excess` returns "
                                "the knee's excess bit for bit. Read only "
                                "with `pinned_vix_calm_knee` and "
                                "`pinned_vix_feedback` on and a VIX pinned "
                                "that session (0.8.5, r17 sf1). Target: the "
                                "S&P 500's same-day log return on a one-day "
                                "VIX spike from under 20, -0.05 per log point "
                                "(1990-2025)",
    },
    "pinned_vix_feedback": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.8, "pt-v22": 0.8, "pt-v23": 0.8},
        "what_would_determine_it": "pt-v21 ships 0.8, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_feedback`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::price_pinned_vix` returns at once "
                                "and the close pulls `vix_feedback` on every "
                                "session. Read only with "
                                "`fair_value_vix_discount` and "
                                "`fair_value_vix_half_life` both set and a "
                                "VIX pinned that session (0.8.5, r13 "
                                "scenario-frontrun: a VIX held at x3.5 for 25 "
                                "sessions moved the paired index 0.00 on the "
                                "morning it was published and -21.7 per cent "
                                "over the next 24 sessions, which an agent "
                                "reading the VIX front-ran). A share since "
                                "r15: 1.0 is the switch as it stood",
    },
    "pinned_vix_priced_cap": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a held pin prices "
                    "once: the feedback's exposure is capped at the share of "
                    "its target the pin prices on the day it lands, so a VIX "
                    "held at one level does not keep stepping toward its "
                    "target",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_priced_cap`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::price_pinned_vix` takes the "
                                "share-of-the-gap step as it stood. Read only "
                                "with `pinned_vix_feedback` on and a VIX "
                                "pinned that session (0.8.5, r17 sf1: at "
                                "`pinned_vix_feedback` 0.8 a held pin closed "
                                "the last fifth of the gap over the next four "
                                "sessions, which capped SF1 near 0.8 and was "
                                "a fall an agent reading the VIX could sell "
                                "ahead of)",
    },
    "pinned_vix_variance_share": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.7, "pt-v22": 0.7, "pt-v23": 0.7},
        "what_would_determine_it": "pt-v21 ships 0.7, chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::pinned_vix_variance_share`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: no pin records a "
                                "priced move, so `Engine::market_sigma_today` "
                                "is the state's sigma bit for bit. Read only "
                                "with `pinned_vix_feedback` on and a VIX "
                                "pinned that session (0.8.5, r15 scenario: "
                                "with the pinned VIX priced when published, "
                                "the 2008 replay's worst month read 131.8 "
                                "against the real 84.3 on seed 201, because "
                                "the session drew the market factor at its "
                                "full variance on top of the priced move)",
    },
    "policy_anticipation": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.8, "pt-v22": 0.75, "pt-v23": 0.75},
        "what_would_determine_it": "pt-v21 ships 1.8. Target: the index's "
                                   "drift after a published hike (C10c's "
                                   "out_federal_funds_rate_up21 levered 2x, "
                                   "ahead in 0.68 of R16A's 90 exam histories "
                                   "against 2/3) and the curve around real "
                                   "hikes (FRED DGS2 +0.46 over the 63 "
                                   "sessions before, +0.01 on the day, "
                                   "1990-2025). Measured at 2 on R16A with the"
                                   " haven at 0.010 (boxes c10c1-c10c3, "
                                   "held-out sets A and B): that rule ahead in"
                                   " 0.41 and 0.44 of histories against 0.62 "
                                   "and 0.64, the index's hike-day excess "
                                   "-0.04 per cent against -1.08 (0.8.5 "
                                   "thirteenth-registration work, "
                                   "sim/r17-c10c). The value was chosen in the"
                                   " project's screens against the registered "
                                   "rows and graded with pt-v21's whole vector"
                                   " (grade 18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::policy_anticipation`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 0.75, under 1, so the curve prices less than "
                  "the next meeting's expected change. It sits beside "
                  "`policy_anticipation_guidance` 1.0, "
                  "`policy_anticipation_half_life` 0.625, "
                  "`policy_anticipation_cut_share` 0.42, "
                  "`treasury_path_anticipated` 1.0 and `fed_eve_decision` 1.0."
                  " The measurement recorded above is at 2 on an older base. "
                  "The repo records no estimate for 0.75. The value was chosen"
                  " in the project's screens against the registered rows and "
                  "is graded with pt-v22's whole vector (validation/pt-v22/). "
                  "A fit of the dial to the 2-year's rise before real hikes on"
                  " held-out histories, with a standard error, would determine"
                  " it",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the close branches "
                                "on `== 0.0` and the curve learns a decision "
                                "the day it is published. Off zero, each close"
                                " runs the meeting on the published economy "
                                "with a silent draw source (no stream is "
                                "touched) and the curve prices this share of "
                                "its change, times the share of the meeting "
                                "interval elapsed, so a decision the market "
                                "saw coming moves the 10-year, the 2-year and "
                                "the corporate yield before the meeting and "
                                "not after it. Target: the index's drift after"
                                " a published hike (C10c's "
                                "out_federal_funds_rate_up21 levered 2x, ahead"
                                " in 0.68 of R16A's 90 exam histories against "
                                "2/3) and the curve around real hikes (FRED "
                                "DGS2 +0.46 over the 63 sessions before, +0.01"
                                " on the day, 1990-2025). Measured at 2 on "
                                "R16A with the haven at 0.010 (boxes "
                                "c10c1-c10c3, held-out sets A and B): that "
                                "rule ahead in 0.41 and 0.44 of histories "
                                "against 0.62 and 0.64, the index's hike-day "
                                "excess -0.04 per cent against -1.08 (0.8.5 "
                                "thirteenth-registration work, sim/r17-c10c)",
    },
    "rate_close_remark": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the rate indices "
                    "re-mark to the curve the close publishes at that close, "
                    "beside the equities' re-mark, so each close's curve is "
                    "priced the same session",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::rate_close_remark`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::advance_macro_day` and the pin path "
                                "do not call `RateBook::remark_now`, so the "
                                "rate indices take each close's curve at the "
                                "next open (`RateBook::open`), and nothing is "
                                "booked to their `repriced` column; an engine "
                                "without rate instruments has nothing to "
                                "re-mark at any value. Off zero they reprice "
                                "to the published curve at the close (0.8.5, "
                                "r13 audit: IGCORP's close-to-close return "
                                "matched the previous close's curve move to "
                                "0.000 bp and missed the same close's by 35 "
                                "bp)",
    },
    "rate_intraday_live": {
        "kind": "derived",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the rate indices "
                    "mark intraday to the curve the session so far implies "
                    "for tonight's close, so the close's move is not readable "
                    "from the session",
        "terms": {"1.0": "on, as pt-v21 ships it"},
        "source": "rust/src/params.rs, `ModelParams::rate_intraday_live`; "
                  "graded with pt-v21's vector in "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: `Engine::tick` "
                                "passes no live curve to "
                                "`RateBook::tick_live`, `refresh_rate_live` "
                                "never runs, and nothing is snapshotted or "
                                "hashed; requires `rate_close_remark`. Off "
                                "zero the rate indices print around the "
                                "published curve plus E[tonight's curve | the "
                                "session] - E[tonight's curve | the open] "
                                "(0.8.5, r13 audit: with the close re-mark "
                                "alone a sign-timing agent on IGCORP still "
                                "earned 13 per cent a year)",
    },
    "treasury_haven_gain": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.014, "pt-v22": 0.0147, "pt-v23": 0.0147},
        "what_would_determine_it": "pt-v21 ships 0.014. Target: the 10-year's "
                                   "change over 63-session windows with the "
                                   "index down more than 10 per cent and CPI "
                                   "inflation under 4, -0.62pp on FRED DGS10 "
                                   "against the tape 1990-2025 (SE 0.11), "
                                   "against pt-v20's 0.00 on held-out seeds. "
                                   "Fitted with `flight_to_quality_gain`, "
                                   "which also makes the monthly stock-bond "
                                   "correlation more negative at low inflation"
                                   " (0.8.5 realism work, bond-hedge-fed). The"
                                   " value was chosen in the project's screens"
                                   " against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::treasury_haven_gain`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 0.0147, against the same target as pt-v21's "
                  "0.014. rust/src/params.rs says that at a flight to quality "
                  "of 0.020 or more this dial should be 0.0 to 0.010, and that"
                  " no such pair has been run; pt-v22 ships it with "
                  "`flight_to_quality_gain` 0.0245 and "
                  "`flight_to_quality_reversal_cut` 0.8, beside "
                  "`treasury_zlb_haven_gain` 0.0595 at the zero bound. The "
                  "repo records no estimate for 0.0147. The value was chosen "
                  "in the project's screens against the registered rows and is"
                  " graded with pt-v22's whole vector (validation/pt-v22/). A "
                  "fit of the pair on held-out histories, with a standard "
                  "error, would determine it",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the 10-year's term "
                                "premium does not read the VIX. Off zero it "
                                "falls by the gain per VIX point above 20 "
                                "while inflation is under 4, daily and at a "
                                "meeting. Target: the 10-year's change over "
                                "63-session windows with the index down more "
                                "than 10 per cent and CPI inflation under 4, "
                                "-0.62pp on FRED DGS10 against the tape "
                                "1990-2025 (SE 0.11), against pt-v20's 0.00 on"
                                " held-out seeds. Fitted with "
                                "`flight_to_quality_gain`, which also makes "
                                "the monthly stock-bond correlation more "
                                "negative at low inflation (0.8.5 realism "
                                "work, bond-hedge-fed)",
    },
    "treasury_path_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v21": 63.0, "pt-v22": 63.0, "pt-v23": 63.0},
        "what_would_determine_it": "set with `treasury_path_pricing`, whose "
                                   "entry gives the target; pt-v21 ships 63, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_path_half_life`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `treasury_path_pricing` is 0.0 "
                                "(sim/r15-postcut)",
    },
    "treasury_path_pricing": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v21 ships 1. Target: no drift in the "
                                   "corporate yield or the index after a "
                                   "published cut (r14's N4 arm: the "
                                   "corporate yield falls a further 0.18pp by "
                                   "63 sessions after a cut and the index "
                                   "outruns its mean by 0.46 per cent) "
                                   "(sim/r15-postcut). The value was chosen "
                                   "in the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::treasury_path_pricing`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the 10-year's "
                                "anchor and the 2-year read the policy rate "
                                "as it stands. Off zero they read the rate "
                                "plus this share of the market's forecast of "
                                "its further change, each past change decayed "
                                "at `treasury_path_half_life`, and a "
                                "meeting's 10-year surprise carries the "
                                "forecast's move. Target: no drift in the "
                                "corporate yield or the index after a "
                                "published cut (r14's N4 arm: the corporate "
                                "yield falls a further 0.18pp by 63 sessions "
                                "after a cut and the index outruns its mean "
                                "by 0.46 per cent) (sim/r15-postcut)",
    },
    "treasury_policy_damping": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.5, "pt-v22": 0.5, "pt-v23": 0.5},
        "what_would_determine_it": "pt-v21 ships 0.5. Off zero its anchor and "
                                   "a meeting's target read the priced rate "
                                   "pulled toward a neutral 2.5 by this "
                                   "share, and a meeting's surprise moves it "
                                   "by the rest; paired with "
                                   "`treasury_path_pricing` so a decision "
                                   "moves the 10-year on the day by what it "
                                   "did before while the forecast takes out "
                                   "the drift after (sim/r15-postcut). The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and graded "
                                   "with pt-v21's whole vector (grade 18 and "
                                   "the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_policy_damping`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: the 10-year reads "
                                "the policy rate one for one. Off zero its "
                                "anchor and a meeting's target read the "
                                "priced rate pulled toward a neutral 2.5 by "
                                "this share, and a meeting's surprise moves "
                                "it by the rest; paired with "
                                "`treasury_path_pricing` so a decision moves "
                                "the 10-year on the day by what it did before "
                                "while the forecast takes out the drift after "
                                "(sim/r15-postcut)",
    },
    "treasury_put_pricing": {
        "kind": "undetermined",
        "presets": {"pt-v21": 1.0, "pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "set with `fed_put_gain`, whose entry "
                                   "gives the target; pt-v21 ships 1, chosen "
                                   "in the project's screens against the "
                                   "registered rows and graded with pt-v21's "
                                   "whole vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::treasury_put_pricing`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "unread while `fed_put_gain` is 0.0 (0.8.5 "
                                "realism work, bond-hedge-fed)",
    },
    "unemployment_okun_coefficient": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.75, "pt-v22": 0.75, "pt-v23": 0.75},
        "what_would_determine_it": "pt-v21 ships 0.75, chosen in the "
                                   "project's screens against the registered "
                                   "rows and graded with pt-v21's whole "
                                   "vector (grade 18 and the by-name "
                                   "certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::unemployment_okun_coefficient`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0: `update_economy_daily` and "
                                "`unemployment_drive_with` in "
                                "economy/daily.rs branch on `== 0.0` and take "
                                "the shipped monthly 0.20 and recovery term; "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "vix_stress_premium": {
        "kind": "undetermined",
        "presets": {"pt-v21": 3.0, "pt-v22": 3.0, "pt-v23": 3.0},
        "what_would_determine_it": "pt-v21 ships 3. Target: the median VIX "
                                   "over trailing 21-session realised "
                                   "volatility on sessions with it at 40 or "
                                   "more, 0.831 on the S&P 500 and ^VIX tape "
                                   "1990-2025 (calendar-year bootstrap SE "
                                   "0.045) against pt-v20's 0.668 on held-out "
                                   "seeds (0.8.5 realism work, vix-peaks). "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and "
                                   "graded with pt-v21's whole vector (grade "
                                   "18 and the by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md). "
                                   "No estimate with an error bar is recorded "
                                   "for this value, so a fit of the dial on "
                                   "held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::vix_stress_premium`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "inert_through_pt_v20": "inert at 0.0 as shipped: "
                                "`Engine::published_vix` returns the VIX "
                                "state untouched and the close writes no "
                                "memory. Off zero it scales the PUBLISHED VIX "
                                "only (macro_fields, macro_state, the macro "
                                "table, the wasm getter) by a premium on the "
                                "variance read-back's memory above "
                                "`vix_stress_premium_knee`, capped by "
                                "`vix_stress_premium_cap`; no internal reader "
                                "moves. Target: the median VIX over trailing "
                                "21-session realised volatility on sessions "
                                "with it at 40 or more, 0.831 on the S&P 500 "
                                "and ^VIX tape 1990-2025 (calendar-year "
                                "bootstrap SE 0.045) against pt-v20's 0.668 "
                                "on held-out seeds (0.8.5 realism work, "
                                "vix-peaks)",
    },
    "vix_stress_premium_cap": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.35, "pt-v22": 0.25, "pt-v23": 0.25},
        "what_would_determine_it": "set with `vix_stress_premium`, whose entry"
                                   " gives the target; pt-v21 ships 0.35, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::vix_stress_premium_cap`; "
                  "validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 0.25, but on pt-v22 the cap is unread: pt-v22 "
                  "turns `vix_stress_premium_undo` on, under which the premium"
                  " is `vix_anchor_weight * max(0, m - knee)` and the cap is "
                  "not read (`Engine::vix_stress_premium_at` in "
                  "rust/src/engine.rs). Validation still requires a cap above "
                  "0 while `vix_stress_premium` is non-zero "
                  "(`ModelParams::invariants` in rust/src/params.rs), so the "
                  "value must be set but moves nothing. The repo records no "
                  "estimate for 0.25",
        "inert_through_pt_v20": "unread while `vix_stress_premium` is 0.0 "
                                "(0.8.5 realism work, vix-peaks)",
    },
    "vix_stress_premium_knee": {
        "kind": "undetermined",
        "presets": {"pt-v21": 0.6, "pt-v22": 0.4, "pt-v23": 0.4},
        "what_would_determine_it": "set with `vix_stress_premium`, whose entry"
                                   " gives the target; pt-v21 ships 0.6, "
                                   "chosen in the project's screens against "
                                   "the registered rows and graded with "
                                   "pt-v21's whole vector (grade 18 and the "
                                   "by-name certification, "
                                   "validation/pt-v21/programme/ptv21-registration-18.md)."
                                   " No estimate with an error bar is recorded"
                                   " for this value, so a fit of the dial on "
                                   "held-out histories, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::vix_stress_premium_knee`;"
                  " validation/pt-v21/programme/ptv21-registration-18.md",
        "date": "2026-10-05",
        "pt_v22": "pt-v22 ships 0.4. With `vix_stress_premium_undo` on, as "
                  "pt-v22 ships it, the knee is where the anchor's pull starts"
                  " to be undone: the premium is `vix_anchor_weight * max(0, m"
                  " - knee)`. rust/src/params.rs gives the target for that "
                  "form: the tape's VIX over trailing 21-session realised "
                  "volatility is flat in a stress spell's age (0.80 to 0.88, "
                  "S&P 500 and ^VIX 1990-2025). The repo records no estimate "
                  "for 0.4. The value was chosen in the project's screens "
                  "against the registered rows and is graded with pt-v22's "
                  "whole vector (validation/pt-v22/). A fit of the knee to "
                  "that ratio on held-out histories, with a standard error, "
                  "would determine it",
        "inert_through_pt_v20": "unread while `vix_stress_premium` is 0.0 "
                                "(0.8.5 realism work, vix-peaks)",
    },

    # ---- pt-v22's dials ------------------------------------------------
    # Every dial below was OUT_OF_SCOPE, inert on every preset through pt-v21,
    # until pt-v22 set it; `inert_through_pt_v21` keeps what that entry said.
    # pt-v22's grade (validation/pt-v22/) grades each with the whole vector.
    "basis_night_share": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.761, "pt-v23": 0.761},
        "what_would_determine_it": "pt-v22 ships 0.761. On the tape most of a "
                                   "close's basis deviation is gone by the "
                                   "next 09:45: on ES against the S&P 500 at "
                                   "five minutes, 2026, the correlation of the"
                                   " close's basis with the next 09:45's is "
                                   "0.35 and with the next close's 0.25, a "
                                   "share of 0.76 "
                                   "(`ModelParams::basis_night_share` doc; "
                                   "docs/MODEL.md, Index futures). The value "
                                   "is that share; the repo records no "
                                   "standard error for it. The value was taken"
                                   " at that figure in the project's screens "
                                   "and is graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The same share "
                                   "measured with a standard error, over more "
                                   "than one year of five-minute data, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::basis_night_share`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`futures_step` decays the basis noise evenly "
                                "over the day's steps, as without it; off zero"
                                " the night's steps carry this share of the "
                                "day's decay, with the noise sized to keep the"
                                " basis's sd, and it reads only the futures' "
                                "own noise, so no price of the underlying "
                                "moves; refused without `night_session_steps`;"
                                " measured on ES against the S&P 500 at five "
                                "minutes; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "basis_persistence": {
        "kind": "measured",
        "presets": {"pt-v22": 0.429, "pt-v23": 0.429},
        "source": "the closing basis of ES against its carry fair value on the"
                  " S&P 500, 2020-10-26 to 2026-09-09, per window of 252 "
                  "sessions after a regression on time to expiry (row IF2): "
                  "the windows' median lag-1 autocorrelation is 0.421, 0.38 to"
                  " 0.64 a year. Fitted with `basis_sd` on 24 held-out pt-v21 "
                  "histories of 21 years, seeds 8101 to 8124 (CHANGELOG.md and"
                  " docs/MODEL.md, Index futures)",
        "date": "2026-10-07",
        "script": "tools/calibration/basis_dials.py derive",
        "estimator": "move `basis_persistence` by the real lag-1 "
                     "autocorrelation less the model's, read by the same "
                     "252-session estimator (which reads an AR(1) about 0.008 "
                     "low), until both basis dials read within a hundredth of "
                     "their targets; one step gives 0.429",
        "residual": "0.420 against the target 0.421 on the fitting histories; "
                    "0.418 (band 0.127 to 0.716) on 24 fresh histories, seeds "
                    "8201 to 8224 (`basis_dials.py measure`), with the windows"
                    " running 0.31 to 0.51 between their 5th and 95th "
                    "percentiles",
        "note": "fitted on pt-v21 with the futures switches and the forecast's"
                " dials at their pt-v21 fit, not refitted on pt-v22's vector; "
                "pt-v22 ships the fitted value. `basis_night_share` keeps the "
                "close-to-close autocorrelation at any value",
        "inert_through_pt_v21": "unread while `futures_index_listed` is 0.0 "
                                "through pt-v21: `futures_step` does not run, "
                                "and at 0.0 each step's noise is independent. "
                                "Fitted with `basis_sd` by "
                                "tools/calibration/basis_dials.py; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "basis_sd": {
        "kind": "measured",
        "presets": {"pt-v22": 3.753, "pt-v23": 3.753},
        "source": "the closing basis of ES against its carry fair value on the"
                  " S&P 500, 2020-10-26 to 2026-09-09, read per window of 252 "
                  "sessions as the residual of a regression on time to expiry,"
                  " sessions six or fewer before an expiry left out (row IF1):"
                  " the windows' median residual sd is 3.738 bp. Fitted with "
                  "`basis_persistence` on 24 held-out pt-v21 histories of 21 "
                  "years, seeds 8101 to 8124 (CHANGELOG.md and docs/MODEL.md, "
                  "Index futures)",
        "date": "2026-10-07",
        "script": "tools/calibration/basis_dials.py derive",
        "estimator": "scale `basis_sd` by the real sd over the model's "
                     "closing-basis sd of the front future (the read is linear"
                     " in it), and repeat until both basis dials read within a"
                     " hundredth of their targets; one step gives 3.753",
        "residual": "3.736 bp against the target 3.738 on the fitting "
                    "histories; 3.72 bp (band 1.21 to 6.27) on 24 fresh "
                    "histories, seeds 8201 to 8224 (`basis_dials.py measure`),"
                    " with the 432 windows running 3.41 to 4.07 between their "
                    "5th and 95th percentiles; the real basis's residual sd "
                    "runs 2.9 to 5.4 bp a year",
        "note": "fitted on pt-v21 with the futures switches and the forecast's"
                " dials at their pt-v21 fit, not refitted on pt-v22's vector; "
                "pt-v22 ships the fitted value. `basis_night_share` sizes each"
                " step's noise so the basis keeps this sd",
        "inert_through_pt_v21": "unread while `futures_index_listed` is 0.0, "
                                "as it ships through pt-v21: `futures_step` "
                                "does not run. Off zero it is the basis "
                                "noise's sd, fitted on held-out histories by "
                                "tools/calibration/basis_dials.py; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "core_trend_persistence": {
        "kind": "measured",
        "presets": {"pt-v22": 0.993, "pt-v23": 0.993},
        "source": "FRED CPILFESL year on year, monthly 1990-2025: an exact "
                  "maximum-likelihood AR(1) fit about 2.0 of core inflation's "
                  "slow trend, jointly with `core_trend_sd`. phi 0.993 a "
                  "month, a half-life of 8.2 years; given room, ML puts no "
                  "weight on a fast component (rust/src/params.rs, "
                  "`ModelParams::core_trend_sd`; docs/MODEL.md). pt-v22 ships "
                  "the fit's phi",
        "date": "2026-10-11",
        "script": "the repo names no script; the estimator is exact maximum "
                  "likelihood of an AR(1) about 2.0 on FRED CPILFESL year on "
                  "year, monthly 1990-2025, as rust/src/params.rs "
                  "(`ModelParams::core_trend_sd`) states it",
        "estimator": "exact maximum likelihood of an AR(1) about 2.0 on FRED "
                     "CPILFESL year on year, monthly 1990-2025",
        "residual": "the fit's unconditional sd is 1.44 against the series' "
                    "1.15, and its implied shares of months at or above 3 and "
                    "4 are 0.231 and 0.078 against the tape's 0.241 and 0.125 "
                    "(docs/MODEL.md). The repo records no standard error for "
                    "either coefficient",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with `core_trend_sd` set, and at "
                                "0.0 it is also left out of the model's digest",
    },
    "core_trend_sd": {
        "kind": "measured",
        "presets": {"pt-v22": 0.17, "pt-v23": 0.17},
        "source": "FRED CPILFESL year on year, monthly 1990-2025: an exact "
                  "maximum-likelihood AR(1) fit about 2.0 of core inflation's "
                  "slow trend, jointly with `core_trend_persistence`. sigma "
                  "0.170 a month (rust/src/params.rs, "
                  "`ModelParams::core_trend_sd`; docs/MODEL.md). Slower "
                  "reversion of headline itself is not the fit: it would "
                  "integrate every monthly push and the oil part. pt-v22 ships"
                  " the fit's sigma",
        "date": "2026-10-11",
        "script": "the repo names no script; the estimator is exact maximum "
                  "likelihood of an AR(1) about 2.0 on FRED CPILFESL year on "
                  "year, monthly 1990-2025, as rust/src/params.rs "
                  "(`ModelParams::core_trend_sd`) states it",
        "estimator": "exact maximum likelihood of an AR(1) about 2.0 on FRED "
                     "CPILFESL year on year, monthly 1990-2025",
        "residual": "the fit's unconditional sd is 1.44 against the series' "
                    "1.15, and its implied shares of months at or above 3 and "
                    "4 are 0.231 and 0.078 against the tape's 0.241 and 0.125 "
                    "(docs/MODEL.md). The repo records no standard error for "
                    "either coefficient",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "headline inflation reverts to the 2.0 target "
                                "as it stood (a branch on `== 0.0` in the "
                                "month-start step); the trend and its key are "
                                "neither stepped, snapshotted nor hashed; at "
                                "0.0 it is also left out of the model's digest",
    },
    "corporate_spread_noise_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 16.0, "pt-v23": 16.0},
        "what_would_determine_it": "pt-v22 ships 16. rust/src/params.rs states"
                                   " the target: off the zero bound, the part "
                                   "of the corporate spread's change the index"
                                   " does not explain has an sd of 1.36 bp a "
                                   "session, 6.4 over 21 and 11.6 over 63 in "
                                   "the model, where the IG closing-price "
                                   "spread (LQD's return less 0.913 IEF's at "
                                   "duration 8.5, on SPY, 2015-2025) has 2.54,"
                                   " 11.5 and 16.7. The 21- and 63-session "
                                   "pair gives a half-life of 16 sessions and "
                                   "a stationary sd of 8.8 bp. The shipped "
                                   "value is that solve's half-life, but the "
                                   "repo records no standard error or residual"
                                   " for it. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "half-life on the tape with a standard "
                                   "error, or the model's 21- and 63-session "
                                   "sds read on held-out histories at pt-v22's"
                                   " vector against the tape's, would "
                                   "determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::corporate_spread_noise_half_life`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with `corporate_spread_noise_sd` "
                                "set, and at 0.0 it is also left out of the "
                                "model's digest",
    },
    "corporate_spread_noise_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.0209, "pt-v23": 0.0209},
        "what_would_determine_it": "pt-v22 ships 0.0209. rust/src/params.rs "
                                   "states the target: off the zero bound, the"
                                   " part of the corporate spread's change the"
                                   " index does not explain has an sd of 1.36 "
                                   "bp a session, 6.4 over 21 and 11.6 over 63"
                                   " in the model, where the IG closing-price "
                                   "spread (LQD's return less 0.913 IEF's at "
                                   "duration 8.5, on SPY, 2015-2025) has 2.54,"
                                   " 11.5 and 16.7. The 21- and 63-session "
                                   "pair gives a half-life of 16 sessions and "
                                   "a stationary sd of 8.8 bp. At a half-life "
                                   "of 16 a stationary sd of 8.8 bp is an "
                                   "innovation sd of about 0.025 a session "
                                   "(tools/calibration/atlas_survey.py bounds "
                                   "this dial at 0.05, twice that sd). "
                                   "pt-v22's 0.0209 is below it, and the repo "
                                   "does not record how 0.0209 was reached. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The same solve on "
                                   "held-out histories at pt-v22's vector, "
                                   "with a standard error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::corporate_spread_noise_sd`; docs/MODEL.md; "
                  "tools/calibration/atlas_survey.py; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "corporate spread moves with the VIX, the "
                                "cycle and the leverage gap as it stood (a "
                                "branch on the state's presence in the close's"
                                " corporate move, the meeting's formula and "
                                "the prehistory carry); credit's own state and"
                                " its key are neither stepped, snapshotted nor"
                                " hashed; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "cycle_inflation_hazard": {
        "kind": "measured",
        "presets": {"pt-v22": 0.0219, "pt-v23": 0.0219},
        "source": "NBER peaks (FRED USREC) in expansion months 1962-2025, 8 "
                  "peaks: the inflation term of a linear probability model on "
                  "1{headline CPI > 4}, 1{funds rate > 5} and the ladder's "
                  "inversion term, +0.0219 a month. On 1976-2025 with the "
                  "2-year spread it is +0.0159 (se 0.0337) "
                  "(rust/src/params.rs, `ModelParams::cycle_inflation_hazard`;"
                  " docs/MODEL.md). pt-v22 ships the 1962-2025 estimate in "
                  "place of the legacy 0.1",
        "date": "2026-10-11",
        "script": "the repo names no script; the estimator is a linear "
                  "probability model of an NBER peak in expansion months on "
                  "1{headline CPI > 4}, 1{funds rate > 5} and the ladder's own"
                  " inversion term, with a block-bootstrap standard error, as "
                  "rust/src/params.rs states it",
        "estimator": "a linear probability model of an NBER peak in expansion "
                     "months on 1{headline CPI > 4}, 1{funds rate > 5} and the"
                     " ladder's own inversion term, with a block-bootstrap "
                     "standard error",
        "standard_error": 0.0133,
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: an "
                                "expansion adds the legacy 0.1 a month with "
                                "inflation above 4 (a branch on `== 0.0` in "
                                "the cycle's ladder); at 0.0 it is also left "
                                "out of the model's digest",
    },
    "cycle_rate_hazard": {
        "kind": "measured",
        "presets": {"pt-v22": 0.0013, "pt-v23": 0.0013},
        "source": "the same fit as `cycle_inflation_hazard`: NBER peaks (FRED "
                  "USREC) in expansion months 1962-2025, 8 peaks; the "
                  "funds-rate term is +0.0013 a month. On 1976-2025 with the "
                  "2-year spread it is -0.0009 (se 0.0107) "
                  "(rust/src/params.rs, `ModelParams::cycle_rate_hazard`; "
                  "docs/MODEL.md). pt-v22 ships the 1962-2025 estimate in "
                  "place of the legacy 0.1; it is within one standard error of"
                  " zero",
        "date": "2026-10-11",
        "script": "the repo names no script; the estimator is a linear "
                  "probability model of an NBER peak in expansion months on "
                  "1{headline CPI > 4}, 1{funds rate > 5} and the ladder's own"
                  " inversion term, with a block-bootstrap standard error, as "
                  "rust/src/params.rs states it",
        "estimator": "a linear probability model of an NBER peak in expansion "
                     "months on 1{headline CPI > 4}, 1{funds rate > 5} and the"
                     " ladder's own inversion term, with a block-bootstrap "
                     "standard error",
        "standard_error": 0.0087,
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: an "
                                "expansion adds the legacy 0.1 a month with "
                                "the funds rate above 5 (a branch on `== 0.0` "
                                "in the cycle's ladder); at 0.0 it is also "
                                "left out of the model's digest",
    },
    "earnings_lookthrough_discount_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 5267.0, "pt-v23": 5267.0},
        "what_would_determine_it": "pt-v22 ships 5267. rust/src/params.rs "
                                   "gives the source: the look-through's "
                                   "discount is ln 2 over the Gordon model's r"
                                   " - g, which is the dividend yield, and "
                                   "Shiller's mean D/P, 1947-2019, is 3.32 per"
                                   " cent a year, a half-life of 5267 "
                                   "sessions. The repo records no standard "
                                   "error or residual for it, so it is not "
                                   "recorded as measured here. pt-v22 ships "
                                   "that figure, and is graded with pt-v22's "
                                   "whole vector (validation/pt-v22/). A "
                                   "standard error on the mean dividend yield "
                                   "over the window, carried through to the "
                                   "half-life, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_lookthrough_discount_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with "
                                "`earnings_lookthrough_half_life` set, and at "
                                "0.0 it is also left out of the model's "
                                "digest. Off zero, 5267 sessions is ln 2 over "
                                "the Gordon model's r - g, Shiller's mean "
                                "dividend yield 1947-2019 (3.32 per cent a "
                                "year)",
    },
    "earnings_lookthrough_gain": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.1605, "pt-v23": 0.1605},
        "what_would_determine_it": "pt-v22 ships 0.1605. rust/src/params.rs "
                                   "gives the source: the tape's steady-state "
                                   "filter gain on the permanent part of S&P "
                                   "500 earnings over nominal GDP, 1947-2019, "
                                   "from the same unobserved-components fit as"
                                   " `earnings_lookthrough_half_life`, run per"
                                   " session, is 0.1605. The repo records no "
                                   "standard error or residual for it, so it "
                                   "is not recorded as measured here. pt-v22 "
                                   "ships that figure, and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The fit's standard "
                                   "errors, carried through to the "
                                   "steady-state gain, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_lookthrough_gain`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with "
                                "`earnings_lookthrough_half_life` set, and at "
                                "0.0 it is also left out of the model's "
                                "digest. Off zero, 0.1605 is the same fit's "
                                "steady-state gain on the permanent part, run "
                                "per session",
    },
    "earnings_lookthrough_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 598.0, "pt-v23": 598.0},
        "what_would_determine_it": "pt-v22 ships 598. rust/src/params.rs gives"
                                   " the source: the reverting part's "
                                   "half-life in an unobserved-components fit "
                                   "of ln(S&P 500 EPS / nominal GDP), "
                                   "Shiller's 12-month EPS and FRED GDP, "
                                   "1947Q1-2019Q4, phi 0.9296 a quarter, is "
                                   "598 sessions. The repo records no standard"
                                   " error or residual for it, so it is not "
                                   "recorded as measured here. pt-v22 ships "
                                   "that figure, and is graded with pt-v22's "
                                   "whole vector (validation/pt-v22/). The "
                                   "fit's standard error on phi, carried "
                                   "through to the half-life, would determine "
                                   "it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::earnings_lookthrough_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "nothing is held, read, snapshotted or hashed "
                                "(a branch on `== 0.0`) and a "
                                "`market.earnings` write is valued in full; at"
                                " 0.0 it is also left out of the model's "
                                "digest. Off zero, 598 sessions is the "
                                "reverting part's half-life in an "
                                "unobserved-components fit of ln(S&P 500 EPS /"
                                " nominal GDP), Shiller's 12-month EPS and "
                                "FRED GDP, 1947Q1-2019Q4 (phi 0.9296 a "
                                "quarter)",
    },
    "fair_value_aggregate_expected": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the aggregate "
                    "earnings level's close step is half the session's "
                    "expected variance of its move, computed at the open from "
                    "the coefficients the session's draws are made at, in "
                    "place of half its realised squared change",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_aggregate_expected`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "aggregate level's step is half its realised "
                                "squared change (a branch on `== 0.0`), no "
                                "expected variance is computed, snapshotted or"
                                " hashed, and with "
                                "`fair_value_aggregate_jensen` at 0.0 there is"
                                " no step; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "fair_value_aggregate_jensen": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: each close adds "
                    "half the square of the aggregate earnings level's change "
                    "to every name's level, so the aggregate's log innovations"
                    " have mean zero and total earnings over the nominal scale"
                    " do not drift down for ever",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_aggregate_jensen`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "close's step of the aggregate earnings level "
                                "is a branch on `== 0.0` with "
                                "`fair_value_aggregate_half_life` also 0.0, so"
                                " no level moves and the aggregate level is "
                                "neither held, snapshotted nor hashed; at 0.0 "
                                "it is also left out of the model's digest",
    },
    "fair_value_aggregate_remark": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the aggregate "
                    "level's close step is priced at the close by re-marking "
                    "each name it moves, so the move lands between the close "
                    "and the next open and not as a gap at the next opening "
                    "print",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::fair_value_aggregate_remark`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "aggregate level's close step re-marks no "
                                "price (a branch on `== 0.0`), and with both "
                                "aggregate dials at 0.0 there is no step to "
                                "price; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "fed_core_inflation": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the central bank "
                    "reads core inflation (headline less the oil "
                    "pass-through's accumulated part) where it read headline, "
                    "in the meeting, the priced put and the intermeeting "
                    "meeting",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::fed_core_inflation`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "meeting, the priced put and the intermeeting "
                                "meeting read headline inflation as they stood"
                                " (`policy_inflation` is `None`), and "
                                "`oil_inflation_level` is neither written, "
                                "snapshotted nor hashed; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "fed_eve_decision": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a scheduled meeting"
                    " delivers the decision the Fed's own reading implied at "
                    "the eve's close, the decision the market priced, instead "
                    "of re-reading the day's economy",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::fed_eve_decision`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a "
                                "scheduled meeting re-reads the day's economy "
                                "as it stood (a branch in the meeting), and "
                                "the stored decision is neither computed, "
                                "snapshotted nor hashed; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "fed_neutral_real_rate": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.25, "pt-v23": 1.25},
        "what_would_determine_it": "pt-v22 ships 1.25. rust/src/params.rs "
                                   "gives the anchor: the "
                                   "Holston-Laubach-Williams US natural rate "
                                   "(NY Fed, one-sided) averages 2.0 over "
                                   "1990Q1-2025Q4, and through the rule on "
                                   "FRED's core CPI and unemployment, DFF sits"
                                   " 1.69 over the rule off the zero bound at "
                                   "0.0 and 0.31 under it at 2.0. 1.25 is not "
                                   "the 2.0 mean, and the repo records no "
                                   "estimate for 1.25. The value was chosen in"
                                   " the project's screens against the "
                                   "registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the dial to"
                                   " the funds rate's level off the zero bound"
                                   " through the model's rule, with a standard"
                                   " error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::fed_neutral_real_rate`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "Taylor rule's neutral is the one that stood "
                                "(a branch on `== 0.0` in the meeting); at 0.0"
                                " it is also left out of the model's digest",
    },
    "flight_to_quality_reversal_cut": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.8, "pt-v23": 0.8},
        "what_would_determine_it": "pt-v22 ships 0.8. rust/src/params.rs gives"
                                   " the anchor: FRED DGS10 against the S&P "
                                   "500, 1990-2025, sessions off the zero "
                                   "bound with core CPI over 4, the daily "
                                   "correlation of the index's log return with"
                                   " minus the 10-year's change is +0.266 (987"
                                   " sessions; +0.183 at 3 to 4, -0.212 under "
                                   "3); at 0.0 the rule took the model's to "
                                   "about +0.52. The repo records no reading "
                                   "of the model's correlation at 0.8 and no "
                                   "fit of the share. The value was chosen in "
                                   "the project's screens against the "
                                   "registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the share "
                                   "to that correlation on held-out histories,"
                                   " with a standard error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::flight_to_quality_reversal_cut`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`close_yields` branches on `== 0.0` and moves"
                                " the curve by the whole reversed flight to "
                                "quality over 4 per cent inflation, as it "
                                "stood; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "forecast_horizon_sessions": {
        "kind": "undetermined",
        "presets": {"pt-v22": 130.0, "pt-v23": 130.0},
        "what_would_determine_it": "pt-v22 ships 130. A whole number of "
                                   "sessions in [0, 252]. The repo's fitting "
                                   "and measuring tools run the forecast at "
                                   "252 "
                                   "(`tools/calibration/forecast_dials.py`, "
                                   "`basis_dials.py`, `margin_dials.py`); past"
                                   " the horizon the oil and rate futures take"
                                   " the forecast's last value. The repo "
                                   "records no reason for 130. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). It is a reach, not "
                                   "an estimate; showing that the rows reading"
                                   " the forecast beyond 130 sessions (the "
                                   "back oil and rate futures, the options' "
                                   "long tenors) read the same at 252 on "
                                   "pt-v22's histories would settle it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_horizon_sessions`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::refresh_forecast` in "
                                "engine/foundations.rs returns at once, so no "
                                "forecast is computed or kept, "
                                "`Engine::forecast` returns None, and nothing "
                                "is snapshotted or hashed; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "forecast_policy_neutral": {
        "kind": "undetermined",
        "presets": {"pt-v22": 2.84, "pt-v23": 2.84},
        "what_would_determine_it": "pt-v22 ships 2.84. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The fit puts the neutral rate at 1.48 on "
                                   "240 histories (40 put it at 1.4 and read "
                                   "the rate 2.6 standard errors low on 96 "
                                   "others). pt-v22's 2.84 is not that fit, "
                                   "and the repo records no fit at it. The "
                                   "dial's default, 2.5, is the neutral rate "
                                   "the curve's damping reads "
                                   "(`TREASURY_NEUTRAL_RATE`). The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::forecast_policy_neutral`;"
                  " validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_policy_reversion` is "
                                "0.0, as it ships through pt-v21; at its "
                                "default of 2.5 it is also left out of the "
                                "model's digest",
    },
    "forecast_policy_persistence": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.7, "pt-v23": 0.7},
        "what_would_determine_it": "pt-v22 ships 0.7. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The fit puts the persistence at 0.6. "
                                   "pt-v22's 0.7 is not that fit, and the repo"
                                   " records no fit at it. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_policy_persistence`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0 through pt-v21: `forecast_policy_path` "
                                "does not run, and at 0.0 it is a branch; at "
                                "0.0 it is also left out of the model's digest",
    },
    "forecast_policy_reversion": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.015, "pt-v23": 0.015},
        "what_would_determine_it": "pt-v22 ships 0.015. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "On pt-v21, 240 held-out histories, the fit"
                                   " closes 0.05 of the gap a meeting toward "
                                   "1.48 per cent. pt-v22's 0.015 is not that "
                                   "fit, and the repo records no fit at it. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_policy_reversion`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0 through pt-v21: `forecast_policy_path` "
                                "does not run, and at 0.0 it is a branch; at "
                                "0.0 it is also left out of the model's digest",
    },
    "forecast_policy_shadow_discount": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.2, "pt-v23": 0.2},
        "what_would_determine_it": "pt-v22 ships 0.2. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The fit of all four policy dials puts this"
                                   " at 0.36; on 16 held-out pt-v21 seeds over"
                                   " 1,000 sessions the change realised by the"
                                   " next meeting was 0.76 of the shadow. "
                                   "pt-v22's 0.2 is not that fit, and the repo"
                                   " records no fit at it. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_policy_shadow_discount`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0 through pt-v21: `forecast_policy_path` "
                                "does not run. A projection fitted on the "
                                "model's held-out histories; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "forecast_vix_dispersion": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.285, "pt-v23": 0.285},
        "what_would_determine_it": "pt-v22 ships 0.285. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The log VIX's long-horizon sd about the "
                                   "forecast is measured at 0.30 on 40 pt-v21 "
                                   "histories. pt-v22's 0.285 is not that "
                                   "measurement, and the repo records none at "
                                   "it. The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::forecast_vix_dispersion`;"
                  " validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0, as it ships through pt-v21: "
                                "`compute_forecast` does not run. Off zero it "
                                "is the log VIX's sd about the forecast, "
                                "measured on held-out histories; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "forecast_vix_dispersion_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 28.0, "pt-v23": 28.0},
        "what_would_determine_it": "pt-v22 ships 28. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The spread's half-life is fitted at 31.5 "
                                   "sessions on 40 pt-v21 histories. pt-v22's "
                                   "28 is not that fit, and the repo records "
                                   "none at it. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_vix_dispersion_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0 through pt-v21, and while "
                                "`forecast_vix_dispersion` is 0.0; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "forecast_vix_dispersion_skew": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.99, "pt-v23": 0.99},
        "what_would_determine_it": "pt-v22 ships 0.99. "
                                   "`tools/calibration/forecast_dials.py "
                                   "derive` fits the forecast's seven dials on"
                                   " held-out pt-v21 histories of 2,000 "
                                   "sessions (the VIX's three on 40, the "
                                   "policy path's four on 240) and gives 0.30,"
                                   " 31.5, 0.81, 0.36, 0.6, 0.05 and 1.48 "
                                   "(docs/MODEL.md, Inputs for derivatives). "
                                   "The skewness of the log VIX's errors at "
                                   "126 to 252 sessions was 0.81 on 40 pt-v21 "
                                   "histories. pt-v22 ships 0.99, the top of "
                                   "the dial's range [-0.99, 0.99] (the "
                                   "skew-normal's reach), not that "
                                   "measurement; the repo records none at it. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). Running "
                                   "`forecast_dials.py derive --law` with "
                                   "pt-v22's dials, and reporting a standard "
                                   "error for the fitted value, would "
                                   "determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::forecast_vix_dispersion_skew`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `forecast_horizon_sessions` is "
                                "0.0 through pt-v21, and while "
                                "`forecast_vix_dispersion` is 0.0. Off zero it"
                                " is the skewness of the log VIX's spread "
                                "about the forecast, measured with the sd on "
                                "held-out histories; at 0.0 it is also left "
                                "out of the model's digest",
    },
    "futures_impact_memory": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.4, "pt-v23": 1.4},
        "what_would_determine_it": "pt-v22 ships 1.4. It is the coefficient Y "
                                   "of the square-root law of metaorder "
                                   "impact, which Toth et al. (Physical Review"
                                   " X 1, 021006, 2011) measured on futures "
                                   "metaorders with Y of order one; with the "
                                   "linear mark a day's TWAP of 10 per cent of"
                                   " daily volume costs about 0.005 daily "
                                   "sigma, against 0.10 to 0.21 for the "
                                   "square-root law (docs/MODEL.md, Index "
                                   "futures). The repo records no fit of 1.4. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the index "
                                   "futures' metaorder cost curve on pt-v22's "
                                   "histories to a futures metaorder cost "
                                   "measurement, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::futures_impact_memory`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`futures_memory_on` is false, so "
                                "`futures_meet` books no memory, "
                                "`futures_book` bounds nothing and "
                                "`futures_step` keeps the spec's linear mark; "
                                "it reads only agents' futures flow, so an "
                                "untraded run is the run without it whatever "
                                "its value; refused without "
                                "`futures_index_listed`; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "futures_impact_memory_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 780.0, "pt-v23": 780.0},
        "what_would_determine_it": "pt-v22 ships 780. In open ticks: 780 is "
                                   "two sessions of 390 ticks, and the value "
                                   "`impact_memory_slow_half_life` ships on "
                                   "pt-v21 (docs/MODEL.md). The doc's reason "
                                   "for a long half-life is that Toth et al. "
                                   "(2011) find the impact at a futures "
                                   "metaorder's end follows the square-root "
                                   "law for durations up to a day, which needs"
                                   " a memory that does not fade within the "
                                   "day; with the equity's fast half-life a "
                                   "day's TWAP on the futures costs a third or"
                                   " less of the law's. The repo records no "
                                   "estimate for this value. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The cost of a day's "
                                   "TWAP read against the square-root law at "
                                   "several half-lives on pt-v22's histories, "
                                   "with a standard error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::futures_impact_memory_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`futures_memory_step` decays the futures' "
                                "memory at the equity's "
                                "`impact_memory_half_life`, as without it; off"
                                " zero it is the futures' memory's fast "
                                "half-life, which reads only agents' futures "
                                "flow, so an untraded run is the run without "
                                "it whatever its value; refused without "
                                "`futures_impact_memory`; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "futures_index_listed": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine lists "
                    "the front two quarterly futures on its price index, each "
                    "priced at its carry fair value plus a basis, with an "
                    "agent-facing book, settling in cash on the index of its "
                    "expiry session's opening prints",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::futures_index_listed`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::futures_open`, "
                                "`futures_close_marks`, `futures_session_step`"
                                " and `futures_list_initial` in "
                                "engine/futures.rs return at once with the "
                                "switch off, `Engine::contracts` is empty, "
                                "`Engine::quote` returns None, the DERIVATIVES"
                                " stream is never drawn, and nothing is "
                                "snapshotted or hashed; at 0.0 it is also left"
                                " out of the model's digest",
    },
    "futures_oil_listed": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine lists "
                    "the next twelve monthly oil futures, each priced at the "
                    "forecast's expected oil price at settlement with no "
                    "premium and settling in cash on the oil price at its "
                    "expiry's open",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::futures_oil_listed`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`oil_futures_open`, `oil_futures_close_marks`"
                                " and `oil_futures_session_step` in "
                                "engine/oil_futures.rs return at once with the"
                                " switch off, `Engine::contracts` lists no oil"
                                " future, `Engine::quote` returns None for "
                                "one, and nothing is snapshotted or hashed; at"
                                " 0.0 it is also left out of the model's "
                                "digest",
    },
    "futures_rates_listed": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine lists "
                    "thirteen monthly policy-rate futures and eight quarterly "
                    "term-rate futures, each priced at 100 less the period's "
                    "realised and expected policy rate and a frozen premium, "
                    "settling in cash at its period's last close",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::futures_rates_listed`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`rate_futures_open`, "
                                "`rate_futures_close_marks` and "
                                "`rate_futures_session_step` in "
                                "engine/rate_futures.rs return at once with "
                                "the switch off, `Engine::contracts` lists no "
                                "rate future, `Engine::quote` returns None for"
                                " one, and nothing is snapshotted or hashed; "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "index_level_listed": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine keeps a "
                    "price index of its roster, opening at 1000, whose divisor"
                    " resets at each listing, delisting, bankruptcy or name "
                    "taken private, and which writes nothing a price reads",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::index_level_listed`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::index_open`, `index_mark_close`, "
                                "`index_before_change` and `index_rebase` in "
                                "engine/foundations.rs return at once with the"
                                " switch off, `Engine::index_level` returns "
                                "None, and nothing is snapshotted or hashed; "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "margin_option_minimum": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.375, "pt-v23": 0.375},
        "what_would_determine_it": "pt-v22 ships 0.375. FINRA Rule 4210(g)(7) "
                                   "margins a portfolio-margin account at the "
                                   "greater of the largest theoretical loss "
                                   "and (B) $.375 for each listed option times"
                                   " its multiplier: 0.375 a unit "
                                   "(`ModelParams::margin_option_minimum` doc;"
                                   " docs/MODEL.md). A rule's figure taken as "
                                   "written, not an estimate. The value was "
                                   "taken at that figure in the project's "
                                   "screens and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). Nothing on "
                                   "the tape sets it; the rule's text fixes "
                                   "the figure, and what it rests on is the "
                                   "scan's accounts being portfolio-margin "
                                   "accounts, as the doc states.",
        "source": "rust/src/params.rs, `ModelParams::margin_option_minimum`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: an "
                                "option book's margin is the scan's alone, as "
                                "it stood (a branch in each margin); read only"
                                " with `margin_scan_coverage` on; at 0.0 it is"
                                " also left out of the model's digest",
    },
    "margin_pretrade_check": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: an account's order "
                    "is refused when its equity after the order would be under"
                    " the initial margin it then asks, as FINRA Rule 4210(b) "
                    "and Regulation T's initial amounts (12 CFR 220.4(c)) ask;"
                    " an order that takes risk off is never refused",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::margin_pretrade_check`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: no "
                                "margin is checked before an order, as it "
                                "stood; read by `Portfolio`, not the engine, "
                                "so no price moves at any value; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "margin_scan_coverage": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.99, "pt-v23": 0.99},
        "what_would_determine_it": "pt-v22 ships 0.99. 0.99 is the confidence "
                                   "level 17 CFR 39.13(g)(2)(iii) asks of a "
                                   "clearing house over a one-day liquidation "
                                   "time (`ModelParams::margin_scan_coverage` "
                                   "doc; docs/MODEL.md, Margin): a regulatory "
                                   "standard taken as written, not an "
                                   "estimate. The value was taken at that "
                                   "figure in the project's screens and is "
                                   "graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). Nothing on the tape "
                                   "sets it; row MG1 (0.5 to 1.5 per cent of "
                                   "front moves past the margin) reads the "
                                   "margin against it, and `margin_scan_tail` "
                                   "is what is fitted to it.",
        "source": "rust/src/params.rs, `ModelParams::margin_scan_coverage`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`margin_close_update` returns at once and "
                                "every quote's `initial_margin` is None, and "
                                "nothing is snapshotted or hashed; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "margin_scan_option_tail": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.8, "pt-v23": 0.8},
        "what_would_determine_it": "pt-v22 ships 0.8. The doc describes it as "
                                   "a projection fitted on the model's own "
                                   "held-out histories, as `margin_scan_tail` "
                                   "is: the quantile, at the coverage, of a "
                                   "short strangle's one-session change over "
                                   "its scan margin at an allowance of 1. The "
                                   "repo names no script for it and records no"
                                   " fitted value or error bar. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). That quantile "
                                   "measured on pt-v22's histories, with its "
                                   "spread across histories, would determine "
                                   "it.",
        "source": "rust/src/params.rs, `ModelParams::margin_scan_option_tail`;"
                  " validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `margin_scan_coverage` is 0.0, "
                                "as it ships through pt-v21, and refused "
                                "without the coverage; at 0.0 the option scan "
                                "takes `margin_scan_tail`, as the futures' "
                                "margin does; off zero it sizes the option "
                                "scan's price move and volatility shift "
                                "instead, and the scan reads quotes and writes"
                                " nothing, so no price moves. A projection "
                                "fitted on the model's held-out histories, as "
                                "`margin_scan_tail` is: a short strangle's "
                                "one-session change over its scan margin at an"
                                " allowance of 1, at the coverage's quantile; "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "margin_scan_tail": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.258, "pt-v23": 1.258},
        "what_would_determine_it": "pt-v22 ships 1.258. "
                                   "`tools/calibration/margin_dials.py derive`"
                                   " fits the allowance at 1.762 on 24 "
                                   "held-out pt-v21 histories of 1,500 "
                                   "sessions, seeds 8501 to 8524, with every "
                                   "futures family listed, and `measure` reads"
                                   " row MG1 at 1.05 per cent on 16 fresh "
                                   "histories (CHANGELOG.md; docs/MODEL.md, "
                                   "Margin). pt-v22's 1.258 is not that fit. "
                                   "pt-v22 lists no VIX futures, whose front "
                                   "moves passed the unscaled margin most "
                                   "often (6.7 per cent); the repo records no "
                                   "refit without them. The value was chosen "
                                   "in the project's screens against the "
                                   "registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). `margin_dials.py "
                                   "derive` on pt-v22's vector and contract "
                                   "families, with MG1 and its spread across "
                                   "histories on fresh seeds, would determine "
                                   "it.",
        "source": "rust/src/params.rs, `ModelParams::margin_scan_tail`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `margin_scan_coverage` is 0.0, "
                                "as it ships through pt-v21: only "
                                "`initial_margin` reads it, and refused "
                                "without the coverage. A projection fitted on "
                                "the model's held-out histories by "
                                "tools/calibration/margin_dials.py; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "market_vol_cycle_hold_fade": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.335, "pt-v23": 0.335},
        "what_would_determine_it": "pt-v22 ships 0.335. docs/MODEL.md lists it"
                                   " among the measured values: in the tape's "
                                   "year-long stress the median sd of "
                                   "252-session windows at a VIX median of 25 "
                                   "or more is 1.718 times the sd outside NBER"
                                   " recessions, against 2.257 inside them, so"
                                   " ln 1.718 / ln 2.257 = 0.665 of the log "
                                   "excess stays and 0.335 fades. The repo "
                                   "records no standard error or residual for "
                                   "it. pt-v22 ships that figure, and is "
                                   "graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). A standard error on "
                                   "the two window ratios, carried through to "
                                   "the share, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_hold_fade`; docs/MODEL.md; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "multiplier's target is returned as it stood "
                                "(a branch on `== 0.0`), and it is read only "
                                "with `market_vol_cycle_hold_onset` set; at "
                                "0.0 it is also left out of the model's digest",
    },
    "market_vol_cycle_hold_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 295.0, "pt-v23": 295.0},
        "what_would_determine_it": "pt-v22 ships 295. docs/MODEL.md takes it "
                                   "from `market_vol_level_persistence`'s "
                                   "derivation: the slow level of ^GSPC's log "
                                   "variance, 0.9977 (0.9945 to 0.9992), a "
                                   "half-life of 295 sessions (126 to 866) "
                                   "(rust/src/params.rs, "
                                   "`ModelParams::market_vol_level_persistence`)."
                                   " That interval belongs to the slow level's"
                                   " persistence; the repo records no estimate"
                                   " of the fade's own half-life. pt-v22 ships"
                                   " the borrowed figure, and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the fade's "
                                   "half-life on the tape's long stressed "
                                   "stretches, with a standard error, would "
                                   "determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_hold_half_life`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with `market_vol_cycle_hold_fade` "
                                "set, and at 0.0 it is also left out of the "
                                "model's digest",
    },
    "market_vol_cycle_hold_onset": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.9, "pt-v23": 0.9},
        "what_would_determine_it": "pt-v22 ships 0.9, set by construction at "
                                   "the edge of the model's own range: at 0.9 "
                                   "on the US table the onset is 158 sessions "
                                   "for a contraction and 111 for a trough, so"
                                   " the model's own downturns (troughs last "
                                   "74 sessions on average) are touched only "
                                   "in their last tenth (rust/src/params.rs). "
                                   "The target is a host that holds a downturn"
                                   " for hundreds of sessions (issue #303): "
                                   "realised index volatility at 1.15 to 1.32 "
                                   "times the VIX after 126 to 252 sessions "
                                   "held, where the tape's long stressed "
                                   "stretches read about 0.9. The repo records"
                                   " no estimate for 0.9. The value was chosen"
                                   " in the project's screens against the "
                                   "registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the onset "
                                   "to the tape's ratio of realised volatility"
                                   " to the VIX by the age of a stressed "
                                   "stretch, with a standard error, would "
                                   "determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_cycle_hold_onset`; docs/MODEL.md; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: no "
                                "phase age is counted, and the multiplier's "
                                "target and the coupling's denominator are the"
                                " expressions that stood (a branch on `== "
                                "0.0`); the clock is neither snapshotted nor "
                                "hashed; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "market_vol_vix_hold_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 198.0, "pt-v23": 198.0},
        "what_would_determine_it": "pt-v22 ships 198, the slow pole of the log"
                                   " VIX: a two-pole fit to the ACF of log VIX"
                                   " over 1990-2025 at lags 1 to 504 reads a "
                                   "slow pole of 0.9965 (half-life 198 "
                                   "sessions) carrying 79 per cent of the "
                                   "variance (rust/src/params.rs, "
                                   "`ModelParams::vix_level_persistence`; "
                                   "docs/MODEL.md). The repo records no "
                                   "standard error for that pole, and the fit "
                                   "is of the VIX's own persistence, not of "
                                   "this hold. pt-v22 ships the borrowed "
                                   "figure, and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "held denominator's half-life on the tape's"
                                   " long stressed stretches, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::market_vol_vix_hold_half_life`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "coupling's denominator is the one that stood "
                                "and no held average is kept (a branch on `== "
                                "0.0`), and it is read only with "
                                "`market_vol_cycle_hold_onset` set; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "news_preopen_share": {
        "kind": "measured",
        "presets": {"pt-v22": 0.259, "pt-v23": 0.259},
        "source": "the forty names, 2015-07 to 2025-07, daily bars with the "
                  "open: with each name's four largest idiosyncratic days a "
                  "year set aside as the event proxy, the night carries 0.259 "
                  "of the idiosyncratic variance on each name's top 5% of the "
                  "remaining days (`ModelParams::news_preopen_share` doc; "
                  "docs/MODEL.md; CHANGELOG.md)",
        "date": "2026-10-25",
        "script": "a block bootstrap of the night's share of idiosyncratic "
                  "variance on each name's top 5% of non-event days; the repo "
                  "names no script for it",
        "estimator": "a block bootstrap of the night's share of idiosyncratic "
                     "variance on each name's top 5% of non-event days",
        "standard_error": 0.013,
        "note": "about the share the night carries on ordinary days (0.266); "
                "2005-2015 reads 0.178, and the model with every event priced "
                "in the session reads 0.167",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: every"
                                " endogenous news event is priced through the "
                                "session from its first tick, as it stood; no "
                                "draw of its own (the occurrence uniform "
                                "decides) and no state carried between days; "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "night_session_steps": {
        "kind": "undetermined",
        "presets": {"pt-v22": 10.0, "pt-v23": 10.0},
        "what_would_determine_it": "pt-v22 ships 10. A whole number of steps "
                                   "in [0, 390]. The basis fit and the futures"
                                   " rows run at ten night steps "
                                   "(`tools/calibration/basis_dials.py "
                                   "measure`, docs/MODEL.md, Index futures), "
                                   "where NS1, the night's share of the front "
                                   "future's daily variance, reads 0.516 (band"
                                   " 0.30 to 0.60). The repo records no "
                                   "estimate for the number of steps. The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). It is a "
                                   "discretisation of the night, not a figure "
                                   "on the tape; showing that NS1 and NS2 do "
                                   "not move with finer steps on pt-v22's "
                                   "histories would settle it.",
        "source": "rust/src/params.rs, `ModelParams::night_session_steps`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::night_tick` returns 0 and "
                                "`futures_night_setup` and `futures_retarget` "
                                "return at once, so no copy of the open is run"
                                " and no night is walked or carried; refused "
                                "without `futures_index_listed`; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "oil_convenience_yield": {
        "kind": "undetermined",
        "presets": {"pt-v22": 2.65, "pt-v23": 2.65},
        "what_would_determine_it": "pt-v22 ships 2.65. The premium is the "
                                   "theory of storage (Working 1949; Brennan "
                                   "1958). Its target is row OF2: on EIA's US "
                                   "crude stocks, 1987 to 2024, the curve's "
                                   "slope ln(F4/F1) on stocks' deviation from "
                                   "their five-year mean has a correlation of "
                                   "0.557 and a slope of 0.33 (docs/MODEL.md),"
                                   " band 0.443 to 0.665. The repo records no "
                                   "estimate of k. The value was chosen in the"
                                   " project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of k on"
                                   " held-out histories to OF2's correlation "
                                   "and slope, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_convenience_yield`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and reverts oil to the target that stood, and"
                                " the forecast takes no premium's expectation;"
                                " at 0.0 it is also left out of the model's "
                                "digest",
    },
    "oil_dollar_elasticity": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.69, "pt-v23": 0.69},
        "what_would_determine_it": "pt-v22 ships 0.69. EIA's contracts 1 and 4"
                                   " against FRED's trade-weighted dollar "
                                   "(DTWEXM), daily changes 1987 to 2019: the "
                                   "elasticity is -0.69 for contract 1 and "
                                   "-0.66 for contract 4; over 21 sessions "
                                   "-1.20 and -1.05; DTWEXBGS from 2006 reads "
                                   "2.3 (`ModelParams::oil_dollar_elasticity` "
                                   "doc; docs/MODEL.md). pt-v22 ships the "
                                   "daily contract-1 figure; the repo records "
                                   "no standard error for it. The value was "
                                   "taken at that figure in the project's "
                                   "screens and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). The same "
                                   "regression with a standard error, and a "
                                   "stated choice between the daily and "
                                   "21-session figures, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_dollar_elasticity`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and takes the dollar's daily drag as it "
                                "stood, and rescales nothing after the "
                                "dollar's step; at 0.0 it is also left out of "
                                "the model's digest",
    },
    "oil_forecast_clamp": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the forecast "
                    "publishes oil's expectation truncated at the price's "
                    "bounds, over the spread the short factor and the level "
                    "carriers give it, so the oil futures do not inherit the "
                    "bounds' bias (row OF4)",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_forecast_clamp`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "forecast publishes the unclamped expectation "
                                "it steps, as it stood; it reads the forecast "
                                "only, so no price moves at any value, and at "
                                "0.0 it is also left out of the model's digest",
    },
    "oil_forecast_opec_spread": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the forecast's "
                    "expected OPEC decision reads the oil price's whole "
                    "spread, lognormal, in place of the short factor's alone, "
                    "so the forecast does not undercount the rule's cuts (row "
                    "OF4)",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_forecast_opec_spread`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "forecast's expected OPEC decision reads the "
                                "short factor's spread as it stood (a branch "
                                "on `== 0.0`); it reads the forecast only, so "
                                "the law moves no price at any value, and at "
                                "0.0 it is also left out of the model's digest",
    },
    "oil_inventory_level_gain": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v22 ships 1. A gain in [0, 2520]: at "
                                   "1.0 a shortage raises the price at once by"
                                   " the pressure the standing step adds in "
                                   "one session (0.08 dollars a unit of "
                                   "inventory outside the 40 to 60 dead zone),"
                                   " and the premium unwinds as inventory "
                                   "refills and the price reverts: the "
                                   "convenience yield of Gorton, Hayashi and "
                                   "Rouwenhorst (2013), row OF2. The repo "
                                   "records no estimate of the gain. The value"
                                   " was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the gain on"
                                   " held-out histories to OF2, jointly with "
                                   "`oil_convenience_yield`, with a standard "
                                   "error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::oil_inventory_level_gain`; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and adds inventory's pressure each session as"
                                " the shipped step does, and the forecast's "
                                "expected push is the standing one; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "oil_inventory_noise_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.35, "pt-v23": 0.35},
        "what_would_determine_it": "pt-v22 ships 0.35. Set to a tape target: "
                                   "0.35 gives EIA's 0.087 sd of the log "
                                   "deviation of US crude stocks (WCESTUS1, "
                                   "1987 to 2024) from the trailing five-year "
                                   "mean, with a half-life inside the real 170"
                                   " to 320 sessions; at the standing 0.5 the "
                                   "model reads 0.139 "
                                   "(`ModelParams::oil_inventory_noise_sd` "
                                   "doc; docs/MODEL.md). The repo records no "
                                   "standard error. The value was taken at "
                                   "that figure in the project's screens and "
                                   "is graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The model's sd at "
                                   "0.35 on pt-v22's held-out histories, "
                                   "against the tape's with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_inventory_noise_sd`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`inventory_noise` in economy/daily.rs "
                                "branches on `== 0.0` to the standing 0.5, the"
                                " same draw either way, and the forecast's "
                                "inventory variance keeps 0.25; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "oil_mean_reversion": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.006, "pt-v23": 0.006},
        "what_would_determine_it": "pt-v22 ships 0.006. Futures curves put "
                                   "oil's reversion far slower than the "
                                   "standing 0.03: Bessembinder, Coughenour, "
                                   "Seguin and Smoller (1995) find 44 per cent"
                                   " of a spot shock reversed over eight "
                                   "months, about 0.0035 a session, and "
                                   "Schwartz (1997) a reversion of about a "
                                   "year. EIA's contracts 1 and 4 were read at"
                                   " a reversion of 0.006 for the short "
                                   "factor's noise "
                                   "(`ModelParams::oil_noise_log_sd` doc). The"
                                   " repo records no estimate of 0.006 with an"
                                   " error bar. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A "
                                   "Schwartz-Smith fit of EIA's contracts with"
                                   " a standard error on the reversion would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_mean_reversion`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` in economy/daily.rs "
                                "branches on `== 0.0` and closes the standing "
                                "0.03 of oil's gap to its target, and the "
                                "forecast's oil spread keeps 0.97; at 0.0 it "
                                "is also left out of the model's digest",
    },
    "oil_noise_log_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.006, "pt-v23": 0.006},
        "what_would_determine_it": "pt-v22 ships 0.006. EIA's contracts 1 and "
                                   "4 give the short factor a daily sd of "
                                   "0.017 (the median of seven five-year "
                                   "windows, at a reversion of 0.006), and "
                                   "Schwartz and Smith's 0.286 a year is 0.018"
                                   " (`ModelParams::oil_noise_log_sd` doc; "
                                   "docs/MODEL.md). pt-v22 ships 0.006, about "
                                   "a third of that estimate; the repo does "
                                   "not say why. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "short factor's sd on pt-v22's held-out "
                                   "histories to OF3 and the oil volatility "
                                   "rows, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_noise_log_sd`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and draws the dollar noise as it stood, the "
                                "same draw either way; at 0.0 it is also left "
                                "out of the model's digest",
    },
    "oil_price_ceiling": {
        "kind": "undetermined",
        "presets": {"pt-v22": 279.0, "pt-v23": 279.0},
        "what_would_determine_it": "pt-v22 ships 279. EIA's front month, 1987 "
                                   "to 2024, deflated by FRED's CPIAUCSL, ran "
                                   "from 0.203 to 3.44 times its median; at "
                                   "the model's target at trend growth, 81, "
                                   "those ratios give 16.4 and 279 "
                                   "(`ModelParams::oil_price_floor` doc; "
                                   "docs/MODEL.md). One history's range, with "
                                   "no error bar. The value was taken at that "
                                   "figure in the project's screens and is "
                                   "graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The bounds are read "
                                   "off one history's extremes; row O2's share"
                                   " of sessions near a five-year extreme on "
                                   "held-out histories, against the tape's "
                                   "with a standard error, is what would test "
                                   "them.",
        "source": "rust/src/params.rs, `ModelParams::oil_price_ceiling`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`oil_bounds` branches on `== 0.0` to the "
                                "standing 150; at 0.0 it is also left out of "
                                "the model's digest",
    },
    "oil_price_floor": {
        "kind": "undetermined",
        "presets": {"pt-v22": 16.4, "pt-v23": 16.4},
        "what_would_determine_it": "pt-v22 ships 16.4. EIA's front month, 1987"
                                   " to 2024, deflated by FRED's CPIAUCSL, ran"
                                   " from 0.203 to 3.44 times its median; at "
                                   "the model's target at trend growth, 81, "
                                   "those ratios give 16.4 and 279 "
                                   "(`ModelParams::oil_price_floor` doc; "
                                   "docs/MODEL.md). One history's range, with "
                                   "no error bar. The value was taken at that "
                                   "figure in the project's screens and is "
                                   "graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The bounds are read "
                                   "off one history's extremes; row O2's share"
                                   " of sessions near a five-year extreme on "
                                   "held-out histories, against the tape's "
                                   "with a standard error, is what would test "
                                   "them.",
        "source": "rust/src/params.rs, `ModelParams::oil_price_floor`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`oil_bounds` in economy/daily.rs branches on "
                                "`== 0.0` to the standing 35; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "oil_pushes_in_target": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the oil price is "
                    "the sum of a part that reverts at `oil_mean_reversion` "
                    "and a part that collects the daily pushes and decays at "
                    "the shipped 0.03, so each push keeps its long-run "
                    "response under a slower reversion",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::oil_pushes_in_target`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on the switch"
                                " and steps the whole price as it stood; "
                                "`oil_push_level` is neither read, written, "
                                "snapshotted nor hashed, and at 0.0 it is also"
                                " left out of the model's digest",
    },
    "oil_target_drift_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.012, "pt-v23": 0.012},
        "what_would_determine_it": "pt-v22 ships 0.012. EIA's contracts 1 and "
                                   "4 give the long factor of Schwartz and "
                                   "Smith (2000) a daily sd of 0.018, the "
                                   "median of seven five-year windows, 1987 to"
                                   " 2024 (`ModelParams::oil_target_drift_sd` "
                                   "doc; docs/MODEL.md). pt-v22 ships 0.012, "
                                   "two thirds of that estimate; the repo does"
                                   " not say why. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "long factor's sd on pt-v22's held-out "
                                   "histories, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::oil_target_drift_sd`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "close takes no draw for it "
                                "(`Engine::oil_drift_step` returns None) and "
                                "`update_economy_daily` steps the price that "
                                "stood; nothing is snapshotted or hashed, and "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "option_dealer_spread": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.02, "pt-v23": 0.02},
        "what_would_determine_it": "pt-v22 ships 0.02. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. 0.02 is two vol points a side at "
                                   "the money, before the VIX multiplier and "
                                   "the widening away from the money. The repo"
                                   " records no estimate for this value. The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "dealer's quoted spread to listed SPX and "
                                   "single-name option spreads, with a "
                                   "standard error, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::option_dealer_spread`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `options_index_listed` and "
                                "`options_names_listed` are 0.0, as they ship "
                                "through pt-v21: only `option_priced` and "
                                "`option_thetas` in engine/options.rs and "
                                "`name_priced` and `name_context` in "
                                "engine/name_options.rs read it, and refused "
                                "without a switch; at 0.0 it is also left out "
                                "of the model's digest",
    },
    "option_name_inventory_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 11.4, "pt-v23": 11.4},
        "what_would_determine_it": "pt-v22 ships 11.4. It is the half-life of "
                                   "the dealer's pressure, in sessions of open"
                                   " ticks; off, 15 ticks. CHANGELOG.md heads "
                                   "the five name-dealer dials 'The "
                                   "single-name options' dealer on the tape', "
                                   "but the repo records no tape figure, "
                                   "estimate or error bar for any of them. The"
                                   " value was chosen in the project's screens"
                                   " against the registered rows and is graded"
                                   " with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "dealer's quotes to listed single-name "
                                   "option quotes, with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::option_name_inventory_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`name_options_session_step` keeps the 15-tick"
                                " decay; refused without "
                                "`options_names_listed`; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "option_name_inventory_slope": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.000138, "pt-v23": 0.000138},
        "what_would_determine_it": "pt-v22 ships 0.000138. It is the dealer's "
                                   "volatility response per "
                                   "at-the-money-equivalent contract, as a "
                                   "share of the at-the-money volatility; off,"
                                   " half an at-the-money half-spread per 20 "
                                   "contracts. CHANGELOG.md heads the five "
                                   "name-dealer dials 'The single-name "
                                   "options' dealer on the tape', but the repo"
                                   " records no tape figure, estimate or error"
                                   " bar for any of them. The value was chosen"
                                   " in the project's screens against the "
                                   "registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "dealer's quotes to listed single-name "
                                   "option quotes, with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::option_name_inventory_slope`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`name_context` in engine/name_options.rs "
                                "keeps the constant response; refused without "
                                "`options_names_listed`; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "option_name_spread_itm": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.724, "pt-v23": 0.724},
        "what_would_determine_it": "pt-v22 ships 0.724. It is the half-spread "
                                   "as a share of the price at a delta of 0.75"
                                   " over the at-the-money share; off, a "
                                   "half-spread in volatility. CHANGELOG.md "
                                   "heads the five name-dealer dials 'The "
                                   "single-name options' dealer on the tape', "
                                   "but the repo records no tape figure, "
                                   "estimate or error bar for any of them. The"
                                   " value was chosen in the project's screens"
                                   " against the registered rows and is graded"
                                   " with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "dealer's quotes to listed single-name "
                                   "option quotes, with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, `ModelParams::option_name_spread_itm`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21, with "
                                "`option_name_spread_otm`: `name_priced` keeps"
                                " the half-spread in volatility; refused "
                                "without `options_names_listed`; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "option_name_spread_otm": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.431, "pt-v23": 1.431},
        "what_would_determine_it": "pt-v22 ships 1.431. It is the half-spread "
                                   "as a share of the price at a delta of 0.25"
                                   " over the at-the-money share; off, a "
                                   "half-spread in volatility. CHANGELOG.md "
                                   "heads the five name-dealer dials 'The "
                                   "single-name options' dealer on the tape', "
                                   "but the repo records no tape figure, "
                                   "estimate or error bar for any of them. The"
                                   " value was chosen in the project's screens"
                                   " against the registered rows and is graded"
                                   " with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "dealer's quotes to listed single-name "
                                   "option quotes, with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, `ModelParams::option_name_spread_otm`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21, with "
                                "`option_name_spread_itm`: `name_priced` keeps"
                                " the half-spread in volatility; refused "
                                "without `options_names_listed`; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "option_name_spread_tenor_exponent": {
        "kind": "undetermined",
        "presets": {"pt-v22": -0.167, "pt-v23": -0.167},
        "what_would_determine_it": "pt-v22 ships -0.167. It is the power of "
                                   "sessions over 21 that scales the "
                                   "half-spread; off, flat in tenor. "
                                   "CHANGELOG.md heads the five name-dealer "
                                   "dials 'The single-name options' dealer on "
                                   "the tape', but the repo records no tape "
                                   "figure, estimate or error bar for any of "
                                   "them. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "dealer's quotes to listed single-name "
                                   "option quotes, with a standard error, "
                                   "would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::option_name_spread_tenor_exponent`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`name_priced` keeps the half-spread flat in "
                                "tenor; refused without "
                                "`options_names_listed`; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "option_position_limit": {
        "kind": "undetermined",
        "presets": {"pt-v22": 100.0, "pt-v23": 100.0},
        "what_would_determine_it": "pt-v22 ships 100. A stated simplification "
                                   "of an exchange's position limits, sized to"
                                   " the dealer's displayed depth (500 "
                                   "contracts of an index option, 200 of a "
                                   "name's, at 1.0), not fitted "
                                   "(`ModelParams::option_position_limit` doc;"
                                   " docs/MODEL.md). 100 is the top of its "
                                   "range [0, 100]: 50,000 contracts of an "
                                   "index option, 20,000 of a name's. The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). It is a rule, not an"
                                   " estimate; an exchange's stated limits for"
                                   " the contracts it stands for would set it.",
        "source": "rust/src/params.rs, `ModelParams::option_position_limit`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`option_limit_check` in engine/options.rs "
                                "returns at once and "
                                "`Engine::option_position_limit` reads None; "
                                "refused without a listed option family; a "
                                "stated simplification of exchange limits, "
                                "sized to the dealer's displayed depth, not "
                                "fitted; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "options_names_listed": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine lists "
                    "physically settled American calls and puts on every "
                    "public name, quoted by a dealer from each name's surface,"
                    " with exercise and assignment at the close",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::options_names_listed`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`name_options_open`, `name_options_close` and"
                                " `name_options_session_step` in "
                                "engine/name_options.rs return at once with "
                                "the switch off, `Engine::contracts` lists no "
                                "name option, `Engine::exercise` refuses, and "
                                "no name option state is snapshotted or "
                                "hashed; refused without `surface_ssvi` and "
                                "`forecast_horizon_sessions`; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "pinned_vix_sets_variance": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: every VIX a caller "
                    "pins sets the market factor's variance to the law's fixed"
                    " point at the pinned VIX, as a scenario's "
                    "`vix_sets_variance` does, instead of stepping one GARCH "
                    "step a close toward it",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::pinned_vix_sets_variance`",
        "date": "2026-10-27",
        "note": "docs/MODEL.md records a known cost: in the recession scenario"
                " the index rises about 58% in the 252 sessions after its low "
                "against 69% after the 2009 low, because every pin sets the "
                "variance through the recovery; with the switch off the rise "
                "ties pt-v21 but the 2020 crash replay loses its depth and "
                "timing",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a "
                                "pinned VIX marks tonight's close forced only "
                                "when the caller asks (`vix_sets_variance`), "
                                "as it stood (a branch in `pin_macro`); no "
                                "draw is taken and no state is added; at 0.0 "
                                "it is also left out of the model's digest",
    },
    "policy_anticipation_cut_share": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.42, "pt-v23": 0.42},
        "what_would_determine_it": "pt-v22 ships 0.42. The repo records no "
                                   "estimate for this value. "
                                   "rust/src/params.rs gives the reason for "
                                   "pricing rises first: the priced put and "
                                   "the priced path already price the put's "
                                   "cut and a cycle's next cut, and a stress "
                                   "cut is news. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "share to the 2-year's move before real "
                                   "cuts against before real hikes (FRED "
                                   "DGS2), with a standard error, would "
                                   "determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::policy_anticipation_cut_share`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `policy_anticipation` is 0.0, as"
                                " through pt-v20; pt-v21 ships "
                                "`policy_anticipation` 1.8 and this dial at "
                                "0.0, which prices only an expected rise (1.0 "
                                "prices a cut as a rise)",
    },
    "policy_anticipation_guidance": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v22 ships 1.0, the top of the range: "
                                   "the market takes the anticipated meeting's"
                                   " priced change wholly from the decision "
                                   "the Fed's own reading implies. "
                                   "rust/src/params.rs gives the anchor: the "
                                   "current-quarter Eurodollar futures move in"
                                   " the 30-minute window of a scheduled FOMC "
                                   "announcement, off the zero bound, has an "
                                   "sd of 4.8 bp 1994-2019 (5.0 before 2008, "
                                   "4.2 after; Bauer and Swanson 2022), "
                                   "against about 21 bp on a pt-v22 candidate "
                                   "with the published shadow alone. The repo "
                                   "records no reading of the model's surprise"
                                   " at 1.0 and no fit of the share. The value"
                                   " was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the share "
                                   "to that surprise sd on held-out histories,"
                                   " with a standard error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::policy_anticipation_guidance`; docs/MODEL.md;"
                  " validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "anticipated meeting prices the published "
                                "shadow alone, as it stood (a branch on `== "
                                "0.0` in the shadow meeting); at 0.0 it is "
                                "also left out of the model's digest",
    },
    "policy_anticipation_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.625, "pt-v23": 0.625},
        "what_would_determine_it": "pt-v22 ships 0.625 sessions. "
                                   "rust/src/params.rs gives the anchor: FRED "
                                   "DGS2, 1994-2025 off the zero bound, the "
                                   "scheduled FOMC days carry 0.046 of the "
                                   "variance and the other days' sd is 6.16 "
                                   "bp; with the priced change the shadow's "
                                   "every close and the cut share at 1, the "
                                   "model's other-day sd was 9.8 bp. The repo "
                                   "records no estimate for 0.625. The value "
                                   "was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the "
                                   "half-life to the 2-year's other-day sd and"
                                   " meeting-day share on held-out histories, "
                                   "with a standard error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::policy_anticipation_half_life`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "anticipated meeting's priced change is the "
                                "shadow meeting's every close, as it stood (a "
                                "branch on `== 0.0` in "
                                "`reprice_anticipated_meeting`); at 0.0 it is "
                                "also left out of the model's digest",
    },
    "policy_guidance_signal_sd": {
        "kind": "measured",
        "presets": {"pt-v22": 6.4759, "pt-v23": 6.4759},
        "source": "the Kuttner (2001) surprise: the CME 30-day fed funds "
                  "futures' front-month change (Yahoo ZQ=F) on scheduled FOMC "
                  "decision days scaled by D / (D - d), meetings in a month's "
                  "last seven days and on its first session left out, net in "
                  "quadrature of an ordinary session's change, 2015 and "
                  "2021-2026: 2.55 bp on 33 meetings (bootstrap se 0.69). The "
                  "dial is set so the decision less the eve's posterior mean "
                  "has that sd under the model's own prior (`GUIDANCE_PRIOR`: "
                  "on 64 histories of 21 years, 10,040 eves, the decision is "
                  "the published shadow at 93.2% of eves and a step off at "
                  "4.9%) (`ModelParams::policy_guidance_signal_sd` doc; "
                  "docs/MODEL.md)",
        "date": "2026-10-26",
        "script": "the Kuttner-scaled surprise on ZQ=F, and the signal sd "
                  "solved under the model's prior; the repo names no script "
                  "for either",
        "estimator": "the signal sd, in bp, at which the decision-day surprise"
                     " has the tape's sd of 2.55 bp; docs/MODEL.md gives it as"
                     " 6.48",
        "residual": "the target's se of 0.69 bp puts the dial at 5.65 and 7.42"
                    " bp at one se either side (docs/MODEL.md)",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "forecast prices the next meeting at the "
                                "guidance's blend of the shadows as it stood "
                                "(a branch in the forecast's policy path); its"
                                " draw is keyed on the seed, so no stream is "
                                "touched; at 0.0 it is also left out of the "
                                "model's digest",
    },
    "rate_premium_per_fixing": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: each rate future "
                    "takes the premium at each close of its period at that "
                    "close's distance, inside the mean (FF) or the compounding"
                    " (TR3), so a quarter and its three months carry one "
                    "premium",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::rate_premium_per_fixing`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: a "
                                "rate future's premium is the frozen one at "
                                "its period's last close, as it stood (a "
                                "branch in `rate_futures_valuation`); read "
                                "only with `futures_rates_listed` on; at 0.0 "
                                "it is also left out of the model's digest",
    },
    "surface_curvature": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v22 ships 1. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The curvature eta is in [0, 2); "
                                   "at eta 1 and gamma 1/2 the 21-session SKEW"
                                   " spans about 69 to 131. The repo records "
                                   "no estimate for this value. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the index "
                                   "smile's curvature to the tape's option "
                                   "smiles, or to the SV rows on pt-v22's "
                                   "histories, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_curvature`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` and `surface_fit` "
                                "read it, and refused without the switch; at "
                                "0.0 it is also left out of the model's digest",
    },
    "surface_curvature_exponent": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.5, "pt-v23": 0.5},
        "what_would_determine_it": "pt-v22 ships 0.5. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. 0.5 is the dial's upper bound, "
                                   "where the paper's Remark 4.4 holds; with "
                                   "it the at-the-money skew scales with the "
                                   "tenor as about T^-1/2, where the S&P's "
                                   "falls about as T^-0.4 (Gatheral, Jaisson "
                                   "and Rosenbaum 2018; docs/MODEL.md). The "
                                   "repo records no estimate for this value. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the skew's "
                                   "term scaling to the tape's index smiles, "
                                   "with a standard error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_curvature_exponent`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` and `surface_fit` "
                                "read it, and refused without the switch; at "
                                "0.0 it is also left out of the model's digest",
    },
    "surface_earnings_weight": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.9, "pt-v23": 0.9},
        "what_would_determine_it": "pt-v22 ships 0.9. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The repo records no estimate for "
                                   "this value. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "index surface's short-dated variance "
                                   "around reporting seasons to the tape's, "
                                   "with a standard error, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_earnings_weight`;"
                  " validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_events` and "
                                "`surface_at` read it, and refused without the"
                                " switch and without "
                                "`forecast_horizon_sessions`; at 0.0 it is "
                                "also left out of the model's digest",
    },
    "surface_name_premium": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.22, "pt-v23": 0.22},
        "what_would_determine_it": "pt-v22 ships 0.22. docs/MODEL.md "
                                   "(Single-name options) records that none of"
                                   " the single-name dials is fitted: the "
                                   "premium and the skew are to be screened on"
                                   " rows SS1 to SS4 and EV1 to EV3. The repo "
                                   "records no estimate for this value. The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of single "
                                   "names' implied over expected volatility on"
                                   " the tape, with a standard error, would "
                                   "determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_name_premium`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `options_names_listed` is 0.0 "
                                "through pt-v21: only `name_surface_at` reads "
                                "it, and refused without the switch; unfitted;"
                                " at 0.0 it is also left out of the model's "
                                "digest",
    },
    "surface_name_skew": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.5, "pt-v23": 0.5},
        "what_would_determine_it": "pt-v22 ships 0.5. docs/MODEL.md "
                                   "(Single-name options) records that none of"
                                   " the single-name dials is fitted: the "
                                   "premium and the skew are to be screened on"
                                   " rows SS1 to SS4 and EV1 to EV3. The repo "
                                   "records no estimate for this value. The "
                                   "value was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of single "
                                   "names' smile correlation as a share of the"
                                   " index's on the tape, with a standard "
                                   "error, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_name_skew`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `options_names_listed` is 0.0 "
                                "through pt-v21: only `name_surface_at` reads "
                                "it, and refused without the switch; unfitted;"
                                " at 0.0 it is also left out of the model's "
                                "digest",
    },
    "surface_skew_noise_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 346.0, "pt-v23": 346.0},
        "what_would_determine_it": "pt-v22 ships 346. The doc says the skew "
                                   "noise's sd and persistence are those of "
                                   "the residual of the tape's SKEW on "
                                   "ln(VIX/20), but the repo records no "
                                   "half-life for that residual and no "
                                   "estimate giving 346 sessions. The value "
                                   "was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). The residual's AR(1)"
                                   " half-life on the tape, with a standard "
                                   "error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_skew_noise_half_life`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_skew_noise_sd` is 0.0 "
                                "through pt-v21, and refused without it; at "
                                "0.0 it is also left out of the model's digest",
    },
    "surface_skew_noise_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.155, "pt-v23": 1.155},
        "what_would_determine_it": "pt-v22 ships 1.155. The doc calls it a "
                                   "measured dial: the residual of the tape's "
                                   "Cboe SKEW on ln(VIX/20), whose sd is 1.16 "
                                   "in skewness (11.6 SKEW points) over 1990 "
                                   "to 2026 (docs/MODEL.md, Index options). "
                                   "The value is near that figure; the repo "
                                   "records no standard error and no script "
                                   "for it. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). The "
                                   "residual's sd with a standard error, read "
                                   "on the same series, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_skew_noise_sd`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21, and "
                                "unread: no state, no draw and nothing in the "
                                "snapshot or the state hash; refused without "
                                "`surface_ssvi` and `surface_curvature`; at "
                                "0.0 it is also left out of the model's digest",
    },
    "surface_skew_physical": {
        "kind": "undetermined",
        "presets": {"pt-v22": -0.698, "pt-v23": -0.698},
        "what_would_determine_it": "pt-v22 ships -0.698. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The doc calls it a derived dial, "
                                   "to be measured on the model's own "
                                   "histories as a function of the published "
                                   "VIX with `surface_skew_physical_slope`; "
                                   "the repo records no measurement giving "
                                   "-0.698. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). The skewness "
                                   "of the index's 21-session log return at a "
                                   "VIX of 20, regressed on ln(VIX/20) over "
                                   "pt-v22's held-out histories, with a "
                                   "standard error, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_skew_physical`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0, as it "
                                "ships through pt-v21: only `surface_at` reads"
                                " it, and refused without the switch. A "
                                "derived dial for the model's own physical "
                                "skew, not yet measured; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "surface_skew_physical_slope": {
        "kind": "undetermined",
        "presets": {"pt-v22": -0.51, "pt-v23": -0.51},
        "what_would_determine_it": "pt-v22 ships -0.51. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. On the model's histories the "
                                   "physical skewness deepens as the VIX rises"
                                   " (docs/MODEL.md); the repo records no "
                                   "measurement giving -0.51. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The same regression "
                                   "as `surface_skew_physical`'s, on pt-v22's "
                                   "held-out histories, with a standard error "
                                   "on the slope, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_skew_physical_slope`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` reads it, and "
                                "refused without the switch; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "surface_skew_premium": {
        "kind": "undetermined",
        "presets": {"pt-v22": -1.15, "pt-v23": -1.15},
        "what_would_determine_it": "pt-v22 ships -1.15. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The repo records no estimate for "
                                   "this value. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "Cboe SKEW on ln(VIX/20) on the tape, less "
                                   "the model's physical skewness, with a "
                                   "standard error, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::surface_skew_premium`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` reads it, and "
                                "refused without the switch; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "surface_skew_premium_slope": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.12, "pt-v23": 1.12},
        "what_would_determine_it": "pt-v22 ships 1.12. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. On the tape the SKEW index falls "
                                   "as the VIX rises, and a positive slope "
                                   "lets the premium shrink with the VIX where"
                                   " the model's physical skewness deepens "
                                   "(docs/MODEL.md). The repo records no "
                                   "estimate for this value. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The same fit as "
                                   "`surface_skew_premium`'s, with a standard "
                                   "error on the slope, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_skew_premium_slope`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` reads it, and "
                                "refused without the switch; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "surface_ssvi": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the engine keeps an"
                    " SSVI implied-volatility surface on its price index, "
                    "whose 21-session strip returns the VIX by construction "
                    "(row SV1), and the options are quoted from it",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::surface_ssvi`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::surface` returns None, "
                                "`options_open` and `options_close` in "
                                "engine/options.rs return at once, and the "
                                "options' key is neither snapshotted nor "
                                "hashed; refused without `index_level_listed`;"
                                " at 0.0 it is also left out of the model's "
                                "digest",
    },
    "surface_term_premium_long": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.35, "pt-v23": 0.35},
        "what_would_determine_it": "pt-v22 ships 0.35. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The repo records no estimate for "
                                   "this value. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "log premium of 252-session implied "
                                   "variance over the 21-session point (VIX1Y "
                                   "against the VIX on the tape), with a "
                                   "standard error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_term_premium_long`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` reads it, and "
                                "refused without the switch; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "surface_term_premium_short": {
        "kind": "undetermined",
        "presets": {"pt-v22": -0.08, "pt-v23": -0.08},
        "what_would_determine_it": "pt-v22 ships -0.08. docs/MODEL.md (Index "
                                   "options) records that none of the "
                                   "surface's dials has been fitted: the "
                                   "physical skew is a derived dial still to "
                                   "be measured on the model's own histories, "
                                   "and the premia and the dealer's spread are"
                                   " to be screened on rows SV3 to SV9 and OB1"
                                   " to OB6. The repo records no estimate for "
                                   "this value. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "log premium of 6-session implied variance "
                                   "over the forecast's expected variance "
                                   "(VIX9D against the VIX on the tape), with "
                                   "a standard error, would determine it.",
        "source": "rust/src/params.rs, "
                  "`ModelParams::surface_term_premium_short`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "unread while `surface_ssvi` is 0.0 through "
                                "pt-v21: only `surface_at` reads it, and "
                                "refused without the switch; at 0.0 it is also"
                                " left out of the model's digest",
    },
    "treasury_2y_meeting_carry": {
        "kind": "undetermined",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "what_would_determine_it": "pt-v22 ships 1.0, the top of the range: a "
                                   "meeting keeps the 2-year's whole standing "
                                   "gap to the meeting's formula and moves it "
                                   "by 0.85 of the decision's news and 0.15 of"
                                   " the 10-year's move. rust/src/params.rs "
                                   "gives the anchor: the scheduled FOMC days'"
                                   " share of DGS2's daily variance off the "
                                   "zero bound, 1994-2025, is 0.046 (se 0.006)"
                                   " on 0.031 of sessions, against 41% on 3% "
                                   "of sessions in the model with the "
                                   "meeting's reset. That standard error is "
                                   "the anchor's, not the share's; the repo "
                                   "records no reading at 1.0 and no fit of "
                                   "the share. The value was chosen in the "
                                   "project's screens against the registered "
                                   "rows and is graded with pt-v22's whole "
                                   "vector (validation/pt-v22/). A fit of the "
                                   "share to the meeting days' variance share "
                                   "on held-out histories, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_2y_meeting_carry`; docs/MODEL.md; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "meeting sets the 2-year from the rate as it "
                                "stood (a branch on `== 0.0` in the meeting "
                                "and in the anticipated meeting's books); at "
                                "0.0 it is also left out of the model's digest",
    },
    "treasury_core_inflation": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the Treasury curve "
                    "(the 10-year's term premium, the haven's inflation gate "
                    "and the flight to quality's sign, at the close and at a "
                    "meeting) reads core inflation, as `fed_core_inflation` "
                    "defines it, where it read headline",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::treasury_core_inflation`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`close_yields` and the meeting's 10-year "
                                "target read headline inflation as they stood "
                                "(a branch on `== 0.0`), and "
                                "`oil_inflation_level` is neither written, "
                                "snapshotted nor hashed; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "treasury_path_anticipated": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: a meeting moves the"
                    " priced policy path by the further move the anticipated "
                    "meeting priced, not by the rate's change, so a rate "
                    "surprise reaches the curve once",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_path_anticipated`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "meeting steps the priced path by the rate's "
                                "change as it stood (a branch on the switch in"
                                " the meeting and the engine's path update); "
                                "at 0.0 it is also left out of the model's "
                                "digest",
    },
    "treasury_path_owed_excluded": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: with "
                    "`treasury_path_anticipated` on, the meeting's path step "
                    "leaves out the Fed put's owed step, so the path moves by "
                    "the anticipation's further move alone",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_path_owed_excluded`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with `treasury_path_anticipated` "
                                "on, and the anticipated path's meeting step "
                                "carries the put's owed step as it stood; at "
                                "0.0 it is also left out of the model's digest",
    },
    "treasury_term_premium_half_life": {
        "kind": "undetermined",
        "presets": {"pt-v22": 49.0, "pt-v23": 49.0},
        "what_would_determine_it": "pt-v22 ships 49. rust/src/params.rs gives "
                                   "the solve: DGS10's variance ratio "
                                   "(1990-2025) is 0.974 at 21 sessions and "
                                   "0.950 at 63, where the model without the "
                                   "term premium read 0.70 and 0.55; the pair "
                                   "is solved, with `treasury_10y_noise` "
                                   "re-solved to keep the daily sd, so the "
                                   "model's ratios meet the tape's: sd 0.060 "
                                   "and half-life 49 (stationary sd 0.36 "
                                   "points). pt-v22 ships the solve's "
                                   "half-life with half the solve's sd (0.03),"
                                   " so the pair as shipped is not the solve's"
                                   " pair, and the repo records no tolerance "
                                   "or residual for the solve. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The solve re-run at "
                                   "pt-v22's vector on held-out histories, "
                                   "with its tolerance and a standard error, "
                                   "would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_term_premium_half_life`; "
                  "docs/MODEL.md; validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: it is"
                                " read only with `treasury_term_premium_sd` "
                                "set, and at 0.0 it is also left out of the "
                                "model's digest",
    },
    "treasury_term_premium_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.03, "pt-v23": 0.0468},
        "what_would_determine_it": "pt-v22 ships 0.03. rust/src/params.rs "
                                   "gives the solve: DGS10's variance ratio "
                                   "(1990-2025) is 0.974 at 21 sessions and "
                                   "0.950 at 63, where the model without the "
                                   "term premium read 0.70 and 0.55; the pair "
                                   "is solved, with `treasury_10y_noise` "
                                   "re-solved to keep the daily sd, so the "
                                   "model's ratios meet the tape's: sd 0.060 "
                                   "and half-life 49 (stationary sd 0.36 "
                                   "points). pt-v22's 0.03 is half the solve's"
                                   " 0.060, and the repo does not record why. "
                                   "The value was chosen in the project's "
                                   "screens against the registered rows and is"
                                   " graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The solve re-run at "
                                   "pt-v22's vector on held-out histories, "
                                   "with its tolerance and a standard error, "
                                   "would determine it",
        "source": "rust/src/params.rs, "
                  "`ModelParams::treasury_term_premium_sd`; docs/MODEL.md; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "10-year's anchor and the meeting's 10-year "
                                "target are the expressions that stood (a "
                                "branch on the state's presence); the term "
                                "premium and its key are neither stepped, "
                                "snapshotted nor hashed; at 0.0 it is also "
                                "left out of the model's digest",
        "pt_v23": "pt-v23 ships 0.0468, with `treasury_10y_noise` "
                  "re-solved by the rule above to keep the daily sd. It was "
                  "screened against pt-v22 on 48 fresh paired histories and "
                  "kept: the monthly stock-bond correlation H5 moved from "
                  "-0.355 to -0.315 (paired standard error 0.006) toward the "
                  "real -0.188. 0.0468 is the step a sensitivity map took "
                  "from 0.03, not the solve's 0.060, so the solve re-run at "
                  "pt-v23's vector with its tolerance and a standard error "
                  "would still determine it. Graded with pt-v23's whole "
                  "vector (validation/pt-v23/).",
    },
    "treasury_zlb_haven_gain": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.0595, "pt-v23": 0.0595},
        "what_would_determine_it": "pt-v22 ships 0.0595. rust/src/params.rs "
                                   "gives the anchor: Kim and Wright's term "
                                   "premium (FRED THREEFYTP10) fell 0.36 (se "
                                   "0.13) in the 2008-2015 falls of 10% that "
                                   "began at the zero bound. That standard "
                                   "error is the anchor's, not the gain's, "
                                   "which is points per VIX point above 20. "
                                   "tools/calibration/atlas_survey.py bounds "
                                   "the dial at 0.1, about twice a solved "
                                   "value it does not state; the repo records "
                                   "no estimate for 0.0595. The value was "
                                   "chosen in the project's screens against "
                                   "the registered rows and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the gain to"
                                   " that fall on held-out histories that open"
                                   " at the zero bound, with a standard error,"
                                   " would determine it",
        "source": "rust/src/params.rs, `ModelParams::treasury_zlb_haven_gain`;"
                  " docs/MODEL.md; tools/calibration/atlas_survey.py; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`close_yields` and the meeting's 10-year "
                                "target branch on `== 0.0` and take the term "
                                "premium as it stood; at 0.0 it is also left "
                                "out of the model's digest",
    },
    "treasury_zlb_path": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.972, "pt-v23": 0.972},
        "what_would_determine_it": "pt-v22 ships 0.972. rust/src/params.rs "
                                   "gives the anchor: Kim and Wright's "
                                   "decomposition of the 10-year (FRED "
                                   "THREEFY10, THREEFYTP10) in the 2008-2015 "
                                   "falls of 10% that began at the zero bound "
                                   "has the expected path falling 0.35 (se "
                                   "0.12) with the funds rate unchanged. That "
                                   "standard error is the anchor's, not the "
                                   "share's. tools/calibration/atlas_survey.py"
                                   " bounds the dial at 2.0, about twice a "
                                   "solved value it does not state; the repo "
                                   "records no estimate for 0.972. The value "
                                   "was chosen in the project's screens "
                                   "against the registered rows and is graded "
                                   "with pt-v22's whole vector "
                                   "(validation/pt-v22/). A fit of the share "
                                   "to that fall on held-out histories that "
                                   "open at the zero bound, with a standard "
                                   "error, would determine it",
        "source": "rust/src/params.rs, `ModelParams::treasury_zlb_path`; "
                  "docs/MODEL.md; tools/calibration/atlas_survey.py; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: the "
                                "curve prices the Fed put up to the rate as it"
                                " stood (a branch on `== 0.0` in "
                                "`close_yields` and the meeting's target), and"
                                " `zlb_unmet` is neither written, snapshotted "
                                "nor hashed; at 0.0 it is also left out of the"
                                " model's digest",
    },
    "usd_mean_reversion": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.00095, "pt-v23": 0.00095},
        "what_would_determine_it": "pt-v22 ships 0.00095. FRED's "
                                   "trade-weighted dollar (DTWEXM, 1987 to "
                                   "2019) has an AR(1) half-life of its log "
                                   "level of 729 sessions, 0.00095 a session, "
                                   "and 540 to 580 against its trailing "
                                   "five-year mean "
                                   "(`ModelParams::usd_mean_reversion` doc; "
                                   "docs/MODEL.md). pt-v22 ships that figure; "
                                   "the repo records no standard error for it."
                                   " The value was taken at that figure in the"
                                   " project's screens and is graded with "
                                   "pt-v22's whole vector "
                                   "(validation/pt-v22/). The AR(1) "
                                   "coefficient with a standard error (a block"
                                   " bootstrap, say) would determine it.",
        "source": "rust/src/params.rs, `ModelParams::usd_mean_reversion`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and closes the standing 0.02 of the dollar's "
                                "gap to its target; at 0.0 it is also left out"
                                " of the model's digest",
    },
    "usd_noise_sd": {
        "kind": "undetermined",
        "presets": {"pt-v22": 0.43, "pt-v23": 0.43},
        "what_would_determine_it": "pt-v22 ships 0.43. DTWEXM's daily log "
                                   "change has an sd of 0.0043, 0.43 points at"
                                   " 100; with `usd_mean_reversion` at 0.00095"
                                   " that gives a stationary sd of 9.9 points "
                                   "against the series' 0.108 in log over 1987"
                                   " to 2019 (`ModelParams::usd_noise_sd` doc;"
                                   " docs/MODEL.md). The repo records no "
                                   "standard error for it. The value was taken"
                                   " at that figure in the project's screens "
                                   "and is graded with pt-v22's whole vector "
                                   "(validation/pt-v22/). The same sd with a "
                                   "standard error, and the dollar's sd within"
                                   " a history read on pt-v22's held-out "
                                   "histories, would determine it.",
        "source": "rust/src/params.rs, `ModelParams::usd_noise_sd`; "
                  "validation/pt-v22/",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`update_economy_daily` branches on `== 0.0` "
                                "and draws the standing 0.3 a unit of "
                                "volatility, the same draw either way; at 0.0 "
                                "it is also left out of the model's digest",
    },
    "usd_safe_haven_gain": {
        "kind": "measured",
        "presets": {"pt-v22": 0.001, "pt-v23": 0.001},
        "source": "FRED's trade-weighted dollar (DTWEXM) against CBOE's VIX, "
                  "1990 to 2019: the dollar drifts 0.0010 per cent a session "
                  "per VIX point above 25.5, 0.001 points at a dollar of 100, "
                  "and what it gains has unwound within 21 sessions "
                  "(`ModelParams::usd_safe_haven_gain` doc; docs/MODEL.md; "
                  "CHANGELOG.md)",
        "date": "2026-10-10",
        "script": "a regression of the dollar's daily change on the VIX's "
                  "excess over 25.5; the repo names no script for it",
        "estimator": "a regression of the dollar's daily change on the VIX's "
                     "excess over 25.5",
        "standard_error": 0.0012,
        "note": "the bar is larger than the estimate, so the drift is not "
                "distinguishable from zero; DTWEXBGS from 2006 reads 0.003. "
                "The standing 0.05 was never measured",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`usd_safe_haven_gain` in economy/daily.rs "
                                "branches on `== 0.0` to the standing 0.05, "
                                "read by the dollar's step and the forecast's "
                                "expected bid; at 0.0 it is also left out of "
                                "the model's digest",
    },
    "vix_intraday_live": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the VIX is "
                    "published live within the session as the projection of "
                    "the VIX tonight's close will publish, given the session "
                    "so far, and writes nothing back",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::vix_intraday_live`",
        "date": "2026-10-27",
        "inert_through_pt_v21": "inert at 0.0 as shipped through pt-v21: "
                                "`Engine::tick` and `open_market` pass `vix` "
                                "false to `refresh_live_marks`, so no "
                                "projection is made or kept, "
                                "`Engine::live_vix` returns None, and nothing "
                                "is snapshotted or hashed; at 0.0 it is also "
                                "left out of the model's digest",
    },
    "vix_stress_premium_undo": {
        "kind": "derived",
        "presets": {"pt-v22": 1.0, "pt-v23": 1.0},
        "identity": "a switch whose identity is the value: the published VIX's"
                    " stress premium is the anchor's pull undone above the "
                    "knee, `vix_anchor_weight * max(0, m - knee)`, uncapped, "
                    "in place of the capped hinge",
        "terms": {"1.0": "on, as pt-v22 ships it"},
        "source": "rust/src/params.rs, `ModelParams::vix_stress_premium_undo`",
        "date": "2026-10-27",
        "note": "on pt-v22 (`vix_stress_premium` 3.0) this leaves "
                "`vix_stress_premium_cap` unread and the premium's gain read "
                "only as the on/off gate (`Engine::vix_stress_premium_at` in "
                "rust/src/engine.rs); the premium then scales with "
                "`vix_anchor_weight`, which pt-v22 moves to 0.6",
        "inert_through_pt_v21": "unread while `vix_stress_premium` is 0.0, as "
                                "through pt-v20; at 0.0, as through pt-v21, "
                                "the premium is the capped hinge exactly (a "
                                "branch on the switch in "
                                "`vix_stress_premium_at`); at 0.0 it is also "
                                "left out of the model's digest",
    },
}

#: Dials in scope that carry NO entry.
#:
#: This list is the finding. Seventy-three names declared here against
#: ninety-eight dials in scope (one of them, `vix_mean_reversion`, beside
#: an entry that predates this note), and several
#: carry eight significant figures with no error bar anywhere --
#: `crisis_blend_gain` at 0.8275881, `crisis_vix_threshold` at 30.88325108,
#: `market_vol_vix_anchor` at 15.98426471. A search optimum with decimal
#: places is still a search optimum.
#:
#: NOT EVERY DIAL WITH A DEFECT IS IN THIS SET. `garch_omega` ships 2e-06 in
#: every preset and is not named in `POST_BASELINE`, so it is out of scope
#: here -- while the identity at `rust/src/market/garch.rs` puts the shipped
#: value 18.4x short. A dial every preset gets equally wrong is a defect the
#: difference rule is not shaped to catch, because that rule asks "what did
#: we choose", not "what is right". It enters the set the moment a preset
#: moves it, or the moment somebody declares it post-baseline.
#:
#: It shrinks when a workstream records a derivation and never grows without
#: someone deciding it should. `tests/test_dial_provenance.py` asserts it as
#: a SET in both directions, so a new dial fails until it is either given
#: provenance or added here on purpose.
#:
#: Four names left on 2026-09-10 with pt-v19's entries: `vix_level_identity`,
#: `vix_decay_ratio`, `sector_loading` and `volume_idio_variance_gain`. A
#: fifth left on 2026-09-11 with charter bar B4: `vix_target_shock_cap`,
#: which pt-v19 now sets to the image of its own clamp rather than to a
#: value that bound inside the graded range. Three more left on 2026-09-23
#: with pt-v19's fifth composition (see the note at the head of the list).
#: The list has not GROWN since,
#: which is the point worth recording:
#: `crash_amplifier_conditional_sigma` arrived on 2026-09-11 carrying its
#: own entry, so the one dial added for the stability fix never spent a
#: commit here. A
#: `measured` entry names EVERY in-scope preset's value (asserted in
#: `tests/test_dial_provenance.py`), so where pt-v16 and pt-v18 ship an
#: older value for one of these -- 0.6 and 0.58821442 -- the entry says
#: what the record measured about that value (the paired control; a
#: plateau) rather than leaving it here.
UNPROVENANCED = (
    # `rate_pe_sensitivity` left on 2026-09-26: it became a dial at 0.8.5 at
    # the constant that stood, 1.5, and sat here while no preset moved it;
    # pt-v20's graded arm sets 3.0 and its entry says where that came from.
    # `macro_calendar_days_per_year`, `macro_compound_days_per_year` and
    # `cycle_stationary_opening` left on 2026-09-23 with pt-v19's fifth
    # composition, which moves all three and carries an entry for each: the
    # two clocks at the derived 252.0 and the opening at the stationary law,
    # by the owner's ruling. The 365.0 and 0.0 pt-v16 and pt-v18 carry are
    # pt-v1's own values, which the difference rule does not ask about.
    "crash_amplifier_slope",
    "crash_amplifier_threshold",
    "crisis_blend_cap",
    "crisis_blend_ramp",
    "crisis_blend_source",
    "crisis_vix_threshold",
    "crowd_lean_cap",
    "crowd_momentum_gain",
    "crowd_valuation_gain",
    "daily_credit_floor_gain",
    "endogenous_news_intensity",
    "endogenous_news_sigma",
    "garch_alpha",
    "garch_ceiling_multiple",
    "garch_floor_multiple",
    "garch_omega",
    "garch_vix_coupling",
    "idio_sigma_floor",
    "idio_sigma_scale",
    "inflation_ceiling",
    "inflation_floor",
    "inflation_reversion",
    "informed_flow_fraction",
    "jump_intensity_idio",
    "jump_mean_market",
    "jump_momentum_share",
    "jump_sigma_idio",
    "jump_sigma_market",
    "jump_vix_coupling",
    "market_vol_ceiling_multiple",
    "market_vol_floor_multiple",
    "market_vol_slow_vix_damp",
    "market_vol_slow_weight",
    "market_vol_vix_anchor",
    "market_vol_vix_coupling",
    "mispricing_cap",
    "mispricing_half_life_days",
    "momentum_theta",
    "news_market_weight",
    "news_peer_vix_coupling",
    "news_peer_weight",
    "news_peer_weight_down",
    "news_sector_weight",
    "order_flow_coefficient",
    "price_breaker_fraction",
    "price_hard_cap",
    "qe_pe_gain",
    "sector_loading_beta_slope",
    "sector_vix_coupling",
    "usd_crisis_vix_threshold",
    "vix_cycle_amplitude",
    "vix_realised_vol_weight",
    "vix_return_clamp",
    "vix_return_source",
    "volume_innovation_sigma",
    "volume_move_cap",
    "volume_move_floor",
    "volume_move_noise",
    # pt-v20 returned `volume_move_response` to 0.6, pt-v1's own value, on
    # the D1 screen and grid ptv20e5 (the volume-return correlation crossed
    # its ceiling from 1,260 sessions at 0.8), so the difference rule no
    # longer asks about pt-v20 here, and pt-v16 to pt-v19's 1.0 stays as it
    # was.
    "volume_move_response",
    "volume_persistence",
    "volume_variance_gain",
)


def settable_dials() -> tuple[str, ...]:
    """The surface the partition is over: what a preset can actually set.

    `ModelParams.settable()`, not `to_dict()`. The module note says why the
    two differ and why this is the right one; it is a function rather than a
    constant so a test can substitute a surface with one more name on it and
    check that the unclassified dial fails.
    """
    return tuple(ModelParams.settable())


def _dict(name: str) -> dict[str, float]:
    values = ModelParams.from_preset(name).to_dict()
    return {k: v for k, v in values.items() if k != "name"}


def moved_dials() -> dict[str, dict[str, float]]:
    """Every dial a required preset sets to something other than the baseline.

    The difference rule on its own. Kept separate from `required_dials`
    because the distinction is the finding: a dial in here is a choice
    somebody took against `BASELINE`, and a dial that is in scope only
    through `POST_BASELINE` is one the baseline could not express a choice
    about.
    """
    base = _dict(BASELINE)
    out: dict[str, dict[str, float]] = {}
    for preset in REQUIRED_PRESETS:
        for key, value in _dict(preset).items():
            if key in base and value != base[key]:
                out.setdefault(key, {})[preset] = value
    return out


def required_dials() -> dict[str, dict[str, float]]:
    """Every dial in scope, and what each required preset ships for it.

    Two rules, and the second is there because the first cannot see past a
    frozen baseline: a dial a required preset MOVES off `BASELINE`, and a
    dial named in `POST_BASELINE`, recorded at the value each preset ships
    whether or not it differs.

    Keyed by dial, then by preset, so a dial two presets set differently
    shows both values and an entry has to justify each. A `POST_BASELINE`
    dial is recorded the same way, so an entry for it goes stale on the same
    rule the moment a preset moves it.

    And a third, DECLARED rather than computed: a preset named in
    `RETURNED_TO_BASELINE` for a dial is in scope for that dial at the
    baseline value it ships. The difference rule cannot see a return --
    pt-v19 sets `vix_decay_ratio` to 1.0, which is pt-v1's value, on a
    measurement that pt-v16's 0.6 is the dominated control of -- and
    under the movers-only rule no entry could name pt-v19 for it without
    being refused as claiming a preset that "leaves it at the baseline
    value". `moved_dials` is unchanged, so the audit still reports who
    moved what, and `audit()` refuses a declaration whose preset does not
    in fact ship the baseline or whose dial nobody moved.
    """
    out = moved_dials()
    for preset in REQUIRED_PRESETS:
        values = _dict(preset)
        for key in POST_BASELINE:
            if key in values:
                out.setdefault(key, {})[preset] = values[key]
        for key, presets in RETURNED_TO_BASELINE.items():
            if preset in presets and key in values and key in out:
                out[key].setdefault(preset, values[key])
    return out


def partition() -> dict[str, Any]:
    """Every settable dial, in exactly one bucket, with the leftovers named.

    `unclassified` is the one that matters. A dial added to `ModelParams`
    lands in no bucket, appears here, and fails `check()` until somebody
    decides which bucket it belongs in and writes the reason down. That is
    the whole point: the scope stops being a computation that can silently
    stop covering things.

    `overlapping` catches the other direction. A dial declared out of scope
    that a preset then moves would otherwise be counted twice and read as
    settled in one place while being a live choice in the other.
    """
    surface = set(settable_dials())
    moved = set(moved_dials())
    buckets = {
        "moved": moved,
        "post_baseline": set(POST_BASELINE),
        "out_of_scope": set(OUT_OF_SCOPE),
    }

    faults: list[str] = []
    for label, names in buckets.items():
        for dial in sorted(names - surface):
            faults.append(
                f"{dial}: declared in {label.upper()} and is not a settable "
                "dial of this build")

    overlapping: list[str] = []
    labels = list(buckets)
    for i, left in enumerate(labels):
        for right in labels[i + 1:]:
            for dial in sorted(buckets[left] & buckets[right]):
                overlapping.append(
                    f"{dial}: in both {left.upper()} and {right.upper()}; a "
                    "dial belongs to exactly one, and a live choice filed "
                    "as out of scope is the failure this partition ends")

    claimed = set().union(*buckets.values())
    unclassified = sorted(surface - claimed)

    return {
        "surface": len(surface),
        "moved": sorted(buckets["moved"] & surface),
        "post_baseline": sorted(buckets["post_baseline"]),
        "out_of_scope": sorted(buckets["out_of_scope"]),
        "unclassified": unclassified,
        "overlapping": overlapping,
        "faults": faults,
    }


# WHAT THIS DOES NOT READ, AND WHY: `superseded`.
#
# `sector_loading` passed every rule below for a day while its source, its
# date, its script and its residual all described 0.8 and `presets` shipped
# 0.60. The only field telling the truth was `superseded`. The obvious
# repair -- teach the schema to read it -- was considered on 2026-09-15 and
# REFUSED, twice over.
#
# First, it inverts the rule. `superseded` is where an entry puts a record
# it has itself declared no longer current. A schema that accepted it as
# evidence would let an entry satisfy `source`, `date`, `script` or its
# error bar out of a record the entry says does not apply, which is a
# strictly worse state than the one being fixed: today the stale evidence
# at least sits in a field named for history.
#
# Second, it would not have caught this. The check that would is "do the
# measured fields describe the value in `presets`", and that is a human
# read. The fields are prose; `date` is free text ("2026-09-09 (sectorcomp,
# resolve120); 2026-09-10 (crosscorr, cert4b)"); and the `standard_error`
# note inside this function says why residual shapes are not enumerable
# here. A rule that could only approximate the question would have gone
# green on the entry it was written for -- a guard reporting green because
# its subject sits outside what it can ask, which is the failure the module
# note names one level up. `standard_error` IS checked, because a bar has a
# SHAPE that can be wrong; a stale narrative does not.
#
# So the repair is in the entries and in the audit, not here: history goes
# in `superseded`, the required fields describe what ships, and
# `audit()["in_both"]` closes the guard hole the same audit found. If a
# mechanical form of this is ever wanted, the honest one is a `describes`
# field carrying the value each measured field is about, checked against
# `presets` -- a new obligation on every entry, not a reading of an old
# field. Nobody has paid for that yet, and saying so is cheaper than a rule
# that reports green.
def validate_entry(dial: str, entry: Any) -> list[str]:
    """Everything wrong with one entry, as a list; empty means valid."""
    problems: list[str] = []
    if not isinstance(entry, dict):
        return [f"{dial}: entry is {type(entry).__name__}, not a mapping"]

    kind = entry.get("kind")
    if kind not in KINDS:
        problems.append(f"{dial}: kind {kind!r} is not one of {list(KINDS)}")
        return problems

    for field in REQUIRED_FIELDS[kind] + ("presets",):
        if not entry.get(field):
            problems.append(f"{dial}: {kind} entry has no {field!r}")

    if kind == "measured" and not any(
            entry.get(f) is not None for f in MEASURED_ERROR_FIELDS):
        problems.append(
            f"{dial}: a measured entry carries no {' or '.join(MEASURED_ERROR_FIELDS)}. "
            "A figure shipped without an error bar is a chosen constant with "
            "more decimal places, and it is refused here rather than read as "
            "a measurement"
        )

    # PRESENCE WAS NOT ENOUGH, and an audit found out how. On 2026-09-12
    # `market_vol_gamma` shipped with `standard_error` 0.1556 -- its own
    # POINT ESTIMATE, pasted into the bar field. The check above passed it,
    # because something was there. A bar equal to the value says the
    # coefficient is one sigma from zero, which for a term adopted at a
    # likelihood ratio of 305 is not merely wrong but backwards.
    #
    # So a numeric bar must be positive, finite, and smaller than the value
    # it qualifies on at least one shipped preset. A bar that is not
    # numeric -- a dict recording a likelihood ratio, say -- is left to the
    # entry, because the shapes an honest residual can take are not
    # enumerable here; what is refused is the shape that LOOKS like a
    # standard error and is not one.
    se = entry.get("standard_error")
    if isinstance(se, (int, float)) and not isinstance(se, bool):
        if not (se > 0.0) or se != se or se in (float("inf"), float("-inf")):
            problems.append(
                f"{dial}: standard_error is {se!r}, which is not a positive "
                "finite number"
            )
        else:
            same = sorted({v for v in (entry.get("presets") or {}).values()
                           if isinstance(v, (int, float)) and abs(v) == se})
            if same:
                problems.append(
                    f"{dial}: standard_error {se} is EXACTLY a shipped value "
                    f"{same}. That is the point estimate pasted into the bar "
                    "field, and it claims the coefficient is one sigma from "
                    "zero. Record the bar the estimator produced, or record "
                    "the residual that was actually measured and say which."
                )
            # A BAR BELONGS TO ONE ESTIMATE, and when the entry lists more
            # than one shipped value the bar does not say which. That is
            # how `market_vol_alpha` shipped the symmetric fit's 0.0093
            # (the bar for 0.1059, a value in no preset) beside the GJR
            # value 0.0066: two values in `presets`, one bar, and nothing
            # tying the bar to either. So an entry with more than one
            # distinct shipped value must name the `estimate` its bar
            # qualifies, and that estimate must be one of the values that
            # ship. A bar for a value nobody ships is a bar for a
            # different measurement.
            shipped = {v for v in (entry.get("presets") or {}).values()
                       if isinstance(v, (int, float)) and not isinstance(v, bool)}
            if len(shipped) > 1:
                est = entry.get("estimate")
                if not isinstance(est, (int, float)) or isinstance(est, bool):
                    problems.append(
                        f"{dial}: standard_error {se} sits beside "
                        f"{len(shipped)} distinct shipped values and the entry "
                        "does not say which one it is the bar for. Add "
                        "`estimate`, the value the estimator produced."
                    )
                elif est not in shipped:
                    problems.append(
                        f"{dial}: `estimate` {est} is in no shipped preset "
                        f"({sorted(shipped)}), so standard_error {se} is the "
                        "bar for a measurement this entry does not ship."
                    )

    solve = entry.get("solve")
    if solve is not None:
        if not isinstance(solve, dict) or "tolerance" not in solve or "met" not in solve:
            problems.append(
                f"{dial}: a solve records its tolerance and whether it was met"
            )
        elif solve.get("met") is not True:
            problems.append(
                f"{dial}: the solve behind this value did not meet its "
                f"tolerance ({solve.get('tolerance')!r}), so there is no "
                "converged value to record. A last iterate under a name that "
                "asserts convergence is the defect this rule exists for: "
                "remove the entry rather than shipping the iterate"
            )

    presets = entry.get("presets")
    if isinstance(presets, dict):
        for preset in presets:
            if preset not in REQUIRED_PRESETS:
                problems.append(
                    f"{dial}: entry names preset {preset!r}, which is not in "
                    f"REQUIRED_PRESETS {list(REQUIRED_PRESETS)}"
                )
    return problems


def audit() -> dict[str, Any]:
    """The state of the table against what the presets actually ship.

    `missing` are dials with no entry and no place in `UNPROVENANCED`;
    `stale_unprovenanced` are names listed there that no longer need one;
    `invalid` are entries that fail the schema; `mismatched` are entries
    whose recorded value is not what the preset ships, which is exactly how
    a record goes stale when a dial moves under it; `in_both` are
    dials claiming an entry and an admitted gap at once, which the union
    above cannot see; `post_baseline` are faults in the declared list
    itself; `unclassified` are settable dials
    in no bucket of the partition at all, which is what a newly added dial
    looks like before anyone has decided about it.
    """
    base = _dict(BASELINE)
    moved = moved_dials()
    required = required_dials()
    covered = set(DIAL_PROVENANCE) | set(UNPROVENANCED)

    # THE UNION IS WHERE A DOUBLE BOOKING HIDES, and it hid one until an
    # audit read the record against the table rather than either alone.
    # `missing` is computed from this union, so a dial listed in BOTH
    # sets is counted once here and twice in the two lengths `report()`
    # prints. On 2026-09-15 that dial was `vix_mean_reversion`: 45 entries
    # plus 69 declared names, 113 dials in scope, union 113. Every
    # completeness assertion balanced, `check()` was green, and the table
    # was asserting two contradictory things about one dial.
    #
    # The two sets answer opposite questions -- "where did this value come
    # from" and "nobody has said" -- so a name in both is not a redundancy
    # to be tidied, it is a claim the table is making against itself. It is
    # refused BY NAME rather than left to arithmetic, because the
    # arithmetic is what could not see it: a union has no arity. The suite
    # pins this in `test_a_dial_cannot_be_both_provenanced_and_declared_
    # unprovenanced`, and the older "in both" test next to it is about
    # `MOVED` and `OUT_OF_SCOPE`, a different pair, which is exactly why it
    # never fired here.
    in_both = [
        f"{dial}: carries a DIAL_PROVENANCE entry AND is declared in "
        "UNPROVENANCED. Those are opposite claims about the same dial, and "
        "the union `missing` is computed from cannot see the second one. "
        "Decide which it is: an entry (`undetermined` is a passing kind and "
        "costs no derivation) or an admitted gap"
        for dial in sorted(set(DIAL_PROVENANCE) & set(UNPROVENANCED))
    ]

    post_baseline: list[str] = []
    for dial in sorted(POST_BASELINE):
        if dial not in base:
            post_baseline.append(
                f"{dial}: named in POST_BASELINE and is not a dial of "
                f"{BASELINE}")
        elif dial in moved:
            post_baseline.append(
                f"{dial}: named in POST_BASELINE, and "
                f"{', '.join(sorted(moved[dial]))} moves it off {BASELINE}. "
                "It is already in scope under the difference rule, and "
                "declaring it here as well hides that somebody chose it")

    for dial, presets in sorted(RETURNED_TO_BASELINE.items()):
        if dial not in moved:
            post_baseline.append(
                f"{dial}: named in RETURNED_TO_BASELINE and no required "
                f"preset moves it off {BASELINE}, so there is nothing to "
                "return from")
            continue
        for preset in sorted(presets):
            if preset not in REQUIRED_PRESETS:
                post_baseline.append(
                    f"{dial}: RETURNED_TO_BASELINE names {preset}, which is "
                    f"not in REQUIRED_PRESETS {list(REQUIRED_PRESETS)}")
            elif preset in moved[dial]:
                post_baseline.append(
                    f"{dial}: RETURNED_TO_BASELINE names {preset}, and "
                    f"{preset} ships {moved[dial][preset]!r}, not the "
                    f"{BASELINE} value {base[dial]!r}. A return that is not "
                    "a return hides a move")

    part = partition()
    post_baseline.extend(part["faults"])
    post_baseline.extend(part["overlapping"])

    invalid: list[str] = []
    for dial, entry in sorted(DIAL_PROVENANCE.items()):
        invalid.extend(validate_entry(dial, entry))

    mismatched: list[str] = []
    for dial, entry in sorted(DIAL_PROVENANCE.items()):
        if dial not in required:
            mismatched.append(
                f"{dial}: has provenance but is not in scope -- no required "
                f"preset moves it off {BASELINE}, and it is not named in "
                "POST_BASELINE"
            )
            continue
        for preset, value in (entry.get("presets") or {}).items():
            shipped = required[dial].get(preset)
            if shipped is None:
                mismatched.append(
                    f"{dial}: entry claims {preset} sets it, and {preset} "
                    f"leaves it at the {BASELINE} value")
            elif shipped != value:
                mismatched.append(
                    f"{dial}: entry records {value!r} for {preset}, which "
                    f"ships {shipped!r}")

    return {
        "required": sorted(required),
        "moved": sorted(moved),
        "post_baseline_in_scope": sorted(set(required) - set(moved)),
        "post_baseline": post_baseline,
        "unclassified": part["unclassified"],
        "out_of_scope": part["out_of_scope"],
        "surface": part["surface"],
        "provenanced": sorted(DIAL_PROVENANCE),
        "missing": sorted(set(required) - covered),
        "unprovenanced": sorted(set(required) & set(UNPROVENANCED)),
        "in_both": in_both,
        "stale_unprovenanced": sorted(set(UNPROVENANCED) - set(required)),
        "invalid": invalid,
        "mismatched": mismatched,
        "by_kind": {
            kind: sorted(d for d, e in DIAL_PROVENANCE.items()
                         if e.get("kind") == kind)
            for kind in KINDS
        },
    }


def report() -> str:
    """The audit as a table, for a human deciding what to derive next."""
    a = audit()
    lines = [
        f"{a['surface']} settable dials, partitioned",
        f"  {len(a['out_of_scope'])} out of scope, each with its reason",
        f"  {len(a['unclassified'])} unclassified",
        f"{len(a['required'])} dials in scope for "
        f"{', '.join(REQUIRED_PRESETS)}",
        f"  {len(a['moved'])} moved off {BASELINE}",
        f"  {len(a['post_baseline_in_scope'])} in scope because "
        f"{BASELINE} predates them",
        f"  {len(a['provenanced'])} with provenance "
        + ", ".join(f"{k} {len(v)}" for k, v in a["by_kind"].items()),
        f"  {len(a['unprovenanced'])} declared unprovenanced",
        f"  {len(a['missing'])} with neither",
    ]
    for label in ("missing", "invalid", "mismatched", "in_both",
                  "stale_unprovenanced", "post_baseline", "unclassified"):
        for item in a[label]:
            lines.append(f"  {label.upper()}: {item}")
    return "\n".join(lines)


def check() -> None:
    """Raise unless the table describes what the presets actually ship."""
    a = audit()
    faults = (
        [f"no provenance and not declared unprovenanced: {d}" for d in a["missing"]]
        + a["invalid"] + a["mismatched"] + a["in_both"] + a["post_baseline"]
        + [f"settable and in no bucket of the partition -- decide whether it "
           f"is a choice needing provenance or record why it is not: {d}"
           for d in a["unclassified"]]
        + [f"declared unprovenanced but not in scope for any required "
           f"preset: {d}" for d in a["stale_unprovenanced"]]
    )
    if faults:
        raise ValidationError(
            "dial provenance does not describe the shipped presets:\n  "
            + "\n  ".join(faults))
