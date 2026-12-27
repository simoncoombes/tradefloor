"""The realism envelope, as data: what tradefloor certifies, and what it does not.

The How it is measured page, https://docs.tradefloor.dev/how-its-measured.html, states the
envelope in prose. This module states it in a form a program can read, so a user does not
have to remember a page to find out whether their question is one this
simulator can answer.

Two things live here, and neither is a score.

**Per-statistic intervals** (`intervals`). Every panel statistic is reported
with the spread it actually has across seeds, not as a bare median. A point
estimate from a stochastic simulator invites a precision it does not have.
`abs_return_acf20` is the example, and the number is read out of `CERTIFIED`
below: it reads about +0.0044 at the shipped preset against a seed-to-seed
sd of about 0.047 (`facts.SEED_SD`), so a single seed lands either side of
zero. The
band distance is reported in units of that spread, which
is the same weighting `tradefloor.loss` uses -- so "how far out" is
denominated in the model's own noise rather than in the statistic's
arbitrary units.

**A membership check** (`check`). Given a horizon, the statistics a strategy
leans on, and the shape of the roster, it answers whether the question falls
inside the envelope, and when it does not, says which measurement says so.

## Why there is no single confidence number

`tradefloor.loss.compare_to_real_markets` refuses to emit one realism score,
and this module does not reopen that. Aggregation destroys the only
information that matters here: a model is realistic in some respects, at some
measurement scale, and not others. Modesty has nothing to do with it.

There is also a practical failure mode. A scalar travels and a caveat does
not. "87% realistic" is quotable in a way that "volatility memory reads
below real markets' at every lag and is indistinguishable from zero by lag
30, where real markets stay weakly positive out to lag 60"
is not, so a single number reliably becomes the thing people cite INSTEAD
of the gaps -- which is exactly backwards, because the gaps are what decide
whether a result means anything. A boolean with reasons attached cannot be
quoted without its reasons.

## Provenance

The constants below are measurements, not judgements, and every one is
reproducible from the tooling in `tools/calibration/`. They describe the
shipped default preset, which `PRESET` names.

Nothing here re-checks that at call time. `check` reads these constants and
the question you asked; it never looks at the engine you are about to run.
So if `tradefloor.model_preset()["name"]` is not `PRESET`, this module is
describing a different model than the one you are running and will NOT say
so. The comparison is one line and belongs beside any citation of these
numbers:

    tradefloor.model_preset()["name"] == tradefloor.envelope.PRESET
"""

from __future__ import annotations

import math
import statistics
import textwrap
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from ._arith import ordered_sum
from ._core import (ValidationError, assess_external_flow, calibrated_flow,
                    preset_names)
from . import facts as _facts
from .facts import (CERTIFIED_HORIZON_DAYS, REAL_MARKETS, SEED_SD,
                    SEED_SD_504, band_distance)

#: The preset these measurements describe.
#:
#: pt-v22, the default from 0.11.0. CERTIFIED, MEASURED_504,
#: CERTIFIED_LEVEL and CERTIFIED_CRISIS are written from
#: `presets/pt-v22.json` by `tools/presets/envelope_tables.py`; the typed
#: constants below (DECAY_252, DECAY_SLOPE, MEMORY_VALID_TO_LAG, the
#: structural rows, ROSTER_MEASUREMENT) and the GAPS prose were measured on
#: pt-v21 on 2026-10-05.
PRESET = "pt-v22"

#: The measurement horizon the envelope certifies, in trading days.
#: Not a soft preference, and not a band count either. What holds the
#: horizon here is that `CERTIFIED` was MEASURED here, on thirty seeds and
#: two held-out axes. The 504-day table beside it (`MEASURED_504`) is
#: measured and not certified. At this default, pt-v22, one row is
#: outside it on the 2015-2025 decade bands (`BANDS_504`):
#: `excess_kurtosis`, 6.8414 against a floor of 7.1 (pt-v21: 6.6373;
#: pt-v19: `sector_excess_corr`, 0.0906 against a floor of 0.11). On the ruled
#: bands `score` grades with by default, no row is out at 504 days.
#: `corr_persistence_acf1` was unreadable there until 2026-10-06 and reads
#: 0.3458 against -0.38 to 0.88 (pt-v21: 0.3411).
#:
#: The old reason -- that the thinnest 504-day row cleared its ceiling by
#: only 0.11 -- no longer applies: `annualised_vol_pct` read 33.89 under
#: pt-v12, 30.24 under pt-v14, 28.12 under pt-v16, 25.40 under pt-v18 and
#: 22.58 under pt-v19's fifth composition (23.39 on the 2026-09-14 vector),
#: 21.11 under pt-v20 and 20.44 under pt-v21, against the same 34.0
#: ceiling throughout. The
#: horizon stays 252 because that is where the certification was measured,
#: not because 504 is fragile.
#:
#: CORRECTED 2026-09-14. This comment read "since pt-v12 all fourteen are
#: in band at 504 days as well, and every default since has held them there
#: with more room again", and gave pt-v19's 504-day `annualised_vol_pct` as
#: 23.81. Both described the pt-v19 of `f317f8d` -- pt-v18 plus four dials,
#: `sector_loading` 0.8 -- and not the vector that ships. 23.8123 was that
#: preset's reading, and it stayed in this prose through four regenerations
#: of `MEASURED_504` beneath it (25.1132, 28.9478, 28.0585 and now 23.3899),
#: which is how a figure measured on one vector comes to be quoted for
#: another. `presets/pt-v19.json` read 23.3899 then; it reads 22.5804 on
#: the fifth composition of 2026-09-23, after four more regenerations
#: (24.2780, 23.4833, 24.3476 and 24.7721 on the vectors between).
#:
#: This comment read "three statistics that are in band here leave it by 504
#: days" until 2026-08-27, which described pt-v3. `check` refuses to certify
#: beyond this horizon.
#:
#: Imported from `facts` rather than restated, so the horizon the bands were
#: derived at and the horizon the envelope certifies cannot drift apart: they
#: are one number, and `facts.RULERS_BY_HORIZON` is keyed on it.

#: Measured at the certified horizon: 30 seeds, 40 instruments, 252 days.
#:
#: CORRECTED 2026-09-14, and the correction is about what a count means as
#: much as about its value. This comment read "ALL FOURTEEN in band, at a
#: band-distance loss of 0.0000, and all fourteen again on a held-out
#: 60-name universe", plus "since pt-v12 all fourteen are ALSO in band at
#: 504 days". That is a count quoted as a quality score for the default
#: preset, and the count does not carry that meaning. `facts.REAL_MARKETS`
#: is derived from 2015-2025 windows; the 0.8.0 scoring rule was re-centred
#: on the whole tape and these bands were not, so the count grades a preset
#: against a ruler the project stopped scoring with. A band result is stated
#: as the rows that are out and their distances, never as a bare count.
#:
#: What the rows do at pt-v19's fifth composition (2026-09-23), from
#: `presets/pt-v19.json`: on the 2015-2025 bands of `facts.REAL_MARKETS`,
#: `sector_excess_corr` is out at 0.0904 against a floor of 0.11 at 252
#: days and 0.0906 against 0.11 at 504, and no other row is out. On the
#: ruled bands `score` grades with by default, the record's `misses` are
#: empty in all four cells. The 2026-09-14 vector read 0.1011 and 0.10421
#: on this row, which is what `sector_loading` 0.60 was derived to produce
#: against the whole-tape centre 0.1178; the fifth composition keeps 0.60
#: and reads lower. The values in this dict
#: WERE NOT pt-v19's until 2026-09-14: all fourteen were the pre-31ef261
#: vector's and disagreed with the record, which is `defect-26`. They are
#: written from `presets/pt-v19.json` by `tools/presets/envelope_tables.py`
#: now. The stale `sector_excess_corr` read 0.1809, inside the band, where
#: the measured 0.1011 was outside it, so the row above became visible here
#: only when the table stopped being stale. As an arithmetic check on the
#: dict below rather than as a score, `envelope.score(basis="shipped")`
#: returns thirteen of fourteen shape rows in band at this default, and the
#: row it counts out is `sector_excess_corr`; `envelope.score` on its
#: default ruled basis returns all of them in band.
#:
#: This comment read "nine of ten" until 2026-08-26. It described pt-v3, and
#: survived two era boundaries and four statistics being added to the panel
#: because nothing tests a comment. The counts below are what
#: `envelope.score` actually returns.
#:
#: What "held-out" means here, exactly, because the word carries more weight
#: than it earns if left alone. It means simulation seeds the calibration
#: never drew and a roster it never ran, so it tests that the fit generalises
#: across draws rather than sitting on thirty lucky ones. It does NOT mean a
#: withheld sample of real market data: the bands in `facts.REAL_MARKETS` are
#: derived from real-market windows once and used both to tune and to grade,
#: with no empirical train/test split behind them. And the held-out universe
#: comes from the same `Universe.random()` generator as the training one, a
#: different draw rather than a different market -- `GAPS`
#: "roster-concentration" measures what changes when the roster's sector
#: mix changes. On pt-v19 no graded shape row leaves its band and the level
#: row does.
#: The SHAPE rows only. The level and crisis rows are held in
#: `CERTIFIED_LEVEL` and `CERTIFIED_CRISIS`, because the two kinds are
#: certified separately: a green panel means the fourteen shape rows are in
#: band, and the level and crisis rows are reported beside them with their
#: own verdicts. Those verdicts were red at every default through pt-v16 and
#: green at pt-v18 and pt-v19; the split is a statement about PROTOCOL, not about
#: failure, and it stays whichever way the verdicts read. A row the default
#: preset fails is never widened to pass and never folded into this count.
#: THE FIFTEENTH KEY AND THE FOURTEEN SHAPE ROWS, from 2026-09-22.
#: `crisis_sector_dispersion` joined the library's graded rows
#: (`facts.DISPERSION`), it has a ruled band at both horizons, and this
#: table is what `tools/calibration/preset_panel.py` measures -- `PANEL =
#: tuple(envelope.CERTIFIED)`, so a row reaches the panel artefact, the
#: per-seed rows and the committed record by being added here and by no
#: other route. The count above is still FOURTEEN: the dispersion row is in
#: `facts.DISPERSION` and not in `facts.SHAPE`, so it is in
#: `certify`'s three counts nowhere at all, in no mechanism verdict, and in
#: the "14 of 14" claim nowhere. `score` reports it apart, as
#: `dispersion_in_band` of `dispersion_of`.
#:
#: ITS VALUE IS A MEDIAN OVER THE SEEDS THAT READ IT, AND IT CAN BE `None`.
#: The row needs `facts.CRISIS_DISPERSION_MIN_SESSIONS` (30) sessions above
#: `facts.CRISIS_VIX_THRESHOLD` (30.88) inside the window it is read over,
#: and most 252-day runs of this preset on the certified roster do not hold
#: them. On pt-v22 (the paired run of 2026-11-01) 3 of the 30 seeds read
#: the row and 1.3177 is their median; the record's `dispersion["panel_252"]`
#: carries that count and why each other seed did not read. Three seeds is
#: thin, so read the count beside the value. On the fifth composition
#: (2026-09-23) 4 of the 30 read it, at a median of 1.2029. On the vector before it the
#: entry was `None`: the four seeds measured on 2026-09-22 held 0, 1, 0 and
#: 10 crisis sessions. A preset with no seed that reads the row has NO
#: certified reading at 252 and the honest entry is
#: the row's name against nothing, carried here rather than omitted so that
#: the panel measures it, the record records the absence with the count of
#: readable seeds beside it, and the day a preset holds enough crisis
#: sessions the number lands here by `tools/presets/envelope_tables.py`
#: rather than by somebody noticing. A fabricated 1.0 -- the row's
#: arithmetic floor -- would read as a model with no sector dispersion at
#: all, which is a claim nobody measured.
#:
#: `envelope.certified_panel()` is CERTIFIED without the absent rows, and it
#: is what every caller that GRADES this table reads. `band_distance(None,
#: ...)` is a TypeError, and a row with no reading has no verdict to give.
CERTIFIED: dict[str, float | None] = {
    "annualised_vol_pct": 19.9402,
    "excess_kurtosis": 6.7198,
    "return_acf1": -0.0049,
    "abs_return_acf1": 0.1052,
    "abs_return_acf5": 0.0281,
    "abs_return_acf20": 0.0044,
    "cross_sectional_corr": 0.3115,
    # The two volume rows were re-measured on 2026-10-01 at `ada871e`, after
    # owner decision 1 fixed bar volume (a day bar had read the sum of the
    # day's running totals). Same protocol, roster and seeds; every other
    # row reproduced to the last digit. Before the fix they read 0.5084 and
    # -0.2540. Artefact: tools/presets/results/volume-remeasure-2026-10-01/.
    "volume_abs_return_corr": 0.5928,
    "leverage_effect": -0.0434,
    "volume_change_acf1": -0.2414,
    "corr_asymmetry": 0.0646,
    "corr_asymmetry_lagged": 0.0734,
    "sector_excess_corr": 0.1264,
    "corr_persistence_acf1": 0.0505,
    # Read on 3 of the 30 seeds at this preset, with the reason above.
    # Written by `envelope_tables.py` from the record's `panel_252`, which
    # carries the row only when a seed read it; `dispersion["panel_252"]` on
    # the record carries how many of the thirty did and why the rest did not.
    "crisis_sector_dispersion": 1.3177,
}


def certified_panel() -> dict[str, float]:
    """`CERTIFIED` without the rows the shipped preset could not read.

    A graded panel, for the callers that SCORE this table. `CERTIFIED` is
    allowed to carry `None` for a row the certification run could not read
    -- `crisis_sector_dispersion` needs thirty crisis sessions in the window
    and at 252 days only 4 of the shipped preset's 30 certification seeds
    hold that many -- and a `None` in
    a panel is a `TypeError` inside `band_distance`, one frame down from
    anything that could say what went wrong.

    So the absence is stated once, here, and the callers that grade read
    this rather than filtering it themselves in four spellings. The ones
    that REPORT the table -- `mcp._certified_value`, `red_team`,
    `shapley.certified_column` -- read `CERTIFIED` directly and already
    carry `None` through as "not measured", which is the right answer for a
    reader and the wrong one for a band.
    """
    return {k: v for k, v in CERTIFIED.items() if v is not None}

#: The LEVEL rows the default preset reads at the certified horizon, on
#: `facts.LEVEL_PROTOCOL`'s run -- 252 days, the roster varying WITH the
#: seed, because a level that describes the MODEL cannot be measured on one
#: draw (`facts.AGGREGATE`).
#:
#: `index_drift_pct` is the mean over the 360 seeds of `facts.LEVEL_POOL`,
#: as is `CERTIFIED_CRISIS`'s `index_tail_dn3_pct` pooled over them; the
#: long-run grade reads its D1 on the same seeds by the same estimators.
#: `tools/presets/envelope_tables.py` writes both from the record's
#: `level_protocol["pooled"]`. The record's `certified_level` keeps the
#: certification's thirty-seed mean beside it (pt-v21: 8.8202). The prose
#: below the next paragraph describes the thirty-seed readings of earlier
#: defaults.
#:
#: Measured 2026-09-23 on the box run `ptv19fifth`, at engine commit
#: `4d8f9cf`, pt-v19's fifth composition, by `tools/presets/level_panel.py`
#: and `level_rows.py`. It replaces the reading of each earlier pt-v19
#: vector in turn: 6.3635 (the fourth composition, 2026-09-22), 6.2819
#: (2026-09-20), 6.6238 from the box run `levelproto` at pin `f3cf10e`
#: (2026-09-14), and before that a reading
#: from `b4fix10` at `2d83167`, which described the pt-v19 of that day:
#: nineteen of the preset's coefficients moved at 31ef261 and the block was
#: then deleted by a `record.py --panel` regeneration, leaving this table
#: with nothing measured behind it. That is `defect-26`, and the deletion is
#: why `record.py --panel` now carries the block forward or drops it by
#: name.
#:
#: The outgoing default, pt-v18, was measured on the same build, the same
#: protocol and the same seeds in the same run, and reproduced the four
#: constants its own record publishes to all four printed places, so these
#: readings replace those on one ruler rather than beside another. Those
#: four were first measured at `ee22c65` under 0.6.2 and have reproduced
#: across the 0.7.0 and 0.8.0 boundaries and again on 2026-09-23.
#: `python/tradefloor/presets/pt-v19.json` carries both under
#: `level_protocol`, and `tests/test_preset_records.py` binds this table to
#: it -- the binding `DECAY_252` below still does not have. The table
#: itself is WRITTEN from that record by `tools/presets/envelope_tables.py`
#: rather than typed, since 0.8.0.
#:
#: The protocol is part of the number and not a detail of it: pt-v16 read
#: -13.6431 with the roster varying against +1.9740 with it held, a gap of
#: 15.6 points on one preset, because a drawn roster opens away from fair
#: value by a draw worth several points of first-year drift.
CERTIFIED_LEVEL: dict[str, float] = {
    # pt-v20's graded arm (0.8.5) reads +7.6957 on the level protocol, at
    # position 0.53 of the 2015-2025 band of 2.90 to 11.90 and 0.72 of the
    # ruled band of 1.1 to 10.3, on a thirty-seed standard deviation of
    # 10.41. pt-v20 before its graded arm read +1.1446, below the 2015-2025
    # floor. The control, pt-v19, reproduced its own four published
    # constants on the same build and seeds (paired run in
    # `tools/presets/results/level-rows-pt-v20-2026-09-26.json`). The rest of
    # this comment describes pt-v19, the default in 0.8.0 and 0.8.1.
    #
    # The default preset RETURNS 7.65 per cent a year on its fifth
    # composition, inside the 2015-2025 band of 2.90 to 11.90 at band
    # position 0.53, and inside the ruled band of 1.1 to 10.3 that `score`
    # grades with by default at position 0.71. The 2026-09-14 vector read
    # 6.62 at position 0.41, on a thirty-seed standard error of 1.19 and a
    # thirty-seed standard deviation of 6.52; those two spreads are that
    # vector's and have not been re-read on the fifth composition. pt-v18
    # read 5.7957 at position 0.32; pt-v16 read -13.6431 and was held red
    # here for three eras, and this row exists because of that. The seed
    # spread is wide against the band, so a single seed's first year says
    # almost nothing about the row.
    #
    # pt-v22, over the 360 seeds of `facts.LEVEL_POOL`: a mean of 7.3319 on
    # an across-seed standard error of 0.7100, inside the ruled band of 1.1
    # to 10.3 (the thirty certification seeds read 10.5009). pt-v21 read
    # 7.0047 on 0.6677 (its thirty seeds 8.8202).
    "index_drift_pct": 7.3319,
}

#: The CRISIS rows, reserved for the fear gauge and the index tail, measured
#: on the same run and protocol as the level row (`facts.LEVEL_PROTOCOL`).
#:
#: All three are IN BAND at this default. They are still reported apart from
#: the fourteen shape rows, because they are certified on a different
#: protocol and a green shape panel says nothing about them -- not because
#: they are failing. `check` computes each verdict rather than asserting it;
#: it asserted "held red" here until 0.7.0, which was true of every default
#: through pt-v16 and would have been a false statement the day one held.
CERTIFIED_CRISIS: dict[str, float] = {
    # The -1 per cent row reads 1.9427 on the fifth composition
    # (2026-09-23) in a band of 0.39 to 3.03, at band position 0.59, 0.23
    # ABOVE a centre of 1.71 (1.9359 at the same position on the 2026-09-20
    # vector; 1.7719 at position 0.52 from 2026-09-14). pt-v18 reads 1.5834
    # at position 0.45 and pt-v16 0.9500 at 0.21.
    #
    # THOSE THREE POSITIONS ARE NEW AND THE ROW'S STORY CHANGED WITH THEM.
    # Until 2026-09-15 this band was the 2015-2025 decade's 0.70 to 4.03,
    # where the same three readings sat at 0.32, 0.27 and 0.09, and the
    # sentence here said they were "below centre on every default this
    # project has shipped", which was the reading that made a count of
    # rows-in-band an insufficient answer. Against the whole tape the
    # default is not low: it is a twentieth of the band's width above
    # centre. The model did not move. The ruler did, under
    # `ruling-longest-tape-per-row`, and the old sentence was measuring the
    # decade rather than the model.
    #
    # WHAT DID NOT CHANGE, and it is the half that still says the row is not
    # settled: `loss.rule_table` still scores this row against the decade
    # centre of 2.66, because moving a centre is a scoring-rule change and
    # not a band change. So the row is mid-band on its band and 3.1 tape
    # errors low on its score at the same time. `facts` carries the split in
    # `REAL_MARKETS_PROVENANCE["fear_gauge_dn1"]`.
    #
    # The -3 per cent row reads 5.4237 on the fifth composition, at band
    # position 0.40, 0.67 below the centre of 6.09 (6.4046 at position 0.55
    # on the 2026-09-20 vector; 6.3920 on 52 pooled sessions from
    # 2026-09-14). pt-v18 read
    # 3.2473 at position 0.09, close to the floor of 2.60; pt-v16 read
    # 1.9557 and was BELOW it. The VIX level identity and the symmetric
    # fall-rate are what moved it, and this is the row they were composed to
    # move. Read the session count beside the value: the 2026-09-14 vector
    # stood on 52 sessions, which is thin, against 118 under the pre-31ef261
    # vector, so the median moved on fewer and deeper falls rather than on
    # more of them. The record does not carry the fifth composition's count.
    # pt-v20's graded arm reads 1.6594 and 4.2616 on the two fear rows and
    # 0.8898 on the index tail below (67 sessions at or below -3 per cent in
    # 7,530), all inside their 2015-2025 bands; before its graded arm it
    # read 1.7201, 5.1188 and 0.8234. The comments above and below describe
    # pt-v19's fifth composition.
    "fear_gauge_dn1": 1.9803,
    "fear_gauge_dn3": 5.7468,
    # The index tail row on the same thirty seeds, fifth composition: 86
    # sessions at or below -3 per cent in 7,530, a pooled rate of 1.1421 per
    # cent against the 2015-2025 band of 0.47 to 1.96 (position 0.45) and
    # the ruled band of 0.64 to 2.34 (position 0.30), and a tape centre of
    # 1.2132: 0.1 of a standard error below it. The 2026-09-20 vector read
    # 1.0491 on 79 sessions and the 2026-09-14 vector 0.6906 on 52, where
    # the stochastic level was what held it down. pt-v18 read 1.5803 at
    # position 0.75 on the same build and seeds, so this preset has about
    # seven tenths of pt-v18's crash sessions. The row is the one that says
    # when there are too many crash sessions; the verdict alone does not
    # say whether there are too few.
    #
    # The three counts beside it, which the rate cannot see: 13 of 30 seeds
    # hold no such session (the tape's 35 windows hold 13; pt-v18 held 11),
    # 3 of 30 hold five or more (the tape 7, pt-v18 5), and the worst seed
    # holds 36 (the tape 33, pt-v18 39). More mass at zero than the tape and
    # a far end about the tape's. On the 2026-09-20 vector the three read 19,
    # 3 and 24.
    #
    # GRADED AND COUNTED at this preset since the fifth composition, which
    # set `cycle_stationary_opening` to 1.0: each seed opens at a phase
    # drawn from the stationary law, so year one is no longer an
    # all-expansion opening. Through the 2026-09-22 vector the dial was 0.0
    # and the row was graded and not counted; `envelope.tail_block` carries
    # which as data beside the verdict. The 504-day reading is NOT measured
    # on this vector: the level run is 252 days only, and the year-two
    # figure that stood here (1.2989 per cent) was the pre-31ef261 vector's.
    #
    # pt-v21, pooled over the 360 seeds of `facts.LEVEL_POOL`: 888 sessions
    # at or below -3 per cent in 90,360, a rate of 0.9827 on a standard
    # error of 0.1080, inside the ruled band of 0.64 to 2.34 and below the
    # tape centre of 1.2132. The record's `certified_crisis` keeps the
    # thirty certification seeds' 0.5976 (45 in 7,530) beside it.
    "index_tail_dn3_pct": 1.2450,
}

