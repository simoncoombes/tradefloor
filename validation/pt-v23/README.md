# The v23 round's screens and failures

The next default preset is built one change at a time. Each change is screened before it can join: it runs against the current
base on fresh simulated histories, and every graded row is read. Most changes are not kept. This page lists the ones that were not,
with the rows that decided it. The grade that ships with a preset shows what passed, and this page shows the rest.

Everything here is from simulated histories on fresh seeds. Most changes listed here are not in pt-v23. The few that later joined say so in their row.

## The screen's decision rule
A screen pairs the base and the changed arm on the same seeds, so most of the noise cancels. Each graded row has a real value and a
band. The arm is **dropped** if any graded row:
- crosses an edge of its band that the base sits inside;
- moves away from its real value by more than *k* standard errors of the move and by more than the row's floor (5% of the band's
  width, or a set amount for one-sided rows);
- moves toward an edge by more than *k* standard errors and the floor, using up more than three quarters of the room left.

A row the base already fails counts only if the arm moves it further away. The arm is **kept** if nothing drops it and its target row
moves toward its real value by more than 2 standard errors. Otherwise it is **neither**, and nothing changes.

*k* was 2 for every screen read before 30 November 2026. From then on it is each screen's own family-wise threshold (10% over all of
its tests, about 3.3), and crossing an edge also needs a move larger than *k* standard errors and the floor. The null screen below is
why the rule changed. Verdicts read under the old rule stand as read.

## The null screen
We read the base against itself on independent histories, with the screens' own reader. A change that does nothing should almost
never be dropped. Under the old rule it almost always was.

| rule | independent blocks (12 readings) | half-blocks (8 readings) |
|---|---|---|
| old: *k* = 2, an edge crossing counts whatever the move | **10 of 12 dropped** | **8 of 8 dropped** |
| new: *k* = the family-wise threshold (about 3.35), an edge crossing needs a move larger than *k* standard errors and the floor | **0 of 12** | **0 of 8** |

At *k* = 2 the drops came from two clauses in about equal parts: rows moving more than 2 standard errors from their real value, and
rows crossing an edge they sat close to. [null-screen.md](null-screen.md) has the method, all 20 readings and the rows behind each.

## The screens not kept
All were read under the old rule (*k* = 2). The base is the v23 working base unless the row says otherwise.

| change | verdict | what decided it |
|---|---|---|
| Oil forecast path law, as built | dropped | One forecast-bias test: in expansions the oil forecast's bias moved away from zero (-0.09 to -0.20, standard error 0.04). The target, the forecast error at 126 sessions, improved from 1.55 to 0.41. |
| Oil forecast path law with both its fixes | not passed on replication | On 96 fresh seeds the expansion bias moved from -0.05 to +0.09 (standard error 0.01), crossing zero. Its test then had no floor. A later replication with a floor taken from the real forecast record passed (see below). |
| Fair-value half-life (1959 sessions) | neither | Nothing dropped it. Its target moved toward real by only 1.1 standard errors. |
| Crisis spread slope at 1/25 | dropped | C4b momentum_1step median excess moved from -37.35 to -38.34 (standard error 0.41), further from the real value of 0. |
| Crisis spread slope at 1/20 | dropped | The same row: -37.35 to -41.08 (standard error 1.36). |
| Market-maker depth that thins with the VIX | dropped | C4a: the 65-minute return autocorrelation moved from -0.042 to -0.044 (standard error 0.0004), and the bid-ask bounce ratio from 1.54 to 1.62. Both moved away from their real values, and the autocorrelation used 89% of the room to its edge. |
| Two-year yield on the expected policy path (first reading) | dropped | C10b recovery (true entry: the cycle's turns, read at each arm's own entry dates) crossed its lower edge: 4.43 to 3.16, below 3.2. The move was 1.1 standard errors. The target, RF4, moved from +18.0 to -17.7 bp toward the real -44.8. Later read again with the row's shared-entry reader, which compares the two arms on the same entries, it was kept. |
| Zero-bound lift-off gap | dropped | Stock-bond correlation H5 moved from -0.299 to -0.317 (standard error 0.008), further from the real -0.188. The target, the share of time at the zero bound, moved toward real (0.120 to 0.202, real 0.255). Re-screened alone on a later base under the new rule, it was kept (below). |
| CPI target read net of a CPI-PCE wedge | dropped | Its target was met (mean CPI 1.99 to 2.68, real 2.63). It was dropped on the stock-bond correlation R3m (-0.221 to -0.172) and the held bond rows, each 4 to 7 standard errors, on annual volatility B7 (+0.40, 2.3 standard errors), on the bear-market row F-bear (already at its edge on the base), and on C4b momentum_5day (2.3 standard errors). |
| Zero-bound lift-off gap with a burn-in taper | dropped | H3, the 10-year yield change in sell-offs, moved from -0.434 to -0.411 (standard error 0.010), toward its -0.40 edge with 95% of the room used. C4b momentum_1day median excess moved from -17.44 to -17.73 (standard error 0.13). |

