"""The Atlas survey: every settable parameter, measured, not searched.

Six calibration searches were rejected in two days, and the mechanical
pattern is now understood: a scalar objective picks a trade for you and
hides it, so the optimiser sells whatever the objective cannot see. Every
one of those searches was a flashlight in an unsurveyed room. This driver
runs the survey -- `tradefloor.atlas` -- over the whole settable surface at
both certified horizons plus the two scenario gates, so the next search
direction is read off a map instead of guessed.

What it measures, per sampled vector:

- the ten-statistic realism panel at 252 days AND at 504 days, six seeds
  each under common random numbers (same seed list for every vector, so a
  cross-vector difference at a fixed seed is a parameter effect);
- `loss_252` / `loss_504` / `loss` via `tradefloor.loss.dual_horizon_loss`,
  which scores each horizon against ITS OWN bands and seed sds
  (`REAL_MARKETS`+`SEED_SD` at 252, `REAL_MARKETS_504`+`SEED_SD_504` at
  504). Pairing one horizon's measurement with the other's ruler is a
  mistake this project made three separate times; the loss function is
  used precisely because it cannot make it;
- the two scenario gates -- `shock_ratio_median` and `vol_lever` (plus
  `corr_blend`, free from the same rows) -- through the same `_held_job` /
  `_shock_job` workers `scenario_response.measure_vector` runs, aggregated
  by the same `scenario_response.aggregate`, so the numbers cannot drift
  from the published instrument's.

Six seeds is a SCREENING resolution and every artifact this writes says
so: on the shipped preset, eight of ten panel statistics have their
across-seed p10-p90 range crossing a band edge, so medians at six seeds
rank and describe -- they do not certify. Thirty seeds, never three (nor
six), for verdicts.

# Which parameters, and over what ranges

All 54. The survey exists because nobody has measured which parameters
matter; pre-selecting the ones that "obviously" do would bake the guess
this tool replaces into the tool itself, and under Latin hypercube
sampling extra axes cost nothing per point.

Ranges are the design decision, and they are all in this file, each with
its reason. The defaults follow the calibration convention (`calibrate.
calibration_box`: ~[1/4x, 4x] around pt-v3, intersected with hard
ranges), with three classes of deliberate exception:

- **The 19 parameters shipped inert at 0.0** have no multiplicative box
  (`tradefloor.atlas` refuses to invent one) and get explicit ranges in
  `ZERO_SHIPPED_RANGES`, each justified in place.
- **The crisis dials get ranges far past the convention.** The most
  recent 96-core search found nothing because the [1/4x, 4x] box capped
  `crisis_blend_ramp` at 5.6 while the best known value is 6.0 -- outside
  it. Its surveyed range reaches 50, where the mechanism is effectively
  off (endogenous VIX tops out near 26.6, so a 50-point ramp above the
  25.5 threshold never gets past a few percent of the blend), so the map
  spans saturating-to-disabled and can show whether there is an interior
  optimum. `crisis_blend_cap` spans its whole (0, 1) hard range.
- **The two variance processes are sampled in (persistence, share)
  coordinates**, not raw alpha/beta: pt-v3's market-factor persistence
  (0.98906) sits exactly at the identifiability cap, so independent boxes
  around raw `market_vol_alpha` and `market_vol_beta` that contain the
  preset put roughly half their joint mass across the stationarity line
  -- measured on a candidate plan, not estimated -- and every rejection
  dents the Latin stratification the sample's value rests on. Persistence
  is also the quantity every finding about these processes is stated in
  (half-lives, the persistence cap), so the map answers in the vocabulary
  the decisions use. `vector_to_params` is the (pure, invertible)
  translation; the stationarity gate `instrumentlib.feasibility_violation`
  still runs on every translated vector, and a violation is recorded as
  that vector's result rather than measured -- a sweep once ran two
  non-stationary vectors and reported the best as the day's result.

# Running it

    python atlas_survey.py plan                       # inspect, cost, gate
    python atlas_survey.py run --out results/atlas-2026-08 --workers 96
    python atlas_survey.py collect --out results/atlas-2026-08

`run` is resumable and streams: every finished task is appended to
`tasks.jsonl` and fsynced BEFORE progress is printed (persist before you
print -- two result files were lost to a dead-man switch firing before
collection). Kill it anywhere; re-running resumes ONLY under the same
plan fingerprint -- a changed configuration is refused, and so are rows
whose `meta.json` is missing, because rows are keyed by plan index and
must never outlive the plan that names them. A failed task records its
failure with a kind: a model refusal is deterministic and final, while an
infrastructure failure (OOM, dead worker) is re-runnable with
`--retry-errors` -- left final, those cluster in the expensive corners
and quietly bias the marginals against a region. `collect` builds a
usable `atlas-survey.json` + `atlas-report.txt` from whatever is on disk,
so the survey is readable mid-flight. Progress lines are timestamped;
silence longer than a few task-lengths IS the hang indicator.

Cost, measured (one M-series laptop core, 2026-08-24): panel-252 ~10s,
panel-504 ~20s, held-VIX ~2.5s, shock ~0.3s; about 4.2 core-minutes per
vector, so 4,000 vectors is ~280 core-hours -- roughly 3 hours on the
96-core box (inferred from the laptop measurement, not measured there).

Seeds are the first six TRAINING seeds (101-106). The published seeds
(1-6) stay out: they are held out of every search, and although Atlas is
not a search, its map will steer searches. Reading the held-out seeds into
it would quietly spend their independence.
"""

from __future__ import annotations

import argparse
import hashlib
import dataclasses
import json
import math
import os
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import instrumentlib as lib               # noqa: E402
import scenario_response as sr            # noqa: E402
from calibrate import calibration_box     # noqa: E402

import tradefloor                            # noqa: E402
from tradefloor import atlas                 # noqa: E402
from tradefloor.facts import REAL_MARKETS, aggregate_panels  # noqa: E402

#: Measured by `facts.measure`, judged by nothing yet, recorded per horizon
#: as `<stat>_<days>` beside the thirteen.
DIAGNOSTIC_STATS = ("corr_persistence_acf1",)
from tradefloor.loss import dual_horizon_loss  # noqa: E402

#: Ranges centred here. The vectors themselves set every parameter, so the
#: pt-v1 base inside `instrumentlib.evaluate_panel` and the scenario jobs
#: is fully overridden -- calibration trap #1 ("the search builds from
#: pt-v1") cannot bite a survey that leaves nothing to the base.
BASE_PRESET = "pt-v3"
#: A restriction of the survey to named axes, or None for all of them. Set
#: from `--only`. Every parameter NOT surveyed is pinned at BASE_PRESET's
#: value inside each vector, so a task still sets every parameter and the
#: pt-v1 base inside `instrumentlib.evaluate_panel` never shows through
#: (calibration trap #1). Added 2026-08-25 for the §62 sector surface on the
#: pt-v6 base.
ONLY: tuple[str, ...] | None = None

#: Screening seeds: the first six TRAINING seeds. See the module header
#: for why the published held-out seeds are not used.
SCREEN_SEEDS = lib.TRAIN_SEEDS[:6]

HORIZONS = (252, 504)
DEFAULT_SAMPLES = 4000
DEFAULT_PLAN_SEED = atlas.DEFAULT_SEED