#: THE STRUCTURAL ROWS: the fourth certification block, and the only one
#: whose rows have no band at all.
#:
#: `CERTIFIED` is the fourteen shape rows, `CERTIFIED_LEVEL` and
#: `CERTIFIED_CRISIS` the rows certified on `facts.LEVEL_PROTOCOL`. All
#: three are graded against a WIDTH: a band that says what a real year could
#: read. This one is not, because its row has no band in this library and
#: `facts.RULED_UNREADABLE` says so at both horizons -- the adoption is
#: ruled and the table entry has never landed.
#:
#: What the row does have is the tape itself: `facts.REAL_VIX_AR1_WINDOWS`
#: is 35 per-window readings at 252 days, median 0.929939 after
#: `debias_ar1`, on a standard error of 0.010997. A centre, an error, and no
#: width is the shape an exact sign test reads, and
#: `facts.structure_verdict` is that test. `certify_structure` runs it on
#: the per-seed panels a certification run already produces.
#:
#: A SECOND GATE BESIDE THE PANEL, NOT A FIFTEENTH PANEL ROW, and that is
#: Simon's ruling and not a convenience. The row enters no `in_band` count,
#: no `misses` list and no mechanism count; it is scored on its own, written
#: onto a record under its own field, and read by a bar of its own.
#: `tools/calibration/preset_panel.py` has measured and reported it,
#: ungraded, since the retain repair, and nothing about that changes: what
#: is new is that a verdict is now taken on it and refused on.
#:
#: THE VALUE IS THE DEFAULT PRESET'S READING, like the three tables above.
#: pt-v22, the default from 0.11.0, reads 0.956265 as the median of thirty
#: seeds at 252 days (the record's panel at e96d64d6, `presets/pt-v22.json`),
#: 0.0263 above the tape's centre, and is REFUSED on both panels: k = 26 of
#: 30 at 252 and 28 held out against a cut of 21. The VIX is more persistent
#: day to day than the tape's. The row is reported and does not gate a preset
#: (the ruling below), and pt-v22 passes the long-run criteria.
#: pt-v21, the default from 0.10.0 to 0.10.2, read 0.955667 (box ptv21c1,
#: `presets/pt-v21.json`), REFUSED at k = 25 and 25.
#: pt-v20, the default from 0.8.5 to 0.9.1, reads 0.930223 on its graded arm as the
#: median of thirty seeds at 252 days (box ptv20g6, `presets/pt-v20.json`)
#: and PASSES on both panels, k = 15 of 30 at 252 and 15 held out against a
#: cut of 21. Before the graded arm it read 0.932337 at the same k (box
#: ptv20g3).
#: pt-v19's fifth composition (2026-09-23) reads 0.933726 as the median of
#: thirty seeds at 252 days and PASSES on both panels, k = 18 of 30 at 252
#: and 17 held out against a cut of 21. The fourth composition read 0.946534
#: and was refused on the held-out seeds (k = 23); the recomposed pt-v19 of
#: 2026-09-20 read 0.954280, 0.0243 above the tape's centre, with k = 25 and
#: 22; the 2026-09-14 vector 0.959419 with k = 21, exactly at the cut, and
#: 28 held out. The outgoing pt-v18 PASSES on both panels, at k = 20 and
#: k = 18. The block was first laid down carrying a refusal rather than
#: withheld until it was green: a row nobody can see is a row nobody fixes.
#: By the owner's ruling of 2026-09-23
#: (`validation/pt-v20/programme/longrun/CRITERIA.md`) the row is REPORTED and investigated and
#: does not gate a preset; the pass bar is the long-run criteria and every
#: ruled band.
CERTIFIED_STRUCTURE: dict[str, float] = {
    "vix_ar1_debiased": 0.956265,  # pt-v21: 0.955667; pt-v20: 0.930223; pt-v19: 0.933726
}

#: The default preset's RISE in each structural row from 252 to 504 days,
#: the second gate's one verdict since 2026-09-21 (`facts.REAL_VIX_AR1_RISE`,
#: `facts.structure_rise_verdict`). None until the record carries the block;
#: `test_structure_gate` binds it to the record once it does. pt-v22 reads
#: +0.001691, 90% interval -0.0033 to +0.0074, BELOW the tape's +0.0120 (the
#: record's panel at e96d64d6): about a seventh of the tape's rise, from a
#: 252-day reading that is already high. Reported and not gated, by the
#: owner's ruling of 2026-09-23. pt-v21 read +0.003709, 90% interval -0.0024
#: to +0.0129, which matched the tape's (box ptv21c1). pt-v20's
#: graded arm reads +0.014582, 90% interval +0.0032 to +0.0241, against the
#: tape's +0.0120 (box ptv20g6); before the arm, +0.015596 [+0.0041, +0.0270].
CERTIFIED_STRUCTURE_RISE: dict[str, float | None] = {
    "vix_ar1_debiased": 0.001691,  # pt-v21: 0.003709; pt-v20: 0.014582; pt-v19: 0.014322
}

#: Bands re-derived at a 504-day window, from the same reference roster and
#: estimators as `facts.REAL_MARKETS`. Scoring a 504-day measurement against
#: the 252-day bands is the wrong ruler, and it flatters the model on
#: kurtosis while being harsher elsewhere -- these are mostly TIGHTER.
BANDS_504: dict[str, tuple[float, float]] = {
    # The level band is an annualised long-run mean whose width is the
    # centre's own uncertainty, so the same band grades a 504-day reading;
    # the model's resolution at 504 days is finer, and the centre's is not.
    "index_drift_pct": (2.9, 11.9),
    # The fear rows' bands are per-session statistics whose real-side
    # derivation is per 252-session window, and a 504-day reading pools
    # twice the sessions against the same real distribution.
    #
    # THE TWO ROWS DIFFER HERE AND THEY DID NOT BEFORE 2026-09-15. The -1
    # per cent row now carries its OWN 504 band, re-derived on 15 non-crisis
    # 504-session windows of the whole tape rather than reusing the 252 one:
    # the windows exist at both lengths, so reusing would be a choice where
    # a derivation was available. It is TIGHTER than the 252 band at both
    # edges, 2.14 wide against 2.64, because pooling twice the sessions per
    # window narrows the spread across them. The -3 per cent row keeps the
    # 252 band at both horizons, because its windows are conditioned on
    # holding at least five qualifying sessions and re-cutting at 504 would
    # change what the condition selects as well as the window length.
    # `facts.REAL_MARKETS_PROVENANCE` carries both derivations.
    "fear_gauge_dn1": (0.59, 2.73),
    "fear_gauge_dn3": (2.60, 9.58),
    # The index tail row's band is a per-SESSION rate, so a longer window
    # measures the same quantity with more sessions rather than a different
    # one, and the 252-day band grades both horizons. That is a derivation
    # and not a reuse: the same construction and the same anchor rule on
    # seventeen non-overlapping 504-return windows of the same series give a
    # centre of 1.2372 (106 hits in 8,568), an across-window sd of 1.6916, a
    # standard error of 0.4103 and a raw band of [0.4797, 1.9946], which
    # rounds outward to [0.47, 2.00] -- the same band within a twentieth of
    # its own width.
    # `facts.INDEX_TAIL_WINDOWS` carries both window sets and
    # `tests/test_reference_windows.py` re-derives both bands from them.
    # What the longer horizon does change is the MODEL's own resolution,
    # which improves by about a third, and `certify` reports that as `se_m`
    # beside the verdict.
    "index_tail_dn3_pct": (0.47, 1.96),
    "annualised_vol_pct": (16.0, 34.0),
    "excess_kurtosis": (7.1, 22.0),
    "return_acf1": (-0.03, 0.04),
    "abs_return_acf1": (0.04, 0.22),
    "abs_return_acf5": (0.02, 0.10),
    "abs_return_acf20": (-0.02, 0.07),
    "cross_sectional_corr": (0.23, 0.41),
    "volume_abs_return_corr": (0.48, 0.65),
    "leverage_effect": (-0.13, 0.02),
    "volume_change_acf1": (-0.29, -0.21),
    "corr_asymmetry": (-0.04, 0.13),
    "corr_asymmetry_lagged": (-0.10, 0.47),
    "sector_excess_corr": (0.11, 0.22),
    "corr_persistence_acf1": (0.19, 0.49),
}

# So `facts.check_ruler_horizon` can identify this table when it arrives as an
# argument. `facts` cannot name it -- `envelope` imports `facts`, not the
# other way -- and a table the checker cannot identify is a table it cannot
# refuse.
_facts.register_ruler_table(BANDS_504, 504, "envelope.BANDS_504")

# And its BASIS, because this is the table `score` actually grades a 504-day
# panel with and it was the one band table in the library with no entry in
# `facts.BAND_BASIS`. A table that can grade a record and cannot say what it
# is, is the defect that dict exists for; leaving the library's own 504 ruler
# out of it would have been that defect with a smaller blast radius.
_facts.BAND_BASIS["envelope.BANDS_504"] = {
    "era": "2015-07..2025-07",
    "roster": "the certified forty, exactly",
    "n_windows": 5,
    "rule": "spread",
    "tolerance": 0.16800,
    "rows": len(BANDS_504),
    "note": "the fourteen shape rows of facts.REAL_MARKETS_504 plus the "
            "level and crisis rows carrying their 252-day bands, each "
            "argued inline above. It is NOT facts.REAL_MARKETS_504: that "
            "table has fourteen rows and this one has seventeen, and "
            "facts.report and preset_panel grade the same 504-day panel "
            "against the fourteen-row one",
}

#: The seventeen-row ruler per horizon, which is what `score` grades with.
#: `facts.RULERS_BY_HORIZON` holds the fourteen shape rows at 504;
#: `BANDS_504` adds the level and crisis rows carrying their 252-day bands,
#: with the argument for each stated inline above. Keyed on the horizon and
#: looked up rather than chosen by `horizon_days > 252`, which is what let a
#: 756-day or 1,008-day panel be scored against the 504-day bands without
#: anything saying so.
#:
#: The names are module-qualified and they name the table this function
#: ACTUALLY grades with. `score` reported `"REAL_MARKETS_504"` at 504 days
#: while scoring against `BANDS_504`, which is a different table with three
#: more rows -- a small thing, and the same shape as every finding this
#: branch is repairing: a label asserting a provenance the code did not have.
RULERS_BY_HORIZON: dict[int, tuple[dict[str, tuple[float, float]],
                                   dict[str, float], str]] = {
    CERTIFIED_HORIZON_DAYS: (REAL_MARKETS, SEED_SD, "facts.REAL_MARKETS"),
    504: (BANDS_504, SEED_SD_504, "envelope.BANDS_504"),
}

#: The same lookup with the BASIS as its first key, because a horizon does
#: not determine a band table and pretending it does is the defect this
#: block repairs.
#:
#: `shipped` is the 2015-2025 decade set above, unchanged, and it is still
#: what every existing caller gets. `ruled` is the band the project ACTUALLY
#: RULED: `ruling-the-ruler-is-the-universal-band` for the fourteen shape
#: rows and `ruling-longest-tape-per-row` for the two whole-record rows.
#: Until this dict landed the ruled table was registered in
#: `facts._KNOWN_TABLES` and read by nothing, so the release bar was ruled
#: against one object and computed against another.
#:
#: THE DEFAULT IS `ruled` SINCE 2026-09-15. It read `shipped` from the day
#: this dict landed until then, on the argument that flipping it would move
#: every count in forty-odd tools and tests in one commit. That argument
#: was about cost, not about which band is right, and the ruling it was
#: waiting on -- `ruling-the-ruler-is-the-universal-band` -- had already
#: been made. While it read `shipped`, `facts.REAL_MARKETS` was what
#: actually graded every caller that did not know to ask for a basis, which
#: is every caller written before the argument existed. The one name that
#: carries it is `facts.DEFAULT_BAND_BASIS`, imported below; the provenance
#: is stated there.
RULERS_BY_BASIS: dict[str, dict[int, tuple[dict[str, tuple[float, float]],
                                           dict[str, float], str]]] = {
    "shipped": RULERS_BY_HORIZON,
    "ruled": {
        CERTIFIED_HORIZON_DAYS: (_facts.REAL_MARKETS_RULED, SEED_SD,
                                 "facts.REAL_MARKETS_RULED"),
        504: (_facts.REAL_MARKETS_RULED_504, SEED_SD_504,
              "facts.REAL_MARKETS_RULED_504"),
    },
}

#: The basis `score` grades with when a caller names none. RE-EXPORTED, not
#: redefined: `facts` needs the same default for `compare_to_real_markets`
#: and `report`, `envelope` imports `facts` and not the reverse, so the one
#: definition lives there and every producer in the library reads it. Two
#: modules each holding their own "the default" is how the shipped library
#: came to grade a panel two different ways at 504 days.
DEFAULT_BAND_BASIS = _facts.DEFAULT_BAND_BASIS

#: The basis the RELEASE BAR is read on, which is not the same question.
#: `certify` reports this one beside the default and stamps both bases.
BAR_BAND_BASIS = "ruled"

#: The same panel at 504 days, against `BANDS_504`.
#:
#: CORRECTED 2026-09-14. This comment opened "ALL FOURTEEN in band against
#: `BANDS_504`, which pt-v12 was the first preset to manage", after reading
#: "five of ten" until 2026-08-26 (pt-v3, against the ten-statistic panel of
#: the time) and then "thirteen of fourteen, missing only
#: volume_change_acf1" (pt-v10 and pt-v11). Each of those quoted a count as
#: a preset's quality figure, which it is not: `BANDS_504` is derived from
#: 2015-2025 windows and the 0.8.0 scoring rule is not. At pt-v19's fifth
#: composition the row out at this horizon is `sector_excess_corr`, 0.0906
#: against a floor of 0.11 (0.10421 on the 2026-09-14 vector), and it is the
#: only one. On the ruled 504-day bands no row is out. The values below were
#: stale in the same way
#: `CERTIFIED` was (`defect-26`) and were rewritten from the record on
#: 2026-09-14. Two rows changed their verdict when they stopped being stale:
#: `sector_excess_corr` read 0.1829 inside the band against a measured
#: 0.1042 outside it, and `corr_persistence_acf1` read 0.1493 BELOW the
#: floor of 0.19 against a measured 0.3293 inside. The stale table was wrong
#: in both directions.
#:
#: Read the headroom, not just the count. Under pt-v12 this table's thinnest
#: row was `annualised_vol_pct` at 33.89 against a ceiling of 34.0 -- 0.11 of
#: room on a statistic whose seed spread is far wider, so the count was
#: genuine but would have flipped on a change that barely moved the model.
#: pt-v19's fifth composition reads 22.5804 there, 11.42 of room, having
#: widened it at each of the 0.6.0, 0.7.0 and 0.8.0 boundaries. That figure
#: read 23.81 here until 2026-09-14, which was the four-dial pt-v19 of
#: `f317f8d`, and 23.3899 until 2026-09-23, which was the 2026-09-14 vector.
#:
#: The count is still MEASURED rather than certified: the certified horizon
#: is 252 because that is where `CERTIFIED` was measured.
#:
#: FIFTEEN KEYS SINCE 2026-09-22, for `CERTIFIED`'s reason and with the same
#: possible `None`: `record["panel_504"]` is what `envelope_tables.py` writes
#: this table from, and a table that cannot hold the row the record carries
#: would make the tool refuse every future record as a schema change. The
#: row READS more often at 504 than at 252, since twice the window is twice
#: the chance of thirty crisis sessions: on the fifth composition 9 of the
#: 30 seeds read it at 504 days against 4 at 252, and 1.3462 is their
#: median (`dispersion["panel_504"]` on the record). On 2026-09-22 two of
#: four measured seeds read it at 504 against none at 252.
#:
#: The count above stays FOURTEEN and so does the `out` list in `check`: the
#: dispersion row is graded on `facts.REAL_MARKETS_RULED_504` and is not in
#: `BANDS_504`, and the count is over the rows this table can be graded by.
MEASURED_504: dict[str, float | None] = {
    "annualised_vol_pct": 20.9822,
    "excess_kurtosis": 6.8414,
    "return_acf1": 0.0035,
    "abs_return_acf1": 0.1171,
    "abs_return_acf5": 0.0551,
    "abs_return_acf20": 0.0293,
    "cross_sectional_corr": 0.3210,
    # Re-measured on the fixed bars on 2026-10-01, as in `CERTIFIED`. Before
    # the fix they read 0.5614 and -0.2415. On pt-v22 0.5863 is 0.0437 under
    # the ruled ceiling of 0.63 (`facts.REAL_MARKETS_RULED_504`), about one
    # 504-day seed sd (0.0439), and 2 of the 30 seeds read above 0.63.
    "volume_abs_return_corr": 0.5863,
    "leverage_effect": -0.0495,
    "volume_change_acf1": -0.2406,
    "corr_asymmetry": 0.0780,
    "corr_asymmetry_lagged": 0.0878,
    "sector_excess_corr": 0.1221,
    "corr_persistence_acf1": 0.3458,
    # Read on 9 of the 30 seeds at this preset, and the value is their
    # median. See the note above and `CERTIFIED`'s.
    "crisis_sector_dispersion": 1.1903,
}

#: |return| autocorrelation at the certified horizon, against real markets.
#:
#: MEASURED 2026-10-05 on pt-v21, the default from 0.10.0 to 0.10.2, on the
#: 0.10.0 engine, with the same `decay.py` and protocol as the pt-v20 run below:
#: the roster held at `Universe.random(40, seed=111)`, seeds 101 to 130, 252
#: days, each lag the median across names and then across seeds. pt-v20 ran
#: beside it on the same build and reproduces its curve below to four
#: places, and pt-v21's lags 1, 5 and 20 reproduce its record's
#: `abs_return_acf1`, `abs_return_acf5` and `abs_return_acf20`. The table is
#: written to five places, because at four the near-zero lags 12 and 20 move
#: the slope fit below by 0.007.
#:
#: pt-v21 reads 0.0948 at lag one against real markets' 0.1071, 89 per cent
#: of real, inside the ten real 2015-2025 one-year windows. The memory then
#: dies faster than real: 39 per cent of
#: real at lag 5, a quarter at lag 8, an eighth at lag 12 and 4 per cent at
#: lag 20. Lags 1 to 8 are positive by more than one thirty-seed bootstrap
#: standard error (lag 8: +0.0112 +/- 0.0050, positive on 23 of 30 seeds).
#: Lags 12 and 20 are not distinguishable from zero (+0.0037 +/- 0.0051 and
#: +0.0012 +/- 0.0039, positive on 16 of 30 each). Lags 30, 45 and 60 are
#: RESOLVED negative (-0.0058 +/- 0.0027, -0.0119 +/- 0.0033 and -0.0062 +/-
#: 0.0015), where real markets stay weakly positive.
#:
#: The pt-v20 curve, its history and the runs before it:
#:
#: RE-MEASURED 2026-09-26 on pt-v20's graded arm, the vector 0.8.5 ships
#: (`garch_beta` 0.7905, known-answer digest `72485a9f`), on the protocol
#: `CERTIFIED` is measured on: the roster HELD at
#: `Universe.random(40, seed=111)`, seeds 101 to 130, 252 days, each lag the
#: median across names and then across seeds. The run is the engine
#: repository's fleet run `envgaps-085` at `ba3f020` on `integration/0.8.5`,
#: with docs080's `decay.py` unchanged; the script and the artefacts are in
#: `tools/calibration/results/envgaps-085-2026-09-26/`. pt-v19 ran beside it
#: on the same build and reproduces docs080's curve, slope and error to the
#: last place. Lags 1, 5 and 20 ARE `CERTIFIED`'s `abs_return_acf1`,
#: `abs_return_acf5` and `abs_return_acf20`, and the run reproduces all three
#: of pt-v20's to four places.
#:
#: pt-v20 reads BELOW real at every measured lag, from 0.0282 against 0.1071
#: at lag one, about a quarter of real (pt-v19: 0.0486, less than half). It
#: is about a third of real at lag 5 and a sixth at lags 8 and 20. Every lag
#: from 1 to 20 is positive by more than one thirty-seed bootstrap standard
#: error, but past lag 5 only just: lag 8 reads +0.0071 +/- 0.0042, lag 12
#: +0.0083 +/- 0.0055 and lag 20 +0.0044 +/- 0.0036, positive on 21, 21 and
#: 19 of 30 seeds (pt-v19's lag 20: +0.0085 +/- 0.0042 on 21 of 30). It is
#: not distinguishable from zero at lag 30 (+0.0004 +/- 0.0045; pt-v19:
#: +0.0033 +/- 0.0047). It is RESOLVED negative at lag 45 (-0.0092 +/-
#: 0.0027, 3.4 standard errors) and at lag 60 (-0.0123 +/- 0.0026, negative
#: on 25 of 30 seeds), where real markets stay weakly positive. pt-v19's lags
#: 45 and 60 were negative at about 1.3 standard errors each, so the tail is
#: worse on pt-v20.
#:
#: The same jobs ran twice on earlier pt-v20 vectors and are superseded by
#: this run: `envgaps-pt-v20` at `20269e3` (known answer `b0ef10ef`, the
#: first composition) read 0.0342, 0.0353, 0.0227, 0.0221, 0.0077, 0.0054,
#: 0.0101, 0.0010, -0.0055 and -0.0084 and was folded here from 2026-09-24
#: to 2026-09-26; `envgaps-pt-v20-final` at `0b8dbbc` (`garch_beta` 0.85, a
#: vector that did not ship) read 0.0439 at lag one and was never folded.
#: The first run's artefacts are stored beside this one's; the second's are
#: on the branch `envgaps/pt-v20-final` (6fa7462).
#:
#: pt-v19's curve (docs080, engine `ed15e73`, the same protocol) read 0.0486,
#: 0.0336, 0.0359, 0.0237, 0.0208, 0.0185, 0.0085, 0.0033, -0.0074 and
#: -0.0044 at lags 1, 2, 3, 5, 8, 12, 20, 30, 45 and 60. The script that
#: measures the curve is `decay.py`, which ships inside each run's scripts;
#: this run's copy is
#: `tools/calibration/results/envgaps-085-2026-09-26/scripts/decay.py`.
#:
#: The table read the 2026-09-14 pt-v19 vector's curve until pt-v19's own
#: re-measurement:
#: 0.0477, 0.0298, 0.0293, 0.0188, 0.0197, 0.0155, 0.0017, -0.0009, -0.0076
#: and -0.0059, resolved to lag 12 only and negative at about two and a half
#: standard errors by lag 45. pt-v19 was recomposed four times after that
#: vector, most recently on 2026-09-23 (4d8f9cf), and the curve was not
#: re-run until 2026-09-24, so 0.8.0 shipped the 2026-09-14 curve with a
#: note saying it had not been re-measured. Lags 1, 5 and 20 of each curve
#: agreed with `CERTIFIED` on the vector it was measured on.
#:
#: REPLACED, NOT UPDATED, 2026-09-14, and the distinction is the finding.
#: This table read 0.1413, 0.1063, 0.0897, 0.0496, 0.0371, 0.0173, 0.0082,
#: -0.0052, -0.0120 and -0.0142, published as pt-v14's and carried unchanged
#: across pt-v16, pt-v18 and pt-v19 while every other constant in this module
#: moved at 0.6.0, 0.7.0 and 0.8.0. Re-measuring pt-v14 itself on the
#: protocol above does not reproduce it: lag one reads 0.0721 against the
#: published 0.1413, lag two 0.0535 against 0.1063, lag three 0.0474 against
#: 0.0897, while lag 20 reads 0.0078 against 0.0082 and lag 45 -0.0126
#: against -0.0120. The head was about twice the measured value and the tail
#: sat inside the seed error, which is the shape of a different MEASUREMENT
#: rather than of a different preset -- and the protocol the old curve was
#: taken on is recorded in no file in either repository. So there was no
#: ruler on which the retired values and these are the same quantity, and
#: they were replaced rather than corrected.
#:
#: What must NOT fill this table: `atlas_survey.decay_slope` fits the same
#: quantity through lags 1, 5 and 20 only. Substituting it would put a
#: three-point estimator and a ten-point one under one name, which is the
#: error this project has made three times and documents in
#: `facts.REAL_TAIL3`, `crisisprobe-frontier` and the VIX AR1 row.
#:
#: This table is still TYPED rather than written from the preset record, and
#: that is the remaining half of the defect rather than an accident of
#: formatting: `tools/presets/envelope_tables.py` rewrites
#: `dict[str, float]` literals one row per line and this is a
#: `dict[int, float]`. It is written one lag per line so that a fifth entry
#: in that tool's `TABLES` reaches it.
DECAY_252: dict[int, float] = {
    1: 0.09479,
    2: 0.05853,
    3: 0.04360,
    5: 0.02041,
    8: 0.01124,
    12: 0.00374,
    20: 0.00115,
    30: -0.00579,
    45: -0.01188,
    60: -0.00620,
}
REAL_DECAY: dict[int, float] = {
    1: 0.1071, 5: 0.0518, 8: 0.0453, 12: 0.0295, 20: 0.0286,
    30: 0.0179, 60: 0.0054,
}
#: Log-log slope over lags 1, 2, 3, 5, 8, 12 and 20 of `DECAY_252`. Real
#: markets decay hyperbolically, and this model is built from exponentials.
#:
#: -1.466 on pt-v21 (2026-10-05, the run named above), with a bootstrap
#: standard error of 0.239 over the thirty seeds. On 55 per cent of
#: resamples some lag inside the fit range is non-positive and the slope does
#: not exist, because lags 12 and 20 sit at zero. Real markets read -0.436,
#: which is 1.03 away, about 4.3 standard errors: the memory decays far
#: faster than real, and at thirty seeds that is resolved. The defect is the
#: shape of the curve after lag one.
#:
#: -0.676 on pt-v20 (2026-09-26, run `envgaps-085`, named above), with a
#: bootstrap standard error of 0.188 over the thirty seeds. On 8.2 per cent
#: of resamples some lag inside the fit range is non-positive and the slope
#: does not exist, because lags 8 to 20 sit barely above zero. Real markets
#: read -0.436, which is 0.240 away, about 1.3 standard errors: steeper than
#: real, and not resolved as different at thirty seeds. The LEVEL is the
#: plainer defect, because the curve sits below real at every lag, and so is
#: the tail past lag 20. The first pt-v20 composition read -0.615 +/- 0.129
#: (run `envgaps-pt-v20`, no slope on 1.65 per cent of resamples), which this
#: constant quoted from 2026-09-24 to 2026-09-26.
#:
#: pt-v19: -0.515 +/- 0.109, no slope on 1.2 per cent of resamples, 0.079
#: from real and inside one standard error (docs080, the curve named above;
#: the envgaps-085 run reproduces it). docs080 also refit pt-v18 at
#: -0.648 +/- 0.139, which reproduces the -0.6476 below.
#:
#: This constant read -0.859 from 2026-09-14 until 2026-09-24, fitted on the
#: 2026-09-14 pt-v19 vector's curve, with a bootstrap standard error of 0.199, no
#: slope on 28 per cent of resamples, and a ratio to real of 1.97x. 0.8.0
#: shipped that figure, labelled as the 2026-09-14 vector's.
#:
#: The value read -0.953 while `DECAY_252` was pt-v14's. Refitting the new
#: curve moved it by less than one standard error, which is the honest
#: reading and not a reason to have left it: the curve moved by a factor of
#: three at lag one and the slope did not, because a slope is a ratio of
#: shape to level and that change was mostly level. Neighbouring defaults
#: refit to -0.7368 (pt-v14), -1.4832 (pt-v16) and -0.6476 (pt-v18), so the
#: quantity is not monotone across defaults and pt-v16's is undefined on
#: half its own resamples.
DECAY_SLOPE = -1.466  # pt-v20: -0.676, pt-v19: -0.515
REAL_DECAY_SLOPE = -0.436