**Changes read under the new rule** (from 1 December 2026, each on the v23 base with the two-year path):

| change | verdict | notes |
|---|---|---|
| Zero-bound lift-off gap, alone | kept | No row counts. The zero-bound share moved from 0.114 to 0.187 (standard error 0.009, real 0.255). H5 moved by +0.001. |
| Book depth exponent 0.47 | kept | No row counts. Q1, the metaorder impact exponent, moved from 0.629 to 0.600, toward its real 0.47 to 0.51. |
| Crisis spread slope at 1/25, alone | not dropped, not adopted | No row counts, and it improves no graded row, so it doesn't join. |
| Oil forecast path law with both fixes, with a real-data floor | passed | The forecast error at 126 sessions fell from 1.52 to 0.13 (standard error 0.08). No bias test counted. |
| The 10-year's lag to equities, alone | dropped | Its targets moved toward real (H3 -0.435 to -0.615, H4 -0.283 to -0.383), but R4m, the corporate yield's response to a sell-off, moved away: 0.222 to 0.195 against the real 0.241 (standard error 0.006). |
| The 10-year's lag with the credit spread's lag | kept | No row counts. H3 moved from -0.435 to -0.600 (real -0.624) and H4 from -0.283 to -0.377 (real -0.473). The credit lag brings R4m to 0.267. |
| The two-year path with the oil forecast law, combined | kept | No row counts. RF4, the two-year path's target row (a rate-futures row), moved from +17.9 to -17.6 bp (standard error 0.7) toward the real -44.8, and the oil forecast error at 126 sessions fell from 1.60 without the oil law to 0.09 with it (standard error 0.08). This combination became the v23 candidate. |
| The kept wave changes on that candidate (zero-bound gap, both lags, book depth) | dropped | R4m moved away from its real value: 0.240 to 0.287 against the real 0.241 (standard error 0.006). The zero-bound gap's own construction check also failed on one of its eight histories, whose opening already differed before the gap first bound. The candidate went to the final stage without them. |

## The first candidate failed one test against v21

The first candidate (the v23 base with the two-year path and the oil forecast law) went through the final check on held-out
histories. It passed everything but the class test against v21, on one row.

| R2: the 10-year yield's daily volatility, bp | value |
|---|---|
| real | 5.41 |
| v21 | 5.36 |
| pt-v22 | 5.97 |
| the first candidate | 6.00 |

- Both pt-v22 and the candidate are worse than v21.
- The candidate was 0.034 further from the real value than pt-v22 (standard error 0.011). That is 3.1 standard errors, and the
  test allows 2. The row counted.
- A floor of 5% of R2's band would not have counted a move that small. Applying it after seeing the reading was declined, so the
  result stands as it was read.

## The fix and the final check

- **Where the move came from.** The new 2-year adds daily variance to the 10-year. The 10-year's noise is documented as solved to
  hold the daily volatility, and that solve had been done before the 2-year existed.
- **The fix.** The same solve, re-run with the 2-year in it: the noise goes from 0.04802 to 0.04764. One dial, no new parameter.
  The value was fixed before any screen of it ran.
- **The screen.** On 360 fresh paired histories, R2 moved from 6.006 to 5.970 (standard error 0.002), and no graded row counted.
  It was kept.
- **The final check, again.** R2 read 5.9707 against pt-v22's 5.9700: no move. No row counted against v21,
  the other checks passed, and that candidate is pt-v23.

## The final check by row

`verdict-pt-v23.json` is the final check's record, row by row. It gives each graded row's reading, its standard error, its band
and the chance that it passes on a fresh draw of histories. The check ran 270 held-out histories of 21 years on the engine at
16f03e2c. pt-v23 passes 190 of 190 graded rows. One row, the multi-agent module's code-path check, fails as read
and passes on review, and the record keeps both. The chance that every graded row passes together is 0.911.
These are the graded rows least likely to pass:

| row | pt-v23 | band or rule | chance of passing |
|---|---|---|---|
| RF5 | 1.214 | 0 to 2 | 0.961 |
| B9 | 16.54 / 1.36 | annual within 20% of 17.4; start-up 2/3x to 1.5x | 0.984 |
| D1 | in | every band in | 0.990 |
| S1a | 0.82 | in 45% to 100% | 0.994 |
| S2 | +68.4 | in +25% to +80% | 0.995 |
| H1-100y | H1 pass |  | 0.996 |
| SF2:lc | -2.396 / 81/216 |  | 0.996 |
| D2 | 0.387 / 146.5 | drawdown in 0.237 to 0.441 and sessions in 63 to 252 | 0.997 |

This is the check before the exam grade, and the preset record's own grade slots stay empty until that grade has run.

## Real values that no longer reproduce
Three bond-equity rows have registered real values that we can't reproduce from the public data with the registered method. The
registered values stay for this registration, and the gap is stated here.