#: Explicit ranges for the 19 parameters shipped at exactly 0.0. Each is a
#: modelling decision, made here ON PURPOSE rather than defaulted --
#: `atlas.axes_for` refuses to invent a box around zero because the choice
#: decides what the map can see. Sources: the perturbation table in
#: `tests/test_model_params.py` (values proven to move the market),
#: `instrumentlib.PARAM_SPECS` hard ranges, and the mechanism's own units.
ZERO_SHIPPED_RANGES: dict[str, tuple[float, float]] = {
    # The down-transmission wire and its lagged twin (rounds 108-119).
    # pt-v16 folds the contemporaneous wire at 0.025; the campaign screened
    # both to 0.04 and the mechanism reads as a per-tick transmission
    # multiplier, so 0.1 is far past anything measured useful and bounds
    # the box the way ramp=50 does above: strong-to-implausible.
    "market_beta_down_asym": (0.0, 0.1),
    "market_beta_down_asym_lag": (0.0, 0.1),
    # A SWITCH over the two admissible values, for the reason the box gives:
    # the lagged wire's condition is sampled at the open or sampled live and
    # the interior has no reading. Stops at 1.0; the sign control at 2.0 is a
    # diagnostic arm, not a point of the search surface.
    "market_beta_down_asym_lag_live": (0.0, 1.0),
    # The variance-neutral down-tick reallocation (the project's unpublished
    # design notes): the idiosyncratic shock is suppressed by `1 - c`
    # on a down tick of the factor and inflated by `sqrt(2 - (1 - c)^2)` on
    # an up tick, which holds the unconditional variance exactly and raises
    # the factor's share where `corr_asymmetry` looks.
    #
    # The box runs from the shipped 0.0 -- the mechanism off, and the arm
    # every falsifier is read against -- to 0.5, which is
    # strong-to-implausible in the sense the entries above use rather than a
    # convention. At 0.5 a down tick carries a QUARTER of its idiosyncratic
    # variance and an up tick 1.75 times it, which at the candidate's
    # unconditional pairwise correlation of 0.322 is a tick-level
    # conditional correlation of 0.65 down against 0.21 up: a gap of 0.44
    # where the tape's DAY-level gap is 0.08. The registered response curve
    # stops at 0.20 and the prediction solves near 0.15, so the box holds
    # the useful region several times over.
    "market_idio_down_suppress": (0.0, 0.5),
    # How far the market factor's shock share rotates with its own variance
    # excursion. The top is not a convention: `alpha_beta_at` clamps the
    # rotation at the value holding the GJR fourth-moment coefficient at
    # 0.999, so past the point where the clamp binds on a typical excursion
    # the dial buys nothing and the map would be flat there by
    # construction. The `alphax2` box measured 0.0 to 0.40 and found the
    # response flat across the whole of it, so 0.5 is already past
    # strong-to-implausible and the box spans a refuted mechanism end to
    # end.
    "market_vol_alpha_excursion": (0.0, 0.5),
    # The slow variance LEVEL's two dials. Both are bounded by the tape
    # rather than by convention (a fit to the S&P 500 tape in the project's
    # unpublished design notes): the derived pair is persistence
    # 0.9977 [0.9945, 0.9992] and sigma 0.047 [0.035, 0.064].
    #
    # The persistence box has to CONTAIN the shipped 0.0 -- every range here
    # does, and the survey refuses one that does not, because a map that
    # cannot see the model you are running is a map of somewhere else. So it
    # runs from 0.0, a white-noise level with no memory at all, to 0.9995,
    # a half-life of 1,386 sessions, which is five and a half years and past
    # the point where the tape can tell a level from a drift. The top is
    # deliberately short of 1.0: at 1.0 there is no stationary dispersion to
    # normalise against and the level is a random walk, which is a different
    # model rather than a further setting. The useful region is the top
    # thousandth -- the derived value is 0.9977 -- and a uniform box over
    # the whole interval will spend most of its samples where the level
    # reverts faster than the component it sits under. That is a real cost
    # and it is the price of a range that includes the shipped value; the
    # alternative is a box the survey would refuse.
    "market_vol_level_persistence": (0.0, 0.9995),
    # The sigma box spans zero -- the mechanism off, and the control arm --
    # to 0.15, which at the derived persistence is a stationary
    # `sd(log L)` of 2.2 and a two-sigma level swing of a factor of 80.
    # That is strong-to-implausible in the sense the entries above use: the
    # engine's clamps would be doing the modelling long before the top.
    "market_vol_level_sigma": (0.0, 0.15),
    # The VIX's own slow log-level: persistence up to the same ceiling, and
    # a sigma box from off to three times the derived 0.0256, which at
    # 0.9965 is a stationary sd of 0.9 in logs -- a two-sigma level swing
    # of a factor of six, past which the VIX ceiling does the modelling.
    "vix_level_persistence": (0.0, 0.9995),
    "vix_level_sigma": (0.0, 0.08),
    # The gain the VIX level's dispersion is divided by, so the spread the
    # tape reads on the OUTPUT is not put on the INPUT. 0.0 is off, the
    # shipped vector and the arm every reading is taken against. Above it
    # the loop's own algebra fixes the gain at 1 / (1 - h), with h the
    # held-VIX read-back exponent: 1.75 at the shipped
    # market_vol_vix_exponent and 2.47 at the 4.9 the crisis lever asks
    # for, so a gain is never below one. 6.0 is h = 0.83, past any exponent
    # anyone has proposed. The stretch between 0 and 1 multiplies the
    # dispersion instead of dividing it, which is the correction inverted
    # rather than a wider search; it is inside the box only because the box
    # has to contain the shipped 0.0, the same price
    # market_vol_level_persistence pays above.
    "vix_level_loop_gain": (0.0, 6.0),
    # The VIX's own slow reversion toward the identity's anchor. 0.0 is the
    # branch not taken and the shipped vector; DERIVED 0.046 as the kappa at
    # which the linearised loop's slow pole equals the tape's 0.9965 at
    # market_vol_vix_exponent 1.83 and vix_mean_reversion 0.27. The box stops
    # at 0.5, well under the invariant's own refusal at 1.0 (where the step
    # lands on the anchor every session) and above vix_mean_reversion itself,
    # so the survey can put more weight on the anchor than on the read-back
    # and see what that costs.
    "vix_anchor_reversion": (0.0, 0.5),
    # The anchor's share of the VIX's target, in logs. 0.0 is the branch not
    # taken; DERIVED 0.61 at market_vol_vix_exponent 4.0. The box stops at
    # 0.9, under the invariant's refusal at 1.0 where the VIX ignores the
    # index's variance altogether.
    "vix_anchor_weight": (0.0, 0.9),
    # The anchor's memory rate per session; 0.0 is the instantaneous form.
    "vix_anchor_memory": (0.0, 1.0),
    # Switches (0 shipped, 1 on): the US cycle table, Fed lift-off, PE buybacks.
    "cycle_us_calibration": (0.0, 1.0),
    "fed_liftoff_rule": (0.0, 1.0),
    "market_pe_buybacks": (0.0, 1.0),
    # The anchor's centre (log offset), the weight's level exponent and cap.
    "vix_anchor_centre": (0.0, 1.0),
    "vix_anchor_weight_level": (0.0, 2.0),
    "vix_anchor_weight_level_cap": (0.0, 4.0),
    "vix_anchor_weight_level_knee": (0.0, 1.0),
    "vix_anchor_weight_level_below": (0.0, 1.0),
    # The market variance target's exponent below the anchor; 0.0 reads the
    # one exponent on both sides. The box spans the square's neighbourhood
    # up to the crisis side's 4.9.
    "market_vol_vix_exponent_below": (0.0, 5.0),
    # Whether the level law's knee reads the slow regime level: a switch.
    "vix_anchor_weight_level_knee_fixed": (0.0, 1.0),
    # How fast an endogenous news event's move is priced (2026-09-23,
    # news-speed): the fast part's half-life in ticks, the post-news drift's
    # share and half-life, and the maker's re-quote on news (a switch). 0.0
    # is the straight line over the session; derived 0.6, 0.12, 42 and 1.0.
    "news_absorption_half_life": (0.0, 5.0),
    "news_absorption_drift_share": (0.0, 0.5),
    "news_absorption_drift_half_life": (0.0, 120.0),
    "news_quote_revision": (0.0, 1.0),
    # pt-v20's tape, closing cross, fair-value share, opening spread and
    # stop-ladder scale (validation/pt-v20/programme/ptv20-registration.md).
    "quote_model_weight": (0.0, 1.0),
    "closing_auction": (0.0, 1.0),
    "fair_value_news_share": (0.0, 1.0),
    "opening_mispricing_sigma": (0.0, 0.3),
    "opening_market_sigma": (0.0, 0.3),
    "fair_value_market_share": (0.0, 1.0),
    "treasury_2y_noise": (0.0, 0.1),
    "flight_to_quality_day": (0.0, 1.0),
    "corporate_yield_daily": (0.0, 1.0),
    "earnings_cycle_depth": (0.0, 0.6),
    "earnings_cycle_upside": (0.0, 0.3),
    "earnings_cycle_sigma": (0.0, 0.005),
    "earnings_anticipation_half_life": (0.0, 504.0),
    # Moves what the engine reports as the phase, never a price.
    "cycle_publication_lag": (0.0, 504.0),
    # Moves what the engine reports as GDP growth, never a price.
    "gdp_publication_lag": (0.0, 126.0),
    # Unemployment's partial adjustment, 0 to half a year.
    "unemployment_adjustment_half_life": (0.0, 126.0),
    # A switch: the fear/greed index reads the published phase and growth.
    "fear_greed_published_inputs": (0.0, 1.0),
    "macro_publication_repricing": (0.0, 1.0),
    # The agent-facing book (2026-09-24): read only on an agent's path.
    "book_depth_coefficient": (0.0, 2.0),
    "book_depth_exponent": (0.0, 1.0),
    "book_depth_reach": (0.0, 2.0),
    "book_depth_nesting": (0.0, 1.0),
    "book_shared": (0.0, 1.0),
    "book_refill_half_life": (0.0, 120.0),
    "book_resting": (0.0, 1.0),
    # A switch: a cohort's arrival order at the book is a seeded per-step
    # shuffle rather than label order.
    "book_arrival_shuffle": (0.0, 1.0),
    "fill_impact_coefficient": (0.0, 1.0),
    # The metaorder memory (sqrt-impact): read only on an agent's path, like
    # the book above. Y_M is capped by the book's own Y (0.75 on pt-v20);
    # the half-lives run from a quarter hour to a season of open ticks.
    "impact_memory_coefficient": (0.0, 0.75),
    "impact_memory_half_life": (0.0, 390.0),
    "impact_memory_slow_half_life": (0.0, 39000.0),
    "impact_memory_slow_weight": (0.0, 0.5),
    "impact_memory_crossover": (0.0, 0.01),
    # Switches (sim/r17-wash): a resting order against the memory's lean
    # refills it; a resting order crossed during the session trades at its
    # own limit.
    "impact_memory_refill": (0.0, 1.0),
    "book_cross_at_limit": (0.0, 1.0),
    # How much more volatile the crisis epicentre's names are than the other
    # sectors' at the same VIX. The top is 3.0, above the tape's largest
    # episode ratio (2.43, 2008-09) with room for one worse: five episodes is
    # the whole record, so a box that stopped at the largest seen would be
    # surveying the sample rather than the process. The bottom is 0.0 only
    # because the box has to contain the shipped value, the same price
    # `vix_level_loop_gain` pays above: 0.0 is the branch not taken, not a
    # small epicentre, and everything between it and 0.6052 is refused by
    # `ModelParams::invariants` as an epicentre whose own non-market parts
    # would carry a negative variance. The useful region starts at 1.0, an
    # epicentre no different from anywhere else. The top is inside the OTHER
    # refusal the redistributing solve has: the mechanism holds the roster's
    # mean non-market variance, so past 4.0307 it is every other name's
    # variance that would have to go negative, and 3.0 stops short of it.
    "crisis_epicentre_extra": (0.0, 3.0),
    # The market-side warm-up, in SESSIONS. Not a share and not a rate, so
    # its box comes off the thing it has to outlast rather than off a
    # convention: the warm-up converges geometrically at the SLOW variance
    # component's persistence, 0.9913, so the initial condition is down to
    # 0.012 of itself by session 504 and to 0.002 by 756. A box that ran
    # past about 700 would be surveying arithmetic that has stopped moving.
    # 1,008 is four years, twice the registered length, and holds the whole
    # of the useful region with the flat tail visible at the top -- which is
    # what a survey wants, because a dial whose map goes flat is a dial
    # whose value is bounded rather than free. The bottom is the shipped
    # 0.0, the mechanism off and the arm every falsifier is read against.
    "market_burn_in_sessions": (0.0, 1008.0),
    # A constant added to the VIX target, in points. Not a share, so its box
    # is drawn from the bias it exists to cancel rather than from the unit
    # interval: an asymmetric return gain leaves a standing POSITIVE
    # excursion on the target, worth 10.5 points of excursion and 7.34 of
    # level on the 2020 tape against a measured overshoot of 6.38. The
    # useful side is therefore negative and the top of the box is where the
    # correction is well past exact. -12 to +12 holds both figures with
    # headroom and keeps the sign symmetric, because which way the
    # asymmetry runs is a property of the run rather than of the model.
    "vix_target_offset": (-12.0, 12.0),
    # The SHARE of the first moment the contemporaneous wire injects that
    # is given back. Bounded by its own meaning rather than by a
    # convention: 0.0 is the wire as pt-v16 ships it, 1.0 returns the whole
    # of what it injects, and past 1.0 the dial would inject an upward
    # drift of its own, which is the defect inverted rather than a wider
    # search. So the box is the closed unit interval, and unlike the
    # entries around it there is no strong-to-implausible top to choose:
    # the top is where the correction is exact.
    "market_beta_down_asym_recentre": (0.0, 1.0),
    # The same share for the lagged wire's multiple of the tilt. Its top is
    # where the correction is exact, as for the entry above.
    "market_beta_down_asym_lag_recentre": (0.0, 1.0),
    # A switch: which part of a market shock the market share takes.
    "fair_value_market_linear": (0.0, 1.0),
    # A multiple of the market factor's base sigma; 1 to 3 is where the
    # market's daily sigma spends most of its time (median 0.78, 99th
    # percentile 4.9 on pt-v20).
    "fair_value_market_vol_cap": (0.0, 4.0),
    # A share of what the ceiling takes off the market's permanent share: 0
    # is the ceiling as it stood, 1 no ceiling.
    "fair_value_market_excess_share": (0.0, 1.0),
    # Log discount per log VIX above the knee; 0.3 takes a VIX of 80 to
    # about a quarter off fair value, past any measured feedback.
    "fair_value_vix_discount": (0.0, 0.3),
    # Sessions; 0 reads the VIX as it stands, 63 is a quarter's smoothing.
    "fair_value_vix_half_life": (0.0, 63.0),
    # Sessions the discount is given back at; 0 is the build's half-life.
    # 252 is a year's fear premium after the VIX has gone.
    "fair_value_vix_release_half_life": (0.0, 252.0),
    # Log units below the roster's mean fair-value level; 0 is no knee, and a
    # knee under 2 reaches ordinary names within a few years.
    "fair_value_relative_knee": (0.0, 6.0),
    # Sessions; read only with the knee set. 504 to 2520 is two to ten years.
    "fair_value_relative_half_life": (0.0, 2520.0),
    # Read only on a session a caller pinned a macro field: a switch that
    # holds a pinned field through the close, the share of a pinned VIX
    # priced the moment it is published, and the most of the session's
    # market variance that priced move may take.
    "macro_pins_hold": (0.0, 1.0),
    "pinned_vix_feedback": (0.0, 1.0),
    "pinned_vix_variance_share": (0.0, 1.0),
    # A pinned VIX's calm line: the VIX level it starts at (0 is none; 25
    # is well above the real median of 17.6), its slope as a share of the
    # knee's, and the switch that holds a pin's priced share.
    "pinned_vix_calm_knee": (0.0, 25.0),
    "pinned_vix_calm_share": (0.0, 1.0),
    "pinned_vix_priced_cap": (0.0, 1.0),
    # An annual buyback yield: 0.0 is no ceiling, and 0.3 is past any real
    # name's (real ones run to a few per cent).
    "buyback_yield_cap": (0.0, 0.3),
    # The market's cycle nowcast: the probability a session's report names
    # the true phase. 0.0 prices the true phase, the shipped vector; 1.0 is
    # a report that is always right. The engine refuses (0, 0.2], where a
    # report carries nothing or points away from the truth, and the survey
    # records a draw there as the model's refusal: the price of a box that
    # has to contain the shipped 0.0, as market_vol_level_persistence pays.
    "cycle_nowcast_accuracy": (0.0, 1.0),
    # The share of the spread's cycle multiplier replaced by its occupancy
    # mean: its whole meaning, from the table as it stood to none of it.
    "corporate_spread_cycle": (0.0, 1.0),
    # The r13 macro-clock dials. The share of the anticipated level's
    # expected drift the valuation leaves out: its whole meaning.
    "earnings_anticipation_drift_share": (0.0, 1.0),
    # D's half-life in sessions; 0.0 reads 1260, so the box runs from the
    # shipped 0.0 through a quarter to five years.
    "earnings_anticipation_drift_half_life": (0.0, 1260.0),
    # A growth rate in per cent a year; 0.0 is off. The box stops at 3,
    # where the cut would fire at about trend growth; below zero it waits
    # for output to fall, the ladder's own timing, so the box leaves it out.
    "fed_growth_cut": (0.0, 3.0),
    # A switch: a drawn publication lag for each turn.
    "cycle_publication_lag_draw": (0.0, 1.0),
    # A switch: 0.0 is the term that stood, 1.0 accrues the share count.
    "buyback_accrual": (0.0, 1.0),
    # The rate indices' close re-mark and live mark (r13): switches, whole
    # meaning. The engine refuses the live mark without the re-mark, and the
    # survey records a draw there as the model's refusal.
    "rate_close_remark": (0.0, 1.0),
    "rate_intraday_live": (0.0, 1.0),
    # What derivatives read (pt-v22 phase 1): two switches and the forecast's
    # horizon in sessions, none of which moves a price, so a survey draw on
    # them reads the market it would read without them.
    "index_level_listed": (0.0, 1.0),
    "vix_intraday_live": (0.0, 1.0),
    "forecast_horizon_sessions": (0.0, 252.0),
    # The forecast's derived dials, read only with the horizon set: the log
    # VIX's spread about the forecast (about 0.3 on pt-v21's histories), its
    # half-life and its skewness (about 0.8), and the policy path's three
    # projection shares.
    "forecast_vix_dispersion": (0.0, 0.6),
    "forecast_vix_dispersion_half_life": (0.0, 126.0),
    "forecast_vix_dispersion_skew": (0.0, 0.99),
    # The slow level's nowcast: its gain, its average's half-life and centre.
    "forecast_vix_level_nowcast": (0.0, 1.0),
    "forecast_vix_level_nowcast_half_life": (0.0, 504.0),
    "forecast_vix_level_nowcast_centre": (0.0, 3.5),
    "forecast_policy_shadow_discount": (0.0, 0.5),
    "forecast_policy_persistence": (0.0, 0.9),
    "forecast_policy_reversion": (0.0, 0.3),
    # The index futures and their night session (pt-v22 phase 1): a switch,
    # the basis noise's sd (index basis points) and close-to-close
    # persistence, and the night's steps. None of them moves a stock price.
    "futures_index_listed": (0.0, 1.0),
    "basis_sd": (0.0, 10.0),
    "basis_persistence": (0.0, 0.9),
    "basis_night_share": (0.0, 1.0),
    "night_session_steps": (0.0, 30.0),
    "futures_impact_memory": (0.0, 1.0),
    "futures_impact_memory_half_life": (0.0, 3900.0),
    # The VIX futures (pt-v22 phase 1): a switch and the intraday loading's
    # share and half-lives (sessions). None of them moves a stock price.
    "futures_vix_listed": (0.0, 1.0),
    "futures_vix_live_fast_share": (0.0, 1.0),
    "futures_vix_live_fast_half_life": (0.0, 10.0),
    "futures_vix_live_slow_half_life": (0.0, 120.0),
    # The premium's slope moved toward its measured time-series response: a share.
    "futures_vix_premium_response": (0.0, 1.0),
    # The rate futures (pt-v22 phase 1): a switch. It moves no stock price.
    "futures_rates_listed": (0.0, 1.0),
    "rate_premium_per_fixing": (0.0, 1.0),
    # The oil futures (pt-v22 phase 1): a switch. It moves no stock price.
    "futures_oil_listed": (0.0, 1.0),
    # The contracts' margin (pt-v22 phase 1): its coverage and tail allowance.
    "margin_scan_coverage": (0.0, 0.995),
    "margin_scan_tail": (0.0, 2.0),
    "margin_scan_option_tail": (0.0, 2.0),
    "margin_option_minimum": (0.0, 10.0),
    "margin_option_scan_range": (0.0, 1.0),
    "margin_pretrade_check": (0.0, 1.0),
    "margin_liquidation_worked": (0.0, 1.0),
    "margin_deficit_liquidates": (0.0, 1.0),
    # C4a round 2's two switches (2026-11-04): 0 or 1, refused anywhere else,
    # so the range is the switch itself.
    "maker_ladder_tick_spacing": (0.0, 1.0),
    # v23 round 1's fix 1 (a switch) and fix 2 (the quote's VIX slope; 0 is
    # the shipped 1/30, 1/15 doubles it).
    "market_ladder_tick_spacing": (0.0, 1.0),
    "quote_spread_vix_slope": (0.0, 0.0667),
    # Lift-off from the zero bound (v23 step 10's leg 3): 0 is the shipped
    # 1.0 point over target; the two US lift-offs' mean gap is -0.21.
    "fed_liftoff_gap": (-1.0, 1.0),
    # The bound's compression tapers as lift-off nears (v23 round 4): 0 is the
    # compression whole; the 2013-14 taper ran from +1.85 to +0.93 points over
    # CBO's natural rate. The end is read only with the start set.
    "treasury_zlb_taper_start": (0.5, 3.0),
    "treasury_zlb_taper_end": (-1.0, 1.5),
    "volume_idio_scale_on_vol": (0.0, 1.0),
    # The index options, their surface and their dealer (pt-v22 phase 2):
    # two switches, the surface's skew, curvature, term premia and earnings
    # weight, and the dealer's half-spread. None of them moves a stock price.
    "surface_ssvi": (0.0, 1.0),
    "options_index_listed": (0.0, 1.0),
    "surface_skew_physical": (-2.0, 0.0),
    "surface_skew_physical_slope": (-1.0, 1.0),
    "surface_skew_premium": (-2.0, 0.0),
    "surface_skew_premium_slope": (0.0, 2.0),
    "surface_skew_noise_sd": (0.0, 2.0),
    "surface_skew_noise_half_life": (0.0, 500.0),
    "surface_curvature": (0.0, 1.5),
    "surface_index_curvature": (0.0, 1.5),
    "surface_index_tenor_exponent": (0.0, 0.9),
    "surface_index_tenor_strip": (0.0, 1.0),
    "surface_index_vertex": (0.0, 1.0),
    "surface_curvature_exponent": (0.0, 0.5),
    "surface_term_premium_short": (-0.3, 0.3),
    "surface_term_premium_long": (-0.3, 0.3),
    "surface_earnings_weight": (0.0, 2.0),
    "option_dealer_spread": (0.0, 0.02),
    "options_index_forward_from_future": (0.0, 1.0),
    # The single-name options (pt-v22 phase 3): a switch, the single-name
    # volatility premium and the names' share of the index skew. None of
    # them moves a stock price.
    "options_names_listed": (0.0, 1.0),
    "surface_name_premium": (0.0, 0.25),
    "surface_name_skew": (0.0, 1.0),
    # The options' position limit, in multiples of the dealer's displayed
    # depth: it refuses orders and moves no stock price.
    "option_position_limit": (0.0, 5.0),
    "option_name_inventory_slope": (0.0, 0.01),
    "option_name_inventory_half_life": (0.0, 252.0),
    "option_name_spread_otm": (0.0, 5.0),
    "option_name_spread_itm": (0.0, 5.0),
    "option_name_spread_tenor_exponent": (-1.0, 1.0),
    "surface_name_earnings_premium": (0.0, 5.0),
    "surface_name_term_slope": (-1.0, 1.0),
    # The central bank's stress cut, points per step: 0.5 is a half-point
    # step, two steps a point, which is 2001's and 2008's emergency size.
    "fed_stress_cut": (0.0, 0.5),
    # A scale on each sector's dividend payout; 0.0 is no dividend, 1.0 is
    # the sector payouts as measured, and 2.0 doubles them (each name's
    # payout is capped at the whole of its earnings).
    "dividend_payout_share": (0.0, 2.0),
    # A switch: 1 reads buyback_payout_share as the total payout, so a
    # dividend substitutes for buybacks.
    "dividend_buyback_substitution": (0.0, 1.0),
    # The return memory's gain in log variance per unit of memory. At 4 on
    # a 10-session half-life the index's leverage sum reaches the tape's
    # and its crash rate is two and a half times it (crash-vol-state
    # design), so 5 is past anything plausible.
    "market_vol_leverage": (0.0, 5.0),
    # Sessions; 126 is half a year (Bouchaud, Matacz and Potters 2001 put
    # the index kernel near 10 to 20 sessions). 0 is the shipped value, so
    # the box starts there; a gain drawn with it is recorded infeasible.
    "market_vol_leverage_half_life": (0.0, 126.0),
    # A share: 0 counts up and down days alike, 1 counts falls only.
    "market_vol_leverage_down": (0.0, 1.0),
    # The fast return memory: off to twice a gain that gives the S&P 500's
    # first-week asymmetry; half-life off to a month.
    "market_vol_leverage_fast": (0.0, 6.0),
    "market_vol_leverage_fast_half_life": (0.0, 21.0),
    # A share: 0 counts falls and rises alike, 1 counts rises only.
    "market_vol_leverage_fast_up": (0.0, 1.0),
    # The power on the day's own sd the memory counts a day in: 0 the
    # baseline sd (as shipped), 1 the day's z-score.
    "market_vol_leverage_standardise": (0.0, 1.0),
    # The power of the roster's cap-weighted beta each name's beta is divided
    # by at construction: 0 the instrument's beta (as shipped), 1 a roster
    # whose cap-weighted beta is exactly one.
    "market_beta_normalise": (0.0, 1.0),
    # Degrees of freedom of the day's market draw: 0 is a normal day (as
    # shipped); the S&P 500's GJR-t fit reads 6.9 (6.0 to 8.0), and 3 is
    # past any measured tail. A draw in (0, 3) is refused by the engine.
    "market_day_tail_df": (0.0, 30.0),
    # The share of the day's t scale the variance state reads.
    "market_day_tail_state_share": (0.0, 1.0),
    # The cycle's volatility ratio (bear-dynamics): 0 is off, and the real
    # recession-over-expansion index volatility runs 1.66 to 2.24 (S&P 500
    # by NBER month), so 3 is past any measured.
    "market_vol_cycle_ratio": (0.0, 3.0),
    # The expansion-side multiplier: 0 derives it from the phase shares,
    # and the design's arms ran 0.70 to 0.80; 1.5 is past any of them.
    "market_vol_cycle_expansion": (0.0, 1.5),
    # Sessions; 0 is instant, 126 half a year.
    "market_vol_cycle_half_life": (0.0, 126.0),
    # Powers in [0, 1], at or over one and under one.
    "market_vol_cycle_relative": (0.0, 1.0),
    "market_vol_cycle_relative_calm": (0.0, 1.0),
    # The power on the fair-value cap's ceiling, in [0, 1].
    "market_vol_cycle_cap_relative": (0.0, 1.0),
    # Switches: the multiplier is not applied on a session whose VIX, or
    # whose phase, a caller pinned (bearcycle).
    "market_vol_cycle_pin_neutral": (0.0, 1.0),
    "market_vol_cycle_pin_phase": (0.0, 1.0),
    # The trough's share of the contraction's excess given back, in [0, 1],
    # and the half-life the multiplier falls at, in sessions (0 is the one
    # half-life).
    "market_vol_cycle_trough_release": (0.0, 1.0),
    "market_vol_cycle_release_half_life": (0.0, 126.0),
    # The share of the contraction's excess the index's rally off its low
    # gives back, in [0, 1], and the rally, in log points, that completes
    # it: up to 40 per cent off the low. The box starts at 0, every
    # preset's value; a scale of 0 drawn with a release is refused and
    # recorded infeasible.
    "market_vol_cycle_recovery_release": (0.0, 1.0),
    "market_vol_cycle_recovery_scale": (0.0, 0.4),
    # The published VIX's stress premium: a gain per unit of the anchor
    # memory above the knee. 2 takes a memory 0.2 above the knee to about
    # the cap; the premium moves only the published quote.
    "vix_stress_premium": (0.0, 2.0),
    # A log deviation of the read-back's memory from the anchor's centre;
    # 1.5 is about 4.5 times the centre, past any calibrated arm's peak.
    "vix_stress_premium_knee": (0.0, 1.5),
    # The largest log premium of the quote over the state; 0.5 is 1.65x.
    "vix_stress_premium_cap": (0.0, 0.5),
    # The stress memory's own rate: off (the anchor's) to 0.1 a session,
    # about three times the pt-v22 law's 0.035 anchor rate.
    "vix_stress_premium_memory": (0.0, 0.1),
    # The undo form: a switch.
    "vix_stress_premium_undo": (0.0, 1.0),
    # The VIX's fear memory: the uptake up to half the excursion a session,
    # and the half-life from a week to a year of sessions.
    "vix_fear_uptake": (0.0, 0.5),
    "vix_fear_half_life": (0.0, 252.0),
    # The Fed put: pp of cut per unit of intermeeting log fall. 10 cuts a
    # point on a 10 per cent fall, over three times Cieslak and
    # Vissing-Jorgensen's 30bp.
    "fed_put_gain": (0.0, 10.0),
    # The intermeeting log fall the put ignores; 0.1 is a ten per cent fall.
    "fed_put_threshold": (0.0, 0.1),
    # The put stock's half-life in sessions; 252 is a year.
    "fed_put_half_life": (0.0, 252.0),
    # The VIX close that calls an intermeeting meeting; 0 is never, and
    # under about 25 it calls one every 21 sessions in a calm market.
    "fed_put_emergency_vix": (0.0, 90.0),
    # The share of the put the curve prices before the meeting.
    "treasury_put_pricing": (0.0, 1.0),
    # pp off the 10-year's term premium per VIX point above 20; 0.03 takes
    # 1.2 points off at a VIX of 60.
    "treasury_haven_gain": (0.0, 0.03),
    # Sessions after a stressed close with no rise; 126 is half a year.
    "fed_stress_hold": (0.0, 126.0),
    # The share of the market's forecast of the policy path the curve
    # prices, and that forecast's half-life in sessions.
    "treasury_path_pricing": (0.0, 2.0),
    "treasury_path_half_life": (0.0, 252.0),
    # The share of the policy rate's distance from neutral the 10-year
    # leaves out.
    "treasury_policy_damping": (0.0, 0.8),
    # The next meeting's expected change priced ahead of it; 1 prices the
    # whole of it by the meeting, 2 the next two as if the second repeated it.
    "policy_anticipation": (0.0, 3.0),
    # The share of that an expected cut takes; 0 prices rises only.
    "policy_anticipation_cut_share": (0.0, 1.0),
    # The share of the VIX slope out of the corporate spread's formula.
    "corporate_spread_vix_cut": (0.0, 1.0),
    # pp of spread (times the cycle multiplier) per unit of the index's log
    # fall below its slow average; 3 widens 0.9 points on a 30 per cent fall.
    "corporate_spread_equity_gain": (0.0, 3.0),
    # The slow average's half-life in sessions; 252 is a year.
    "corporate_spread_equity_half_life": (0.0, 504.0),
    # Monthly cycle hazard per unit of the index's log fall below its slow
    # average past the knee, in an expansion and at a peak; 10 adds 0.5 a
    # month on a fall 0.05 past the knee, about a transition in two months.
    "cycle_equity_hazard": (0.0, 10.0),
    # The log fall under which the hazard adds nothing; the gap reads about
    # 0.1 at the 20 per cent line of a bear on roster 111.
    "cycle_equity_hazard_knee": (0.0, 0.2),
    # The market's average added hazard, a month, where the economy runs
    # without one (the opening's law and the burn-in); 0.011 at a hazard of
    # 5 and a knee of 0.1 on R17T.
    "cycle_equity_hazard_opening": (0.0, 0.05),
    # Sessions of market lived before day zero on a copy; 252 leaves 0.11 of
    # the slow variance component's opening gap, 504 leaves 0.012.
    "market_prehistory_sessions": (0.0, 504.0),
    # A switch: the valuation state carried from the prehistory, or not.
    "market_prehistory_valuation": (0.0, 1.0),
    # The share of the put's unanswered fall carried to the next meeting,
    # and the leverage gap at which a meeting holds any rise.
    "fed_put_carry": (0.0, 1.0),
    "fed_drawdown_hold": (0.0, 0.3),
    # The SHARE of nominal output growth the valuation carries. Bounded by
    # its own meaning, as its neighbour above is: 0.0 is a valuation whose
    # earnings never move, 1.0 holds the earnings share of nominal output
    # constant, and past 1.0 earnings outgrow the economy every year, which
    # is an assertion about a quantity this model does not carry. So the box
    # is the closed unit interval and the top is where the claim stops.
    "earnings_nominal_growth": (0.0, 1.0),
    # Two levels rather than a range: 0.0 is the shipped clamped
    # multiplier and anything above it is the measured law, whose
    # exponents come from the literature rather than from a search. The
    # unit interval is the registry's shape, not a claim that 0.5 means
    # half a law.
    "order_flow_impact_law": (0.0, 1.0),
    # Two levels for the same reason: 0.0 divides by depth twice and 1.0
    # once, and nothing between them is a law anybody measured.
    "order_flow_depth_law": (0.0, 1.0),
    # Unemployment's anchor (issue #172). The pull is a monthly share of
    # the gap to the natural rate: 0.0 keeps the shipped 0.06, and past
    # 0.3 (a half-life under two months) the rate loses the persistence
    # UNRATE has. Okun's coefficient is annual: 0.0 is the shipped term,
    # and 1.0 is twice what Ball, Leigh and Loungani (2017) estimate for
    # the US. The natural rate with no long-term unemployment: 0.0 is the
    # shipped 4.0, and the box spans the CBO's NROU, 4.4 to 6.2 since 1949.
    "unemployment_natural_pull": (0.0, 0.3),
    "unemployment_okun_coefficient": (0.0, 1.0),
    "unemployment_natural_rate": (0.0, 6.0),
    # Oil's interior (issues #170 and #171). The inventory reversion is a
    # daily share: 0.01 is a half-life of 69 sessions, at which inventory
    # stays inside the dead zone and the channel goes quiet. The
    # pass-through is a multiple of the shipped 0.01 a dollar above 80,
    # applied both sides, and 2.0 is twice it.
    "oil_inventory_reversion": (0.0, 0.01),
    "oil_inflation_passthrough": (0.0, 2.0),
    "oil_mean_reversion": (0.0, 0.03),
    "oil_noise_sd": (0.0, 3.0),
    "oil_inventory_level_gain": (0.0, 100.0),
    # The convenience premium's elasticity to inventory: 4 is the grid's
    # steepest, a target 16 times higher at the floor of 25. Refused where
    # the draw puts oil_inventory_reversion at 0.
    "oil_convenience_yield": (0.0, 4.0),
    # Oil's long factor: double EIA's 0.018 a session at the top. The pull
    # is a share a session; 0.002 is a half-life of a year and a half.
    "oil_target_drift_sd": (0.0, 0.036),
    "oil_target_drift_reversion": (0.0, 0.002),
    # A switch, and the short factor's log sd: EIA's 0.017 a session, double
    # it at the top.
    "oil_pushes_in_target": (0.0, 1.0),
    "oil_noise_log_sd": (0.0, 0.034),
    # The oil curve's elasticity to the dollar as a level: EIA against FRED
    # gives 0.69 (daily) to 2.3 (broad dollar, 2006 on); 2.4 at the top.
    "oil_dollar_elasticity": (0.0, 2.4),
    # Inventory's daily noise: 0.35 matches EIA's deviation sd; the shipped
    # 0.5 at the top. The forecast's clamp is a switch.
    "oil_inventory_noise_sd": (0.0, 0.5),
    # The dollar's reversion: DTWEXM's AR(1) half-life of 729 sessions is
    # 0.00095; the shipped 0.02 at the top. Its noise: DTWEXM's 0.43 a
    # session at 100, double it at the top.
    "usd_mean_reversion": (0.0, 0.02),
    "usd_noise_sd": (0.0, 0.86),
    "usd_safe_haven_gain": (0.0, 0.1),
    # Oil's bounds: WTI deflated by CPIAUCSL, 1987 to 2024, at the model's
    # centre of 81 gives 16.4 and 279; the standing 35 and 150 inside. 0.0
    # is the standing value on both, and every box contains the base
    # preset's 0.0, as the floor's already did.
    "oil_price_floor": (0.0, 35.0),
    "oil_price_ceiling": (0.0, 300.0),
    "oil_forecast_clamp": (0.0, 1.0),
    "oil_forecast_opec_spread": (0.0, 1.0),
    "oil_forecast_cycle_growth": (0.0, 1.0),
    "oil_forecast_path_law": (0.0, 1.0),
    "oil_path_law_zero_return": (0.0, 1.0),
    "oil_path_law_belief_start": (0.0, 1.0),
    # Switches: the bank's and the curve's inflation, headline or core.
    "fed_core_inflation": (0.0, 1.0),
    "treasury_core_inflation": (0.0, 1.0),
    # The zero bound's pieces: off at the bottom, about twice the solved
    # values (design PR #9, zlb/SOLVE.md) at the top.
    "treasury_zlb_path": (0.0, 2.0),
    "treasury_zlb_haven_gain": (0.0, 0.1),
    # The Taylor rule's neutral real rate: off at the bottom, HLW's 1990-2025
    # high (3.9) at the top.
    "fed_neutral_real_rate": (0.0, 4.0),
    # Core inflation's trend: off to twice the CPILFESL fit's sd; persistence
    # off to 0.998.
    "core_trend_sd": (0.0, 0.34),
    # The expansion's inflation and rate hazards: off (the legacy 0.1) to
    # the legacy value itself.
    "cycle_inflation_hazard": (0.0, 0.1),
    # Two switches.
    "fed_eve_decision": (0.0, 1.0),
    "policy_guidance_signal_sd": (0.0, 100.0),
    "treasury_path_owed_excluded": (0.0, 1.0),
    # Credit's repricing lag, sessions.
    "corporate_spread_equity_lag": (0.0, 21.0),
    "corporate_spread_equity_lag_gain": (0.0, 2.0),
    # The market's next-session reversal: off to twice the S&P's lag-1 autocorrelation.
    "market_factor_reversal": (0.0, 0.16),
    "market_factor_reversal_vix_power": (0.0, 2.0),
    "market_factor_reversal_transient": (0.0, 1.0),
    # Two switches on the business cycle, off on every preset: the daily
    # transition probability that compounds to the monthly hazard (refused
    # unless the hazard is read per month), and the phase-entry growth
    # shock on the first session only. Any value but the two ends is
    # refused, so the interval is the pair of them.
    "cycle_hazard_compound": (0.0, 1.0),
    "phase_entry_shock_once": (0.0, 1.0),
    # A switch on the traded path, off on every preset: each tick's
    # settlement book keeps every agent's resting order instead of 32 a
    # side. Any value but the two ends is refused.
    "book_settle_every_order": (0.0, 1.0),
    # The share of company news released before the open.
    "news_preopen_share": (0.0, 1.0),
    # The share of session news released on the measured in-session profile.
    "news_session_release_share": (0.0, 1.0),
    # The share of the close's re-mark's growth the next open prices.
    "remark_growth_open_share": (0.0, 1.0),
    # The 10-year's repricing lag, sessions, and its term, points per unit gap.
    "treasury_equity_lag": (0.0, 63.0),
    "treasury_equity_lag_gain": (0.0, 4.0),
    # Credit's own state: off to twice addendum L's sd; half-life off to a year.
    "corporate_spread_noise_sd": (0.0, 0.05),
    # Every pin sets the variance: a switch.
    "pinned_vix_sets_variance": (0.0, 1.0),
    "pinned_vix_variance_map": (0.0, 4.0),
    "pinned_vix_return": (0.0, 0.05),
    "corporate_spread_noise_half_life": (0.0, 252.0),
    # The 10-year's own term premium: off to twice the measured sd; half-life
    # off to a year.
    "treasury_term_premium_sd": (0.0, 0.12),
    "treasury_term_premium_half_life": (0.0, 252.0),
    # The time-held fade: the onset a quantile of the model's own sojourn;
    # the fade a share; its half-lives off to two years.
    "market_vol_cycle_hold_onset": (0.0, 0.99),
    "fair_value_aggregate_jensen": (0.0, 1.0),
    "fair_value_aggregate_half_life": (0.0, 5040.0),
    "fair_value_aggregate_remark": (0.0, 1.0),
    "fair_value_aggregate_expected": (0.0, 1.0),
    "earnings_lookthrough_half_life": (0.0, 2520.0),
    "earnings_lookthrough_gain": (0.0, 1.0),
    "earnings_lookthrough_discount_half_life": (0.0, 25200.0),
    "market_vol_cycle_hold_fade": (0.0, 1.0),
    "market_vol_cycle_hold_half_life": (0.0, 504.0),
    "market_vol_vix_hold_half_life": (0.0, 504.0),
    "cycle_rate_hazard": (0.0, 0.1),
    "core_trend_persistence": (0.0, 0.998),
    # The 2-year's carry through a meeting: a share, so its own bounds.
    "treasury_2y_meeting_carry": (0.0, 1.0),
    "treasury_2y_expected_path": (0.0, 1.0),
    "flight_to_quality_reversal_cut": (0.0, 1.0),
    # The priced meeting's half-life: off at the bottom, a quarter at the top.
    "policy_anticipation_half_life": (0.0, 63.0),
    # A switch.
    "treasury_path_anticipated": (0.0, 1.0),
    # A share.
    "policy_anticipation_guidance": (0.0, 1.0),
    # The share of oil demand supply answers on the daily step. Bounded by
    # meaning again: 0.0 is the hardcoded zero the reference writes, 1.0 is
    # the value that makes the inventory random walk driftless, and past 1.0
    # supply would exceed demand every day and inventory would ramp the
    # other way. So the box is the closed unit interval and its top is
    # where the process is stationary.
    "oil_supply_response": (0.0, 1.0),
    # How much of the OPEC rule's direction is removed. A share again:
    # 0.0 is the rule as written, 1.0 is the symmetric form that keeps its
    # total intervention, and past 1.0 the two branches would cross and the
    # rule would push oil DOWN on net, which is the asymmetry inverted.
    "oil_opec_symmetry": (0.0, 1.0),
    # Where oil's seasonal shape acts, as a share of its own amplitude.
    # Bounded by meaning again: 0.0 puts the whole shape on the price
    # level, where the daily factors compound to 5.119 over a certified
    # year, 1.0 puts the whole of it on the reversion target, where it
    # integrates to +0.672 per cent, and past 1.0 the level would carry
    # the shape inverted. So the box is the closed unit interval and its
    # top is where the shape stops compounding.
    "oil_seasonality_target": (0.0, 1.0),
    # The clock the cycle hazard is read on. 0.0 draws a rate whose scale is
    # in months once a day, which makes a full cycle 2.6 trading years; 1.0
    # reads it on the 30-day month the phase clock already keeps, which makes
    # it 9.7; and past 1.0 the cycle would run slower than the scale states.
    # So the box is the closed unit interval and its top is where the unit is
    # right rather than where a search stopped.
    "cycle_hazard_per_month": (0.0, 1.0),
    # THE LEVEL IDENTITY, and it is two LEVELS rather than a range: 0.0 is
    # the phase table plus the offset plus the factor read back through a
    # conversion 1.326x the identity's, and 1.0 is the index's own
    # conditional variance in VIX points. A vector that landed on 0.4 would
    # be running neither -- the target would be four tenths of a variance
    # and six tenths of a table, which is not a model anybody proposed. The
    # unit interval is the registry's shape, as it is for
    # order_flow_impact_law above, not a claim that a half means half a
    # mechanism.
    "vix_level_identity": (0.0, 1.0),
    "trough_growth_floor": (0.0, 1.0),
    "phase_target_range_draw": (0.0, 1.0),
    # Days the economy is advanced alone before day zero. 0.0 is
    # construction as every earlier preset does it, 755 is the day the last
    # field the valuation reads enters its stationary band, and 1095 is the
    # horizon the burn-in that measured both ran to. Past that the box would
    # describe a transient nobody has measured.
    "macro_burn_in_days": (0.0, 1095.0),
    # The share of earnings returned as net buybacks. 0.0 is a model with
    # no share retirement, a third is the US large-cap filing record this
    # era declares, and 1.0 returns the whole of earnings every year. Past
    # that a company returns more than it earns, which is a claim about
    # leverage this model does not carry, so the box is the closed unit
    # interval and its top is where the earnings run out -- except under
    # `dividend_buyback_substitution`, where this is the TOTAL payout
    # (dividends and buybacks, about 0.8 of earnings on the S&P 500 over
    # 2001-2025) and a name's buyback share is it less the name's own
    # dividend payout, so the box reaches 1.5.
    "buyback_payout_share": (0.0, 1.5),
    # The overnight move's variance as a fraction of a session's. 0.0 is no
    # overnight process, which is every earlier preset; 1.0 is a night as
    # large as a session, above anything the real panel reads; past it the
    # night would carry more than the day, which no window has shown.
    "overnight_variance_ratio": (0.0, 1.0),
    # The night's SHARE of the day's variance, split rather than added:
    # 0.0 is no night; the real forty read 0.46 of the index's variance and
    # a median 0.31 of a name's own overnight, and past 0.9 the session
    # would carry almost nothing of the day.
    "overnight_market_share": (0.0, 0.9),
    "overnight_idio_share": (0.0, 0.9),
    # Student-t degrees of freedom: 0.0 is a normal night, 3 the fattest
    # with a variance; the box is the integers the validation takes.
    "overnight_idio_df": (0.0, 30.0),
    # The earnings surprise in own-sigma units: 0.0 is no calendar and 6 is
    # past the real reaction day's 3.5 sd.
    "earnings_surprise_sigma": (0.0, 6.0),
    "earnings_surprise_df": (0.0, 30.0),
    # The reaction session's own discovery and the next session's, in the
    # same units, both well under the surprise the real days carry.
    "earnings_session_sigma": (0.0, 4.0),
    "earnings_followthrough_sigma": (0.0, 4.0),
    # A volume multiple: 0.0 and 1.0 are none, and 4 is well past the real
    # reaction session's 2.16.
    "earnings_volume_multiple": (0.0, 4.0),
    # A SHARE of the cycle's move held for the report: 0.0 is none and 1.0
    # holds the whole of it, past which a name would unlearn the cycle.
    "earnings_cycle_report_share": (0.0, 1.0),
    # How much of the jump's own drift is given back. 0.0 is the
    # uncompensated process, 1.0 is the martingale, and past 1.0 the
    # compensator exceeds the drift and the jump pushes the other way.
    "jump_mean_compensated": (0.0, 1.0),
    # How far the two stop ladders are matched. 0.0 is the shipped pair,
    # 1.0 is the mirror at the mean of the two, and past 1.0 the ladders
    # cross and the upside becomes the larger one, which is the asymmetry
    # inverted rather than a wider search.
    "cascade_symmetry": (0.0, 1.0),
    # EMA days on the VIX the market variance target reads (round 99).
    # Measured dead at 3 and 10 along the driven window; 20 trading days
    # is a month of smoothing, past which the fear response is no longer
    # a response. Sampled to there so the map shows the whole slope.
    "market_vol_vix_smooth": (0.0, 20.0),
    # Gain on ln(holdings ratio) in the target P/E (round 103's stock
    # formulation). The measured covid ratio peaks at ~1.9 (ln ~0.64), and
    # the era's P/E premium peaked at ~1.29x fair, so gain ~7 reproduces
    # the whole premium through this channel alone; 10 bounds the box.
    "qe_pe_stock_gain": (0.0, 10.0),
    # Fear events (round 134): a few per year at ~10 points reproduces the
    # real P(VIX>30) tail; 12/yr at 30 points is far past plausible.
    "vix_jump_intensity": (0.0, 12.0),
    "vix_jump_scale": (0.0, 30.0),
    # The VIX-dynamics dials, each
    # shipped at the value where its branch is not taken and each MEASURED
    # on the tape with an error bar, so the box is drawn around the
    # measurement rather than searched: a Latin hypercube over it maps the
    # neighbourhood of a derived value, and the same written-down defect
    # its siblings above carry applies -- the hypercube never draws the
    # exact zero at which the branch is off.
    "vix_return_level_exponent": (0.0, 1.0),
    "vix_return_level_exponent_up": (-1.5, 0.0),
    "vix_innovation_sigma": (0.0, 0.06),
    "vix_innovation_return_sigma": (0.0, 0.04),
    "vix_jump_level_scale": (0.0, 4.0),
    "vix_jump_return_intensity": (0.0, 12.0),
    # The per-component states, boxes around the
    # measured values; the same hypercube caveat as the rows above.
    "sector_vol_alpha": (0.0, 0.2),
    "sector_vol_beta": (0.0, 0.98),
    "jump_idio_excitation": (0.0, 4.0),
    "jump_idio_excitation_decay": (0.0, 0.9),
    # The per-name idiosyncratic variance state: a shock share up to 0.3 and
    # a persistence up to 0.9, the box the vol-clustering grid searched
    # (half-lives of a session to a few weeks). `ModelParams::invariants`
    # refuses a sum of 1 or more, so the box's top corner (alpha + beta past
    # 1) is refused as the epicentre's gap above is.
    "idio_vol_alpha": (0.0, 0.3),
    "idio_vol_beta": (0.0, 0.9),
    "idio_vol_jump_bump": (0.0, 3.0),
    "jump_idio_vix_decoupled": (0.0, 1.0),
    # Flow composition: lean per VIX point above threshold. At 0.001 and
    # the covid peak (40 points above), the daily common shock is 0.04 --
    # twice the crowd cap; 0.005 is far past plausible and bounds the box.
    "forced_flow_gain": (0.0, 0.005),
    "forced_flow_beta_exponent": (0.0, 3.0),
    # The reservoir (round 143): covid's above-50 excess integrates to
    # ~400 VIX-point-days, so the box spans drains-mid-crash to
    # never-drains.
    "forced_flow_reservoir": (0.0, 2000.0),
    "forced_flow_replenish": (0.0, 0.25),

    # The VIX's feedback weight (§68): a share, so its box is the unit
    # interval. At 1.0 the loop gain is exactly one by construction, since
    # the implied VIX is the forward coupling's own inverse, so the top of
    # the box is a boundary worth sampling rather than an arbitrary cap.
    "vix_realised_vol_weight": (0.0, 1.0),
    # Per-name idiosyncratic volatility as beta^k (§47). Measured 0 to 3 on
    # pt-v12 and pt-v14: the interquartile volatility ratio runs 1.205 to
    # 1.290 across that span and the curve is still rising at 3, but the
    # 504-day panel starts losing blocks past 2 and collapses at 3 (§71). The
    # box reaches 3 so the map spans in-band to broken rather than stopping
    # where the answer is already known.
    "idio_sigma_beta_exponent": (0.0, 3.0),
    # How far the crisis injection is decoupled from the market factor's
    # magnitude (§80). A share of an exponent, so the unit interval is its
    # natural box. Measured across it on four blocks: crisis co-movement's
    # level falls monotonically from +0.002 off centre to -0.139 and the
    # lever goes from 0.020 to 0.208, so the whole box is surveyed with the
    # far end known to be broken, so an interior optimum, if there is one,
    # is worth finding.
    "crisis_blend_variance_damp": (0.0, 1.0),
    # The daily credit spread floor (#48), shipped off. A gain on a floor, so
    # the unit interval is the domain: 0 is today's behaviour and 1 enforces
    # the floor the meeting already applies.
    "daily_credit_floor_gain": (0.0, 1.0),
    # A name's own variance following the VIX (§78).
    "garch_vix_coupling": (0.0, 1.0),
    # A jump's arrival RATE following the VIX (§84). A share, so the unit
    # interval is the whole domain: at 1.0 the rate is the shipped rate times
    # (vix / 15)^2, which at a pinned VIX 65 is about eighteen times as many
    # jump days and at VIX 5 about a ninth.
    "jump_vix_coupling": (0.0, 1.0),
    # Endogenous news (§101). Both ship at zero, so both need explicit
    # ranges. Intensity to 0.25 is about one event a week per name; sigma to
    # 0.10 spans a 10% surprise, which is a large earnings move.
    "endogenous_news_intensity": (0.0, 0.25),
    "endogenous_news_sigma": (0.0, 0.10),
    # Crisis contagion (§105). Ships at zero so it needs an explicit range,
    # and the interesting region is well above zero because the spike it
    # multiplies is below one.
    "news_peer_vix_coupling": (0.0, 8.0),
    # Per-name volume persistence (§107), mirroring the common pair's ranges.
    # How much a name's sector loading follows its beta (§108). Ships at
    # zero, so it needs an explicit range. Bounded at 1.0 because a slope of
    # one already makes a beta-2 name load twice as hard on its industry as
    # a beta-1 one, which is past any cross-section anybody has measured.
    "sector_loading_beta_slope": (0.0, 1.0),
    # Volume following a name's own variance (§112). Ships at zero.
    "volume_idio_variance_gain": (0.0, 2.0),
    "volume_idio_persistence": (0.0, 0.99),
    "volume_idio_sigma": (0.0, 0.6),
    # `vix_cycle_amplitude` lived here from the 2026-08-26 boundary, when
    # pt-v10 took the default shipping it at 0.0. pt-v16 ships 0.85, so it is
    # zero on neither pt-v3 nor the default and the entry is dead: the
    # convention box around the base's own value takes over. The stale guard
    # below is what found it.
    # Which return the VIX reads: a share between the last tick and the day.
    "vix_return_source": (0.0, 1.0),
    # Jumps. Intensity is per-day probability: 0.25 is roughly one jump a
    # week, already a violent market; the perturbation table's 1.0 proves
    # wiring, not plausibility. Market jump mean is signed and surveyed
    # NEGATIVE-to-zero -- market-wide jumps model crashes; an upward-jump
    # regime is a different mechanism nobody has proposed.
    "jump_intensity_market": (0.0, 0.25),
    "jump_intensity_idio": (0.0, 0.25),
    "jump_mean_market": (-0.08, 0.0),
    "jump_sigma_market": (0.0, 0.08),
    "jump_sigma_idio": (0.0, 0.08),
    # How much of a market jump's log return joins the day's factor shock,
    # so the variance update sees a crash day. A share, so the unit
    # interval is the whole domain: 0.0 is the shipped update, which reads
    # the diffusion alone, and 1.0 is the DERIVED value -- the whole of the
    # jump, because the whole of it was in the index returns the GJR
    # coefficients were fitted to. Past 1.0 the shock would carry more of
    # the jump than the jump moved, so the top is where the fit's own
    # series is rather than where a search stopped.
    "jump_market_variance_share": (0.0, 1.0),
    # Volatility-persistence spread across names. Ships at zero, so no
    # multiplicative box exists; the range is the headroom to the GJR
    # persistence ceiling.
    "garch_beta_dispersion": (0.0, 0.15),
    # Fraction of the loss-maker book floor applied to profitable companies.
    # A blend weight, so the range is the whole domain by definition. 1.0 is
    # the monotonic valuation; anything between is a partial floor.
    "fair_value_book_floor": (0.0, 1.0),
    # Where the crisis blend takes from, and whether sector variance follows
    # VIX. Both blend weights, whole domain.
    "crisis_blend_source": (0.0, 1.0),
    "sector_vix_coupling": (0.0, 1.0),
    # Ships at 0.0 and its whole content is the far end: at 1.0 omega goes
    # onto the identity `sector_base_variance * (1 - persistence)`, which is
    # the cascade path's own arithmetic (garch.rs:187). A blend between is
    # meaningful, so the axis is the unit interval.
    "garch_omega_sector_scaled": (0.0, 1.0),
    # Whether a name's GJR shock is fed the name's own innovation in the
    # name's own units instead of the whole day's noise. A blend weight, so
    # the unit interval is the domain: 0.0 is the shipped arithmetic, where
    # the market's noise reaches a name as a shock, and 1.0 feeds
    # `noise_idio_sum / sqrt(kappa2)`, whose mean square is the variance
    # the coefficients were fitted in. The interior reads, because the two
    # innovations blend linearly, and 1.0 is taken exactly rather than as
    # the blend's limit. It travels with the entry above: taking the common
    # noise out of the innovation takes the level with it.
    "garch_innovation_commensurate": (0.0, 1.0),
    # Whether day zero is drawn from the cycle's stationary law. A SWITCH,
    # not a share: a day-zero state is either drawn from that law or it is
    # not, and there is no half-drawn phase, so the two admissible values
    # are the two ends and the interior has no reading. The range is stated
    # here rather than left to the convention box for the usual reason --
    # the dial ships at 0.0, so a multiplicative box is the degenerate
    # point (0.0, 0.0) -- and a survey that lands inside the interval gets
    # the same opening as 1.0, which the dial's own tests assert.
    "cycle_stationary_opening": (0.0, 1.0),
    # Which sigma the crash amplifier measures a shock in. A SWITCH on
    # exactly the same footing as the entry above -- the branch is at zero
    # and every nonzero value selects the conditional normaliser -- and the
    # entry is here because the zero-shipped guard demands a range, not
    # because the interval means anything.
    #
    # AND IT IS WORSE HERE THAN ABOVE, WHICH IS RECORDED RATHER THAN FIXED.
    # The plan draws a Latin hypercube over each axis, and a hypercube over
    # [0, 1] never draws exactly 0.0, so this axis surveys the dial
    # PERMANENTLY ON and its map has no off arm at all. `cycle_stationary_
    # opening` has the same defect and gets away with it because its two
    # levels differ only in a day-zero state; this one changes the crash
    # amplifier's denomination on every tick of every run. The right
    # treatment is a two-level set -- `atlas.SWITCH_DIALS`, which does not
    # exist yet -- surveyed at its ends rather than sampled over an
    # interval. Until it does, read any surface over this axis as a
    # measurement of the conditional normaliser alone.
    "crash_amplifier_conditional_sigma": (0.0, 1.0),
    # Which VIX the factor's variance target reads: the level against a
    # fixed anchor, or the excursion above the identity's own read-back.
    # THE THIRD SWITCH IN THIS BLOCK, and it carries the same defect as the
    # two above for the same reason: the branch is at zero, every nonzero
    # value selects the excursion form, and a Latin hypercube over [0, 1]
    # never draws exactly 0.0, so this axis surveys the dial PERMANENTLY ON.
    # It belongs in the two-level set `atlas.SWITCH_DIALS`, which still does
    # not exist. Until it does, read any surface over this axis as a
    # measurement of the excursion form alone.
    #
    # This one is the most misleading of the three if that caveat is
    # dropped, because the dial does not change a magnitude anywhere: it
    # changes what the ratio's denominator MEANS, from a constant to a
    # state variable. A response surface in it is two models, not one model
    # at two settings.
    "market_vol_vix_excursion": (0.0, 1.0),
    # News peer transfer: weights of a peer's surprise, natural unit range.
    "news_peer_weight": (0.0, 1.0),
    "news_peer_weight_down": (0.0, 1.0),
    # VIX points added by a non-expansion regime. From the resting VIX of
    # 15, +20 crosses the 25.5 crisis gate with margin; beyond that the
    # survey would mostly measure a permanently-in-crisis market.
    "regime_stress_points": (0.0, 20.0),
    # Blend weights between tiered and continuous size/spread curves.
    "size_effect_smoothness": (0.0, 1.0),
    "spread_size_smoothness": (0.0, 1.0),
    # Universe stress memory: a decay of 0.995 is a 138-day half-life,
    # about the longest a 252-day window can read as a rate rather than a
    # level (the persistence-cap reasoning, applied as a range).
    "universe_stress_decay": (0.0, 0.995),
    "universe_stress_weight": (0.0, 2.0),
    # The persistent volume component; innovation 0.3 is proven live, the
    # range doubles it.
    "volume_persistence": (0.0, 0.99),
    "volume_innovation_sigma": (0.0, 0.6),
    # A damping fraction.
    "market_vol_slow_vix_damp": (0.0, 1.0),
    # The pt-v4 slow-variance component and volume-variance coupling:
    # PARAM_SPECS declares their hard ranges; survey all of each.
    "market_vol_slow_persistence": (0.0, 0.999),
    "market_vol_slow_gain": (0.0, 0.5),
    "market_vol_slow_weight": (0.0, 2.0),
    "volume_variance_gain": (0.0, 8.0),
}