#: The last lag at which the model's volatility memory is resolved as
#: positive. Beyond it the memory is indistinguishable from zero and then
#: reads negative, so a strategy reading volatility over a longer window is
#: reading a process that stops predicting where the market persists.
#:
#: 8 on pt-v21 (2026-10-05, the run named above): lag 8 reads +0.0112 +/-
#: 0.0050, 2.3 standard errors, positive on 23 of 30 seeds; lags 12 and 20
#: are within one standard error of zero, and lag 30 is resolved negative.
#: So a strategy reading volatility over more than eight sessions is reading
#: memory this model does not have.
#:
#: 20 on pt-v20 (2026-09-26, run `envgaps-085`), and only just: lag 20 reads
#: +0.0044 +/- 0.0036, 1.2 standard errors, positive on 19 of 30 seeds, and
#: lags 8 and 12 are positive by 1.7 and 1.5. Lag 30 reads +0.0004 +/-
#: 0.0045, which settles nothing, and lag 45 is resolved negative. The first
#: pt-v20 composition (run `envgaps-pt-v20`) also gave 20, with lag 20 at
#: +0.0101 +/- 0.0031. pt-v19: 20, on its fifth composition's curve
#: (docs080), where lag 20 read +0.0085 +/- 0.0042 on 21 of 30 seeds and lag
#: 30 +0.0033 +/- 0.0047.
#: It read 12 from 2026-09-14 on
#: the previous vector, where lag 20 stood at +0.0017 against a standard
#: error of 0.0050 and the last lag positive by more than one standard error
#: was 12 (+0.0155 +/- 0.0041), and 20 before that from pt-v14's curve,
#: where lag 20 stood at +0.0082. The move back to 20 loosens what this
#: module forbids, because the curve under it moved.
MEMORY_VALID_TO_LAG = 8

#: The concentrated sector mixes the roster measurement ran, as counts out
#: of forty. They are `SHAPES` in `tools/calibration/roster_shapes.py` less
#: the balanced mix `Universe.random` deals. `check` takes one of these
#: names as `sector_concentrated`. A roster matching none of them was not
#: measured, and `sector_concentrated=True` does not say which mix it is,
#: so `check` refuses both.
ROSTER_SHAPES: dict[str, dict[str, int]] = {
    "sp500_like": {
        "technology": 13, "financial_services": 5, "healthcare": 5,
        "consumer_discretionary": 4, "industrials": 3, "consumer_staples": 3,
        "energy": 2, "telecommunications": 2, "utilities": 1,
        "real_estate": 1, "materials": 1,
    },
    "tech_heavy": {"technology": 24, "consumer_discretionary": 6,
                   "healthcare": 5, "financial_services": 5},
    "all_technology": {"technology": 40},
    "defensive": {"consumer_staples": 10, "utilities": 10, "healthcare": 10,
                  "real_estate": 10},
}

#: Where the roster measurement comes from. The certified forty names
#: (universe seed 111) are relabelled to each mix, so sector is the only
#: thing that changes, and each mix runs seeds 101 to 130 at 252 and 504
#: days. `measurements/roster-shapes-pt-v19.json` is the run's output as
#: collected, and `tests/test_envelope.py` re-scores it against the tables
#: below.
#:
#: `check` accepts a concentrated roster only for a question on the preset
#: named here. The preset is `check`'s `preset` argument, `PRESET` when it
#: is not passed, so a new default loses the grant until it is measured
#: again. The default was pt-v20 from 0.8.5 and pt-v21 from 0.10.0, and is
#: pt-v22 from 0.11.0. The mixes are pt-v19's, so
#: a caller whose run names pt-v19 keeps the grant and every other caller
#: is refused. The same run on pt-v20 is kept as
#: `measurements/roster-shapes-pt-v20.json` and grants nothing: two mixes
#: miss `volume_abs_return_corr` at 504 days there. The run on pt-v21
#: (2026-10-05) is `measurements/roster-shapes-pt-v21.json` and grants
#: nothing for the same reason: the technology-heavy and all-technology
#: mixes miss `volume_abs_return_corr` at 504 days.
ROSTER_MEASUREMENT: dict[str, Any] = {
    "preset": "pt-v19",
    "run": "docs080b",
    "date": "2026-09-24",
    "tool": "tools/calibration/roster_shapes.py",
    "record": "measurements/roster-shapes-pt-v19.json",
    "seeds": tuple(range(101, 131)),
    "universe_seed": 111,
    "horizons": (252, 504),
    "basis": "ruled",
}


def _shape_rows(*without: str) -> tuple[str, ...]:
    return tuple(k for k in _facts.SHAPE if k not in without)


#: The shape rows each mix held in band on the ruled bands, per horizon.
#: Every row the bands could grade was in band for every mix. One row is
#: left out where the measurement could not grade it: `sector_excess_corr`
#: is undefined on an all-technology roster, because it asks how far a name
#: moves with its own industry beyond the market, and with one sector the
#: two are the same. `corr_persistence_acf1` was left out at 504 days too
#: until 2026-10-06, when the ruled table gained its two-year band; the
#: four mixes of the pt-v19 run read 0.3427 to 0.4287 there, against a band
#: of -0.38 to 0.88.
ROSTER_SHAPE_ROWS: dict[str, dict[int, tuple[str, ...]]] = {
    "sp500_like": {252: _shape_rows(), 504: _shape_rows()},
    "tech_heavy": {252: _shape_rows(), 504: _shape_rows()},
    "all_technology": {252: _shape_rows("sector_excess_corr"),
                       504: _shape_rows("sector_excess_corr")},
    "defensive": {252: _shape_rows(), 504: _shape_rows()},
}

#: `index_drift_pct` on the held roster, the median over the thirty seeds
#: at 252 and 504 days. The level row is certified on
#: `facts.LEVEL_PROTOCOL`, where the roster varies with the seed and the
#: estimator is a mean, so these readings certify nothing. They are kept
#: because they show the level row moving with the mix: the balanced
#: roster reads inside the ruled band of 1.1 to 10.3 and every
#: concentrated mix reads above it.
ROSTER_INDEX_DRIFT: dict[str, tuple[float, float]] = {
    "balanced": (4.8522, 5.4489),
    "sp500_like": (18.2124, 12.4087),
    "tech_heavy": (34.4531, 20.3449),
    "all_technology": (52.7374, 29.1161),
    "defensive": (22.0414, 13.8965),
}


@dataclass(frozen=True)
class Gap:
    """One measured way the model departs from real markets.

    `forbids` is the operative field: a gap nobody can act on is trivia.
    """

    id: str
    summary: str
    detail: str
    forbids: str
    statistics: tuple[str, ...] = ()
    #: None when the gap applies at every horizon.
    beyond_days: int | None = None
    #: Selectable presets that bring this gap's statistics into band.
    #:
    #: Empty for a gap nothing closes. A preset named here is NOT a
    #: certification: `CERTIFIED` is measured on the shipped preset, and this
    #: field says only that another one, which a caller has to ask for by
    #: name, does not carry the gap. A reader who needs it closed can select
    #: that preset and give up the certification, and that trade is theirs to
    #: make rather than one this module makes quietly by moving the default.
    closed_by: tuple[str, ...] = ()


def _sector_reading() -> str:
    """`sector_excess_corr`'s own reading and distance, read off the tables.

    The `scenario-magnitude` gap used to TYPE this pair. It said "in band on
    the shipped preset, 0.2081 at 252 days and 0.1817 at 504 against bands
    starting at 0.11" from 0.2.0 until 2026-09-14, and 0.1817 is pt-v13's
    504-day reading to four places. Across five defaults the shipped preset
    walked down to 0.1011 and 0.1042 and left the band, and the sentence did
    not move, so the module published a PASS on a row its own `CERTIFIED`
    table twenty lines away says misses. A gap that restates a number this
    module already publishes will eventually restate a stale one, so this one
    reads `CERTIFIED` and `MEASURED_504`, which
    `tools/presets/envelope_tables.py` writes from `presets/pt-v19.json` and
    `tests/test_preset_records.py` binds to it. The sentence can now only go
    stale if the record does, and that already fails a test.

    The VERDICT is deliberately not stated here, by either name. Which band
    applies is still open: on the 2015-2025 bands these tables carry the row
    is outside at both horizons, and on the wider 1987-2025 band, whose floor
    is 0.04 at 252 and 0.06 at 504, the same readings are inside at both.
    Picking one so the sentence resolves is the error the sentence already
    made in the other direction.
    """
    v252 = CERTIFIED["sector_excess_corr"]
    v504 = MEASURED_504["sector_excess_corr"]
    b252 = REAL_MARKETS["sector_excess_corr"]
    b504 = BANDS_504["sector_excess_corr"]
    say = [f"{d:.4f} outside {b}" if d else f"inside {b}"
           for d, b in ((band_distance(v252, *b252), b252),
                        (band_distance(v504, *b504), b504))]
    return (f"{v252:.4f} at 252 days ({say[0]}) and {v504:.4f} at 504 days "
            f"({say[1]})")


#: `abs_return_acf1`'s band on the default basis, for the decay-shape gap
#: below. That gap typed the 2015-2025 decade band, 0.02 to 0.22, until
#: 0.8.5, while `score` and `certified` graded the row on 0.02 to 0.17.
_ACF1_BAND = RULERS_BY_BASIS[DEFAULT_BAND_BASIS][CERTIFIED_HORIZON_DAYS][0][
    "abs_return_acf1"]

GAPS: tuple[Gap, ...] = (
    # RETIRED 2026-08-26: the "volume-change" gap. It read that
    # volume_change_acf1 sat about 2.2 seed-sd outside its tighter 504-day
    # band and was the only row of fourteen to miss at that horizon. pt-v12
    # reads -0.2572 at 504 days against a band of -0.29 to -0.21 and -0.2656
    # at 252, comfortably inside both, so the restriction it carried is
    # lifted rather than reworded.
    #
    # Worth remembering what this gap claimed before it was closed. Its first
    # version said the row was UNREACHABLE without spending a passing
    # statistic; that was withdrawn when pt-v10 held both rows at 252 days,
    # and the gap was rewritten as "a horizon problem, not a trade-off". Then
    # the horizon half closed too, and neither closure came from the volume
    # mechanisms three calibration sections were spent on: it came from a
    # literal 4.0 in tick.rs that saturated volume's response to a name's own
    # move at a four percent day. Two confident structural claims about one
    # statistic, both wrong, both refuted by measurement.
    Gap(
        id="horizon",
        summary="the certified horizon is 252 days",
        detail=(
            "Against bands re-derived at the matching window, the shipped "
            "pt-v21 holds all fourteen shape rows at 504 days on the "
            "ruled band.\n\n"
            "The certified horizon stays at 252 days because CERTIFIED, the "
            "table this module certifies, is measured at 252 days on thirty "
            "seeds. The 504-day table is measured and not certified. "
            "Headroom no longer argues for the limit: annualised_vol_pct "
            "reads 20.44 at 504 days on pt-v21, 13.56 inside its band.\n\n"
            "Nothing runs away over ten years. Clustering at lags one and "
            "five stays inside its ruled bands at every horizon measured. "
            "The decay curve is the defect past a few days, and the "
            "decay-shape gap carries it.\n\n"
            "The longer horizons are measured on pt-v21. "
            "tools/calibration/long_horizon.py runs 756, 1260 and 2520 days "
            "on thirty seeds. At every one of them the panel holds all 14 "
            "shape rows on the ruled 504-day bands and on the 2015-2025 "
            "504-day bands. Both rulers are 504-day bands, quoted at ten "
            "years only because no ten-year bands have been derived. "
            "tools/calibration/memory_vs_drift.py reads annualised "
            "volatility year by year over ten years on twenty seeds, and "
            "needs no band: on pt-v21 18.3, 19.1, 20.1, 19.1, 19.2, 19.9, "
            "19.1, 19.1, 18.6 and 18.2 percent, so volatility wanders "
            "without a trend and ends 1 per cent below year one.\n\n"
            "For the shipped preset's own long run, "
            "`preset_record()[\"long_run\"]` carries 270 21-year "
            "histories scored against 40 long-run criteria. So a "
            "five-year study is reading numbers that exist and are "
            "published. What it does not have is a band derived at its own "
            "horizon, and no committed tool derives one. That keeps the "
            "certification at 252 days."
        ),
        forbids="multi-year backtests, and anything keyed on volatility dynamics beyond one year",
        statistics=("abs_return_acf1", "abs_return_acf5", "return_acf1", "excess_kurtosis"),
        beyond_days=CERTIFIED_HORIZON_DAYS,
    ),
    Gap(
        id="decay-shape",
        summary="volatility memory decays faster than real past the first day",
        detail=(
            f"At lag 1 the model reads {DECAY_252[1]} against real markets' "
            f"{REAL_DECAY[1]}, and abs_return_acf1 sits inside the real "
            f"2015-2025 one-year windows. From there the memory falls away "
            f"faster than real: {DECAY_252[5]} against {REAL_DECAY[5]} "
            f"at lag 5, below every real window, about a quarter of real at "
            f"lag 8, an eighth at lag 12 and {DECAY_252[20]} against "
            f"{REAL_DECAY[20]} at lag 20. The memory is positive by more than "
            f"one standard error to lag {MEMORY_VALID_TO_LAG}, "
            f"indistinguishable from zero at lags 12 and 20, and resolved "
            f"negative at lags 30, 45 and 60, where real markets remain "
            f"weakly positive to lag 60. The log-log slope over lags 1 to 20 "
            f"is {DECAY_SLOPE} +/- 0.239 against real markets' "
            f"{REAL_DECAY_SLOPE}, about 4.3 standard errors steeper, and it "
            f"does not exist on 55 per cent of bootstrap resamples because "
            f"lags 12 and 20 sit at zero. Measured on pt-v21, thirty seeds "
            f"on the certified protocol (envelope.DECAY_252).\n\n"
            f"This is a mechanism gap and not a calibration one. The process "
            f"is built from exponentials, and a sum of exponentials dies out "
            f"where a power law persists.\n\n"
            f"The model has two timescales. De-trending |r| by a centred "
            f"252-day rolling mean over 2520 days on twenty seeds, pt-v21 "
            f"keeps 74% of its lag-1 autocorrelation, 55% of lag 5 and 15% "
            f"of lag 20. Lags 1 and 5 are memory from the variance "
            f"recursions. Lag 20 is mostly a slowly varying variance level "
            f"fed by the VIX and business-cycle channels, and that level has "
            f"no trend: annualised volatility runs between 18.2% and 20.1% "
            f"from year to year over ten years and ends 1 per cent below "
            f"year one. The raw log-log slope at 2520 days reads -0.307 and "
            f"the de-trended one -0.600, either side of real's "
            f"{REAL_DECAY_SLOPE}, so a long estimator adds regime variation "
            f"on top of the defect and does not cure it.\n\n"
            f"So the target is to make the FAST component decay "
            f"hyperbolically rather than exponentially, with lag 1 held "
            f"where it is.\n\n"
            f"The slope alone is not the target. On pt-v12, turning on the "
            f"market factor's slow variance component improved the log-log "
            f"slope from -0.716 to -0.504 by LOWERING lag-1 autocorrelation "
            f"from 0.1107 to 0.0693, while lag 20 did not move at all. A "
            f"flatter line through a lower point is a better slope and a "
            f"worse market. Real markets have both short-lag clustering, "
            f"`abs_return_acf1` inside {_ACF1_BAND[0]} to {_ACF1_BAND[1]} on "
            f"the {DEFAULT_BAND_BASIS} bands, and weakly positive "
            f"autocorrelation out to lag 60. Work on this gap at "
            f"lags 5 to 60 WITH LAG 1 HELD, never on the slope alone. The "
            f"same pt-v12 run cost `excess_kurtosis` its 504-day band on "
            f"five arms of six, because a smoother variance has thinner "
            f"tails.\n\n"
            f"The claim is about this model's parameters: no setting of them "
            f"turns its memory into a power law's, because a sum of "
            f"exponentials is not a power law. Closing this gap needs a new "
            f"mechanism, and tuning the existing dials will not do it."
        ),
        forbids=(
            f"strategies whose edge depends on volatility clustering past "
            f"lag {MEMORY_VALID_TO_LAG}: volatility forecasts over more than "
            f"a week, and vol targeting and risk parity on a one-month or "
            f"longer estimate"
        ),
        statistics=("abs_return_acf1", "abs_return_acf5",
                    "abs_return_acf20"),
    ),
    Gap(
        id="scenario-magnitude",
        summary="a driven scenario moves prices at about half to four-fifths of the real size",
        detail=(
            "On pt-v21 a driven scenario moves prices in the direction "
            "theory fixes and at about half to four-fifths of the size real "
            "markets showed, and the spread of "
            "daily returns around that response is close to real.\n\n"
            "The steady-state lever, how much more violent a sustained "
            "crisis is than a calm market, reads 4.98x on pt-v21 against "
            "real markets\' 6.16x, measured from a held VIX 5 to a held VIX "
            "65 on the certified 40-name roster over 252 days at thirty "
            "seeds, after 252 discarded sessions at each pin (17.01 per cent "
            "annualised at the low pin, 84.76 at the high one). On the same "
            "method pt-v21 sits 19 per cent below real. A crisis held at a "
            "fixed fear level is milder here than in a real market.\n\n"
            "The driven window is measured rather than asserted. It drives "
            "the real 2020-21 macro path (the VIX, the policy rate, a "
            "credit yield converted from the high-yield bond fund HYG, 5.54% "
            "rising to 11.4%, and the valuation proxy) through a roster "
            "of a simulated AAPL on its FY2019 accounts and 39 generated "
            "names, and compares the simulated AAPL\'s 504 daily returns "
            "with real AAPL\'s over the same window. Measured on pt-v21, "
            "the median of seven seeds (2020 and 101 to 106):\n"
            "  OLS slope of return on the driver's daily change\n"
            "    VIX                          -0.00360 (real -0.00500)\n"
            "    credit yield                 -5.915   (real -7.445)\n"
            "    valuation proxy              +0.686   (real +1.272)\n"
            "  correlation with the driver's daily change\n"
            "    VIX                          -0.365   (real -0.622)\n"
            "    credit yield                 -0.391   (real -0.592)\n"
            "    valuation proxy              +0.368   (real +0.803)\n"
            "  absolute return vs VIX level   +0.466   (real +0.489)\n\n"
            "Every slope carries the sign theory fixes on all seven seeds. "
            "The gains are 0.72, 0.79 and 0.54 of real. The valuation input "
            "moves nothing on pt-v16 and later, because qe_pe_gain is 0.0 "
            "there, so its slope reads what the other drivers did on the "
            "same days. The simulated AAPL\'s daily return sd is 1.24x real "
            "AAPL\'s (0.98 to 1.42 across the seeds), so the spread is close "
            "to real. The same "
            "script reproduces pt-v12\'s published gains, -0.00520, -8.194 "
            "and +1.192 with an sd ratio of 1.573, all within ten per cent "
            "of real, so the difference between presets is in the model and "
            "the method is the same.\n\n"
            "THE RESPONSE ARRIVES THROUGH THE CREDIT LEG. Notebook 09 drives "
            "Moody\'s Baa (FRED DBAA, 3.86% to a 5.15% peak), the yield the "
            "model discounts at, and the NBER phases as the cycle. On that "
            "path, measured on pt-v20 with the same seeds and regressions, "
            "the VIX slope reads -0.00001, 0.003 of real, and the valuation "
            "slope -0.029, and real AAPL\'s slope on Baa\'s daily change is "
            "+0.395 at a correlation of +0.009, so the credit leg has no "
            "real response to be compared with. The phases change little: "
            "the HYG path with them reads gains of 0.25, 0.44 and 0.24 on "
            "pt-v20, and Baa without them 0.02 on the VIX. So most of the "
            "response above is what a credit leg that moves daily with the "
            "VIX carries into prices. On a scenario whose credit yield "
            "barely moves, the simulated AAPL\'s daily return follows the "
            "VIX\'s daily change much less, though the spread of its "
            "returns still widens with the VIX.\n\n"
            "An event study over the five sessions after each of six dated "
            "2020-21 events agrees on sign three times out of six on pt-v21 "
            "at seed 2020, and on 2 to 6 of the six over the seven seeds. "
            "The Fed\'s intermeeting cut of 3 March 2020 goes the wrong way, "
            "+3.2% on pt-v21 against AAPL\'s -1.4%, because an announcement-effect "
            "channel is absent rather than miscalibrated. The selloff from "
            "the February peak, the VIX record close of 16 March (-1.9% "
            "against -7.4%) and the March trough (+26.5% against +13.6%) "
            "agree. The vaccine result and Omicron are single-name Apple "
            "news, which a run driven only by a macro path cannot know, and "
            "on pt-v21 both disagree.\n\n"
            "Sector structure is the same shortfall measured a second "
            "way, and whether it is closed turns on the BAND BASIS "
            "rather than on the model. In calm markets the shipped preset "
            f"reads {_sector_reading()} against the 2015-2025 bands these "
            "tables carry. Against the wider 1987-2025 band, whose floor is "
            "0.04 at 252 days and 0.06 at 504, the same two readings are "
            "inside at both horizons. Which band applies is still open, so "
            "a reader who needs this row should read both numbers and the "
            "band they're graded against.\n\n"
            "The crisis shape is right from pt-v11 on. Under a held VIX 45 "
            "pt-v12 reads a sector excess correlation of +0.109 against a "
            "real +0.103, and crisis co-movement reads 0.696 against a real "
            "0.664 to 0.727. What remains in this gap is the size of the "
            "driven response above, which is about sizing a scenario rather "
            "than about structure."
        ),
        forbids="sizing a scenario's impact rather than detecting it",
    ),
    Gap(
        id="macro-range",
        summary="the endogenous macro state cannot reach its own crisis regimes",
        detail=(
            "Left to itself the economy stays in a moderate band, and two "
            "consequences follow that are easy to mistake for defects.\n\n"
            "INFLATION. Measured over thirty seeds and five years on the "
            "shipped pt-v21 (tools/calibration/macro_range.py, seeds 101 to "
            "130), endogenous inflation peaks at a median 2.8% and never "
            "reaches 3.5% (its highest is 3.40%), with a median sd of 0.29 "
            "around a mean of 2.2% and monthly AR(1) 0.903. US CPI year-on-year 2015-2025 (FRED "
            "CPIAUCSL) has mean 2.87, sd 2.18, a peak of 9.0% in June 2022 "
            "and monthly AR(1) 0.978. So the mean is close to real and the "
            "range is narrow. "
            "The cap is the inflation update's "
            "mean reversion, 0.55 of the gap to target each month, a "
            "half-life under a month. That coefficient and the 6.0% clamp "
            "are dials since 0.1.4, `inflation_reversion` and "
            "`inflation_ceiling`, shipped at the old values so every preset "
            "reproduces. Measured: at reversion "
            "0.15 the endogenous series matches the real mean and sd to the "
            "second decimal (2.85 / 2.10 against 2.87 / 2.18) and then sits "
            "on the clamps; persistence does not move with the dial because "
            "it comes from the cycle, wages and unemployment. No preset takes "
            "either dial yet, because what a real inflation range does to "
            "the equity panel has not been scored, so this gap stands.\n\n"
            "THE CENTRAL BANK'S CRISIS CADENCE. The bank pulls its next "
            "meeting in to 21-30 days when a decision leaves it more than 2pp "
            "behind an inflation rate above 4%. That path is correct and "
            "well exercised, firing in 22.0% of the 11,898 central-bank cases "
            "in the parity corpus, but a default run cannot reach it because "
            "inflation does not get there: on pt-v21 its condition held on "
            "none of the 37,800 simulated days above. It also "
            "fires in STAGFLATION "
            "rather than in high inflation as such: at inflation 4.5% with "
            "unemployment 9.0% the bank cuts for the output gap and leaves "
            "itself further behind, so pinning inflation high with "
            "unemployment low will not trigger it however high you pin it.\n\n"
            "So a 2022-style inflation shock has to be driven through a "
            "scenario. It will not arise on its own, and neither will the "
            "policy response to it.\n\n"
            "DRIVING ONE WORKS, and the lever is inflation rather than the "
            "policy rate. Measured on real 2022 data over six seeds, against "
            "a real S&P of -20.0%: a scenario driving `inflation_rate` with "
            "the published CPI path returns a median -23.3%, where the same "
            "run with no scenario at all returns -12.6% and one driving only "
            "`federal_funds_rate` with the real seven-hike path returns "
            "-13.1%, which is the drift and nothing more. Inflation works "
            "because it steers the bank's own reaction into the corporate "
            "bond yield; an externally pinned policy rate does not reproduce "
            "that. Leave `corporate_bond_yield` FREE when doing this, since "
            "pinning it severs the very channel the inflation path is using."
        ),
        forbids="studying inflation regimes or policy crises from the endogenous economy alone",
        statistics=(),
    ),
    Gap(
        id="roster-concentration",
        summary=("a concentrated roster is granted on pt-v19 only, for "
                 "four sector mixes and the shape rows"),
        detail=(
            "`Universe.random()` assigns sectors round-robin over the twelve "
            "in `sectors.SECTORS`, so a roster is as close to balanced as its "
            "size allows: the certified 40 names put four in each of four "
            "sectors and three in each of the other eight. No real index is "
            "balanced that way. The S&P is roughly a third technology and "
            "the Nasdaq more so.\n\n"
            "Measured on pt-v19: the certified roster relabelled "
            "to four concentrated mixes (`ROSTER_SHAPES`), thirty seeds "
            "(101 to 130), 252 and 504 days, graded on the ruled bands "
            "`score` uses by default. The tool is "
            "tools/calibration/roster_shapes.py and its output is "
            "measurements/roster-shapes-pt-v19.json. The table gives each "
            "mix's shape rows in band and its cross-sectional correlation:"
            "\n\n"
            "                      252d     504d   xs corr 252d / 504d\n"
            "  balanced           14/14    14/14   0.3063 / 0.2966\n"
            "  S&P-like           14/14    14/14   0.3085 / 0.3008\n"
            "  technology-heavy   14/14    14/14   0.3208 / 0.3164\n"
            "  all-technology     13/13    13/13   0.3751 / 0.3933\n"
            "  defensive          14/14    14/14   0.3172 / 0.3212\n\n"
            "The all-technology counts are one lower because "
            "sector_excess_corr is undefined with one sector: it asks how "
            "far a name moves with its own industry beyond the market, and "
            "with one sector the two are the same. On the 2015-2025 decade "
            "bands every mix but all-technology misses sector_excess_corr at "
            "both horizons, as the balanced roster does, and no other shape "
            "row. Cross-sectional correlation rises with concentration, "
            "0.3063 balanced to 0.3751 all-technology at 252 days, and stays "
            "inside its band.\n\n"
            "`check` accepts a roster named as one of the four mixes, for "
            "example `sector_concentrated=\"tech_heavy\"`, when the question "
            "names pt-v19 as its preset (`preset=\"pt-v19\"`), the horizon "
            "is 504 days or less, and every named statistic is a shape row "
            "that mix held at that horizon (`ROSTER_SHAPE_ROWS`). The "
            "default has been pt-v22 since 0.11.0 and was pt-v21 from 0.10.0 "
            "to 0.10.2. The same run on pt-v21 "
            "(measurements/roster-shapes-pt-v21.json) held every shape row "
            "the bands could grade at 252 days for all four mixes, but at "
            "504 days the technology-heavy and all-technology mixes read "
            "volume_abs_return_corr at 0.6302 and 0.6407 against a ceiling "
            "of 0.63, where the balanced roster reads 0.5935. The same run "
            "on pt-v20 (measurements/roster-shapes-pt-v20.json) read the S&P-"
            "like and technology-heavy mixes at 0.6367 and 0.6332 on that "
            "row. So the grant is not extended to pt-v21 or pt-v20, and "
            "`check` refuses a "
            "concentrated roster on any preset but "
            "pt-v19, and says the grant is measured on pt-v19 only. Two "
            "limits remain and come back as "
            "warnings: each mix is one roster draw, and the bands come from "
            "broad real-market windows, so a single-sector portfolio is "
            "graded on a broad market's ruler.\n\n"
            "`check` still refuses the rest. `sector_concentrated=True` does "
            "not say which mix the roster is, and no mix outside the four "
            "was measured. A question that names no statistics may lean on "
            "a level or crisis row. The level and crisis rows are certified "
            "on facts.LEVEL_PROTOCOL, where the roster varies with the seed, "
            "and this tool holds one roster. On that one roster "
            "index_drift_pct read 4.85 balanced and 18.21 to 52.74 for the "
            "concentrated mixes at 252 days on pt-v19, against a ruled band "
            "of 1.1 to 10.3 (`ROSTER_INDEX_DRIFT`); on pt-v21 the same "
            "roster reads 10.10 balanced and 6.40 to 9.64 for the mixes. sector_excess_corr on an "
            "all-technology roster was not graded, for the reason above. "
            "Neither run went past 504 days."
        ),
        forbids=(
            "citing the certification for a concentrated roster on a level "
            "or crisis row, past 504 days, on any preset but pt-v19 (pt-v20, "
            "pt-v21 and the default, pt-v22, included), or for a sector mix other "
            "than the "
            "four measured"
        ),
        statistics=_facts.LEVEL + _facts.CRISIS + ("sector_excess_corr",),
    ),
    Gap(
        id="external-flow",
        summary=("every statistic is measured under the preset's own shock "
                 "flow, and the news, economic shocks, earnings revisions, "
                 "VIX levels and ticks outside the regular session a host "
                 "adds are outside it"),
        detail=(
            "Every statistic this module states, the two-year panel and the "
            "long-run criteria were measured with the engine making its own "
            "shocks and nothing else: company news drawn at each open, "
            "idiosyncratic and market jumps, one macro step a trading "
            "session with no economic shocks, and only the 390 minutes of "
            "the regular session. CALIBRATED_FLOW states that flow for every "
            "preset. A host that adds its own news, economic shocks, "
            "earnings revisions or VIX levels, or ticks the engine outside "
            "the regular session, is outside it, and `external_flow` says "
            "which channels and by how much, including news or revisions "
            "that move fair value one way.\n\n"
            "Measured on one host-driven embedder over 504 sessions and five "
            "seeds, every channel was outside: company news at 1.9 to 2.6 "
            "times the fitted company news variance, sector and market-wide "
            "news at 0.41 to 0.80 of the market factor's base daily "
            "variance, earnings revisions at 50 to 105 times the fitted "
            "company news variance, economic shocks on 52 to 74 percent of "
            "macro steps, the VIX written by 0.08 to 0.72 points a session, "
            "and the economy stepped 1.39 times a session. Replayed into "
            "pt-v20 on a 108-name roster over 20 seeds, that flow took "
            "index volatility from 12.0 to 23.1 percent a year, the VIX "
            "mean from 13.4 to 18.8, the share of days with the VIX above "
            "40 from 0.2 to 1.3 percent and the largest daily index move "
            "from 3.1 to 7.3 percent, and the host's GDP writes held GDP "
            "growth at its 5 percent cap on 47 percent of days. The economic "
            "shocks moved the VIX most, through its target and, on pt-v20, "
            "the market factor's variance that follows it. The response "
            "grows about as the square of the flow's size and does not run "
            "away: news and shocks at half, full and double size read 14.9, "
            "18.9 and 32.4 percent against 12.2 without them. On pt-v21 a "
            "browser game's flow, rebuilt from its source, took index "
            "volatility from 12.7 to 19.5 percent a year and the two-year "
            "index return from +24.9 to -19.9 percent, the fall mostly "
            "through stock splits written as earnings cuts. "
            "docs/REALISM.md gives every arm, and docs/EMBEDDING.md how a "
            "host's loop should call the engine."
        ),
        forbids=(
            "citing the certification, the two-year panel or the long-run "
            "criteria for a market a host drives with its own news or "
            "economic shocks beyond the flow in CALIBRATED_FLOW"
        ),
    ),
)


