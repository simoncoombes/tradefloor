//! The FOMC's meeting calendar, as the reference implementation keeps it
//! (margin-call `engine/fomcCalendar.ts`, 2026-11-30).
//!
//! Eight scheduled meetings a year, each decided on a Wednesday at 14:00:
//! the last Wednesday of January, the third of March, the first of May, the
//! third of June, the last of July, the third of September, the last of
//! October and the second of December, the pattern of the Board's published
//! 2024-2026 schedules. An emergency meeting is not on it.
//!
//! Timestamps are integer minutes on the game clock. The reference reads a
//! timestamp's date against a time that carries both; its golden vectors
//! pass bare timestamps, which it reads against the product's opening,
//! 2 January 2025 07:00 at timestamp 0, and that is the anchor here.
//!
//! Only [`PolicyOptions::reference_calendar`](super::PolicyOptions) reads it;
//! no preset does.

const MINUTES_PER_DAY: i64 = 24 * 60;

/// The hour the decision is released.
pub const FOMC_DECISION_HOUR: i64 = 14;

const WEDNESDAY: i64 = 3;

/// Which Wednesday of its month each meeting falls on: 1-4, or -1 for the last.
const MEETING_PATTERN: [(i64, i64); 8] = [(1, -1), (3, 3), (5, 1), (6, 3), (7, -1), (9, 3), (10, -1), (12, 2)];

/// Days from 1970-01-01 to a proleptic Gregorian date (Hinnant's algorithm).
pub fn days_from_civil(year: i64, month: i64, day: i64) -> i64 {
    let y = if month <= 2 { year - 1 } else { year };
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = y - era * 400;
    let mp = (month + 9) % 12;
    let doy = (153 * mp + 2) / 5 + day - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468
}

/// The date of a day count from 1970-01-01 (Hinnant's algorithm).
pub fn civil_from_days(z: i64) -> (i64, i64, i64) {
    let z = z + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (if m <= 2 { y + 1 } else { y }, m, d)
}

/// Day of the week of a day count from 1970-01-01, 0 Sunday .. 6 Saturday.
fn weekday(days: i64) -> i64 {
    (days + 4).rem_euclid(7)
}

fn days_in_month(year: i64, month: i64) -> i64 {
    let next = if month == 12 { days_from_civil(year + 1, 1, 1) } else { days_from_civil(year, month + 1, 1) };
    next - days_from_civil(year, month, 1)
}

/// The day of the month of the n-th given weekday of a month (n = -1: the last).
pub fn nth_weekday_of_month(year: i64, month: i64, wd: i64, n: i64) -> i64 {
    if n > 0 {
        let first = weekday(days_from_civil(year, month, 1));
        1 + (wd - first).rem_euclid(7) + 7 * (n - 1)
    } else {
        let last_day = days_in_month(year, month);
        let last = weekday(days_from_civil(year, month, last_day));
        last_day - (last - wd).rem_euclid(7)
    }
}

/// Minutes from 1970-01-01 00:00 to game timestamp 0: 2 January 2025 07:00.
fn epoch_minutes() -> i64 {
    days_from_civil(2025, 1, 2) * MINUTES_PER_DAY + 7 * 60
}

fn year_of(timestamp: i64) -> i64 {
    civil_from_days((timestamp + epoch_minutes()).div_euclid(MINUTES_PER_DAY)).0
}

fn decision_timestamp(year: i64, month: i64, wednesday: i64) -> i64 {
    let day = nth_weekday_of_month(year, month, WEDNESDAY, wednesday);
    days_from_civil(year, month, day) * MINUTES_PER_DAY + FOMC_DECISION_HOUR * 60 - epoch_minutes()
}

/// The first scheduled decision strictly after `after`.
pub fn next_fomc_decision(after: i64) -> i64 {
    let year = year_of(after);
    for y in year..=year + 1 {
        for &(month, n) in MEETING_PATTERN.iter() {
            let ts = decision_timestamp(y, month, n);
            if ts > after {
                return ts;
            }
        }
    }
    after + 42 * MINUTES_PER_DAY
}

/// The last scheduled decision at or before `at`.
pub fn previous_fomc_decision(at: i64) -> i64 {
    let year = year_of(at);
    for y in (year - 1..=year).rev() {
        for &(month, n) in MEETING_PATTERN.iter().rev() {
            let ts = decision_timestamp(y, month, n);
            if ts <= at {
                return ts;
            }
        }
    }
    at - 42 * MINUTES_PER_DAY
}

#[cfg(test)]
mod tests {
    use super::*;

    fn date(ts: i64) -> (i64, i64, i64, i64) {
        let m = ts + epoch_minutes();
        let (y, mo, d) = civil_from_days(m.div_euclid(MINUTES_PER_DAY));
        (y, mo, d, m.rem_euclid(MINUTES_PER_DAY) / 60)
    }

    #[test]
    fn civil_round_trips() {
        for z in [-800_000, -1, 0, 1, 20_000, 20_090, 60_000] {
            let (y, m, d) = civil_from_days(z);
            assert_eq!(days_from_civil(y, m, d), z);
        }
        assert_eq!(weekday(days_from_civil(2025, 1, 2)), 4);
    }

    #[test]
    fn the_2025_schedule() {
        let mut t = 0;
        let mut got = Vec::new();
        for _ in 0..8 {
            t = next_fomc_decision(t);
            let (_, m, d, h) = date(t);
            assert_eq!(h, FOMC_DECISION_HOUR);
            got.push((m, d));
        }
        assert_eq!(got, vec![(1, 29), (3, 19), (5, 7), (6, 18), (7, 30), (9, 17), (10, 29), (12, 10)]);
        assert_eq!(date(previous_fomc_decision(0)), (2024, 12, 11, 14));
    }
}