#: Ranges chosen against the convention on purpose. The crisis dials are
#: the ones whose default box already cost a 96-core run -- see the module
#: header. Both known-good values (ramp 6.0, cap 0.98) are asserted inside
#: these ranges at plan time.
EXPLICIT_RANGES: dict[str, tuple[float, float]] = {
    # The dividend's companions, read only with `dividend_payout_share`
    # set. The ceiling is a multiple of the target yield and 1.0 is its
    # floor (a cut whenever the yield rises at all); the cutoff a revenue
    # growth rate; the speed an annual Lintner speed, of which S&P 500 fits
    # on earnings give 0.1 to 0.4.
    "dividend_yield_ceiling": (1.0, 4.0),
    "dividend_growth_cutoff": (0.1, 1.0),
    "dividend_adjustment_speed": (0.1, 1.0),
    # The policy rate the forecast's path reverts toward, read only with
    # `forecast_policy_reversion` set: per cent, about the range the model's
    # policy rate spends its time in.
    "forecast_policy_neutral": (0.0, 5.0),
    # The stop and squeeze ladders' scale: 1.0 on every preset through
    # pt-v19, 0.1 on pt-v20 (measured against the daily Lo-MacKinlay book).
    # The whole unit range, off to full.
    "cascade_gain": (0.0, 1.0),
    # The 10-year's noise and the flight to quality's size: 0.03 and 0.02
    # through pt-v19, 0.025 and 0.008 on pt-v20.
    "treasury_10y_noise": (0.0, 0.1),
    # The earnings cycle's half-life in sessions: 60 through every preset
    # (unread there), a quarter to two years around it.
    "earnings_cycle_half_life": (20.0, 504.0),
    "flight_to_quality_gain": (0.0, 0.05),
    # The macro calendar's year in steps: 365 as shipped, 252 the session
    # calendar (21-step months, 63-step quarters).
    "macro_calendar_days_per_year": (252.0, 365.0),
    # The economy steps a year's GDP and CPI growth compounds over: 365 as
    # shipped, 252 the session clock (the economy steps once per session).
    "macro_compound_days_per_year": (252.0, 365.0),
    # The crisis epicentre's hysteresis, in SESSIONS, shipped at 21. 1 is an
    # episode that ends on the first session back under the threshold, which
    # is the mechanism with no memory at all; 63 is a quarter, half again the
    # longest gap the tape's five episodes contain inside one crisis. Past
    # that the counter stops ending episodes at all within a registered year
    # and the map goes flat.
    "crisis_epicentre_end_sessions": (1.0, 63.0),
    # The sector draw's sigma. Shipped 0.002 gives a [1/4x, 4x] box topping
    # out at 0.008, and §59 measured the band reached at 0.012 and overshot
    # at 0.020, so the box is the range that can see the answer.
    "sector_factor_sigma": (0.0, 0.02),
    # The tick's absolute variance floor, in daily VARIANCE units. It ships
    # NONZERO at 1e-4, so the convention box is multiplicative and cannot
    # reach 0.0 -- and 0.0, which removes the floor, is the value the dial
    # exists for. Stated explicitly for that reason.
    "idio_sigma_floor": (0.0, 4.0e-4),
    # The crisis market-factor gain (§97). Shipped 0.5, and the [1/4x, 4x]
    # convention box would top out at 2.0 anyway; stated explicitly because
    # the interesting region is ABOVE the shipped value, not around it.
    "crisis_blend_gain": (0.25, 2.0),
    # The idiosyncratic scale. Its [1/4x, 4x] box around 0.81 spans 0.2 to
    # 3.3, most of which is annualised volatility far outside any band; §60
    # measured 0.65 to 0.81 as the region where the trim is a trade rather
    # than a wreck, so the range is the one a retrim can use.
    "idio_sigma_scale": (0.5, 1.0),
    # The market factor's variance clamp, in multiples of the target. pt-v10
    # ships 32, whose [1/4x, 4x] convention box tops out at 128 against a
    # hard range of [1.0, 50.0]: a third of a 3000-vector plan planned above
    # the cap and was thrown away as infeasible before it measured anything.
    # The box is the shipped value's lower quarter up to the cap itself.
    "market_vol_ceiling_multiple": (8.0, 50.0),
    # The fear channel's two bounded quantities (§70, §71). Their
    # multiplicative default boxes run past the hard ranges the calibration
    # specs give them, which the stationarity gate then rejects one vector
    # at a time; naming the box here makes every sampled point feasible.
    #
    # The clamp is in PERCENT on both paths, which is the unit bug §70 found:
    # pt-v3's 0.03 clamps the fear channel at three basis points where the
    # arithmetic reads as though it were three percent, and pt-v9's 15.0 is
    # fifteen points. One box has to contain both, so it is log-scaled across
    # four decades, and the low half of it maps the market with no fear
    # channel at all rather than being wasted.
    "vix_return_clamp": (0.005, 30.0),
    "vix_target_shock_cap": (10.0, 70.0),
    # The market factor's GARCH memory (§64), in the survey's own transformed
    # axes (persistence is alpha + beta, alpha_frac is alpha's share, so
    # every point maps to a stationary process). Shipped 0.989 and 0.473
    # has no fourth moment (3a^2 + 2ab + b^2 = 1.42); the textbook region is
    # persistence 0.95 to 0.995 at a share of 0.05 to 0.15. Narrower than
    # the published TRANSFORMED_AXES box on purpose.
    "market_vol_persistence": (0.90, 0.998),
    "market_vol_alpha_frac": (0.03, 0.55),
    # The factor's calm sigma. A freed memory raises the factor's typical
    # variance (the heavy-tailed process spent most days below its mean),
    # so the level has to be able to come down: half of shipped to 1.5x.
    "market_factor_sigma": (0.006, 0.024),
    # Market jumps take over the tails the old alpha was making. Shipped
    # sigma 0.0024 is a quarter-percent jump; real index jumps run to a few
    # percent, so the box reaches 3 percent; it starts at zero because pt-v3
    # ships jumps off and every range must contain its base.
    "jump_sigma_market": (0.0, 0.03),
    "crisis_blend_ramp": (0.35, 50.0),
    "crisis_blend_cap": (0.0, 1.0),
    # Ships at 1.0, so it has a multiplicative box in principle, and that box
    # is wrong: it is a share on the unit interval and doubling it is not a
    # defined thing to ask for. The whole interval IS the mechanism. At 1.0 a
    # jump is a re-rating that momentum_theta continues, coupling 504-day
    # kurtosis to 252-day return autocorrelation. At 0.0 the
    # jump moves the momentum reference with it, so herding never sees it.
    "jump_momentum_share": (0.0, 1.0),
    # The volume-move expression (§113). These ship NON-zero, at the four
    # literals they replaced, so the survey needs ranges that bracket the
    # shipped point rather than start at it. The cap is the wide one on
    # purpose: 4.0 is a saturation nobody chose and 20.0 is a twenty percent
    # day, past which no real session goes without a halt.
    "volume_move_cap": (2.0, 20.0),
    "volume_move_floor": (0.0, 1.5),
    "volume_move_noise": (0.0, 0.6),
    "volume_move_response": (0.2, 1.5),
    # The variance cascade (§122). `components` ships at zero and the other
    # two ship NON-zero, so the trio needs explicit ranges rather than a
    # convention box: a box around a zero count is a box around "off".
    # Ratio starts at 2.0 because below it the components overlap and the
    # cascade is a slower single process rather than a spread of timescales.
    "garch_cascade_components": (0.0, 8.0),
    "garch_cascade_ratio": (2.0, 6.0),
    "garch_cascade_weight": (0.0, 1.0),
}


