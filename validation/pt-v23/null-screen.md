# The null screen

**The question:** the rate at which the screening rule drops a change that does nothing.

**The method:**
- The v23 working base was read against itself, by the screens' own reader, on histories that share nothing.
- Each reading treats one set of histories as the base and another as the "arm".
- There is no real change, so any drop is a false drop.
- The method was written down and checked before any pair was read.

**Two kinds of reading:**
- **Independent blocks:** four blocks of fresh seeds, A to D, each the size of a real screen's block. Each pair is read in both
  directions: 12 readings.
- **Half-blocks:** each block split into odd and even seeds, each half read against the other: 8 readings. Each half is half a
  screen's size, so its floors are met more often, and some intraday rows can't be read on it.

## The result
| rule | independent blocks | half-blocks |
|---|---|---|
| old: *k* = 2; an edge crossing counts whatever the move | 10 of 12 dropped | 8 of 8 dropped |
| old, with the shared-entry C10b reader the screens use now | 6 of 12 | 6 of 8 |
| old, but an edge crossing needs a move larger than 2 standard errors | 6 of 12 | 4 of 8 |
| *k* = the family-wise threshold (10% over all the screen's tests, about 3.35) | 6 of 12 | 6 of 8 |
| **new: the family-wise threshold, and an edge crossing needs a move larger than it and the floor** | **0 of 12** | **0 of 8** |

- The family-wise threshold counts every one-sided test a screen makes on rows that have a standard error. The screens' set of rows
  has 248 such tests, giving 3.351. Each screen uses its own count: 3.337 for 236 tests, and 3.299 for 206.
- A raised threshold alone can't stop an edge crossing, since that clause took no standard error. The second change is what removes
  the rest.
- Rows with no standard error keep zero tolerance: crossing their edge still counts.

## The old rule's drops by clause
Of the 20 readings, a row crossing an edge dropped 12, a row moving away from its real value by more than 2 standard errors dropped
10, and a row moving toward an edge dropped 1. A reading can count on more than one clause.

## Every reading under the old rule
| kind | reading (base vs arm) | dropped | rows that counted (clause) |
|---|---|---|---|
| blocks | D vs C | yes | C10b recovery, true entry (crossed an edge) |
| blocks | D vs A | yes | C4b momentum_1step median excess (moved away) |
| blocks | D vs B | yes | C4b mean_reversion_1day wins (moved away) |
| blocks | C vs D | yes | C10b contraction, true entry (crossed an edge) |
| blocks | C vs A | yes | C4b momentum_1step median excess (moved away) |
| blocks | C vs B | no | none |
| blocks | A vs D | yes | C10b contraction, true entry (crossed an edge) |
| blocks | A vs C | yes | C10b recovery, true entry (crossed an edge) |
| blocks | A vs B | no | none |
| blocks | B vs D | yes | F-stress hike (moved away); Q1 (moved away); C10b contraction, true entry (crossed an edge) |
| blocks | B vs C | yes | Q1 (moved away); C10b recovery, true entry (crossed an edge) |
| blocks | B vs A | yes | R5 (moved away) |
| halves | D even vs odd | yes | C10b contraction and recovery, true entry (crossed an edge) |
| halves | D odd vs even | yes | futures RF1 at 1 and 3 months (moved away) |
| halves | C even vs odd | yes | Q5 (moved away); C10b contraction, true entry (crossed an edge) |
| halves | C odd vs even | yes | R6 (c) (moved away); B11 (moved away) |
| halves | A even vs odd | yes | C10b contraction, true entry (crossed an edge) |
| halves | A odd vs even | yes | C2 (crossed an edge) |
| halves | B even vs odd | yes | B11, H3 and H4 (moved away); H3 and H4 (toward an edge); H3 (crossed an edge) |
| halves | B odd vs even | yes | D2b (crossed an edge); C10b recovery, true entry (crossed an edge) |

Under the new rule, none of the 20 readings drops.

## The readings' lessons
- **Every block drops when it is the base.** The high rate isn't one unusual block.
- **The true-entry C10b rows (the cycle's turns, read at each arm's own entry dates) were the commonest edge crossing.** The base sits close to both of their edges, and two independent sets
  of histories enter at different times. They are now read on entries both arms share. That reading can't be tested on independent
  histories, which share almost none.
- **The deciding moves of earlier screens, set against these null moves:**
  - the zero-bound lift-off gap's H5 move, and the taper's H3 move, are larger, in standard errors, than every independent-block
    reading. On the half-blocks, 2 of 8 readings reach the taper's H3 move; none reaches the gap's H5 move;
  - the crisis spread slope's C4b move is inside the null spread: 2 of the 12 null readings move more in standard errors;
  - the two-year path's C10b recovery move is ordinary (4 of 12).

## Limits
- **Upper bound:** independent histories differ more than a real change's paired histories do, so the 12-reading rate overstates
  what a near-null change would see.
- **Few blocks:** four blocks and one reader family. The pairs share blocks, so the shares aren't independent counts.