@dataclass(frozen=True)
class Verdict:
    """The answer `check` returns. Falsy when the question is outside.

    `requested` is the statistics the caller named, and it keeps the printed
    verdict honest. A `check` is conditional on the question asked:
    it consults the horizon, the flags, and the statistics you passed, and it
    says nothing about the eleven you did not. Printing a bare "inside the
    envelope" read as a global all-clear, which it never was, so the head
    line names its own scope.
    """

    inside: bool
    reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    gaps: tuple[Gap, ...] = field(default=(), repr=False)
    requested: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return self.inside

    def __str__(self) -> str:
        if not self.inside:
            head = "OUTSIDE the envelope"
        elif self.requested:
            head = "inside the envelope for the statistics you named"
        else:
            head = "inside the envelope for the horizon you named"
        lines = [head]
        lines += [f"  - {r}" for r in self.reasons]
        lines += [f"  ? {w}" for w in self.warnings]
        return "\n".join(lines)


def _ruler(basis: str, horizon_days: int) -> tuple[
        dict[str, tuple[float, float]], dict[str, float], str]:
    """The band table, noise scale and table name for one basis and horizon.

    The one lookup `check`, `score` and `intervals` read their bands
    through, so the three cannot grade the same question on two tables.
    Until 0.8.5 `check` and `intervals` read `facts.REAL_MARKETS`, the
    2015-2025 decade table, while `score` and `certified` read the default
    basis, and `abs_return_acf1` printed as (0.02, 0.22) from one and
    (0.02, 0.17) from the other.
    """
    if basis not in RULERS_BY_BASIS:
        raise ValidationError(
            f"{basis!r} is not a band basis; the bases are "
            f"{sorted(RULERS_BY_BASIS)}. A basis is an era, a window count "
            f"and a rule, and `facts.band_basis` states each one")
    if horizon_days not in RULERS_BY_BASIS[basis]:
        raise ValidationError(
            f"no band set has been derived at {horizon_days} days; the "
            f"horizons with a ruler are {sorted(RULERS_BY_HORIZON)}. A "
            f"nearer band set is not an approximation -- the 252-day and "
            f"504-day tables differ on twelve of fourteen rows and their "
            f"noise scales differ by factors from 0.80 to 3.23 -- so this "
            f"refuses rather than picking one.")
    return RULERS_BY_BASIS[basis][horizon_days]


def intervals(
    panels: Sequence[Mapping[str, Any]],
    *,
    seed_sd: Mapping[str, float] | None = None,
    basis: str = DEFAULT_BAND_BASIS,
) -> dict[str, dict[str, Any]]:
    """Per-statistic spread across seeds, beside the median and the band.

    `panels` is a sequence of `facts.measure` results, one per seed -- the
    same input `loss.band_distance_loss` takes. The bands are the 252-day
    table of `basis`, the one `score` and `check` use by default. Returns,
    for each statistic:

        median      the point estimate a single panel would report
        low, high   the actual min and max ACROSS SEEDS
        p10, p90    the 10th and 90th percentile, for a less brittle range
        sd          across-seed standard deviation, measured here
        shipped_sd  `facts.SEED_SD`, measured at the shipped baseline
        band        the real-market band on `basis`
        distance    band distance of the median, zero inside
        sd_out      that distance in units of `shipped_sd`
        extremes_straddle  True when min or max crosses a band edge
        typical_straddles  True when the p10-p90 range crosses one

    `typical_straddles` is the field worth reading. A statistic whose MEDIAN
    sits inside its band while its p10-p90 range crosses an edge is not
    comfortably in band -- it is in band on AVERAGE and out of band on a
    large minority of seeds. That distinction is invisible in a point
    estimate, and a user running one seed meets it.
    `extremes_straddle` uses min and max instead, where a crossing is close
    to expected over thirty draws and is information rather than a finding.

    Refuses fewer than two panels: a spread over one observation is not a
    spread, and reporting it as one would be the false precision this
    function exists to remove.
    """
    if len(panels) < 2:
        raise ValidationError(
            "intervals needs at least two per-seed panels; a spread over one "
            "observation is not a spread"
        )
    bands, _, _ = _ruler(basis, CERTIFIED_HORIZON_DAYS)
    scales = SEED_SD if seed_sd is None else seed_sd
    out: dict[str, dict[str, Any]] = {}
    for key, (low, high) in bands.items():
        values = [p.get(key) for p in panels]
        present = [v for v in values if v is not None]
        if len(present) < 2:
            out[key] = {"median": None, "band": (low, high)}
            continue
        ordered = sorted(present)
        med = statistics.median(present)
        sd = statistics.stdev(present)
        shipped = scales.get(key)
        distance = band_distance(med, low, high)
        out[key] = {
            "median": med,
            "low": ordered[0],
            "high": ordered[-1],
            "p10": _percentile(ordered, 0.10),
            "p90": _percentile(ordered, 0.90),
            "sd": sd,
            "shipped_sd": shipped,
            "band": (low, high),
            "distance": distance,
            "sd_out": (distance / shipped) if (shipped and distance) else 0.0,
            # Two containment tests, because they answer different questions
            # and only one of them is defensible as evidence.
            #
            # `extremes_straddle` uses the min and max, and with thirty draws
            # an extreme crossing an edge is close to expected -- it says
            # "some seed did this", which is worth knowing and is not a
            # finding.
            #
            # `typical_straddles` uses the 10th-90th percentile band, and is
            # the one to read: it says the MIDDLE EIGHTY PERCENT of seeds
            # crosses an edge, so a user running one seed is likely, not
            # merely able, to measure out of band on a statistic whose
            # median is comfortably inside.
            "extremes_straddle": ordered[0] < low or ordered[-1] > high,
            "typical_straddles": (
                _percentile(ordered, 0.10) < low or _percentile(ordered, 0.90) > high
            ),
            "seeds": len(present),
        }
    return out