#: Lags the decay exponent is fitted over. The same three the panel already
#: measures, so the slope costs no extra simulation: it is a pure function
#: of numbers every surveyed vector already produces.
DECAY_LAGS = (1, 5, 20)


def decay_slope(panel_medians: dict[str, float], days: int) -> float | None:
    """Log-log slope of the `|r|` autocorrelation through lags 1, 5 and 20.

    A power law is a straight line on log-log axes and a sum of exponentials
    bends. Real markets read about -0.436 over these lags; the shipped preset
    reads about -0.95.

    This exists because the survey measured the region containing the answer
    and could not report it. `garch_persistence` spans (0.21, 0.99) in
    TRANSFORMED_AXES, and a vector at 0.94 moves the slope more than a third
    of the way to real markets, but the decay exponent is not one of the ten
    panel statistics, so four thousand samples were scored and filed without
    it. An outcome nobody records cannot be optimised, and looks immovable
    however much of the space is covered (§56a).

    None when any of the three autocorrelations is non-positive, which
    happens at long lags in a fast-decaying vector and has no logarithm.
    """
    pts = []
    for lag in DECAY_LAGS:
        v = panel_medians.get(f"abs_return_acf{lag}_{days}")
        if v is None or v <= 0.0:
            return None
        pts.append((math.log(lag), math.log(v)))
    mx = sum(x for x, _ in pts) / len(pts)
    my = sum(y for _, y in pts) / len(pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    if den == 0.0:
        return None
    return sum((x - mx) * (y - my) for x, y in pts) / den


#: The six raw parameters replaced by (persistence, share) axes.
#:
#: `market_vol_gamma` joined them because a raw box around it cannot be
#: sampled. Its stationarity condition is alpha + beta + gamma/2 < 1 and
#: the shipped market-vol persistence is 0.98906, so at the ship point
#: the whole feasible range of gamma is under 0.022 -- any honest raw
#: range would be rejected by the stationarity gate almost everywhere.
#: Under the reparameterisation the dial trades against persistence
#: instead, which is both samplable and the form the R&D actually ran
#: it in (the "swap": alpha down, alpha + gamma/2 preserved).
REPARAMETERISED = ("garch_alpha", "garch_beta", "garch_gamma",
                   "market_vol_alpha", "market_vol_beta",
                   "market_vol_gamma", "market_vol_slow_gamma")

#: The replacement axes. Ships (pt-v3): garch persistence 0.8364 with
#: alpha fraction 0.0711 and gamma/2 fraction 0.1095; market-vol
#: persistence 0.98906 (the identifiability cap exactly) with alpha share
#: 0.4731. Every range contains its ship; every point in the box maps to a
#: stationary, non-negative coefficient set by construction (fractions sum
#: below one), buying back the ~half of the raw-coordinate box the
#: stationarity gate would have rejected.
TRANSFORMED_AXES = (
    atlas.Axis("garch_persistence", 0.21, 0.99),
    atlas.Axis("garch_alpha_frac", 0.01, 0.50),
    atlas.Axis("garch_gamma_frac", 0.0, 0.45),
    atlas.Axis("market_vol_persistence", 0.25, 0.998),
    atlas.Axis("market_vol_alpha_frac", 0.05, 0.95),
    # gamma/2 as a share of what alpha LEAVES, not of persistence -- the
    # one difference from `garch_gamma_frac`, and a forced one. The garch
    # alpha share stops at 0.50 so alpha + gamma there can never exceed
    # 0.95 of persistence; this one runs to 0.95 on its own, so a share
    # of persistence would put beta = p(1 - ms - mg) below zero across a
    # fifth of the box. Nesting the share keeps every point non-negative
    # and summing to p exactly without narrowing an axis that was fine.
    #
    # Whole domain, because both ends mean something: 0.0 is the
    # symmetric factor every preset ships, and 1.0 puts the entire
    # non-alpha budget in the leverage term (beta exactly zero), which is
    # a boundary worth sampling rather than an arbitrary cap.
    atlas.Axis("market_vol_gamma_frac", 0.0, 1.0),
    # The slow component's GJR loading as a share of the most it may take:
    # it gives back half of itself from the slow carried share
    # `(1 - gain) * persistence`, so it may be at most twice that, and at
    # most 1.0 (its own range). A raw box cannot be sampled against the
    # slow gain and persistence the survey draws beside it -- a third of a
    # 64-vector plan fell outside -- and the share can (crash-vol-state).
    atlas.Axis("market_vol_slow_gamma_frac", 0.0, 1.0),
)


def _slow_gamma_ceiling(params: dict[str, float]) -> float:
    """The most `market_vol_slow_gamma` may be at these slow dials: twice
    the slow carried share, and never past 1.0. Dials the vector does not
    carry read the base preset's values."""
    base = tradefloor.ModelParams.from_preset(BASE_PRESET).to_dict()
    gain = float(params.get("market_vol_slow_gain", base["market_vol_slow_gain"]))
    pers = float(params.get("market_vol_slow_persistence",
                            base["market_vol_slow_persistence"]))
    return max(0.0, min(1.0, 2.0 * (1.0 - gain) * pers))


def vector_to_params(vector: dict[str, float]) -> dict[str, float]:
    """Axis coordinates -> the raw 54-parameter override dict.

    garch_alpha = frac_a * p; garch_gamma = 2 * frac_g * p;
    garch_beta = p * (1 - frac_a - frac_g), so alpha + beta + gamma/2 = p
    exactly.

    The market-vol triple splits the same budget in two steps rather than
    three shares of one: alpha takes `market_vol_alpha_frac` of
    persistence, and gamma/2 takes `market_vol_gamma_frac` of what is
    left. It sums to p exactly the same way, and it stays non-negative
    over the whole box where three shares of one budget would not, because
    this alpha share runs to 0.95 rather than garch's 0.50.

    Pure, so a survey row is reconstructible from its parameters without
    this process's state.
    """
    p = dict(vector)
    pg = p.pop("garch_persistence")
    af = p.pop("garch_alpha_frac")
    gf = p.pop("garch_gamma_frac")
    p["garch_alpha"] = af * pg
    p["garch_gamma"] = 2.0 * gf * pg
    p["garch_beta"] = pg * (1.0 - af - gf)
    mp = p.pop("market_vol_persistence")
    ms = p.pop("market_vol_alpha_frac")
    mg = p.pop("market_vol_gamma_frac")
    rest = mp * (1.0 - ms)
    p["market_vol_alpha"] = ms * mp
    p["market_vol_gamma"] = 2.0 * mg * rest
    p["market_vol_beta"] = (1.0 - mg) * rest
    sgf = p.pop("market_vol_slow_gamma_frac")
    p["market_vol_slow_gamma"] = sgf * _slow_gamma_ceiling(p)
    return p


def params_to_vector(params: dict[str, float]) -> dict[str, float]:
    """The inverse of `vector_to_params`, for placing presets on the map."""
    v = {k: float(v) for k, v in params.items()
         if k not in REPARAMETERISED}
    a, b, g = (float(params[k]) for k in
               ("garch_alpha", "garch_beta", "garch_gamma"))
    pg = a + b + g / 2.0
    v["garch_persistence"] = pg
    v["garch_alpha_frac"] = a / pg
    v["garch_gamma_frac"] = (g / 2.0) / pg
    ma, mb, mg = (float(params[k]) for k in
                  ("market_vol_alpha", "market_vol_beta", "market_vol_gamma"))
    mpers = ma + mb + mg / 2.0
    v["market_vol_persistence"] = mpers
    v["market_vol_alpha_frac"] = ma / mpers
    # The nested share: what gamma took out of what alpha left. `rest` is
    # zero only if alpha took the entire persistence, in which case beta
    # and gamma are both zero and the share is undefined rather than
    # wrong -- 0.0 is the reading that round-trips.
    rest = mpers - ma
    v["market_vol_gamma_frac"] = (mg / 2.0) / rest if rest > 0.0 else 0.0
    ceiling = _slow_gamma_ceiling(params)
    sg = float(params["market_vol_slow_gamma"])
    v["market_vol_slow_gamma_frac"] = sg / ceiling if ceiling > 0.0 else 0.0
    return v


def survey_axes() -> list[atlas.Axis]:
    """One axis per settable parameter, deterministic order, every range
    accounted for. The count is not written down here because it moved
    every time the model grew and the number in this line did not."""
    settable = tradefloor.ModelParams.settable()
    ship = tradefloor.ModelParams.from_preset(BASE_PRESET).to_dict()
    # A reparameterised parameter never gets a raw box -- it is replaced
    # by transformed axes below -- so demanding a range for one is asking
    # for a number that would be discarded. This mattered the moment a
    # zero-shipped parameter joined REPARAMETERISED: `market_vol_gamma`
    # ships at 0.0 and is reparameterised, and the guard refused every
    # survey until it was given a range it could not have used.
    zeros = {n for n in settable
             if float(ship[n]) == 0.0 and n not in REPARAMETERISED}
    # These guards are raises, not asserts, on purpose: they are the same
    # registry-drift class this project added tests for AFTER a missing
    # PARAM_SPECS entry killed a 96-core search, and an assert vanishes
    # under `python -O`, the kind of flag a "fast" production launch might
    # add.
    #
    # Only the UNRANGED direction is an error. A base other than pt-v3 ships
    # some of these nonzero (pt-v6 carries jumps), and for those the explicit
    # zero range is simply not used: the convention box around the base's
    # value takes over below.
    unranged = zeros - set(ZERO_SHIPPED_RANGES) - set(EXPLICIT_RANGES)
    if unranged:
        raise RuntimeError(
            "the zero-shipped set moved and ZERO_SHIPPED_RANGES did not: "
            f"unranged {sorted(unranged)}. Choose ranges on purpose; atlas "
            "refuses to guess them.")
    # The stale direction is checked against the union of the presets a
    # survey is actually based on, rather than against pt-v3 alone. pt-v3 was
    # the only base when this guard was written; the 2026-08-26 era boundary
    # moved the default to pt-v10, which ships `vix_cycle_amplitude` at zero
    # where pt-v3 ships it at one. Pinning the check to one preset would
    # either refuse a legitimate range or force a base-specific registry.
    zero_on_any = set()
    for preset in ("pt-v3", tradefloor.ModelParams.from_preset().fingerprint):
        d = tradefloor.ModelParams.from_preset(preset).to_dict()
        zero_on_any |= {n for n in settable if float(d[n]) == 0.0}
    stale = set(ZERO_SHIPPED_RANGES) - zero_on_any
    if stale:
        raise RuntimeError(
            "stale ZERO_SHIPPED_RANGES entries, zero on neither pt-v3 nor "
            f"the shipped default: {sorted(stale)}")
    # The other side of the exemption just granted. A reparameterised
    # parameter is excused a raw range because transformed axes cover it;
    # if those axes stop covering it, the exemption becomes a hole and the
    # parameter leaves the survey with nothing said. `vector_to_params` is
    # the authority, since it is what actually turns axes into parameters.
    probe = {axis.name: axis.low for axis in TRANSFORMED_AXES}
    covered = set(vector_to_params(probe))
    orphaned = set(REPARAMETERISED) - covered
    if orphaned:
        raise RuntimeError(
            "these parameters are reparameterised, so they have no raw "
            f"range, and no transformed axis produces them: {sorted(orphaned)}. "
            "They would be surveyed at neither the base value nor anything "
            "else.")

    raw = sorted(n for n in settable if n not in REPARAMETERISED)
    ranges: dict[str, tuple[float, float]] = {}
    for name in raw:
        spec = lib.PARAM_SPECS[name]
        if name in EXPLICIT_RANGES:
            ranges[name] = EXPLICIT_RANGES[name]
        elif name in ZERO_SHIPPED_RANGES and float(ship[name]) == 0.0:
            ranges[name] = ZERO_SHIPPED_RANGES[name]
        elif spec["kind"] == "abs" and spec.get("step_unit") is None:
            # A bounded MULTIPLE (the garch/market-vol ceiling and floor
            # multiples). `calibration_box` clips every "abs" parameter to
            # a default hard range of (0, 0.999) that was written for
            # shares, which for a ceiling shipped at 5.0 yields the empty
            # box (1.25, 0.999) -- so the convention box is applied
            # directly, as `instrumentlib.default_box`'s multiples branch
            # does. Not fixed in calibrate.py here: that box arithmetic
            # backs committed certificates, and re-scoping it is not this
            # survey's call.
            ranges[name] = (float(ship[name]) / 4.0, float(ship[name]) * 4.0)
        else:
            ranges[name] = calibration_box(name, float(ship[name]))
        # A multiplicative box around a NEGATIVE base value comes out
        # inverted, (base/4, base*4) with base*4 the smaller number. pt-v3
        # ships no negative coefficient, so the full survey never saw this;
        # pt-v6 ships jump_mean_market at -0.85 percent and did.
        lo, hi = ranges[name]
        if lo > hi:
            ranges[name] = (hi, lo)
    log = tuple(n for n in raw
                if lib.PARAM_SPECS[n]["kind"] == "log" and ranges[n][0] > 0)
    axes = atlas.axes_for(raw, preset=BASE_PRESET, ranges=ranges, log=log)
    # A transformed axis keeps its published box unless EXPLICIT_RANGES
    # names it: §64's survey wants the market factor's memory sampled where
    # the answer can be, not across the 0.25 to 0.90 of persistence that
    # every earlier search has already scored as a wreck.
    axes += [dataclasses.replace(a, low=EXPLICIT_RANGES[a.name][0],
                                 high=EXPLICIT_RANGES[a.name][1])
             if a.name in EXPLICIT_RANGES else a
             for a in TRANSFORMED_AXES]
    if ONLY is not None:
        known = {a.name for a in axes}
        unknown = sorted(set(ONLY) - known)
        if unknown:
            raise RuntimeError(f"--only names axes that do not exist: {unknown}; "
                               f"axes are {sorted(known)}")
        axes = [a for a in axes if a.name in ONLY]

    # The specific failure this file exists to prevent, checked rather
    # than remembered: the best known crisis vector must be inside the box.
    by_name = {a.name: a for a in axes}
    for name, best in (("crisis_blend_ramp", 6.0), ("crisis_blend_cap", 0.98)):
        if name not in by_name:
            continue
        a = by_name[name]
        if not a.low <= best <= a.high:
            raise RuntimeError(
                f"{name} range ({a.low}, {a.high}) excludes the best known "
                f"value {best} -- the crisisearch4 failure, again")
    # And the preset itself must be on the map, or nothing found on it can
    # be anchored to the model actually being run.
    ship_vector = params_to_vector({n: ship[n] for n in settable})
    for a in axes:
        v = ship_vector[a.name]
        if not a.low <= v <= a.high:
            raise RuntimeError(
                f"{a.name} range ({a.low}, {a.high}) excludes the "
                f"{BASE_PRESET} value {v}")
    return axes


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def task_list(index: int, overrides: dict[str, float]) -> list[dict]:
    """The 48 measurement tasks for one vector: 12 panels, 30 held, 6 shock."""
    tasks: list[dict] = []
    for days in HORIZONS:
        for seed in SCREEN_SEEDS:
            tasks.append({"id": f"{index}:panel{days}:{seed}",
                          "index": index, "kind": "panel", "days": days,
                          "seed": seed, "overrides": overrides})
    for vix in sr.HELD_VIX:
        for seed in SCREEN_SEEDS:
            tasks.append({"id": f"{index}:held{vix:g}:{seed}",
                          "index": index, "kind": "held", "vix": vix,
                          "seed": seed, "overrides": overrides})
    for seed in SCREEN_SEEDS:
        tasks.append({"id": f"{index}:shock:{seed}",
                      "index": index, "kind": "shock", "seed": seed,
                      "overrides": overrides})
    return tasks


def error_kind(exc: BaseException) -> str:
    """Which of two very different things an exception is.

    "model" -- the library refused the vector's region (its ValidationError
    / OrderError). Deterministic: re-running reproduces it, so resume may
    treat it as final. It is a finding about the model.

    "infrastructure" -- the MACHINE failed (out of memory, a dead worker,
    an interrupted syscall). Not a property of the vector, except that it
    correlates with one: OOMs cluster in the expensive high-volatility,
    high-jump corners, so treating these as final quietly biases every
    marginal against exactly a REGION while the drop tally looks benign.
    `--retry-errors` re-runs these.

    Everything else is "unclassified" and retried with infrastructure,
    because the safe default for an unknown failure is to look again.
    """
    if isinstance(exc, (tradefloor.ValidationError, tradefloor.OrderError)):
        return "model"
    if isinstance(exc, (MemoryError, OSError, TimeoutError,
                        ConnectionError)):
        return "infrastructure"
    return "unclassified"


def completed_ids(rows: list[dict], retry_errors: bool = False) -> set[str]:
    """The task ids a resume may skip.

    Successes and infeasible markers are always done. Errored tasks are
    done ONLY when they are model refusals or the caller did not ask to
    retry: with `retry_errors`, infrastructure and unclassified failures
    are re-run, because a transient failure recorded as permanent is a
    dropped measurement wearing a legitimate-looking error string.
    """
    done = set()
    for row in rows:
        if (retry_errors and "error" in row
                and row.get("error_kind", "unclassified") != "model"):
            continue
        done.add(row["id"])
    return done


def run_task(task: dict) -> dict:
    """One task, in a worker process. Never raises: an exception is the
    task's RESULT (a region that breaks the model is a fact about the
    model), and a raise here would take the whole pool's future with it.
    The result carries `error_kind` so a model refusal and a machine
    failure -- which deserve opposite treatment on resume -- never blur."""
    started = time.perf_counter()
    out = {"id": task["id"], "index": task["index"], "kind": task["kind"],
           "seed": task["seed"]}
    try:
        if task["kind"] == "panel":
            row = lib.evaluate_panel((task["overrides"], task["seed"],
                                      task["days"], lib.PANEL_UNIVERSE_N,
                                      lib.PANEL_UNIVERSE_SEED))
            out.update(days=task["days"], panel=row["panel"],
                       fingerprint=row["fingerprint"],
                       draws_by_stream=row["draws_by_stream"])
        elif task["kind"] == "held":
            vix, seed, p = sr._held_panel(
                (task["overrides"], task["vix"], task["seed"]))
            out.update(vix=vix, vol=p["annualised_vol_pct"],
                       corr=p["cross_sectional_corr"],
                       sector_ex=p["sector_excess_corr"],
                       kurt=p["excess_kurtosis"])
        elif task["kind"] == "shock":
            seed, ratio = sr._shock_job((task["overrides"], task["seed"]))
            out.update(ratio=ratio)
        else:
            raise ValueError(f"unknown task kind {task['kind']!r}")
    except Exception as exc:  # noqa: BLE001 - the error IS the result
        out["error"] = f"{type(exc).__name__}: {exc}"
        out["error_kind"] = error_kind(exc)
    out["seconds"] = round(time.perf_counter() - started, 3)
    return out


# ---------------------------------------------------------------------------
# The streamed result file
# ---------------------------------------------------------------------------

def append_row(handle, row: dict) -> None:
    """One JSON line, flushed AND fsynced before returning: persist before
    you print. Two result files died with the instance that held them."""
    handle.write(json.dumps(row, sort_keys=True) + "\n")
    handle.flush()
    os.fsync(handle.fileno())


def read_rows(path: Path) -> list[dict]:
    """Every complete row of a tasks.jsonl; a torn final line (the run was
    killed mid-write) is dropped with a warning rather than poisoning the
    resume."""
    rows: list[dict] = []
    if not path.exists():
        return rows
    with open(path, encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"warning: dropping unparseable line {lineno} of "
                      f"{path} (a torn write from a killed run)")
    return rows


def plan_fingerprint(axes, samples: int, plan_seed: int) -> str:
    doc = {"axes": [[a.name, a.low, a.high, a.log] for a in axes],
           "samples": samples, "plan_seed": plan_seed,
           "base_preset": BASE_PRESET, "only": list(ONLY) if ONLY else None,
           "seeds": list(SCREEN_SEEDS), "horizons": list(HORIZONS),
           "panel_universe": [lib.PANEL_UNIVERSE_N, lib.PANEL_UNIVERSE_SEED],
           "gate_universe": [sr.UNIVERSE_N, sr.UNIVERSE_SEED]}
    return hashlib.sha256(
        json.dumps(doc, sort_keys=True).encode()).hexdigest()[:16]


def build_meta(axes, samples: int, plan_seed: int, fingerprint: str) -> dict:
    """The survey's identity, written once per outdir and verified on
    every resume. One constructor, shared with the tests that exercise
    `collect` against fabricated rows, so a drift between what `run`
    writes and what `collect` reads fails in CI rather than on a box."""
    return {
        "plan_fingerprint": fingerprint,
        "base_preset": BASE_PRESET,
        "only": list(ONLY) if ONLY else None,
        "samples": samples,
        "plan_seed": plan_seed,
        "seeds": list(SCREEN_SEEDS),
        "horizons": list(HORIZONS),
        "axes": [{"name": a.name, "low": a.low, "high": a.high,
                  "log": a.log} for a in axes],
        "panel_universe": f"Universe.random({lib.PANEL_UNIVERSE_N}, "
                          f"seed={lib.PANEL_UNIVERSE_SEED})",
        "gate_universe": f"Universe.random({sr.UNIVERSE_N}, "
                         f"seed={sr.UNIVERSE_SEED})",
        "provenance": lib.provenance(),
    }


def build_plan(samples: int, plan_seed: int):
    axes = survey_axes()
    vectors = atlas.plan(axes, samples, plan_seed)
    if ONLY is not None:
        # Complete every vector with the base preset's coordinates on the
        # axes not surveyed, so `vector_to_params` yields the full override
        # set and nothing falls through to evaluate_panel's pt-v1 base.
        base = tradefloor.ModelParams.from_preset(BASE_PRESET).to_dict()
        pinned = params_to_vector({n: base[n] for n in tradefloor.ModelParams.settable()})
        vectors = [dict({k: v for k, v in pinned.items() if k not in ONLY}, **vec)
                   for vec in vectors]
    ship = lib.shipped_values()
    feasibility = [lib.feasibility_violation(vector_to_params(v), ship)
                   for v in vectors]
    return axes, vectors, feasibility


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_plan(args) -> int:
    axes, vectors, feasibility = build_plan(args.samples, args.plan_seed)
    ship = tradefloor.ModelParams.from_preset(BASE_PRESET).to_dict()
    ship_vector = params_to_vector(
        {n: ship[n] for n in tradefloor.ModelParams.settable()})
    print(f"{'axis':30s} {'low':>12s} {'high':>12s} {'scale':>6s} "
          f"{BASE_PRESET:>12s}")
    for a in axes:
        print(f"{a.name:30s} {a.low:>12.6g} {a.high:>12.6g} "
              f"{'log' if a.log else 'lin':>6s} "
              f"{ship_vector[a.name]:>12.6g}")
    bad = sum(1 for f in feasibility if f)
    tasks = len(vectors) * (len(HORIZONS) * len(SCREEN_SEEDS)
                            + len(sr.HELD_VIX) * len(SCREEN_SEEDS)
                            + len(SCREEN_SEEDS))
    per_vector_s = (len(SCREEN_SEEDS) * (10 + 20)
                    + len(sr.HELD_VIX) * len(SCREEN_SEEDS) * 2.5
                    + len(SCREEN_SEEDS) * 0.3)
    core_hours = len(vectors) * per_vector_s / 3600.0
    print(f"\nvectors {len(vectors)}  infeasible {bad}  "
          f"tasks {tasks}  seeds {list(SCREEN_SEEDS)}")
    print(f"estimated ~{core_hours:.0f} core-hours "
          "(per-task timings measured on one laptop core 2026-08-24; "
          "inferred, not measured, for any other machine)")
    if bad:
        first = next((f, i) for i, f in enumerate(feasibility) if f)
        print(f"first violation: vector {first[1]}: {first[0]}")
    fingerprint = plan_fingerprint(axes, args.samples, args.plan_seed)
    print(f"plan fingerprint {fingerprint}")

    # Write the plan out when asked, so that a `run` at a DIFFERENT --samples
    # hits the fingerprint refusal in cmd_run instead of quietly measuring
    # something else.
    #
    # MEASURED, 2026-08-25: this printed a forecast and wrote nothing, and
    # `--samples` is one top-level argument that `run` re-reads from its own
    # default of 4000. So `plan --samples 1000 --out D` followed by `run --out
    # D` forecast "vectors 1000, tasks 48000, ~71 core-hours" and then ran 4000
    # vectors and 192000 tasks, four times the size, under a different plan
    # fingerprint printed one line apart in the same log.
    #
    # That is not only a wrong forecast. The operator sizes the dead-man switch
    # off it: the first survey launch was killed by `shutdown -h +90` at 63.9%
    # complete having been forecast at a quarter of what it ran. The refusal is
    # cheap and the guard for it already existed; it simply had nothing to
    # compare against.
    if args.out:
        outdir = Path(args.out)
        outdir.mkdir(parents=True, exist_ok=True)
        meta_path = outdir / "meta.json"
        if meta_path.exists():
            existing = json.loads(meta_path.read_text())
            if existing["plan_fingerprint"] != fingerprint:
                print(f"\nREFUSING to overwrite {meta_path}: it holds plan "
                      f"{existing['plan_fingerprint']} and this is {fingerprint}. "
                      "Use a fresh --out rather than mixing two plans in one "
                      "directory.")
                return 2
        else:
            meta_path.write_text(json.dumps(
                build_meta(axes, args.samples, args.plan_seed, fingerprint),
                indent=1, sort_keys=True) + "\n")
            print(f"wrote {meta_path}; `run` against a different --samples "
                  "will now refuse rather than measure a different plan")
    return 0


def cmd_run(args) -> int:
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    axes, vectors, feasibility = build_plan(args.samples, args.plan_seed)
    fingerprint = plan_fingerprint(axes, args.samples, args.plan_seed)

    meta_path = outdir / "meta.json"
    meta = build_meta(axes, args.samples, args.plan_seed, fingerprint)
    rows_exist = (outdir / "tasks.jsonl").exists()
    if meta_path.exists():
        existing = json.loads(meta_path.read_text())
        if existing["plan_fingerprint"] != fingerprint:
            print(f"REFUSING to resume: {meta_path} was written for plan "
                  f"{existing['plan_fingerprint']}, this configuration is "
                  f"{fingerprint}. An index-based resume against a "
                  "different plan would silently mislabel every vector. "
                  "Use a fresh --out.")
            return 2
    elif rows_exist:
        # Measurements without the plan that produced them. The fingerprint
        # refusal above cannot fire, so writing a fresh meta here would adopt
        # every existing row as belonging to THIS configuration -- and the
        # rows are keyed by index, so vector 0's measurement would be
        # attributed to a different vector 0 entirely. Demonstrated during
        # review: deleting meta.json and re-running at a different sample
        # count adopted 48 rows and mislabelled them on 54 of 54 parameters.
        #
        # This is the `model_preset()` failure again -- a record describing a
        # thing that is no longer the thing -- and it needs exactly the
        # partial-retrieval mishap this project has already had twice.
        print(f"REFUSING to resume: {outdir / 'tasks.jsonl'} exists but "
              f"{meta_path} does not. The rows are keyed by plan index, so "
              "without the plan that produced them there is no way to tell "
              "which vector each measurement belongs to -- and adopting them "
              "under a fresh meta would mislabel every one. Restore "
              "meta.json, or use a fresh --out and re-measure.")
        return 2
    else:
        meta_path.write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")

    limit = args.limit if args.limit else len(vectors)
    rows_path = outdir / "tasks.jsonl"
    done = completed_ids(read_rows(rows_path),
                         retry_errors=args.retry_errors)

    pending: list[dict] = []
    n_infeasible = 0
    with open(rows_path, "a", encoding="utf-8") as sink:
        for index, vector in enumerate(vectors[:limit]):
            # Shard on the GLOBAL index so every shard agrees about which
            # vector is which, and a concatenation of their tasks.jsonl
            # files reconstitutes the whole run.
            if index % args.shard_n != args.shard_i:
                continue
            if feasibility[index]:
                n_infeasible += 1
                marker_id = f"{index}:infeasible"
                if marker_id not in done:
                    append_row(sink, {"id": marker_id, "index": index,
                                      "kind": "infeasible",
                                      "violation": feasibility[index]})
                    done.add(marker_id)
                continue
            overrides = vector_to_params(vector)
            pending += [t for t in task_list(index, overrides)
                        if t["id"] not in done]

        total = len(pending)
        shard = (f"shard {args.shard_i}/{args.shard_n} of "
                 if args.shard_n > 1 else "")
        print(f"plan {fingerprint}: {shard}{limit} vectors, {n_infeasible} "
              f"infeasible (recorded), {len(done)} tasks already done, "
              f"{total} to run on {args.workers} workers", flush=True)
        if not pending:
            print("nothing to do; collect can run now")
            return cmd_collect(args)

        started = time.time()
        finished = errors = 0
        last_print = 0.0
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(run_task, t) for t in pending]
            for future in as_completed(futures):
                row = future.result()
                append_row(sink, row)          # persisted...
                finished += 1
                if "error" in row:
                    errors += 1
                now = time.time()
                if now - last_print >= 30 or finished == total:
                    rate = finished / max(now - started, 1e-9)
                    eta_h = (total - finished) / max(rate, 1e-9) / 3600.0
                    stamp = time.strftime("%H:%M:%S")
                    print(f"[{stamp}] {finished}/{total} tasks "
                          f"({100.0 * finished / total:.1f}%)  "
                          f"{rate * 60:.1f}/min  eta {eta_h:.1f}h  "
                          f"errors {errors}  last {row['id']} "
                          f"in {row.get('seconds', 0):.1f}s",
                          flush=True)         # ...before printed
                    last_print = now
    print(f"run complete: {finished} tasks, {errors} errors")
    return cmd_collect(args)