| row | what it measures | registered real | the registered method on the data today | the mean over window start dates |
|---|---|---|---|---|
| H3 | mean change in the 10-year yield in 63-session windows where the index falls more than 10% (CPI under 4) | -0.624 (standard error 0.108) | -0.671 | -0.645 |
| H4 | the 10-year bond's return over the index's, in H3's windows | -0.473 (standard error 0.064) | -0.501 | -0.480 |
| H5 | correlation of the monthly index return with the fall in the 10-year yield (CPI under 3) | -0.188 (standard error 0.082) | -0.235 | -0.200 |

- Data: S&P 500 (^GSPC), FRED DGS10 and CPIAUCSL, 1990 to mid-2025.
- No single change of convention (trading-day calendar, CPI timing, end date) gives the registered H3. The likeliest cause is an
  earlier data vintage, since a CPI revision moves which windows qualify.
- The mean over the possible window start dates is close to each registered value, and it reproduces exactly. A future registration
  may register that form.

## The out-of-sample check: 1990-2014
The realism bands were derived from 2015-2025. We measured the same statistics on 1990-2014 with the same method and the same 40
large companies, and derived 1990-2014 bands with the same rule.
- The method was fixed and committed before any 1990-2014 data was fetched. As a control, the script first reproduced the published
  2015-2025 window table: the ten panel statistics exactly, the three correlation-structure ones to five decimal places, and the
  shipped crisis window.
- One 1990-2014 window is a crisis by the rule used (the S&P 500 falls 30% or more inside it): 2008-07 to 2009-07. It is excluded
  from the bands, as the 2015-2025 COVID window is.

| statistic | 2015-2025 band | 1990-2014 band | 1990-2014 windows (min to max) | pt-v22 | in both |
|---|---|---|---|---|---|
| annualised_vol_pct | 15 to 36 | 10 to 58 | 19.0 to 49.1 | 19.9 | yes |
| excess_kurtosis | 1.6 to 41 | -8.1 to 130 | 2.7 to 112.2 | 6.7 | yes |
| return_acf1 | -0.08 to 0.06 | -0.14 to 0.10 | -0.105 to 0.065 | -0.005 | yes |
| abs_return_acf1 | 0.02 to 0.22 | -0.04 to 0.20 | 0.001 to 0.164 | 0.105 | yes |
| abs_return_acf5 | 0.01 to 0.12 | -0.04 to 0.16 | -0.006 to 0.127 | 0.028 | yes |
| abs_return_acf20 | -0.04 to 0.08 | -0.05 to 0.10 | -0.030 to 0.074 | 0.004 | yes |
| cross_sectional_corr | 0.08 to 0.56 | 0.04 to 0.70 | 0.138 to 0.603 | 0.311 | yes |
| volume_abs_return_corr | 0.46 to 0.66 | 0.31 to 0.60 | 0.367 to 0.545 | **0.593** | yes, at the edge |
| leverage_effect | -0.16 to 0 | -0.11 to 0.04 | -0.080 to 0.015 | -0.043 | yes |
| volume_change_acf1 | -0.32 to -0.20 | -0.31 to -0.16 | -0.283 to -0.192 | -0.241 | yes |
| corr_asymmetry | -0.25 to 0.45 | -0.19 to 0.28 | -0.112 to 0.208 | 0.065 | yes |
| corr_asymmetry_lagged | -0.20 to 0.55 | -0.23 to 0.29 | -0.160 to 0.222 | 0.073 | yes |
| sector_excess_corr | 0.11 to 0.23 | 0.04 to 0.24 | 0.079 to 0.207 | 0.126 | yes |

- **pt-v22 is in band on all 13 rows in both periods.** The fourteenth shape row, corr_persistence_acf1, has no real-data script and
  isn't measured.
- **That is weaker than it sounds.** The 1990-2014 windows spread more, so its bands are wider, and "in band" means less.
- **The clearest tension is volume and volatility.** pt-v22's correlation of volume with absolute returns, 0.593, is higher than in
  every one of the 23 real 1990-2014 windows (the highest is 0.545). It is inside the band only because the band rule widens past the
  highest window.
- **Volatility sits low.** pt-v22's 19.9% is below 22 of the 23 windows.
- **Limits:** these are 2015's large companies read backwards (survivorship), the early windows have 32 to 36 of the 40 names,
  adjusted prices for old corporate actions come from one source, and only the one-year horizon is measured.

## Known limits that v23 doesn't close
- **Nothing below the 65-minute step is calibrated.** One-minute returns have a lag-1 autocorrelation near -0.40, from bid-ask
  bounce.
- **Market depth doesn't thin in a crisis.** The change that made it thin was dropped (above), so crisis depth stays as it is in
  calm markets.
- **The metaorder impact exponent Q1 stays high.** The kept book-depth change moves Q1 from 0.629 to 0.600, but the real value is
  0.47 to 0.51, so a gap remains.
- **Three bond-equity real values don't reproduce** as registered (above).
- **The 10-year yield is too volatile day to day.** R2 is 6.00 bp against the real 5.41, and it is what stopped v23 (above).