def _percentile(ordered: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile of an already-sorted sequence."""
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * frac


def report_intervals(rows: Mapping[str, Mapping[str, Any]]) -> str:
    """`intervals` as a fixed-width table, for reading rather than parsing."""
    head = (
        f"{'statistic':24s} {'median':>9s} {'p10':>9s} {'p90':>9s} "
        f"{'sd':>8s} {'band':>16s}  verdict"
    )
    lines = [head, "-" * len(head)]
    for key, r in rows.items():
        if r.get("median") is None:
            lines.append(f"{key:24s} {'unmeasured':>9s}")
            continue
        lo, hi = r["band"]
        if r["distance"]:
            verdict = f"OUT {r['sd_out']:.1f} sd"
        elif r["typical_straddles"]:
            verdict = "in band on the median; p10-p90 crosses an edge"
        elif r["extremes_straddle"]:
            verdict = "in band (an extreme seed crosses)"
        else:
            verdict = "in band"
        lines.append(
            f"{key:24s} {r['median']:>9.4f} {r['p10']:>9.4f} {r['p90']:>9.4f} "
            f"{r['sd']:>8.4f} {f'({lo}, {hi})':>16s}  {verdict}"
        )
    return "\n".join(lines)


def _and(names: Iterable[str]) -> str:
    """`a`, `a and b`, `a, b and c`."""
    names = list(names)
    return (names[0] if len(names) == 1 else
            f"{', '.join(names[:-1])} and {names[-1]}")


def _roster_source() -> str:
    """Where the roster measurement comes from, for a reason to cite."""
    m = ROSTER_MEASUREMENT
    return (f"measured on {m['preset']} over {len(m['seeds'])} seeds at "
            f"{' and '.join(str(h) for h in m['horizons'])} days on the "
            f"{m['basis']} bands ({m['tool']}, fleet run {m['run']}, "
            f"{m['date']})")


def _roster_horizon(horizon_days: int) -> int | None:
    """The measured horizon a question falls under, or None past the last.

    A question at or under 252 days is read at 252, the way the certified
    table is. One between 252 and 504 is read at 504, whose table is the
    smaller of the two.
    """
    for h in sorted(ROSTER_MEASUREMENT["horizons"]):
        if horizon_days <= h:
            return h
    return None


def _roster_refusal(shape: str | None, horizon_days: int,
                    wanted: Sequence[str], preset: str) -> str | None:
    """Why a concentrated roster is refused, or None when it is covered.

    Covered means: a mix from `ROSTER_SHAPES`, a question on the preset the
    measurement ran on, a horizon it ran to, and statistics named, every one of them a
    shape row the mix held at that horizon. Everything else is refused
    with the reason, so a caller can see which part of the question the
    measurement does not reach.
    """
    m = ROSTER_MEASUREMENT
    if shape is None:
        return (
            f"the roster is sector-concentrated and its mix is not named. "
            f"Four mixes are {_roster_source()}, and each held every shape "
            f"row the bands could grade: {_and(ROSTER_SHAPES)}. If your "
            f"roster is one of them, pass its name as `sector_concentrated`. "
            f"Otherwise measure your own roster, since no other mix was "
            f"measured")
    if preset != m["preset"]:
        return (
            f"the {shape} mix was {_roster_source()}, and the question is "
            f"on {preset}. The grant is measured on {m['preset']} only "
            f"(the roster-concentration gap says why pt-v20's run of "
            f"{m['tool']} is not granted). Measure {preset} before citing it "
            f"for a concentrated roster, or pass preset={m['preset']!r} if "
            f"the run names {m['preset']}")
    h = _roster_horizon(horizon_days)
    if h is None:
        return (
            f"horizon {horizon_days}d is past the {max(m['horizons'])} days "
            f"the roster mixes were measured to. The {shape} mix was "
            f"{_roster_source()}, and nothing was measured beyond that")
    if not wanted:
        return (
            f"no statistics named, and the {shape} mix was "
            f"{_roster_source()} for the shape rows only. Name the rows the "
            f"result leans on, since the level and crisis rows are not "
            f"covered")
    held = ROSTER_SHAPE_ROWS[shape][h]
    missing = [k for k in dict.fromkeys(wanted) if k not in held]
    if not missing:
        return None
    why = []
    level = [k for k in missing if k in _facts.LEVEL + _facts.CRISIS]
    if level:
        lo, hi = RULERS_BY_BASIS[m["basis"]][252][0]["index_drift_pct"]
        drift, base = ROSTER_INDEX_DRIFT[shape][0], ROSTER_INDEX_DRIFT[
            "balanced"][0]
        why.append(
            f"{_and(level)} {'is' if len(level) == 1 else 'are'} "
            f"certified on facts.LEVEL_PROTOCOL, where the roster varies "
            f"with the seed, and the roster measurement holds one roster, so "
            f"it does not cover the level and crisis rows. On that one "
            f"roster index_drift_pct read {drift:.2f} for the {shape} mix "
            f"at 252 days against {base:.2f} balanced and a ruled band of "
            f"{lo} to {hi}")
    for k in missing:
        if k in level:
            continue
        if k == "sector_excess_corr" and shape == "all_technology":
            why.append(
                "sector_excess_corr is undefined on an all-technology "
                "roster: it asks how far a name moves with its own industry "
                "beyond the market, and with one sector the two are the same")
        else:
            why.append(f"The {shape} mix is not recorded as holding {k} at "
                       f"{h} days (ROSTER_SHAPE_ROWS)")
    return (f"the roster is the {shape} mix, {_roster_source()}. "
            + ". ".join(why))


#: The lowest value a row can read at all, for the rows where a band's floor
#: can sit below it. A floor under this value cannot reject any reading, so
#: the row is tested on its ceiling alone, and `score` and `check` say so in
#: the row's note so that a two-sided band is not read as a two-sided test.
#: The comparison is made against the band in use each time. The 2015-2025
#: kurtosis floor (1.6) and the ruled 504-day dispersion floor (1.03) sit
#: above these values and do bind.
#:
#: KNOWN LIMITATION, kept for pt-v20 and marked for the next preset. The
#: ruled `excess_kurtosis` band, -13 to 24 at 252 days and -9.3 to 24 at 504,
#: comes from the fixed rule (the median of the real windows plus or minus
#: 2.11 trimmed standard deviations), and that rule is symmetric while the
#: statistic is bounded below and skewed to the right. So the floor lands far
#: under -2 and only the ceiling tests anything. pt-v20 was graded 40 of 40
#: on these bands, so they stay as they are for 0.8.5. A one-sided or
#: log-scale rule for this row belongs with the next preset's bands.
#: `facts.BAND_EDGE_LIVENESS` records the same finding under the blocker
#: excess-kurtosis-floor-cannot-reject.
_ARITHMETIC_FLOOR: dict[str, tuple[float, str]] = {
    "excess_kurtosis": (
        -2.0, "the lowest excess kurtosis any distribution can have"),
    _facts.CRISIS_DISPERSION_ROW: (
        1.0, "the lowest this row can read, since it divides the largest "
             "sector ratio by the median one"),
}


def _dead_floor(name: str, band: tuple[float, float]) -> str | None:
    """A sentence saying the band's floor cannot bind, or None when it can."""
    floor = _ARITHMETIC_FLOOR.get(name)
    if floor is None or band[0] >= floor[0]:
        return None
    return (f"Its floor, {band[0]:g}, is below {floor[0]:g}, {floor[1]}, so "
            f"the floor cannot reject any reading and only the ceiling, "
            f"{band[1]:g}, tests this row.")


def _fmt(x: float) -> str:
    return f"{x:.4g}"


def _real_context(name: str, value: float, *,
                  horizon_days: int) -> dict[str, Any] | None:
    """Where `value` falls among the real windows for `name`, or None.

    The shape rows only, read from the per-window tables in `facts`
    (`REAL_MARKETS_WINDOWS` at 252 days, `REAL_MARKETS_WINDOWS_504` and
    `REAL_PERSISTENCE_WINDOWS_504` at 504) through `facts.real_windows`, so
    the crisis window is left out here exactly as the band rule and
    `facts.real_centre` leave it out. The median is `facts.real_centre`,
    the same centre `certify`'s `centre` block and the scoring rule use.

    These are the 2015-2025 reference windows, the only real record kept
    window by window for every shape row at both horizons. The ruled bands
    come from a longer record (1987-2025, 32 names), so a value can sit
    below every window here and still be inside its ruled band. The band
    says whether a real year could read the value, and this says how
    typical the value is of the recent decade.

    The level and crisis rows get None. Their real side is a different
    corpus with its own estimator (an index over decades, a pooled rate),
    and `facts.rule_row` states each one.
    """
    if name not in _facts.SHAPE:
        return None
    windows = _facts.real_windows(name, horizon_days=horizon_days)
    if not windows:
        return None
    source = _facts.rule_row(name, horizon_days=horizon_days,
                             require=False)["source"]
    table = getattr(_facts, source.split(".", 1)[1])
    labels = [w for i, w in enumerate(table["windows"])
              if i != table["crisis_index"]]
    n = len(windows)
    under = sum(1 for w in windows if w < value)
    over = sum(1 for w in windows if w > value)
    if over == n:
        position = f"below all {n}"
    elif under == n:
        position = f"above all {n}"
    elif under == 0:
        position = f"level with the lowest of {n}"
    elif over == 0:
        position = f"level with the highest of {n}"
    else:
        position = f"above {under} of {n}"
    return {
        "source": source,
        "span": (labels[0].split("..")[0], labels[-1].split("..")[1]),
        "left_out": table["windows"][table["crisis_index"]],
        "windows": n,
        "median": _facts.real_centre(name, horizon_days=horizon_days),
        "lowest": min(windows),
        "highest": max(windows),
        "windows_below": under,
        "position": position,
    }


def _row_note(name: str, value: float, band: tuple[float, float] | None,
              real: Mapping[str, Any] | None, *,
              horizon_days: int) -> str | None:
    """The row's plain-language note: where the value sits, and dead edges."""
    parts: list[str] = []
    if real is not None:
        length = {252: "one-year", 504: "two-year"}.get(
            horizon_days, f"{horizon_days}-day")
        parts.append(
            f"{_fmt(value)} is {real['position']} non-crisis real {length} "
            f"windows from {real['span'][0]} to {real['span'][1]} (median "
            f"{_fmt(real['median'])}, lowest {_fmt(real['lowest'])}, highest "
            f"{_fmt(real['highest'])}; {real['source']}).")
        inside = band is not None and band_distance(value, *band) == 0
        if inside and value < real["lowest"]:
            parts.append("The band admits it, but none of those windows read "
                         "this low.")
        elif inside and value > real["highest"]:
            parts.append("The band admits it, but none of those windows read "
                         "this high.")
    if band is not None:
        dead = _dead_floor(name, band)
        if dead:
            parts.append(dead)
    return " ".join(parts) or None


#: The shock flow each preset generates for itself, read from the engine
#: (`tradefloor.flow::CalibratedFlow`): company news a name a session and its
#: log-size sd, the sector and market-wide news rates (zero on every preset),
#: the jump rates and sizes, the market factor's base daily sigma, the share
#: of macro steps with an active economic shock (zero) and macro steps a
#: trading session (one). Every statistic this module states was measured
#: under the flow on its preset's row and nothing else; `external_flow` says
#: whether a caller's own news and shocks stay inside it.
CALIBRATED_FLOW: dict[str, dict[str, float]] = {
    name: calibrated_flow(name) for name in preset_names()
}


def external_flow(
    *,
    sessions: int,
    names: int,
    company_news: Iterable[float] = (),
    sector_news: Iterable[float] = (),
    market_news: Iterable[float] = (),
    fundamental_moves: Iterable[float] = (),
    vix_writes: Iterable[float] = (),
    macro_steps: int | None = None,
    macro_shock_loads: Iterable[float] = (),
    off_session_ticks: int = 0,
    vix_target_premiums: Iterable[float] = (),
    vix_target_floor_sessions: int = 0,
    cycle_phases: Iterable[str] = (),
    preset: str | None = None,
) -> Verdict:
    """Is the news and shock flow a caller adds inside the flow the preset
    was fitted at?

    Pass what the engine was handed over `sessions` trading sessions on a
    roster of `names`. `company_news`, `sector_news` and `market_news` are
    the log moves each event landed, one entry an event, as fractions (0.05
    for five per cent): an event handed to one `Engine.tick` lands its
    `price_impact` divided by 390, and one handed to a whole `run_session`
    lands its `price_impact`. Scope is the engine's: a company event names a
    company, a sector event names a sector and no company, a market event
    names neither. `fundamental_moves` are the log changes in earnings the
    host wrote with `Engine.set_fundamentals`, one entry a revision that
    moved a figure: fair value is earnings times a target multiple, so each
    moves that name's fair value by the same log amount. `vix_writes` are
    the changes, in VIX points, the host made by writing the economy's VIX
    directly. `macro_steps` is how many macro steps ran (the default is one
    a session) and `macro_shock_loads` has one entry for each step that
    carried active economic shocks, the sum of `gdp_impact * severity` over
    them. `off_session_ticks` counts the `Engine.tick` calls made outside
    09:30 to 16:00 on a weekday, pre-market or after-hours.
    `vix_target_premiums` are the changes, in VIX points, each
    `Engine.set_vix_target_premium` made to the premium standing, and
    `vix_target_floor_sessions` counts the sessions closed with a floor set
    by `Engine.set_vix_target_floor`; the preset is fitted with neither, so
    any is outside. `cycle_phases` is the cycle phase each session traded
    in, in order, one name a session (`"expansion"`, `"peak"`,
    `"contraction"`, `"trough"` or `"recovery"`): a run of one phase longer
    than 99 in 100 of the preset's own sojourns in it, or a contraction and
    trough together longer than 99 in 100 of the preset's own, is outside.
    The share of sessions in each phase is reported against the preset's own
    share (`CALIBRATED_FLOW`'s `<phase>_share`) and not judged, since a run
    of a few years holds one or two cycles and its share is mostly where it
    opened.

    Each move list is signed. Its squares give the channel's variance and
    its sum the drift it adds to fair value: the fitted news has mean zero,
    so news or earnings revisions that move fair value one way by more than
    one per cent a year on average are outside even when their variance is
    not. Ticks outside the regular session are outside above one per cent of
    its 390.
    A stock split written as an earnings cut, without dividing the engine's
    price, is a revision of `-ln(ratio)`.

    Returns a `Verdict`, falsy when any channel is outside, with one reason
    a channel. The arithmetic is the engine's own
    (`tradefloor.flow::ExternalFlow::assess` in the Rust crate), so the two
    languages give the same answer. A preset is fitted with its own flow and
    no other (`CALIBRATED_FLOW`); see the `external-flow` gap for what a
    measured host flow did to pt-v20.
    """
    if preset is None:
        preset = PRESET
    elif preset not in preset_names():
        raise ValidationError(
            f"unknown preset {preset!r}; the presets are {preset_names()}")
    if sessions < 1 or names < 1:
        raise ValidationError(
            f"sessions and names must be positive, got {sessions} and {names}")
    if int(off_session_ticks) != off_session_ticks or off_session_ticks < 0:
        raise ValidationError(
            f"off_session_ticks must be a non-negative integer, got "
            f"{off_session_ticks!r}")
    if (int(vix_target_floor_sessions) != vix_target_floor_sessions
            or vix_target_floor_sessions < 0):
        raise ValidationError(
            f"vix_target_floor_sessions must be a non-negative integer, got "
            f"{vix_target_floor_sessions!r}")
    def tally(moves: Iterable[float], what: str) -> tuple[int, float, float]:
        xs = [float(x) for x in moves]
        if any(not math.isfinite(x) for x in xs):
            raise ValidationError(f"{what} holds a value that is not finite")
        xs = [x for x in xs if x != 0.0]
        return len(xs), ordered_sum(x * x for x in xs), ordered_sum(xs)
    c_n, c_sq, c_sum = tally(company_news, "company_news")
    s_n, s_sq, s_sum = tally(sector_news, "sector_news")
    m_n, m_sq, m_sum = tally(market_news, "market_news")
    f_n, f_sq, f_sum = tally(fundamental_moves, "fundamental_moves")
    vix = [abs(float(x)) for x in vix_writes]
    if any(not math.isfinite(x) for x in vix):
        raise ValidationError("vix_writes holds a value that is not finite")
    vix = [x for x in vix if x != 0.0]
    premiums = [abs(float(x)) for x in vix_target_premiums]
    if any(not math.isfinite(x) for x in premiums):
        raise ValidationError("vix_target_premiums holds a value that is not finite")
    premiums = [x for x in premiums if x != 0.0]
    phases = [str(x) for x in cycle_phases]
    loads =[abs(float(x)) for x in macro_shock_loads]
    steps = sessions if macro_steps is None else int(macro_steps)
    if steps < len(loads):
        raise ValidationError(
            f"macro_shock_loads has {len(loads)} entries and macro_steps is "
            f"{steps}; each entry is one step that carried shocks")
    tally: dict[str, Any] = {
        "names": int(names), "sessions": int(sessions),
        "company_events": c_n, "company_sum_sq": c_sq,
        "sector_events": s_n, "sector_sum_sq": s_sq,
        "market_events": m_n, "market_sum_sq": m_sq,
        "fundamental_events": f_n, "fundamental_sum_sq": f_sq,
        "vix_writes": len(vix), "vix_write_abs": ordered_sum(vix),
        "vix_write_max": max(vix, default=0.0),
        "macro_steps": steps, "macro_shock_steps": len(loads),
        "macro_shock_load": ordered_sum(loads),
        "company_sum": c_sum, "sector_sum": s_sum, "market_sum": m_sum,
        "fundamental_sum": f_sum, "off_session_ticks": int(off_session_ticks),
        "vix_target_writes": len(premiums),
        "vix_target_write_abs": ordered_sum(premiums),
        "vix_target_floor_sessions": int(vix_target_floor_sessions),
    }
    if phases:
        tally["cycle_phases"] = phases
    a = assess_external_flow(tally, preset)
    fit = CALIBRATED_FLOW[preset]
    summary = (
        f"{preset} is fitted with company news at {fit['company_news_rate']:g} "
        f"events a name a session of log sd {fit['company_news_sigma']:.4f}, "
        f"no sector or market-wide news, no macro shocks, one macro step "
        f"a session and the regular session's 390 ticks. The flow passed "
        f"adds {a['company_news_ratio']:.2f}x the fitted company news variance and {a['common_news_ratio']:.2f} of "
        f"the market factor's base daily variance as common news, and "
        f"its fundamental revisions {a['fundamental_ratio']:.2f}x the fitted "
        f"company news variance; it wrote "
        f"{a['vix_write_per_session']:.2f} VIX points a session; "
        f"{100 * a['macro_shock_share']:.0f}% of its macro steps carried a "
        f"shock, and it stepped the economy "
        f"{a['macro_steps_per_session']:.2f} times a session. Its news moves "
        f"fair value by {100 * a['news_drift']:+.1f}% a year and its "
        f"revisions by {100 * a['fundamental_drift']:+.1f}%, and it ran "
        f"{a['off_session_ticks_per_session']:.0f} ticks a session outside "
        f"the regular session")
    if premiums or vix_target_floor_sessions:
        summary += (
            f"; it wrote {a['vix_target_per_session']:.2f} points of VIX "
            f"target premium a session and closed "
            f"{100 * a['vix_target_floor_share']:.0f}% of its sessions under a "
            f"VIX target floor")
    if phases:
        summary += (
            f"; {100 * a['downturn_share']:.0f}% of its {len(phases)} sessions "
            f"with a phase were in a contraction or trough, against "
            f"{100 * fit['downturn_share']:.0f}% on the preset's own cycle, and "
            f"its longest contraction ran {a['contraction_longest']} sessions, "
            f"its longest trough {a['trough_longest']} and its longest "
            f"recovery {a['recovery_longest']}, where 99 in 100 of the "
            f"preset's own end by {fit['contraction_run_limit']}, "
            f"{fit['trough_run_limit']} and {fit['recovery_run_limit']}")
    findings = tuple(a["findings"])
    if findings:
        reasons = tuple(findings) + (
            "the statistics this module states, and the long-run criteria, "
            "were measured under the preset's own flow, so they do not "
            "describe a market driven this way. The external-flow gap gives "
            "what a measured host flow did to pt-v20",)
    else:
        reasons = ("the flow passed is inside the flow the preset was "
                   "fitted at",)
    return Verdict(
        inside=bool(a["inside"]),
        reasons=reasons,
        warnings=(summary,),
        gaps=() if a["inside"] else tuple(
            g for g in GAPS if g.id == "external-flow"),
    )


#: `external_flow` under another name, for `check`, whose keyword of the same
#: name hides it.
_external_flow_verdict = external_flow


def check(
    *,
    horizon_days: int,
    statistics: Iterable[str] = (),
    sector_concentrated: bool | str = False,
    scenario_magnitude: bool = False,
    macro_regime: bool = False,
    preset: str | None = None,
    basis: str = DEFAULT_BAND_BASIS,
    external_flow: Mapping[str, Any] | None = None,
) -> Verdict:
    """Does this question fall inside the envelope?

    `horizon_days` is how long the simulation runs, in trading days.
    `statistics` names the panel statistics the result leans on -- the
    properties of the market the conclusion would change with. Pass the
    keys of `facts.REAL_MARKETS`; unknown names are refused rather than
    ignored, because a silently dropped statistic is a silently granted
    certification.

    `abs_return_acf1`, `abs_return_acf5` and `abs_return_acf20` fire the
    `decay-shape` gap at any horizon. The model's volatility clustering is
    below real at every lag, a quarter of real at lag 1, so a question on
    short-lag clustering is outside even though the two short-lag rows are
    inside their bands. Before 0.8.5 only lag 20 fired it.

    `basis` picks the band table, and defaults to `DEFAULT_BAND_BASIS`, the
    one `score` and `certified` use. Each named statistic is reported
    against that table with the ruler named, and each shape row says where
    the certified value falls among the real 2015-2025 windows. A value can
    be inside its band and still sit below every one of those windows, as
    `abs_return_acf1` does on pt-v20. Before 0.8.5 this function read the
    decade table `facts.REAL_MARKETS` whatever `score` used, so the two
    could print different bands for the same row. Pass `basis="shipped"`
    for the decade table.

    `macro_regime` says the result depends on the ECONOMY reaching a
    particular state -- an inflation regime, a policy crisis -- rather than on
    a scenario you drive yourself. It fires `macro-range`, because the
    endogenous economy stays in a moderate band and cannot get to its own
    crisis regimes.

    `sector_concentrated` says the roster is not sector-balanced, which a
    real index never is. `True` says only that, and is refused on the
    `roster-concentration` gap. A name from `ROSTER_SHAPES` says which
    measured mix the roster is, and is accepted when the horizon is 504
    days or less and every named statistic is a shape row that mix held
    (`ROSTER_SHAPE_ROWS`) and the question is on the preset the mixes were
    measured on, which is pt-v19. Any other name raises. `scenario_magnitude`
    says the result depends on the SIZE of a scenario's effect rather than
    its direction.

    `preset` names the preset the question's run uses, and defaults to
    `PRESET`, the shipped default this module describes. It decides one
    thing: the roster mixes were measured on pt-v19 only, so a concentrated
    roster is refused on any other preset, pt-v20, pt-v21 and the default,
    pt-v22, included.
    Every other table here describes `PRESET` whatever is passed, and a
    verdict on another preset says so in a warning. An unknown name raises.

    `external_flow` is for a host that hands the engine its own news,
    economic shocks, earnings revisions or VIX levels, or ticks it outside
    the regular session: the keyword arguments of `envelope.external_flow`
    other than `preset`, as a mapping. A flow outside the one the preset was
    fitted at (`CALIBRATED_FLOW`) fires the `external-flow` gap, with one
    reason a channel; one inside it adds a warning that says so.

    Returns a `Verdict`, which is falsy when the answer is no. Every reason
    names the measurement behind it, so a refusal can be checked rather
    than believed.

    The answer is CONDITIONAL on the question. A verdict consults the
    horizon, the flags, and the statistics named in `statistics`; it says
    nothing about the rest of the panel, so the printed head line names its
    own scope rather than reading as a global all-clear. If your
    conclusion leans on a statistic you did not pass, this function has not
    been asked about it.
    """
    if horizon_days < 1:
        raise ValidationError(f"horizon_days must be positive, got {horizon_days}")
    wanted = tuple(statistics)
    unknown = [s for s in wanted if s not in REAL_MARKETS]
    if unknown:
        raise ValidationError(
            f"unknown statistics {sorted(unknown)}; expected keys of "
            f"facts.REAL_MARKETS: {sorted(REAL_MARKETS)}"
        )
    if preset is None:
        preset = PRESET
    elif preset not in preset_names():
        raise ValidationError(
            f"unknown preset {preset!r}; the presets are {preset_names()}")
    if (isinstance(sector_concentrated, str)
            and sector_concentrated not in ROSTER_SHAPES):
        raise ValidationError(
            f"unknown roster mix {sector_concentrated!r}; the measured mixes "
            f"are {sorted(ROSTER_SHAPES)}, and `True` says the roster is "
            f"concentrated without naming one"
        )
    bands, _, ruler_name = _ruler(basis, CERTIFIED_HORIZON_DAYS)

    reasons: list[str] = []
    warnings: list[str] = []
    hit: list[Gap] = []

    def fire(gap: Gap, why: str) -> None:
        hit.append(gap)
        reasons.append(why)

    by_id = {g.id: g for g in GAPS}

    if horizon_days > CERTIFIED_HORIZON_DAYS:
        g = by_id["horizon"]
        # The count is COMPUTED, not written down. This sentence read "13 of
        # 14 ... missing only volume_change_acf1" and stayed that way after
        # pt-v12 brought that row inside its 504-day band, so `check` was
        # telling callers a statistic missed while quoting a number that is
        # plainly inside the band printed beside it.
        # OVER THE ROWS THIS TABLE CAN BE GRADED BY, which since 2026-09-22
        # is not every row it carries. `crisis_sector_dispersion` has no
        # entry in `BANDS_504` -- its 504 band is on the ruled basis,
        # `facts.REAL_MARKETS_RULED_504` -- and a preset whose seeds hold too
        # few crisis sessions carries no reading for it. Both are skipped by
        # name rather than by a
        # `KeyError` or a `TypeError` two frames down, and the denominator
        # is the rows tested, so "all fourteen" stays a count of fourteen.
        #
        # AND ON THE DEFAULT BASIS FIRST, since 2026-09-24. This sentence
        # graded on `BANDS_504` alone, the 2015-2025 decade table, while
        # `score` and `certified()` grade on `DEFAULT_BAND_BASIS` and the
        # horizon gap's own detail quoted the ruled count. It reports the
        # shape rows on the default basis, names the rows that basis cannot
        # read, and then gives the decade table's count beside it.
        #
        # ON THE CALLER'S `basis` since 0.8.5, which defaults to the same
        # thing. The decade sentence is left out when the caller asked for
        # the decade basis, since it would repeat the first.
        ruled = score({k: v for k, v in MEASURED_504.items()
                       if v is not None and k in _facts.SHAPE},
                      horizon_days=504, basis=basis)
        rows = ruled["statistics"]
        graded = [k for k in rows if rows[k]["in_band"] is not None]
        missed = [k for k in graded if not rows[k]["in_band"]]
        held_ruled = (
            f"holds all {len(graded)} shape rows the {basis} "
            f"bands can grade ({ruled['ruler']})"
            if not missed else
            f"holds {len(graded) - len(missed)} of {len(graded)} shape rows "
            f"on the {basis} bands ({ruled['ruler']}), out on "
            + ", ".join(f"{k} at {rows[k]['measured']:.4f} against "
                        f"{rows[k]['band']}" for k in missed))
        if ruled["unreadable"]:
            held_ruled += (f"; {', '.join(ruled['unreadable'])} has no band "
                           f"there")
        graded504 = {k: v for k, v in MEASURED_504.items()
                     if v is not None and k in BANDS_504}
        out = [k for k, v in graded504.items()
               if not (BANDS_504[k][0] <= v <= BANDS_504[k][1])]
        held = (f"holds all {len(graded504)}"
                if not out else
                f"holds {len(graded504) - len(out)} of {len(graded504)}, "
                f"missing "
                + ", ".join(f"{k} at {MEASURED_504[k]:.4f} against "
                            f"{BANDS_504[k]}" for k in out))
        decade = ("" if RULERS_BY_BASIS[basis][504][0] is BANDS_504 else
                  f" On the 2015-2025 decade bands (BANDS_504) it {held}.")
        # In-band rows only: a row already out is named above, and calling
        # it "inside" at a negative room would contradict that.
        roomy = [k for k in graded
                 if rows[k]["in_band"] and rows[k]["room_sd"] is not None]
        near = min(roomy, key=lambda k: rows[k]["room_sd"]) if roomy else None
        nearest = ("" if near is None else
                   f" The row nearest an edge of its {basis} "
                   f"band is {near} at {rows[near]['measured']:.4f} against "
                   f"{rows[near]['band']}, {rows[near]['room_sd']:.2f} "
                   f"seed-sd inside.")
        # The plain sentence first, then the figures behind it. The reason
        # opened on the 504-day band counts, and a reader asking whether a
        # 450-day backtest is covered had to find the answer in them.
        fire(g, (
            f"A {horizon_days}-day run is longer than the "
            f"{CERTIFIED_HORIZON_DAYS} days this model is certified for, so "
            f"the certification does not cover it. At 504 days the model "
            f"{held_ruled}.{decade}{nearest} Beyond 504 days the panel is "
            f"measured but "
            f"has no ruler of its own: at 2520 days pt-v21 holds all 14 "
            f"shape rows on the ruled 504-day bands and on the decade bands "
            f"(tools/calibration/long_horizon.py), and its "
            f"annualised volatility wanders between 18.2% and 20.1% from "
            f"year to year, ending 1 per cent below year one "
            f"(tools/calibration/memory_vs_drift.py). No bands have been "
            f"derived at a five-year window, so the certification "
            f"stops at {CERTIFIED_HORIZON_DAYS} days"
        ))
        if "excess_kurtosis" in wanted:
            # COMPUTED, for the reason the horizon count above is computed.
            # This read "about 0.3 seed-sd above the floor" until 2026-08-27,
            # which was right for the 8.26 pt-v10 measured at 504 days and
            # wrong for the 7.75 pt-v12 reads there: the room halved and the
            # sentence did not move. Computed since, so none of pt-v14,
            # pt-v16, pt-v18 and pt-v19 moving it needed an edit here.
            #
            # And the conclusion is computed too, since 2026-09-24. It read
            # "so a tail study at this horizon is reading the low edge of
            # the band" at every room, which was pt-v10's 0.3 seed-sd and
            # was still printed at pt-v19's 6.34. The decade band is the
            # one quoted because the ruled band's floor, -9.3, is below the
            # statistic's theoretical minimum of -2 and grades nothing.
            # Since 0.8.5 the warning says that too, when the caller's basis
            # has such a floor, so the switch of table is not silent.
            room_sd = ((MEASURED_504["excess_kurtosis"]
                        - BANDS_504["excess_kurtosis"][0])
                       / SEED_SD_504["excess_kurtosis"])
            edge = ("so a tail study at this horizon is reading the low "
                    "edge of the band" if room_sd < 2.0 else
                    "which is well clear of it")
            own = RULERS_BY_BASIS[basis][504][0].get("excess_kurtosis")
            why = ("" if own is None
                   or _dead_floor("excess_kurtosis", own) is None else
                   f". The {basis} band at 504 days is {own}, and its floor, "
                   f"{own[0]:g}, is below -2, the lowest excess kurtosis any "
                   f"distribution can have, so it cannot bind and the "
                   f"2015-2025 floor is the one quoted here")
            warnings.append(
                f"excess_kurtosis reads {MEASURED_504['excess_kurtosis']:.2f} "
                f"at 504 days against the 2015-2025 band "
                f"{BANDS_504['excess_kurtosis']}: inside it, "
                f"{room_sd:.2f} seed-sd above the floor, {edge}{why}"
            )

    decay = by_id["decay-shape"]
    for name in wanted:
        # `volume_change_acf1` fired a gap here at any horizon past 252 until
        # pt-v12 brought it inside the 504-day band (-0.2572 against
        # -0.29..-0.21). The arm is deleted rather than made conditional: a
        # gap that no longer exists in GAPS cannot be looked up, and the
        # lookup is what failed when the gap was retired.
        #
        # The short lags fire the decay-shape gap too, since 0.8.5. Its
        # statistics named lag 20 alone, so a question on one-to-five-day
        # clustering passed as inside while the gap's own text said the
        # level at lag 1 is the defect. The band warning below still runs
        # for them, so the reader sees the band and the real windows.
        if name in decay.statistics and name != "abs_return_acf20":
            lag = int(name.rsplit("acf", 1)[1])
            fire(decay, (
                f"{name} leans on how strongly volatility clusters, and "
                f"the model's clustering is close to real at lag 1 and "
                f"falls away faster than real after it: the |return| "
                f"autocorrelation reads {DECAY_252[lag]} at lag {lag} "
                f"against real markets' {REAL_DECAY[lag]}, "
                f"{DECAY_252[lag] / REAL_DECAY[lag]:.0%} of real, and "
                f"{DECAY_252[20]} against {REAL_DECAY[20]} at lag 20 "
                f"(envelope.DECAY_252). The row can sit inside its band "
                f"and still be that far from real, so a result that "
                f"depends on clustering past the first day or two, such as "
                f"a volatility forecast over a week, is measured on a "
                f"market whose memory is shorter than real"
            ))
        if name == "abs_return_acf20":
            g = decay
            fire(g, (
                f"abs_return_acf20 depends on the decay shape, which is a "
                f"mechanism gap: the |return| autocorrelation reads "
                f"{DECAY_252[1]} at lag 1 against real markets' "
                f"{REAL_DECAY[1]} and falls away faster than real after it ({DECAY_252[20]} "
                f"against {REAL_DECAY[20]} at lag 20). It is resolved as "
                f"positive only to lag {MEMORY_VALID_TO_LAG}, is "
                f"indistinguishable from zero at lags 12 and 20, and is "
                f"resolved negative at lags 30, 45 and 60, where real markets "
                f"stay positive to lag 60. The log-log slope over lags 1 to "
                f"20, {DECAY_SLOPE} against real markets' {REAL_DECAY_SLOPE}, "
                f"is about 4.3 of its own standard errors steeper, so the "
                f"shape is the defect. Measured on the shipped pt-v21 "
                f"(envelope.DECAY_252)"
            ))
            continue
        if name not in CERTIFIED:
            # A level or crisis row. The verdict is COMPUTED, for the reason
            # the two counts above are: this arm read the band and then said
            # "held red" without comparing against it. That was true of every
            # default through pt-v16 and false the moment one held the row,
            # and a warning asserting a verdict it did not read is the same
            # defect as a count written down.
            value = CERTIFIED_LEVEL.get(name, CERTIFIED_CRISIS.get(name))
            if value is None:
                warnings.append(
                    f"{name} is graded and its certified value has not been "
                    f"measured on the pinned protocol yet")
            elif bands.get(name) is None:
                warnings.append(
                    f"{name} has no band in {ruler_name}, so the {basis} "
                    f"basis gives it no verdict at the certified horizon")
            else:
                lo, hi = bands[name]
                seeds = (len(_facts.LEVEL_POOL["seeds"])
                         if name in _facts.LEVEL_POOL["rows"]
                         else len(_facts.LEVEL_PROTOCOL["seeds"]))
                if band_distance(value, lo, hi) == 0:
                    warnings.append(
                        f"{name} is in band at the certified horizon "
                        f"({value:.4f} in {(lo, hi)} on {ruler_name}, at band "
                        f"position {(value - lo) / (hi - lo):.2f}) -- it is "
                        f"reported apart from the shape rows because it is "
                        f"read on facts.LEVEL_PROTOCOL's run over {seeds} "
                        f"seeds, where the roster varies with the seed, and "
                        f"a pass close to an edge is a pass and not a "
                        f"demonstration that the row is right")
                else:
                    warnings.append(
                        f"{name} is held red at the certified horizon "
                        f"({value:.4f} against {(lo, hi)} on {ruler_name}); "
                        f"a result leaning on it leans on a row the shipped "
                        f"preset does not hold")
        elif horizon_days <= CERTIFIED_HORIZON_DAYS:
            # ON THE CALLER'S BASIS, and with the real windows beside the
            # band, since 0.8.5. This read `REAL_MARKETS[name]` while
            # `score` read the default basis, and it said nothing at all
            # about a row outside its band. A row in band now also says
            # where the certified value falls among the real 2015-2025
            # windows: `abs_return_acf1` is inside its ruled band at 0.0282
            # and below every one of those windows.
            value = CERTIFIED[name]
            band = bands.get(name)
            note = _row_note(name, value, band,
                             _real_context(name, value,
                                           horizon_days=CERTIFIED_HORIZON_DAYS),
                             horizon_days=CERTIFIED_HORIZON_DAYS)
            tail = f" {note}" if note else ""
            if band is None:
                warnings.append(
                    f"{name} has no band in {ruler_name}, so the {basis} "
                    f"basis gives it no verdict at the certified "
                    f"horizon.{tail}")
            elif band_distance(value, *band) == 0:
                warnings.append(
                    f"{name} is in band at the certified horizon "
                    f"({value:.4f} in {band} on {ruler_name}).{tail} That is "
                    f"a median across 30 seeds, so check `intervals` for the "
                    f"spread before relying on one seed")
            else:
                warnings.append(
                    f"{name} is OUT of band at the certified horizon "
                    f"({value:.4f} against {band} on {ruler_name}), so a "
                    f"result leaning on it leans on a row the shipped preset "
                    f"does not hold.{tail}")

    if sector_concentrated:
        # NARROWED 2026-09-24. This arm fired on every concentrated roster,
        # whatever the question named. `_roster_refusal` now grants what
        # the roster measurement covers and refuses the rest by name.
        shape = (sector_concentrated if isinstance(sector_concentrated, str)
                 else None)
        why = _roster_refusal(shape, horizon_days, wanted, preset)
        if why is None:
            h = _roster_horizon(horizon_days)
            warnings.append(
                f"the roster is the {shape} mix. It held all "
                f"{len(ROSTER_SHAPE_ROWS[shape][h])} shape rows the ruled "
                f"bands could grade at {h} days, {_roster_source()}. That is "
                f"one roster draw, and the bands come from broad real-market "
                f"windows, so a single-sector portfolio is graded on a broad "
                f"market's ruler")
        else:
            fire(by_id["roster-concentration"], why)

    if scenario_magnitude:
        g = by_id["scenario-magnitude"]
        fire(g, (
            "the result depends on the SIZE of a scenario's response. On "
            "the shipped pt-v21 a driven scenario moves prices in the right "
            "direction at about half to four-fifths of the real size: "
            "driving the real 2020-21 macro path through the model, the "
            "regression gain of a simulated AAPL's daily return on the VIX, "
            "the credit yield and the valuation proxy is 0.72, 0.79 and 0.54 "
            "of real AAPL's (median of seven seeds, 2026-10-05), while its "
            "daily return sd is 1.24x real. That is on a credit yield "
            "converted from the high-yield fund HYG, which moves daily with "
            "the VIX. On Moody's Baa, which notebook 09 drives, the VIX and "
            "valuation gains fall to about zero (measured on pt-v20), "
            "because the response arrives through the credit leg. On pt-v21 the steady-state volatility lever from "
            "VIX 5 to VIX 65 reads 4.98x against real markets' 6.16x, so a "
            "crisis held at a fixed fear level is about a fifth milder here "
            "than in a real market. Use a scenario to ask WHETHER a "
            "strategy breaks, and read the size as a distribution over "
            "seeds that sits below "
            "a real market's"
        ))

    if macro_regime:
        g = by_id["macro-range"]
        fire(g, (
            "the result depends on the economy reaching a regime it does not "
            "reach on its own. Measured over thirty seeds and five years on "
            "the shipped pt-v21 (2026-10-05), endogenous inflation peaks at "
            "a median 2.8% against a 6.0% clamp and never reaches 3.5%, "
            "with sd 0.29 around a mean of 2.2%, where US CPI year-on-year "
            "over 2015-2025 (FRED CPIAUCSL) has sd 2.18 and a peak of 9.0% "
            "in June 2022. So the central bank's own inflation crisis "
            "cadence, which is correct and fires in 22.0% of the parity "
            "corpus, is unreachable from a default run: its condition held "
            "on none of 37,800 simulated days. Drive "
            "the regime through a scenario, and note that the crisis cadence "
            "responds to "
            "STAGFLATION rather than to high inflation alone"
        ))

    if external_flow is not None:
        flow = _external_flow_verdict(**dict(external_flow), preset=preset)
        if flow:
            warnings.append(flow.reasons[0] + ". " + flow.warnings[0])
        else:
            g = by_id["external-flow"]
            for why in flow.reasons:
                fire(g, why)
            warnings.extend(flow.warnings)

    if preset != PRESET:
        warnings.append(
            f"the question is on {preset} and this module's tables describe "
            f"{PRESET}. The roster grant is measured on "
            f"{ROSTER_MEASUREMENT['preset']}, and every other part of this "
            f"answer is {PRESET}'s")

    if not wanted:
        warnings.append(
            "no statistics named, so only the horizon and roster were "
            "checked; naming what the result leans on gives a sharper answer"
        )

    if not reasons:
        reasons.append(
            f"horizon {horizon_days}d is within the certified "
            f"{CERTIFIED_HORIZON_DAYS}d, and no named statistic meets a "
            f"measured gap"
        )
    return Verdict(
        inside=not hit,
        reasons=tuple(reasons),
        warnings=tuple(warnings),
        gaps=tuple(dict.fromkeys(hit)),
        requested=wanted,
    )


#: The keys `facts.measure()` returns beside its statistics, which `score`
#: sets aside by name: which run it was, how much data each row stands on,
#: and why a row is absent. They are listed one by one, with no pattern
#: match, so a new statistic added to `measure` is still refused as unknown
#: until someone decides whether it is graded.
MEASURE_RECORD_KEYS: frozenset[str] = frozenset({
    "seed", "days", "burn", "universe_fingerprint", "model_fingerprint",
    "instruments", "observations",
    "dependence_instruments", "dependence_observations",
    "fear_sessions_scored",
    "fear_gauge_dn1_sessions", "fear_gauge_dn3_sessions",
    "fear_gauge_dn5_sessions", "fear_gauge_up1_sessions",
    "fear_gauge_dn3_samples", "fear_gauge_dn5_samples",
    "index_tail_dn3_hits", "index_tail_dn3_sessions",
    "index_tail_up3_hits", "index_tail_up3_sessions",
    _facts.VIX_AR1_ROW + "_blind", _facts.CRISIS_DISPERSION_ROW + "_blind",
})

#: The statistics `facts.measure()` reports and no band grades: `skew`, and
#: the rows `facts.REPORTING_ONLY` gives a reason for. `score` sets them
#: aside by name as well.
MEASURE_UNGRADED: frozenset[str] = frozenset(
    {"skew", *_facts.REPORTING_ONLY})


def score(panel: Mapping[str, Any], *,
          horizon_days: int | None = None,
          basis: str = DEFAULT_BAND_BASIS) -> dict[str, Any]:
    """How a measured panel sits against the bands for its own horizon.

    `panel` maps statistic names to measured values: what `facts.measure()`
    returns for one seed, or a median across seeds. A `measure()` result can
    be passed as it is. Its other keys (the seed, the fingerprints, the
    session counts, the `_blind` reasons) are in `MEASURE_RECORD_KEYS`, its
    ungraded statistics such as `skew` are in `MEASURE_UNGRADED`, and both
    are set aside and listed under `set_aside`. Any other name is still
    refused. Until 0.8.5 every one of those keys was refused too, so a
    `measure()` result had to be filtered by hand before it could be scored.

    A row the panel carries as None, or reports absent through a `_blind`
    key, is listed under `unmeasured` with the reason and is in no count.
    `measure()` returns None for a row the run could not read, such as the
    3 per cent fear row on a seed with no 3 per cent fall.

    `horizon_days` defaults to the panel's own `days` when it has one, so a
    504-day `measure()` result is graded on the 504-day bands, and to the
    certified 252 otherwise. A `days` that disagrees with an explicit
    `horizon_days` is refused.

    Each graded row carries `real` and `note` beside its band. `real` says
    where the value falls among the real 2015-2025 windows for a shape row
    (`facts.REAL_MARKETS_WINDOWS` at 252 days, the 504-day tables at 504):
    their median, lowest and highest, how many read below the value, and a
    `position` such as "below all 9". It is None for the level and crisis
    rows, whose real side is a different record. `note` says the same in a
    sentence, and says when the band's floor sits below the lowest value
    the statistic can take and so cannot reject anything, as the ruled
    `excess_kurtosis` floor of -13 does. The band says whether a real year
    could read the value, and `real` says how typical the value is of the
    real years on record.

    The horizon chooses the ruler. That is why this exists as a function
    rather than a comparison anyone can write inline: a
    504-day panel scored against the 252-day bands is the wrong-ruler
    error, and it has been made repeatedly in this project. It flatters the
    model on kurtosis -- the 5.2 that pt-v3 read at 504 days sits
    comfortably inside the 252-day band of 1.6 to 41 and is OUT of the
    horizon-matched 7.1 to 22 -- while being harsher elsewhere. The shipped
    preset reads 7.75 there, inside. That is what grading a 504-day panel
    with `BANDS_504` buys.

    `room_sd` is how far inside its band a statistic sits, in that
    horizon's own seed noise, signed so negative means out. A statistic
    barely inside is one seed away from not being, and the band loss cannot
    see the difference.

    The counts are split by group. `in_band` and `of` total every row
    scored and are kept for readers that predate the split; a gate asks
    `shape_in_band` against `shape_of`, because the level and crisis rows
    are certified on a different protocol and a total that folds them in
    answers a question no protocol asked. Nothing here answers "is the
    panel green" without a group. CORRECTED 2026-09-14: this read "the
    level and crisis rows are held red at the default preset on purpose",
    which described every default through pt-v16. All four are in band at
    pt-v19 -- `CERTIFIED_LEVEL` and `CERTIFIED_CRISIS` carry the values --
    and the split was never about the verdict.

    THE COUNT IS AN ARITHMETIC CHECK ON THIS TABLE AND NOT A QUALITY SCORE,
    recorded 2026-09-14. It is returned because a caller that lists rows
    wants to know it has them all, and because a gate needs one comparison.
    It does not say a preset is good, and it does not compare two presets.
    `facts.REAL_MARKETS` and `BANDS_504` are derived from 2015-2025
    windows, and the 0.8.0 scoring rule was re-centred on 1987-2025 and
    these tables were not, so a count taken here grades a preset against a
    ruler the project stopped scoring with. State a band result as the rows
    that are out and how far: `rows` carries `in_band` and `room_sd` per
    statistic for exactly that, and the preset records carry `misses` by
    name beside every `in_band` count for the same reason.

    A HORIZON WITH NO RULER IS REFUSED. This used to read `far = horizon_days
    > CERTIFIED_HORIZON_DAYS`, so a 756-day panel -- and the 1,008-day runs
    the settling study makes -- scored against the 504-day bands with nothing
    saying so, and 253 scored against the 252-day ones. The lookup below has
    two keys and refuses everything else by name, because a band set derived
    at one window is not an approximate ruler for another window: it is a
    ruler for a different quantity.
    """
    panel_days = _facts.horizon_of_panels([panel], what="this panel")
    if horizon_days is None:
        horizon_days = (CERTIFIED_HORIZON_DAYS if panel_days is None
                        else panel_days)
    elif panel_days is not None and panel_days != horizon_days:
        raise ValidationError(
            f"the panel was measured over {panel_days} days (its `days` key) "
            f"and horizon_days asks for the {horizon_days}-day bands. A band "
            f"built for one window length does not grade a reading taken "
            f"over another. Pass horizon_days={panel_days}, or leave it out "
            f"and the panel's own `days` is used")
    if horizon_days < 1:
        raise ValidationError(
            f"horizon_days must be positive, got {horizon_days}")
    # `loss.STRUCTURAL` names the statistics excluded from the objective by
    # design; imported here rather than at module scope because `loss`
    # imports this module's facts and a top-level import would cycle.
    from .loss import STRUCTURAL

    bands, noise, ruler_name = _ruler(basis, horizon_days)

    from .facts import SHAPE, LEVEL, CRISIS, PERSISTENCE, DISPERSION

    # THE GATE IS THE LIBRARY'S GRADED ROWS, NOT ONE BAND TABLE'S KEYS.
    #
    # This read `set(REAL_MARKETS)` -- the eighteen-row decade table -- and
    # `facts.PERSISTENCE` sits OUTSIDE that partition by construction, which
    # `facts.SHAPE`'s neighbours say in as many words: `SHAPE + LEVEL +
    # CRISIS` is an exact partition of `REAL_MARKETS` and the persistence
    # row is the one group that is scored and not banded. So a measured
    # panel carrying `vix_ar1_debiased` -- and `facts.measure` emits it on
    # every run -- was REFUSED here, with `unknown statistics`, BEFORE any
    # band lookup ran.
    #
    # That is the same fault this basis machinery was built to end, one row
    # lower down. `REAL_MARKETS_UNIVERSAL` was registered and reachable by
    # no lookup; the nineteenth row is reachable by no GATE. In both cases
    # the ruling names an object the producer cannot address, and in both
    # cases the reason has nothing to do with whether the row has a band.
    #
    # Admitting it moves NO count and NO verdict: the row still has no
    # band in any table here, so it falls through to the UNREADABLE branch
    # below and reports the reason `facts.RULED_UNREADABLE` already records
    # for it. That reason cited `vix-ar1-band-derivation.md` section 9 until
    # 2026-09-18, a note that exists in no commit of either repository, and
    # it now names the ledger entries that do exist. What changes is that
    # adopting that band becomes a table entry on its own, instead of a
    # table entry plus this line, and that the row is now named as
    # unreadable rather than refused as unknown. Absent with a stated reason
    # is a different fact from rejected as a typo.
    #
    # `facts.DISPERSION` joined the gate on 2026-09-22 for the same reason
    # and with the opposite effect on the counts: `crisis_sector_dispersion`
    # sits outside the `REAL_MARKETS` partition too, because the decade
    # panel has no reading for it, and it DOES have a ruled band at both
    # horizons. So it is graded here, it is the twentieth row, and the
    # ruled basis reads 40 cells where it read 38.
    graded_rows = frozenset(SHAPE + LEVEL + CRISIS + PERSISTENCE + DISPERSION)
    #
    # AND `facts.measure()`'s OTHER KEYS ARE SET ASIDE BY NAME, since 0.8.5.
    # The docstring said the panel could be what `measure()` returns, and
    # every such panel was refused here for its `seed`, `days` and session
    # counts. The two sets are explicit lists, so a name outside them and
    # outside the graded rows is still refused as unknown.
    set_aside = sorted(k for k in panel
                       if k in MEASURE_RECORD_KEYS or k in MEASURE_UNGRADED)
    unknown = sorted(set(panel) - graded_rows - set(set_aside))
    if unknown:
        raise ValidationError(
            f"unknown statistics {unknown}; the rows this library grades "
            f"are facts.SHAPE + LEVEL + CRISIS + PERSISTENCE + DISPERSION: "
            f"{sorted(graded_rows)}. The other keys facts.measure() returns "
            f"are set aside by name (envelope.MEASURE_RECORD_KEYS and "
            f"envelope.MEASURE_UNGRADED), and these are in neither")

    # A row with no reading has no verdict, so it is named with its reason
    # and kept out of every count, the same way `certified` keeps a row
    # with no certified value out of its table. `band_distance(None, ...)`
    # raises, which is what a `measure()` result carrying None did here.
    unmeasured: dict[str, str] = {}
    for key in set_aside:
        if key.endswith("_blind") and key[:-len("_blind")] not in panel:
            unmeasured[key[:-len("_blind")]] = str(panel[key])
    for name, measured in panel.items():
        if name in graded_rows and measured is None:
            unmeasured[name] = (
                "the panel carries None for this row, which is how "
                "facts.measure reports a statistic the run could not read")

    unreadable_reasons = _facts.RULED_UNREADABLE.get(horizon_days, {})
    rows: dict[str, Any] = {}
    for name, measured in panel.items():
        if name not in graded_rows or measured is None:
            continue
        band = bands.get(name)
        real = _real_context(name, measured, horizon_days=horizon_days)
        if band is None:
            # A row this basis has no band for. UNREADABLE, by name and with
            # the reason, rather than dropped or filled from another basis:
            # a cell nobody can grade is a different thing from a cell that
            # passed, and folding the two is how "38 of 38" gets written
            # about a bar that tested 31.
            rows[name] = {
                "measured": measured,
                "band": None, "distance": None, "in_band": None,
                "room_sd": None,
                "structural": name in STRUCTURAL,
                "unreadable": unreadable_reasons.get(
                    name, f"{ruler_name} carries no band for this row"),
                "real": real,
                "note": _row_note(name, measured, None, real,
                                  horizon_days=horizon_days),
            }
            continue
        low, high = band
        sd = noise.get(name)
        rows[name] = {
            "measured": measured,
            "band": (low, high),
            "distance": band_distance(measured, low, high),
            "in_band": band_distance(measured, low, high) == 0,
            "room_sd": (None if not sd
                        else min(measured - low, high - measured) / sd),
            "structural": name in STRUCTURAL,
            "edges": _facts.edge_liveness(name),
            # Where the value sits among the real windows, and a sentence
            # saying so and naming any band edge that cannot bind. Added in
            # 0.8.5; the counts below do not read either.
            "real": real,
            "note": _row_note(name, measured, band, real,
                              horizon_days=horizon_days),
        }
    def count(group):
        names = [n for n in rows if n in group and rows[n]["in_band"] is not None]
        return sum(1 for n in names if rows[n]["in_band"]), len(names)

    shape_in, shape_of = count(SHAPE)
    level_in, level_of = count(LEVEL)
    crisis_in, crisis_of = count(CRISIS)
    # 0 of 0 today, because the row has no adopted band at either horizon.
    # It is reported rather than omitted so the count the bar needs exists
    # before the band does: a group with no key is how a row goes missing
    # from a nineteen-row claim without anything disagreeing.
    persistence_in, persistence_of = count(PERSISTENCE)
    # 1 of 1 on the ruled basis and 0 of 0 on the decade and universal ones,
    # which carry no band for the row. Reported rather than folded into the
    # crisis count: the row is not on `facts.CRISIS` and adding it to that
    # total would move a number three records already carry.
    dispersion_in, dispersion_of = count(DISPERSION)
    for name in rows:
        rows[name]["group"] = ("shape" if name in SHAPE else
                               "level" if name in LEVEL else
                               "crisis" if name in CRISIS else
                               "dispersion" if name in DISPERSION else
                               "persistence")
    unreadable = sorted(n for n in rows if rows[n]["in_band"] is None)
    return {
        "horizon_days": horizon_days,
        "ruler": ruler_name,
        # THE BASIS, NOT THE NAME. `ruler` above is a symbol, and swapping
        # that symbol's contents leaves every record asserting the same
        # provenance while every count under it changes. This block is the
        # era, the roster, the window count, the rule and the per-row
        # composition, so a record carries what it was actually graded by.
        "basis": basis,
        "basis_detail": _facts.band_basis(ruler_name),
        "statistics": rows,
        "in_band": sum(1 for r in rows.values() if r["in_band"]),
        "of": sum(1 for r in rows.values() if r["in_band"] is not None),
        # Named, never folded into `of`. Each of these is a ship blocker.
        "unreadable": unreadable,
        "unreadable_of": len(unreadable),
        "edge_form": _facts.published_edge_form(horizon_days)
                     if basis == BAR_BAND_BASIS else None,
        # THE ROW SET `edge_form` COUNTED OVER, WHICH IS NOT THIS PANEL'S.
        # `published_edge_form` counts the HORIZON's whole graded set, and
        # `unreadable_of` above counts the rows this caller handed in, so
        # the two disagree whenever a panel is short of nineteen rows. That
        # is not hypothetical: `certify` grades
        # `aggregate_panels(panels, keys=facts.SHAPE)`, so every certificate
        # the library produces reads `unreadable_of` 0 at 252 beside an edge
        # form saying "3 of 3 unreadable", and 1 beside "4 of 4" at 504.
        # Both numbers are right about different row sets, which is exactly
        # the state `row-value-carries-its-container` refuses, so each count
        # now says what it was taken over.
        "edge_form_rows": (ordered_sum(_facts.edge_liveness_counts(
            horizon_days).values()) if basis == BAR_BAND_BASIS else None),
        "panel_rows": len(rows),
        # What the panel carried that is not graded, by name, and the
        # graded rows it carried no reading for, with the reason. Neither
        # enters a count.
        "set_aside": set_aside,
        "unmeasured": unmeasured,
        # The split. A gate reads `shape_in_band` against `shape_of`; the
        # level and crisis counts are reported beside it and never added
        # to it.
        "shape_in_band": shape_in, "shape_of": shape_of,
        "level_in_band": level_in, "level_of": level_of,
        "crisis_in_band": crisis_in, "crisis_of": crisis_of,
        "persistence_in_band": persistence_in, "persistence_of": persistence_of,
        "dispersion_in_band": dispersion_in, "dispersion_of": dispersion_of,
    }


#: The row `tail_block` reads, and the only `pooled_rate` row there is.
TAIL_ROW = "index_tail_dn3_pct"


def tail_block(panels: Sequence[Mapping[str, Any]], *,
               horizon_days: int = CERTIFIED_HORIZON_DAYS,
               basis: str = DEFAULT_BAND_BASIS,
               stationary_opening: bool | None = None) -> dict[str, Any] | None:
    """The index tail row's certificate line, from the per-seed panels.

    None when the panels do not carry the row's counts, which is what a
    panel measured before the row existed looks like; the certificate then
    says nothing about the tail rather than reporting a rate it cannot
    compute.

    THREE COUNTS, NEVER ONE. The graded value is a pooled rate and a rate
    cannot see its own mixture: thirty seeds at three hits each and a
    mixture of zeros and a crash year have the same mean. So the block
    carries the share of seeds with no hit, the share with five or more and
    the largest single count, beside the tape's own 13 of 35, 7 of 35 and
    33. Those three are REPORTED and not gated, because the tape's are three
    integers with no useful error bar.

    AT THE EDGE. The band's half-width is the TAPE's standard error, which
    is the narrowest it can honestly be; the run has an error of its own,
    `se_m`, and at thirty seeds it is about the same size. A verdict whose
    margin to the nearer band edge is under one `se_m` is therefore a
    verdict this run cannot resolve, and it is flagged rather than reported
    as a clean pass or a clean failure -- the treatment `mechanism_verdict`
    gives a sign count sitting on its cut.

    `stationary_opening` is the run's own answer to whether every seed
    opened at phase age zero. On a preset that opens at phase age zero
    (`cycle_stationary_opening` 0.0, every preset through pt-v18) year one
    is all-expansion on every seed and year two a synchronised contraction, so
    a rate measured there reads the OPENING and not the model; passed False,
    the block is graded, printed and NOT counted, with the reason carried as
    data. Passed None it says the opening was not stated, which is not the
    same as saying it was stationary.
    """
    from . import facts as _facts

    # Refused rather than answered with the wrong ruler, the same way `score`
    # refuses a horizon with no band set: the row's real windows exist at two
    # lengths and a rate read against the other one's counts is a number that
    # looks plausible and means nothing.
    if basis not in RULERS_BY_BASIS:
        raise ValidationError(
            f"{basis!r} is not a band basis; the bases are "
            f"{sorted(RULERS_BY_BASIS)}. A basis is an era, a window count "
            f"and a rule, and `facts.band_basis` states each one")
    if (horizon_days not in RULERS_BY_BASIS[basis]
            or int(horizon_days) not in _facts.INDEX_TAIL_WINDOWS["windows"]):
        raise ValidationError(
            f"the index tail row has no real windows at {horizon_days} days; "
            f"measured horizons are "
            f"{sorted(_facts.INDEX_TAIL_WINDOWS['windows'])}. Run "
            "tools/calibration/tail_band.py at that horizon and record them")

    hit_key, session_key = _facts.pooled_rate_counts(TAIL_ROW)
    hits = [p.get(hit_key) for p in panels]
    sessions = [p.get(session_key) for p in panels]
    if any(h is None for h in hits) or not ordered_sum(n or 0 for n in sessions):
        return None

    bands, _, ruler_name = RULERS_BY_BASIS[basis][horizon_days]
    low, high = bands[TAIL_ROW]
    rate = 100.0 * ordered_sum(hits) / ordered_sum(sessions)
    rates = [100.0 * h / n for h, n in zip(hits, sessions) if n]
    se_m = (statistics.stdev(rates) / math.sqrt(len(rates))
            if len(rates) > 1 else None)
    centre = _facts.real_centre(TAIL_ROW, horizon_days=horizon_days)
    se_real = _facts.real_centre_se(TAIL_ROW, horizon_days=horizon_days)
    margin = min(rate - low, high - rate)
    tape = _facts.INDEX_TAIL_WINDOWS["windows"][int(horizon_days)]
    tape_counts = [k for _, _, k, _ in tape]
    return {
        "row": TAIL_ROW,
        "horizon_days": horizon_days,
        # THE BASIS, NOT THE NAME, for the same reason `score` stamps both:
        # a rate carrying only a band's symbol asserts the same provenance
        # whatever the symbol now holds, and this row's two bases differ by
        # 0.38 on the ceiling alone.
        "basis": basis,
        "basis_detail": _facts.band_basis(ruler_name),
        "seeds": len(rates),
        "hits": ordered_sum(hits),
        "sessions": ordered_sum(sessions),
        "rate": rate,
        "band": [low, high],
        "in_band": low <= rate <= high,
        "verdict": ("in" if low <= rate <= high
                    else "HIGH" if rate > high else "LOW"),
        "margin": margin,  # signed: positive inside the band, negative outside
        "se_m": se_m,
        "real_centre": centre,
        "se_real": se_real,
        "z_r": ((rate - centre) / math.sqrt(se_m ** 2 + se_real ** 2)
                if se_m is not None and se_real else None),
        # Within one run standard error of the nearer edge, on EITHER side:
        # the run cannot resolve this verdict. `margin` is signed, positive
        # inside the band and negative outside it, so the flag takes its
        # magnitude -- a reading far outside is resolved, not at the edge.
        "at_the_edge": se_m is not None and abs(margin) < se_m,
        "zero_share": sum(1 for h in hits if h == 0) / len(hits),
        "five_or_more_share": sum(1 for h in hits if h >= 5) / len(hits),
        "max_hits": max(hits),
        "tape": {
            "windows": len(tape_counts),
            "zero_share": sum(1 for k in tape_counts if k == 0) / len(tape_counts),
            "five_or_more_share": sum(1 for k in tape_counts if k >= 5) / len(tape_counts),
            "max_hits": max(tape_counts),
        },
        "counted": stationary_opening,
        "not_counted": (
            None if stationary_opening else
            "year one of a non-stationary opening: every seed opens in "
            "expansion at phase age zero, so the ensemble rate reads the "
            "opening and not the model -- 0.57x to 0.97x of the centre in "
            "year one and 2.06x to 2.19x in year two on the same preset and "
            "the same seeds. Graded and printed, not counted, until the run "
            "carries a stationary opening"
            if stationary_opening is False else
            "the run did not state whether its opening is stationary, and "
            "an unstated opening is not a stationary one: pass "
            "stationary_opening to count this row"),
    }


def certify_structure(panels: Sequence[Mapping[str, float]], *,
                      horizon_days: int = CERTIFIED_HORIZON_DAYS
                      ) -> dict[str, Any]:
    """The STRUCTURAL certificate: `facts.STRUCTURE`, signed against the tape.

    The second gate, beside the panel and mixed into none of it. `certify`'s
    three counts grade the fourteen shape rows against bands; this grades
    the rows that HAVE no band against the tape's own centre, by
    `facts.structure_verdict`. It is called from `certify` so one run
    produces both and they cannot be measured on two different panels, and
    it is a function of its own so `record.py --structure-rows` can build
    the block from a retained artefact's per-seed rows without re-measuring
    anything.

    THE BLOCK IS ALREADY RECORD-SHAPED. `certification_record` exists
    because `certify`'s mechanism answer carries objects a JSON record
    cannot hold; every field here is JSON-safe, so there is no second shape
    to drift from and no trimming function to keep in step.

    A row the panels do not carry is ABSENT rather than passed. The
    per-seed panels of a run that stopped measuring `vix_ar1_debiased` would
    otherwise produce an empty `refused` list, which reads as a clean
    certificate -- the `not_shown`-shrinks failure one gate over, in its own
    spelling. `structure_bar` refuses on `absent` for that reason.
    """
    from . import facts as _facts

    rows: dict[str, Any] = {}
    absent: list[str] = []
    for row in _facts.STRUCTURE:
        values = [p[row] for p in panels if p.get(row) is not None]
        if len(values) < 2:
            absent.append(row)
            continue
        rows[row] = _facts.structure_verdict(values, row,
                                             horizon_days=horizon_days)
    passed = sorted(r for r, v in rows.items() if v["verdict"] == "pass")
    refused = sorted(r for r, v in rows.items() if v["verdict"] == "refused")
    return {
        "horizon_days": horizon_days,
        "seeds": len(panels),
        "counts": {
            "structure_pass": len(passed),
            "structure_of": len(rows),
        },
        "passed": passed,
        "refused": refused,
        "absent": sorted(absent),
        "at_the_cut": sorted(r for r, v in rows.items() if v["at_the_cut"]),
        "rows": rows,
    }


#: The rise block's field on a preset record, beside `STRUCTURE_BAR_PANELS`.
STRUCTURE_RISE_FIELD = "structure_rise"


def certify_structure_rise(panels_252: Sequence[Mapping[str, float]],
                           panels_504: Sequence[Mapping[str, float]]
                           ) -> dict[str, Any]:
    """The second gate's ONE verdict: the rise in each structural row from
    one year to two, on the same seeds, against the tape's rise.

    `certify_structure` at each horizon stays on the record by name; this
    block is what the bar reads since 2026-09-21. A row missing at either
    horizon is ABSENT rather than passed, for `certify_structure`'s reason.
    """
    from . import facts as _facts

    rows: dict[str, Any] = {}
    absent: list[str] = []
    for row in _facts.STRUCTURE:
        a = [p.get(row) for p in panels_252]
        b = [p.get(row) for p in panels_504]
        if len(a) != len(b) or any(v is None for v in a + b) or len(a) < 2:
            absent.append(row)
            continue
        rows[row] = _facts.structure_rise_verdict(a, b, row)
    return {
        "horizons": [CERTIFIED_HORIZON_DAYS, 504],
        "seeds": len(panels_252),
        "matches": sorted(r for r, v in rows.items() if v["verdict"] == "matches"),
        "below": sorted(r for r, v in rows.items() if v["verdict"] == "below"),
        "above": sorted(r for r, v in rows.items() if v["verdict"] == "above"),
        "absent": sorted(absent),
        "rows": rows,
    }


def structure_rise_bar(fresh: Mapping[str, Any] | None,
                       recorded: Mapping[str, Any] | None,
                       *, label: str = STRUCTURE_RISE_FIELD) -> dict[str, Any]:
    """Non-regression on the rise: a row whose record MATCHES the tape's
    rise may not read below or above it again. Same three refusals as
    `structure_bar`: lost, absent, no record."""
    from . import facts as _facts

    def refuse(reason: str, **extra: Any) -> dict[str, Any]:
        out = {"label": label, "passed": False, "rows_matching": [],
               "recorded_matching": [], "lost": [], "absent": [], "gained": [],
               "reason": reason}
        out.update(extra)
        return out

    if recorded is None:
        return refuse(f"{label}: no committed rise certificate to read against; lay one down with `record.py --panel` on an artefact that retains per_seed_504")
    if fresh is None:
        return refuse(f"{label}: the record carries a rise certificate and this run produced none, which is a gate that stopped being run rather than a preset that passed it")
    now = set(fresh.get("matches") or ()); was = set(recorded.get("matches") or ())
    accounted = now | set(fresh.get("below") or ()) | set(fresh.get("above") or ())
    absent = sorted(set(_facts.STRUCTURE) - accounted)
    lost = sorted(r for r in was if r not in now and r not in absent)
    gained = sorted(r for r in now if r not in was)
    reasons = []
    if absent:
        reasons.append(f"{label}: the certificate does not answer " + ", ".join(absent) + " -- the row has left the gate rather than failed it")
    if lost:
        reasons.append(f"{label}: the record MATCHES the tape's rise on " + ", ".join(lost) + " and this certificate reads " + ", ".join(
            f"{r} {fresh['rows'][r]['verdict']} (median rise {fresh['rows'][r]['median_rise']:+.4f} [{fresh['rows'][r]['ci90'][0]:+.4f}, {fresh['rows'][r]['ci90'][1]:+.4f}] against the tape's {fresh['rows'][r]['tape_rise']:+.4f})"
            if (fresh.get("rows") or {}).get(r) else r for r in lost))
    return {"label": label, "passed": not reasons, "rows_matching": sorted(now), "recorded_matching": sorted(was),
            "lost": lost, "absent": absent, "gained": gained,
            "reason": "; ".join(reasons) if reasons else (
                f"{label}: every one of the {len(was)} row(s) the record matches the tape's rise on matches again"
                + (", and " + ", ".join(gained) + " newly matches" if gained else "")
                + ("" if was or gained else "; nothing matched the tape's rise on the record and nothing does now, which is the reading and not a regression"))}


def certify(panels: Sequence[Mapping[str, float]], *,
             horizon_days: int = CERTIFIED_HORIZON_DAYS,
             stationary_opening: bool | None = None) -> dict[str, Any]:
    """The certificate, as THREE counts, from the per-seed panels themselves.

    `score` grades one aggregated panel against the bands and answers one
    question: could a real year read this. `certify` takes the per-seed
    panels the certification run already produces and answers three, because
    one band cannot answer more than one.

      in band          a of 14   FIDELITY. `score`, unchanged, clamps
                                 included. "Could a real year read this."
      mechanism shown  b of N    MECHANISM. An exact sign test of the
                                 per-seed readings against each row's
                                 mechanism-absent reading. "Is a model
                                 without the mechanism excluded."
      at real centre   c of 14   CENTRE. `z_r` against the real median,
                                 diagnostic, never a gate.

    Why the second count has to exist. `facts.BAND_RULE` builds a prediction
    interval for ONE real year and the panel grades a thirty-seed median,
    whose sampling sd is about a quarter of one seed's. The band is
    therefore about five times wider than the resolution of the thing it
    judges, and it contains the mechanism-absent reading on five of the
    fourteen rows -- measured with the shipped preset's own seed noise, a
    null model's graded median passes the band with probability 1.000 on
    three of them. Fourteen of fourteen in band is a true statement about
    fidelity and says nothing at all about whether the mechanisms are
    there. See `facts.NULLS`.

    `N` is the mechanism rows this horizon GRADES: a row named in
    `facts.MECHANISM_DIAGNOSTIC` for the horizon still gets a verdict, is
    printed, and is not counted, because a correct model would fail it here
    and a count that included it would grade the reference rather than the
    model.

    REVERSED is reported separately from NOT SHOWN and by name. A model with
    the sign of a real effect backwards is a different failure from one whose
    effect is too small to see, and the fidelity band cannot tell them apart.
    """
    from . import facts as _facts

    panels = [dict(p) for p in panels]
    if len(panels) < 2:
        raise ValidationError(
            f"a certificate needs at least two per-seed panels; a sign test "
            f"on one seed has no power. Got {len(panels)}")

    graded = _facts.aggregate_panels(panels, keys=_facts.SHAPE)
    # PINNED TO `shipped`, NOT TAKEN FROM THE DEFAULT, since 2026-09-15.
    # This block exists to be the shipped reading BESIDE the ruled one, and
    # its own comment below says so. It read the default, so when
    # `DEFAULT_BAND_BASIS` moved to `ruled` the two blocks became the same
    # count and the certificate lost the comparison it is built around --
    # with `counts.basis` and `counts.basis_ruled` both naming the ruled
    # table and nothing saying the shipped reading had gone. That is the
    # defect family this branch is repairing, one storey up, so `certify`
    # is the one producer in the library that names both of its bases and
    # takes neither from the default.
    fidelity = score(graded, horizon_days=horizon_days, basis="shipped")
    # THE SAME PANEL AGAINST THE BAND THE PROJECT RULED, beside the band it
    # ships. Both, never one: the shipped block keeps its meaning so no
    # reader's number moves underneath them, and the ruled block is the
    # first time anything in this library grades a panel against
    # `ruling-the-ruler-is-the-universal-band`. Which of the two is the bar
    # is Simon's decision and `BAR_BAND_BASIS` names it.
    bar = score(graded, horizon_days=horizon_days, basis=BAR_BAND_BASIS)

    def readings(row: str) -> list[float]:
        return [p[row] for p in panels if p.get(row) is not None]

    mechanism: dict[str, Any] = {}
    centre: dict[str, Any] = {}
    for row in _facts.SHAPE:
        values = readings(row)
        if len(values) < 2:
            continue
        if row in _facts.MECHANISM:
            mechanism[row] = _facts.mechanism_verdict(
                values, row, horizon_days=horizon_days)
        centre[row] = _facts.centre_distance(values, row,
                                             horizon_days=horizon_days)

    counted = {r: v for r, v in mechanism.items() if v["counted"]}
    shown = sorted(r for r, v in counted.items() if v["verdict"] == "shown")
    not_shown = sorted(r for r, v in counted.items() if v["verdict"] == "not shown")
    backwards = sorted(r for r, v in counted.items() if v["verdict"] == "reversed")
    at_the_cut = sorted(r for r, v in counted.items() if v["at_the_cut"])
    determined = {r: v for r, v in centre.items() if v["z_r"] is not None}
    at_centre = sorted(r for r, v in determined.items() if v["at_centre"])

    return {
        "horizon_days": horizon_days,
        "seeds": len(panels),
        "graded": graded,
        "fidelity": fidelity,
        "bar": bar,
        "mechanism": mechanism,
        # THE SECOND GATE, BESIDE THE THREE COUNTS AND IN NONE OF THEM.
        # `facts.STRUCTURE`'s rows have no band, so they are in `fidelity`,
        # in `counts` and in `mechanism` nowhere at all; the ruling is that
        # a structural row goes in a gate of its own rather than into the
        # panel. It is computed here so that one run produces both
        # certificates off ONE set of per-seed panels -- the failure to
        # avoid is a bar reading a structural verdict from a different run
        # than the mechanism verdict beside it.
        #
        # `certification_record` does NOT carry this and must not: the
        # mechanism block is written onto every committed record and folding
        # a structural row into it is the mixing the ruling forbids. It
        # reaches a record through `record.py --structure-rows`, under its
        # own field, exactly as `CERTIFIED_LEVEL` reaches one through
        # `--level-rows`.
        "structure": certify_structure(panels, horizon_days=horizon_days),
        "centre": centre,
        # The index tail row, which is neither a shape row nor a mechanism
        # row: it counts events rather than reading a shape, so it has its
        # own line and its own three counts. None on panels that do not
        # carry it.
        # PINNED TO `BAR_BAND_BASIS`, NOT TAKEN FROM THE DEFAULT, for the
        # same reason `fidelity` and `bar` are pinned above: `certify` names
        # both of its bases and takes neither from the default.
        "tail": tail_block(panels, horizon_days=horizon_days,
                           basis=BAR_BAND_BASIS,
                           stationary_opening=stationary_opening),
        "counts": {
            "in_band": fidelity["shape_in_band"],
            "in_band_of": fidelity["shape_of"],
            # The same count on the ruled band, and the basis each was
            # taken against. Two counts with two bases, because one count
            # with one symbol is what let the bar be ruled against one
            # object and computed against another for a fortnight.
            "in_band_ruled": bar["shape_in_band"],
            "in_band_ruled_of": bar["shape_of"],
            "basis": fidelity["basis_detail"],
            "basis_ruled": bar["basis_detail"],
            "mechanism_shown": len(shown),
            "mechanism_of": len(counted),
            "at_centre": len(at_centre),
            "at_centre_of": len(determined),
        },
        "shown": shown,
        "not_shown": not_shown,
        "reversed": backwards,
        "at_the_cut": at_the_cut,
        "diagnostic": sorted(r for r, v in mechanism.items() if not v["counted"]),
        "off_centre": sorted(r for r, v in determined.items()
                             if not v["at_centre"]),
        "centre_undetermined": sorted(r for r, v in centre.items()
                                      if v["z_r"] is None),
        # A row can be in band and reversed at once, which is the whole
        # finding; naming those rows is cheaper than expecting a reader to
        # intersect two lists.
        "in_band_and_reversed": sorted(
            r for r in backwards
            if fidelity["statistics"].get(r, {}).get("in_band")),
    }


def certification_record(result: Mapping[str, Any]) -> dict[str, Any]:
    """`certify`'s answer, trimmed to what a committed record should carry.

    JSON-safe, and it drops the fidelity block because a preset record
    already carries `panel_252` and `in_band` beside this. What it keeps per
    row is the sign test itself -- the count, the cut, the null and the
    verdict -- plus both effect sizes, so a reader can see how far from the
    cut a verdict sat without re-running anything.

    Defined here rather than in the tool that writes records, so the tool and
    `envelope.CERTIFIED_MECHANISM` cannot drift into two shapes.
    """
    return {
        "horizon_days": result["horizon_days"],
        "seeds": result["seeds"],
        "counts": dict(result["counts"]),
        "shown": list(result["shown"]),
        "not_shown": list(result["not_shown"]),
        "reversed": list(result["reversed"]),
        "at_the_cut": list(result["at_the_cut"]),
        "diagnostic": list(result["diagnostic"]),
        "in_band_and_reversed": list(result["in_band_and_reversed"]),
        "rows": {
            row: {
                "k": m["k"], "n": m["n"], "cut": m["cut"],
                "null": m["null"], "median": m["median"],
                "p": m["p"], "verdict": m["verdict"],
                "at_the_cut": m["at_the_cut"], "counted": m["counted"],
                "z0_normal": m["z0_normal"],
                "z0_bootstrap": m["z0_bootstrap"],
                "tolerance": m["tolerance"],
                "band_windows": m["band_windows"],
            }
            for row, m in result["mechanism"].items()
        },
        "centre": {
            row: {"z_r": c["z_r"], "median": c["median"],
                  "real_centre": c["real_centre"], "se_m": c["se_m"],
                  "se_real": c["se_real"], "at_centre": c["at_centre"],
                  "undetermined": c["undetermined"]}
            for row, c in result["centre"].items()
        },
        # Kept whole: every field is JSON-safe and the three counts are the
        # part a reader cannot recompute from the rate.
        "tail": result.get("tail"),
    }


def mechanism_bar(fresh: Mapping[str, Any] | None,
                  recorded: Mapping[str, Any] | None,
                  *, label: str = "mechanism",
                  horizon_days: int = CERTIFIED_HORIZON_DAYS) -> dict[str, Any]:
    """One certificate against the one a preset committed: the SUBSET rule.

    `certify` has published `mechanism_shown` on every record since the gate
    was built and NOTHING HAS EVER REFUSED ON IT. This is the refusal. It is
    a function rather than an assertion inside a test so that the rule has
    ONE definition and the two things that enforce it -- `record.py`, which
    refuses to overwrite a certificate that shows less, and the `ship_bar`
    test, which refuses the release -- read the same object. The failure to
    avoid is rows that justified a decision and then existed in no scorer.

    THE RULE, in one sentence. A preset's `not_shown` must be a SUBSET of
    the `not_shown` its own committed record carries: it may show more
    mechanisms than its record, never fewer, and never a DIFFERENT one at
    the same count.

    WHY A SET AND NOT A COUNT, which is the whole of the choice. Every fixed
    count is either unreachable or arbitrary -- ten of ten fails every
    preset ever shipped, the best of the eighteen being nine, and any
    threshold under it is a number picked because it clears. Non-regression
    on the COUNT is reachable and still blind to the failure worth catching:
    a model that loses `leverage_effect` and gains `corr_asymmetry` reads
    nine of ten on both sides of the change, and a count cannot tell that
    swap from no change at all. The set can, so the bar names rows.

    EACH PRESET AGAINST ITSELF, never against another preset and never
    against a fixed roster. The eighteen committed records read six shown
    through nine, measured on different builds across three eras; one rule
    over all of them would be a rule about the history of the programme. The
    subset form asks only that a model not LOSE what it was recorded doing,
    which is what a regression is.

    THREE REFUSALS, each with its own reason string, because a bare count in
    a failure message would waste the change:

      lost        a row the record shows and this certificate does not,
                  whether it now reads NOT SHOWN or REVERSED.
      reversed    named separately where a lost row went backwards rather
                  than quiet, since `certify` distinguishes them and a sign
                  flip is the louder failure.
      absent      a row in none of the certificate's four lists. It has left
                  the gate rather than failed it, which a subset test on
                  `not_shown` alone reads as a PASS -- `not_shown` shrinks
                  when a row vanishes.

    NO RECORD IS A REFUSAL, not a vacuous pass. Subset is defined against a
    committed set and a preset that has laid none down has nothing to be
    read against; a bar that passed it would be reporting an absence as a
    result. You lay down a record before you ship against it. The tool that
    WRITES the first record is the exception and says so at its own call
    site, because a first measurement cannot regress against itself.

    `fresh` and `recorded` are blocks from `certification_record`, or a
    `certify` result, which carries the same four lists. Both must be the
    same PANEL as well as the same horizon -- 252 against 252, held-out
    against held-out -- and `record_bar` is what pairs them.
    """
    from . import facts as _facts

    def lists(block: Mapping[str, Any]) -> tuple[set[str], set[str], set[str],
                                                 set[str]]:
        return (set(block.get("shown") or ()),
                set(block.get("not_shown") or ()),
                set(block.get("reversed") or ()),
                set(block.get("diagnostic") or ()))

    def refuse(reason: str, **extra: Any) -> dict[str, Any]:
        out = {"label": label, "horizon_days": horizon_days, "passed": False,
               "shown": [], "recorded_shown": [], "lost": [], "reversed": [],
               "absent": [], "gained": [], "reason": reason}
        out.update(extra)
        return out

    if recorded is None:
        return refuse(
            f"{label}: no committed certificate to read against. The bar is "
            "a subset rule and a preset with no record has laid down no set "
            "to be a subset of; lay the record down before shipping against "
            "it")
    if fresh is None:
        return refuse(
            f"{label}: the record carries a certificate and this run "
            "produced none, which is a mechanism gate that stopped being "
            "run rather than a preset that passed it")

    for name, block in (("this run", fresh), ("the record", recorded)):
        days = block.get("horizon_days")
        if days is not None and int(days) != int(horizon_days):
            # Refused rather than read, for `score`'s reason: the rows a
            # horizon GRADES are not the rows another one grades, so a
            # subset taken across two horizons compares sets built from
            # different denominators and means nothing.
            return refuse(
                f"{label}: {name} was certified at {days} days and the bar "
                f"reads {horizon_days}; the rows a horizon counts are set by "
                f"facts.MECHANISM_DIAGNOSTIC and differ between them")

    shown, not_shown, backwards, reported = lists(fresh)
    was_shown, was_not_shown, _, _ = lists(recorded)
    accounted = shown | not_shown | backwards | reported
    absent = sorted(set(_facts.MECHANISM) - accounted)

    # THE SUBSET, TAKEN ON THE SHOWN SIDE and not on `not_shown`, because
    # the two are equivalent only while the roster holds. A row deleted from
    # the certificate leaves `not_shown` SMALLER, so `not_shown <= recorded`
    # passes on exactly the change that removed the row from the gate. Read
    # on the shown side a vanished row is lost, which is what it is.
    lost = sorted(r for r in was_shown if r not in shown and r not in absent)
    lost_backwards = sorted(r for r in lost if r in backwards)
    gained = sorted(r for r in shown if r not in was_shown)

    reasons = []
    if absent:
        reasons.append(
            f"{label}: the certificate does not answer "
            + ", ".join(absent)
            + " -- a mechanism row in none of shown, not_shown, reversed or "
              "diagnostic has left the gate rather than failed it")
    if lost:
        reasons.append(
            f"{label}: the record shows " + ", ".join(lost)
            + " and this certificate does not"
            + (" (" + ", ".join(lost_backwards) + " read REVERSED, which is "
               "a sign flip and not a quiet row)" if lost_backwards else ""))

    return {
        "label": label,
        "horizon_days": horizon_days,
        "passed": not reasons,
        "shown": sorted(shown),
        "recorded_shown": sorted(was_shown),
        "lost": lost,
        "reversed": lost_backwards,
        "absent": absent,
        "gained": gained,
        "reason": "; ".join(reasons) if reasons else (
            f"{label}: every one of the {len(was_shown)} mechanism(s) the "
            f"record shows is shown again"
            + (f", and {len(gained)} more (" + ", ".join(gained) + ")"
               if gained else "")),
    }


#: The two certificates a preset record carries, and the field each is read
#: from. BOTH ARE READ AND EITHER FAILING IS A FAILURE.
#:
#: Not the 252 panel alone: the held-out seeds exist to catch a mechanism
#: visible only on the thirty seeds the preset was measured against, and a
#: bar that read the measured panel only would spend exactly that
#: protection. Not the held-out panel alone either, since 252 is the panel
#: the certificate is published and quoted on.
#:
#: AND EACH AGAINST ITS OWN COUNTERPART, never crossed. The two panels are
#: different seed sets and the committed records disagree between them
#: routinely -- pt-v16 records `corr_asymmetry_lagged` not shown at 252 and
#: shown on the held-out seeds -- so a row shown on one panel is no evidence
#: at all about the other. Crossing them would manufacture both a false
#: refusal and a false pass on the same file.
MECHANISM_BAR_PANELS = ("mechanism_252", "mechanism_heldout_seeds")


def record_bar(fresh: Mapping[str, Any],
               recorded: Mapping[str, Any] | None,
               *, horizon_days: int = CERTIFIED_HORIZON_DAYS) -> dict[str, Any]:
    """`mechanism_bar` on both of a record's certificates, as one verdict.

    Takes two preset RECORDS -- the one this run would write and the one
    committed -- and pairs `MECHANISM_BAR_PANELS` by name. The verdict
    passes only if both panels pass, and its `reason` names every row that
    went missing and the panel it went missing on.
    """
    panels = {}
    for field in MECHANISM_BAR_PANELS:
        panels[field] = mechanism_bar(
            fresh.get(field), (recorded or {}).get(field),
            label=field, horizon_days=horizon_days)
    failed = [v for v in panels.values() if not v["passed"]]
    return {
        "horizon_days": horizon_days,
        "passed": not failed,
        "panels": panels,
        "lost": sorted({r for v in panels.values() for r in v["lost"]}),
        "absent": sorted({r for v in panels.values() for r in v["absent"]}),
        "reason": "; ".join(v["reason"] for v in (failed or panels.values())),
    }


def mechanism_bar_line(verdict: Mapping[str, Any]) -> str:
    """The bar's verdict as one line, to sit beside the three counts."""
    return (f"  mechanism bar    {'PASS' if verdict['passed'] else 'REFUSED'}"
            f"     no mechanism the record shows may go unshown -- "
            + verdict["reason"])


def structure_bar(fresh: Mapping[str, Any] | None,
                  recorded: Mapping[str, Any] | None,
                  *, label: str = "structure",
                  horizon_days: int = CERTIFIED_HORIZON_DAYS) -> dict[str, Any]:
    """The structural certificate against the one a preset committed.

    THE SAME RULE AS `mechanism_bar`, IN THE SAME FORM: subset, both
    panels. A preset must not read REFUSED on a structural row
    its own committed record reads PASS. It may pass MORE rows than its
    record, never fewer, and a row that leaves the certificate is a loss and
    not a shorter list.

    WHAT THIS DOES AND DOES NOT DO, said here because the block was laid
    down RED and a reader will otherwise expect it to have been blocking.
    The bar is a non-regression rule rather than a fidelity threshold, so a
    preset with no earlier PASS to regress from is not stopped by a REFUSED
    row. The block buys visibility -- the row is on every record, by name,
    with its `k`, its cut and its side -- and the ratchet: the first model
    that repairs the row lays down a PASS, and from that record on no model
    may lose it again. pt-v19 as shipped PASSES `vix_ar1_debiased` on both
    panels, at k = 18 and 17 of 30 against a cut of 21.

    WHY NOT A HARD FAIL ON REFUSED, which is the obvious alternative and the
    one the row's own evidence argues for. The sign test has no width, its
    separation is bought by treating the tape's centre as exact, and at
    thirty seeds the tape's standard error is 1.29 times the test's own
    resolution (`facts.STRUCTURE`). A gate that REFUSED a release on that
    would make a 0.03 offset a ship-stopper on a ruler known to be softer
    than the offset it is measuring. Non-regression asks a question the form can answer: it
    compares two models on one ruler, and an exact ruler is not needed to
    say that one model moved off a point the other sat on.

    THREE REFUSALS, each named, exactly as the mechanism bar names its own:

      lost      a row the record passes and this certificate refuses.
      absent    a row in neither list -- it has left the gate rather than
                failed it, which a subset on `refused` alone reads as a
                PASS because `refused` shrinks when a row vanishes.
      no record a preset that has laid none down. Subset against nothing is
                an absence and an absence is not a result. The tool that
                WRITES the first record is the exception, and it says so at
                its own call site rather than here.

    `fresh` and `recorded` are `certify_structure` blocks. Both must be the
    same PANEL as well as the same horizon; `structure_record_bar` pairs
    them by name.
    """
    from . import facts as _facts

    def lists(b: Mapping[str, Any]) -> tuple[set[str], set[str]]:
        return set(b.get("passed") or ()), set(b.get("refused") or ())

    def refuse(reason: str, **extra: Any) -> dict[str, Any]:
        out = {"label": label, "horizon_days": horizon_days, "passed": False,
               "rows_passed": [], "recorded_passed": [], "lost": [],
               "absent": [], "gained": [], "reason": reason}
        out.update(extra)
        return out

    if recorded is None:
        return refuse(
            f"{label}: no committed structural certificate to read against. "
            f"The bar is a subset rule and a preset with no record has laid "
            f"down no set to be a subset of; lay the record down with "
            f"`record.py --structure-rows` before shipping against it")
    if fresh is None:
        return refuse(
            f"{label}: the record carries a structural certificate and this "
            f"run produced none, which is a gate that stopped being run "
            f"rather than a preset that passed it")

    for name, b in (("this run", fresh), ("the record", recorded)):
        days = b.get("horizon_days")
        if days is not None and int(days) != int(horizon_days):
            return refuse(
                f"{label}: {name} was certified at {days} days and the bar "
                f"reads {horizon_days}; a structural row's tape centre is "
                f"per horizon (facts.REAL_VIX_AR1_WINDOWS) and a subset "
                f"taken across two of them signs against two different points")

    now_pass, now_refused = lists(fresh)
    was_pass, _ = lists(recorded)
    accounted = now_pass | now_refused
    absent = sorted(set(_facts.STRUCTURE) - accounted)

    # THE SUBSET, TAKEN ON THE PASSING SIDE, for `mechanism_bar`'s reason
    # one row over: a row deleted from the certificate leaves `refused`
    # SMALLER, so `refused <= recorded` passes on exactly the change that
    # removed the row from the gate.
    lost = sorted(r for r in was_pass if r not in now_pass and r not in absent)
    gained = sorted(r for r in now_pass if r not in was_pass)

    reasons = []
    if absent:
        reasons.append(
            f"{label}: the certificate does not answer "
            + ", ".join(absent)
            + " -- a structural row in neither passed nor refused has left "
              "the gate rather than failed it")
    if lost:
        reasons.append(
            f"{label}: the record PASSES " + ", ".join(lost)
            + " and this certificate REFUSES "
            + ", ".join(
                f"{r} (k {fresh['rows'][r]['k']} of {fresh['rows'][r]['n']} "
                f"{fresh['rows'][r]['side']} the tape centre "
                f"{fresh['rows'][r]['real_centre']:.6f}, cut "
                f"{fresh['rows'][r]['cut']})"
                if (fresh.get("rows") or {}).get(r) else r
                for r in lost))

    return {
        "label": label,
        "horizon_days": horizon_days,
        "passed": not reasons,
        "rows_passed": sorted(now_pass),
        "recorded_passed": sorted(was_pass),
        "lost": lost,
        "absent": absent,
        "gained": gained,
        "reason": "; ".join(reasons) if reasons else (
            f"{label}: every one of the {len(was_pass)} structural row(s) "
            f"the record passes passes again"
            + (f", and {len(gained)} more (" + ", ".join(gained) + ")"
               if gained else "")),
    }


#: The two structural certificates a preset record carries, and the field
#: each is read from. BOTH ARE READ AND EITHER FAILING IS A FAILURE, for
#: `MECHANISM_BAR_PANELS`' reasons exactly: the two panels are different
#: seed sets, the held-out seeds exist to catch what the measured thirty
#: cannot, and the 2026-09-14 pt-v19 vector read k = 21 of 30 at 252 and
#: k = 28 of 30 held-out -- one at the cut and one nowhere near it, on the
#: same preset and the same build. (The fifth composition that ships reads
#: 18 and 17, both passing.) A bar reading either panel alone would
#: spend exactly the protection the second panel is there to give.
STRUCTURE_BAR_PANELS = ("structure_252", "structure_heldout_seeds")


def structure_record_bar(fresh: Mapping[str, Any],
                         recorded: Mapping[str, Any] | None,
                         *, horizon_days: int = CERTIFIED_HORIZON_DAYS
                         ) -> dict[str, Any]:
    """`structure_bar` on both of a record's structural certificates.

    Takes two preset RECORDS and pairs `STRUCTURE_BAR_PANELS` by name. The
    verdict passes only if both panels pass, and its `reason` names every
    row that was lost AND the panel it was lost on -- which is why the
    per-panel bar is labelled with the field rather than with the word
    "structure".
    """
    panels = {}
    for field in STRUCTURE_BAR_PANELS:
        panels[field] = structure_bar(
            fresh.get(field), (recorded or {}).get(field),
            label=field, horizon_days=horizon_days)
    # THE RISE, since 2026-09-21, read whenever the record carries it. A
    # record written before the block existed has laid down no rise to
    # regress from, and that is said in the verdict rather than refused: the
    # seventeen presets that will never be re-measured are not thereby
    # failing a gate that did not exist when they were recorded.
    if (recorded or {}).get(STRUCTURE_RISE_FIELD) or fresh.get(STRUCTURE_RISE_FIELD):
        if (recorded or {}).get(STRUCTURE_RISE_FIELD) is None:
            panels[STRUCTURE_RISE_FIELD] = {
                "label": STRUCTURE_RISE_FIELD, "passed": True, "first": True,
                "rows_matching": [], "recorded_matching": [], "lost": [],
                "absent": [], "gained": [],
                "reason": f"{STRUCTURE_RISE_FIELD}: the record predates the rise certificate and lays down none to regress from; this run lays one down"}
        else:
            panels[STRUCTURE_RISE_FIELD] = structure_rise_bar(
                fresh.get(STRUCTURE_RISE_FIELD), recorded.get(STRUCTURE_RISE_FIELD))
    failed = [v for v in panels.values() if not v["passed"]]
    return {
        "horizon_days": horizon_days,
        "passed": not failed,
        "panels": panels,
        "lost": sorted({r for v in panels.values() for r in v["lost"]}),
        "absent": sorted({r for v in panels.values() for r in v["absent"]}),
        "reason": "; ".join(v["reason"] for v in (failed or panels.values())),
    }


def structure_bar_line(verdict: Mapping[str, Any]) -> str:
    """The structural bar's verdict as one line, beside the mechanism's."""
    return (f"  structure bar    {'PASS' if verdict['passed'] else 'REFUSED'}"
            f"     no structural row the record passes may go refused -- "
            + verdict["reason"])


def certification_report(result: Mapping[str, Any]) -> str:
    """`certify`'s three counts as text, each saying what it answers.

    The sentences are not decoration. "Fourteen of fourteen in band" has
    been read as "this model reproduces real markets" for three eras, and
    it is a statement about whether a real YEAR could read these numbers.
    """
    counts = result["counts"]
    lines = [
        f"certification: {result['seeds']} seeds, {result['horizon_days']} days",
        "",
        f"  in band          {counts['in_band']:2d} of {counts['in_band_of']}"
        "   fidelity: could a real year read this",
        f"  mechanism shown  {counts['mechanism_shown']:2d} of "
        f"{counts['mechanism_of']}"
        "   is a model WITHOUT the mechanism excluded",
        f"  at real centre   {counts['at_centre']:2d} of "
        f"{counts['at_centre_of']}"
        "   diagnostic, never a gate",
        "",
        f"{'row':24s} {'median':>10s} {'null':>9s} {'k':>7s} {'p':>7s}  "
        f"{'z_0 norm':>8s} {'z_0 boot':>8s}  {'z_R':>6s}  verdict",
    ]
    for row, m in result["mechanism"].items():
        c = result["centre"].get(row, {})
        z_r = c.get("z_r")
        band = result["fidelity"]["statistics"].get(row, {})
        marks = [m["verdict"]]
        if m["at_the_cut"]:
            marks.append("AT THE CUT")
        if not m["counted"]:
            marks.append("diagnostic, not counted")
        if not band.get("in_band", True):
            marks.append("OUT OF BAND")
        def effect(value: float | None) -> str:
            # None where the seeds do not scatter at all, which makes the
            # standard error zero and the ratio undefined. The GATE still has
            # an answer there -- it counts sides and needs no estimator --
            # so a dash in an effect-size column is not a missing verdict.
            return f"{value:>+8.2f}" if value is not None else f"{'--':>8s}"

        lines.append(
            f"{row:24s} {m['median']:>10.4f} {m['null']:>9.4f} "
            f"{m['k']:>3d}/{m['n']:<3d} {m['p']:>7.3f}  "
            f"{effect(m['z0_normal'])} {effect(m['z0_bootstrap'])}  "
            + (f"{z_r:>+6.2f}" if z_r is not None else f"{'--':>6s}")
            + "  " + ", ".join(marks))
    for row, c in result["centre"].items():
        if row in result["mechanism"]:
            continue
        z_r = c["z_r"]
        kind = ("equivalence: its real value IS its null"
                if row in ("return_acf1",) else "level-only: no mechanism null")
        lines.append(
            f"{row:24s} {c['median']:>10.4f} {'--':>9s} {'--':>7s} {'--':>7s}  "
            f"{'--':>8s} {'--':>8s}  "
            + (f"{z_r:>+6.2f}" if z_r is not None else f"{'--':>6s}")
            + "  " + kind)
    tail = result.get("tail")
    if tail:
        marks = [tail["verdict"]]
        if tail["at_the_edge"]:
            marks.append("AT THE EDGE")
        if not tail["counted"]:
            marks.append("graded, not counted")
        lines += [
            "",
            f"{tail['row']:24s} {tail['rate']:>10.4f} "
            f"{'--':>9s} {'--':>7s} {'--':>7s}  "
            f"{'--':>8s} {'--':>8s}  "
            + (f"{tail['z_r']:>+6.2f}" if tail["z_r"] is not None
               else f"{'--':>6s}")
            + "  " + ", ".join(marks),
            f"  {tail['hits']} hits in {tail['sessions']} sessions over "
            f"{tail['seeds']} seeds, pooled; band "
            f"{tail['band'][0]:.2f} to {tail['band'][1]:.2f}, centre "
            f"{tail['real_centre']:.3f} (se {tail['se_real']:.3f}); "
            + (f"run se {tail['se_m']:.3f}, " if tail["se_m"] is not None
               else "")
            + f"margin to the nearer edge {tail['margin']:+.3f}",
            # The mixture, which the rate cannot see. Printed beside the
            # tape's own three so a reader can tell "the right rate" from
            # "the right rate for the right reason".
            f"  seeds at zero {tail['zero_share']:.2f} (tape "
            f"{tail['tape']['zero_share']:.2f}), at five or more "
            f"{tail['five_or_more_share']:.2f} (tape "
            f"{tail['tape']['five_or_more_share']:.2f}), most in one seed "
            f"{tail['max_hits']} (tape {tail['tape']['max_hits']}); "
            "reported, not gated",
        ]
        if tail["not_counted"]:
            lines += textwrap.wrap(tail["not_counted"], 76,
                                   initial_indent="  ", subsequent_indent="  ")
    if result["reversed"]:
        lines += [
            "",
            "REVERSED, which the band cannot see: "
            + ", ".join(result["reversed"]),
        ]
        if result["in_band_and_reversed"]:
            lines.append(
                "  and in band while reversed: "
                + ", ".join(result["in_band_and_reversed"])
                + " -- the model has the sign of a real effect backwards and "
                "the fidelity count reads it as a pass")
    if result["at_the_cut"]:
        lines += ["", "at the cut, so undetermined at this seed count: "
                  + ", ".join(result["at_the_cut"])]
    if result["diagnostic"]:
        lines += ["", "reported and NOT counted at this horizon:"]
        for row in result["diagnostic"]:
            lines += textwrap.wrap(
                f"{row}: {result['mechanism'][row]['diagnostic']}", 76,
                initial_indent="  ", subsequent_indent="  ")
    if result["centre_undetermined"]:
        lines += ["", "no centre distance: "
                  + ", ".join(result["centre_undetermined"])]
    return "\n".join(lines)


def regressions(panel: Mapping[str, float], *,
                horizon_days: int = CERTIFIED_HORIZON_DAYS,
                basis: str = DEFAULT_BAND_BASIS) -> list[str]:
    """Statistics the SHIPPED preset holds in band and this panel does not.

    BOTH SIDES ON ONE RULER, and that had to be repaired on 2026-09-15 when
    the default basis moved. The candidate side came from `score` at
    whatever basis was live while the baseline side read
    `REAL_MARKETS[name]` by name, so a ruled-basis candidate was compared
    with a decade-band baseline and a row could be reported lost because
    the two sides were graded by different tables. `basis` now picks one
    table and both sides read it.

    A row the basis cannot read is SKIPPED rather than reported lost. Its
    `in_band` is None, `not None` is True, and this function decides
    whether a candidate becomes the default, so the difference between "the
    candidate lost this row" and "nobody graded this row" is the whole
    answer.

    The reconciliation this module was missing. The calibration objective
    sums two horizons; the envelope certifies one. A search can therefore
    improve its own score by spending the certification, and the resulting
    candidate looks like a straightforward win until somebody measures the
    whole panel by hand.

    That is not hypothetical. `pt-v4` halves the dual-horizon loss and is
    the first vector ever to close the thin-tails gap, retired at 0.2.0 when
    the shipped preset closed it too -- and it surrenders
    `return_acf1` at the certified horizon, on training seeds, held-out
    seeds and a held-out universe alike. It was called a win twice before
    anyone counted.

    The trade pt-v4 pays was later shown to be a wiring accident rather
    than a law. A jump landed on `mispricing_s` after the momentum roll had
    already recorded the pre-jump level, so herding read the jump as a
    re-rating and continued it: fattening the tail and adding return
    continuation were the same write. `pt-v5` separates them and holds both,
    nine of the original ten at the certified horizon with the 504-day tail
    closed. That does not soften the policy below. pt-v5 passes the
    controls and is still not the default, because passing the controls is
    not certification
    and `CERTIFIED` is measured on the shipped preset.

    So the count is a function now rather than a judgement. An empty list
    means the candidate certifies at least as well as what ships; a
    non-empty one names exactly what it costs, and the policy that follows
    is simple: **a candidate that regresses the certified horizon does not
    become the default, whatever the objective says.** The objective is the
    search's proxy. The envelope is the contract.

    Only meaningful at the certified horizon, where a shipped baseline
    exists to compare against; `CERTIFIED` is measured there.
    """
    if horizon_days != CERTIFIED_HORIZON_DAYS:
        raise ValidationError(
            f"regressions compares against CERTIFIED, which is measured at "
            f"{CERTIFIED_HORIZON_DAYS} days, not {horizon_days}. Use "
            f"`score` to read another horizon on its own ruler.")
    theirs = score(panel, horizon_days=horizon_days, basis=basis)["statistics"]
    # The shipped preset's own panel, graded by the SAME table, so the
    # comparison is between two readings and not between two rulers.
    # `certified_panel()` and not `CERTIFIED`: a row the shipped preset
    # could not read carries `None` there, and a candidate cannot LOSE a row
    # the baseline never held. It is dropped before the score rather than
    # after, because `band_distance(None, ...)` raises.
    ours = score(certified_panel(), horizon_days=horizon_days,
                 basis=basis)["statistics"]
    lost = []
    for name, row in theirs.items():
        # Being outside the calibration objective is not a licence to lose
        # the row. Until 0.2.0 every `structural` statistic was skipped here,
        # on the reasoning that the shipped preset did not hold them either;
        # pt-v10 holds all fourteen at the certified horizon, so that
        # reasoning expired and the skip with it. The condition below is the
        # one that always did the work: a row the shipped preset does not
        # hold in band cannot be lost by a candidate.
        # A level or crisis row is certified on a different protocol, so it
        # is absent from `CERTIFIED` and skipped. CORRECTED 2026-09-14: this
        # read "is held red at the shipped preset", which was true through
        # pt-v16 and is not true of pt-v19 -- all four of its level and
        # crisis rows are in band (`CERTIFIED_LEVEL`, `CERTIFIED_CRISIS`).
        # The skip never depended on the verdict, only on the protocol.
        # `.get(name) is None` and not `not in`, since 2026-09-22: a row
        # CERTIFIED carries against no reading is as absent from the
        # baseline as one it does not carry at all.
        if CERTIFIED.get(name) is None:
            continue
        # `is False` and `is True`, never truthiness: a row this basis
        # cannot read is None on both sides and belongs in neither list.
        if ours.get(name, {}).get("in_band") is True and \
                row["in_band"] is False:
            lost.append(name)
    return sorted(lost)


def certified(basis: str = DEFAULT_BAND_BASIS) -> dict[str, Any]:
    """The envelope as a plain mapping, for serialising into a manifest.

    The statistics carry their group. The shape rows are what a green panel
    certifies; the level and crisis rows are reported with their own
    verdicts, computed here from the band rather than assumed, and a level
    or crisis row whose certified value has not been measured yet is listed
    under ``unmeasured`` rather than given a number.

    THE BASIS IS AN ARGUMENT, `DEFAULT_BAND_BASIS` unless named, so a
    manifest records its verdict on the same ruler `score` grades with. A
    row the basis has no band for reports `band` and `in_band` as None and
    is named in ``unreadable``, which is what `score` does, rather than
    raising or borrowing another basis's band.
    """
    from .facts import SHAPE, LEVEL, CRISIS, DISPERSION
    from . import facts as _facts
    if basis not in RULERS_BY_BASIS:
        raise ValidationError(
            f"{basis!r} is not a band basis; the bases are "
            f"{sorted(RULERS_BY_BASIS)}. A basis is an era, a window count "
            f"and a rule, and `facts.band_basis` states each one")
    if CERTIFIED_HORIZON_DAYS not in RULERS_BY_BASIS[basis]:
        raise ValidationError(
            f"{basis!r} has no band set at the certified horizon of "
            f"{CERTIFIED_HORIZON_DAYS} days; it carries "
            f"{sorted(RULERS_BY_BASIS[basis])}")
    bands, _, ruler_name = RULERS_BY_BASIS[basis][CERTIFIED_HORIZON_DAYS]
    statistics: dict[str, Any] = {}
    for table, group in ((CERTIFIED, "shape"), (CERTIFIED_LEVEL, "level"),
                         (CERTIFIED_CRISIS, "crisis")):
        for k, v in table.items():
            # The row's OWN group, not the table's, since `CERTIFIED` gained
            # `crisis_sector_dispersion` on 2026-09-22: the table is the
            # panel this library measures and `facts.DISPERSION` is where
            # that row is graded, so a manifest that called it a shape row
            # would put it inside the "14 of 14" a reader counts.
            row_group = "dispersion" if k in DISPERSION else group
            # A row with NO READING is unmeasured, exactly as a level or
            # crisis row measured on no protocol yet is. It carries no
            # verdict, so it goes nowhere near a band: `band_distance(None,
            # ...)` raises, and a row nobody could read has not passed.
            if v is None:
                continue
            band = bands.get(k)
            statistics[k] = {
                "measured": v,
                "band": list(band) if band is not None else None,
                "in_band": (band_distance(v, *band) == 0
                            if band is not None else None),
                "group": row_group,
            }
    unmeasured = [k for k in LEVEL + CRISIS + DISPERSION
                  if k not in statistics]
    unreadable = sorted(k for k, s in statistics.items()
                        if s["in_band"] is None)
    return {
        "preset": PRESET,
        "certified_horizon_days": CERTIFIED_HORIZON_DAYS,
        # THE BASIS, NOT THE NAME, for the reason `score` stamps both: a
        # manifest carrying only a ruler's symbol asserts the same
        # provenance whatever that symbol now holds.
        "band_basis": basis,
        "band_basis_detail": _facts.band_basis(ruler_name),
        "statistics": statistics,
        "unreadable": unreadable,
        # Four groups since 2026-09-22. `dispersion` is named rather than
        # folded into `shape`: the row is graded, it is not in the fourteen,
        # and a manifest that hid it inside them would move a count three
        # committed records already publish.
        "groups": {"shape": list(SHAPE), "level": list(LEVEL),
                   "crisis": list(CRISIS), "dispersion": list(DISPERSION)},
        "unmeasured": unmeasured,
        "gaps": [
            {
                "id": g.id,
                "summary": g.summary,
                "detail": g.detail,
                "forbids": g.forbids,
                "statistics": list(g.statistics),
                "beyond_days": g.beyond_days,
                # A reader who cites the artifact and needs a gap closed
                # should be able to find out whether anything closes it,
                # without reading the source.
                "closed_by": list(g.closed_by),
            }
            for g in GAPS
        ],
    }