def cmd_collect(args) -> int:
    outdir = Path(args.out)
    meta = json.loads((outdir / "meta.json").read_text())
    axes = [atlas.Axis(**a) for a in meta["axes"]]
    vectors = atlas.plan(axes, meta["samples"], meta["plan_seed"])
    if plan_fingerprint(axes, meta["samples"], meta["plan_seed"]) \
            != meta["plan_fingerprint"]:
        # A raise, not an assert: this is the guard against reading rows
        # under the wrong plan, and it must not vanish under `python -O`.
        raise RuntimeError(
            f"{outdir / 'meta.json'} does not reproduce its own plan "
            "fingerprint; the rows cannot be attributed to vectors")

    by_index: dict[int, dict[str, dict]] = {}
    for row in read_rows(outdir / "tasks.jsonl"):
        # Among successes, first write wins: a duplicated task (two runs
        # against one outdir) must not let a later measurement silently
        # replace an earlier one. The one sanctioned replacement is a
        # success over an error -- that is what `--retry-errors` appends,
        # and keeping the stale error over its retried measurement would
        # undo the retry.
        existing = by_index.setdefault(row["index"], {})
        prev = existing.get(row["id"])
        if prev is None or ("error" in prev and "error" not in row):
            existing[row["id"]] = row

    seeds = meta["seeds"]
    expected = (len(meta["horizons"]) * len(seeds)
                + len(sr.HELD_VIX) * len(seeds) + len(seeds))
    survey = atlas.Survey(axes=axes)
    pending = 0
    errors_by_kind: dict[str, int] = {}
    market_draws: dict[tuple, dict[int, int]] = {}
    for index, vector in enumerate(vectors):
        rows = by_index.get(index)
        if not rows:
            pending += 1
            continue
        marker = rows.get(f"{index}:infeasible")
        if marker:
            survey.record(index, vector,
                          error=f"infeasible: {marker['violation']}")
            continue
        failed = [r for r in rows.values() if "error" in r]
        if failed:
            # The kind travels into the survey row, and the row keeps its
            # full parameter vector -- so a reader can test the drops for
            # spatial clustering (errors() rows against the axes) instead
            # of trusting a benign-looking tally. An infrastructure
            # cluster in one corner of the space biases every marginal
            # near it.
            first = failed[0]
            kind = first.get("error_kind", "unclassified")
            errors_by_kind[kind] = errors_by_kind.get(kind, 0) + 1
            survey.record(index, vector,
                          error=f"[{kind}] {first['id']}: {first['error']}")
            continue
        if len(rows) < expected:
            pending += 1
            continue

        outputs: dict[str, float] = {}
        panels = {days: [rows[f"{index}:panel{days}:{s}"]["panel"]
                         for s in seeds] for days in meta["horizons"]}
        for days, batch in panels.items():
            # The graded rows by their own estimators: a level row as a
            # mean, a pooled row over the samples of every seed, and a row
            # absent from every panel omitted rather than medianed over
            # None, which is how a batch with no session at -3 percent on
            # one seed stopped the collect.
            for stat, value in aggregate_panels(batch).items():
                outputs[f"{stat}_{days}"] = value
            # Diagnostics: measured, unbanded, recorded so the map can see
            # them. Correlation persistence (§64) is the first.
            for stat in DIAGNOSTIC_STATS:
                vals = [p[stat] for p in batch if p.get(stat) is not None]
                if vals:
                    outputs[f"{stat}_{days}"] = statistics.median(vals)
        # Free: the slope is a pure function of acf1/5/20, which the panel
        # above already recorded. No extra simulation.
        for _d in meta["horizons"]:
            _sl = decay_slope(outputs, _d)
            if _sl is not None:
                outputs[f"decay_slope_{_d}"] = _sl
        loss = dual_horizon_loss(panels[252], panels[504])
        outputs["loss_252"] = loss["loss_252"]
        outputs["loss_504"] = loss["loss_504"]
        outputs["loss"] = loss["loss"]
        held = [(rows[f"{index}:held{vix:g}:{s}"]["vix"], s,
                 rows[f"{index}:held{vix:g}:{s}"]["vol"],
                 rows[f"{index}:held{vix:g}:{s}"]["corr"])
                for vix in sr.HELD_VIX for s in seeds]
        shock = [(s, rows[f"{index}:shock:{s}"]["ratio"]) for s in seeds]
        gates = sr.aggregate(held, shock, seeds)
        outputs["shock_ratio_median"] = gates["shock_ratio_median"]
        outputs["vol_lever"] = gates["vol_lever"]
        outputs["corr_blend"] = gates["corr_blend"]
        # The crisis state's sector excess, kurtosis and CO-MOVEMENT at VIX
        # 45. §62 named the first as the column the next survey needed;
        # co-movement was added after the crisis-survey run of §102, which
        # could not answer the question it was launched for because
        # cross-sectional correlation at VIX 45 was measured on every row
        # and never surfaced. `corr_blend` is a RATIO of crisis correlation
        # to calm, so a vector that raises calm correlation reads LOW on it
        # while having the higher crisis LEVEL, the thing a preset is judged
        # on. The level is what belongs here. Rows streamed by an
        # older driver lack these, so a resume without them is tolerated.
        for key, name in (("sector_ex", "sector_ex_45"), ("kurt", "kurt_45"),
                          ("corr", "xs_45")):
            vals = [rows[f"{index}:held45:{s}"].get(key) for s in seeds]
            vals = [v for v in vals if v is not None]
            if vals:
                outputs[name] = statistics.median(vals)
        survey.record(index, vector, outputs=outputs)

        for days in meta["horizons"]:
            for s in seeds:
                counts = rows[f"{index}:panel{days}:{s}"]["draws_by_stream"]
                market_draws.setdefault((days, s), {})[index] = \
                    counts.get(lib.CRN_STREAM, -1)

    # The CRN ledger. Across vectors at a fixed seed the market stream's
    # draw count should not move -- when it does, the vector changed the
    # active roster (a delisting under an extreme regime, say), and its
    # panel difference is partly re-aligned noise rather than purely a
    # parameter effect. In a survey that is DATA about the region, not a
    # failure, so it is counted and named rather than asserted on.
    deviating: set[int] = set()
    for key, counts in market_draws.items():
        modal = statistics.mode(counts.values())
        deviating.update(i for i, c in counts.items() if c != modal)

    survey.meta = {
        **{k: meta[k] for k in ("plan_fingerprint", "base_preset", "samples",
                                "plan_seed", "seeds", "horizons",
                                "panel_universe", "gate_universe",
                                "provenance")},
        "resolution": (
            f"{len(seeds)} seeds per vector is a SCREENING resolution: on "
            "the shipped preset eight of ten panel statistics have their "
            "across-seed p10-p90 range crossing a band edge, so these "
            "medians rank and describe -- they do not certify. Thirty "
            "seeds for any verdict."),
        "reparameterisation": (
            "garch_{persistence,alpha_frac,gamma_frac} and "
            "market_vol_{persistence,alpha_frac} replace the raw "
            "alpha/beta/gamma axes; atlas_survey.vector_to_params is the "
            "pure translation"),
        "vectors_pending": pending,
        "errors_by_kind": errors_by_kind,
        "crn_market_deviations": sorted(deviating)[:50],
        "crn_market_deviation_count": len(deviating),
    }
    out_path = outdir / "atlas-survey.json"
    survey.save(str(out_path))
    report_path = write_report(survey, outdir)
    prov = survey.provenance()
    print(f"written: {out_path}")
    print(f"written: {report_path}")
    print(f"rows {prov['rows']}  measured {prov['measured']}  "
          f"errors {prov['errors']}  pending {pending}  "
          f"crn deviations {len(deviating)}")
    return 0


def write_report(survey: atlas.Survey, outdir: Path) -> Path:
    """The first read of the map, written to disk before it is printed."""
    sections: list[str] = []

    def section(title: str, render) -> None:
        try:
            body = render()
        except Exception as exc:  # noqa: BLE001 - a refusal is the content
            body = f"not available: {exc}"
        sections.append(f"== {title} ==\n{body}")

    prov = survey.provenance()
    sections.append(
        f"atlas survey: {prov['measured']} measured of {prov['rows']} "
        f"recorded vectors ({prov['errors']} errors); "
        f"{survey.meta.get('resolution', '')}")
    for output in ("loss", "loss_252", "loss_504",
                   "shock_ratio_median", "vol_lever"):
        section(f"what moves {output}", lambda o=output: survey.explain(o))
    section(
        "the frontier: realism at both horizons against the crisis gates",
        lambda: survey.report_front({"loss_252": "min", "loss_504": "min",
                                     "shock_ratio_median": "max",
                                     "vol_lever": "max"}))

    def candidate_attribution() -> str:
        ship = tradefloor.ModelParams.from_preset(BASE_PRESET).to_dict()
        base = params_to_vector(
            {n: ship[n] for n in tradefloor.ModelParams.settable()})
        candidate = dict(base, crisis_blend_ramp=6.0, crisis_blend_cap=0.98)
        return survey.attribution(base, candidate, "loss")["summary"]

    section(f"attribution: {BASE_PRESET} -> the pt-v4 candidate "
            "(ramp 6.0, cap 0.98), on combined loss", candidate_attribution)

    path = outdir / "atlas-report.txt"
    path.write_text("\n\n".join(sections) + "\n")
    return path


def main() -> int:
    global BASE_PRESET, ONLY
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n", 1)[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("plan", "run", "collect"))
    parser.add_argument("--out", default=None,
                        help="result directory (required for run/collect)")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    parser.add_argument("--base", default=BASE_PRESET,
                        help="preset the ranges are centred on and every "
                             "unsurveyed parameter is pinned to (default: "
                             "%(default)s)")
    parser.add_argument("--only", default=None,
                        help="comma list of axes to survey; every other "
                             "parameter is pinned at --base's value inside "
                             "each vector, so a task still sets all of them")
    parser.add_argument("--plan-seed", type=int, default=DEFAULT_PLAN_SEED)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--limit", type=int, default=None,
                        help="run only the first N vectors -- a smoke run "
                             "before committing a big box to the rest")
    parser.add_argument("--shard", default=None, metavar="I/N",
                        help="run only vectors where index %% N == I, so one "
                             "plan can span N boxes. The plan, its "
                             "fingerprint and the global vector indices are "
                             "identical on every shard, so the tasks.jsonl "
                             "files can be concatenated and "
                             "collected as one run. Spot quota, not money, "
                             "is what caps N.")
    parser.add_argument("--retry-errors", action="store_true",
                        help="re-run tasks whose recorded failure was "
                             "infrastructure (OOM, dead worker) rather "
                             "than a model refusal. Transient failures "
                             "cluster in the expensive corners of the "
                             "space, so leaving them final biases the "
                             "marginals against a region.")
    args = parser.parse_args()
    args.shard_i, args.shard_n = 0, 1
    if args.shard:
        try:
            i, n = (int(x) for x in args.shard.split("/", 1))
        except ValueError:
            raise SystemExit(f"--shard wants I/N, got {args.shard!r}")
        if not (n >= 1 and 0 <= i < n):
            raise SystemExit(
                f"--shard {args.shard}: need N >= 1 and 0 <= I < N")
        args.shard_i, args.shard_n = i, n
    BASE_PRESET = args.base
    ONLY = tuple(x.strip() for x in args.only.split(",") if x.strip()) if args.only else None
    if args.command != "plan" and not args.out:
        parser.error(f"{args.command} needs --out")
    return {"plan": cmd_plan, "run": cmd_run,
            "collect": cmd_collect}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
