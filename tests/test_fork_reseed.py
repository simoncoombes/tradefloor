"""Reseeded forks: ``Engine.fork(count, reseed=k)``.

A plain fork is a control: every copy replays the parent's future draw for
draw. A reseeded fork is the other experiment: the same state, a different
random future. These tests hold the four things that claim rests on.

1. ``reseed=None`` is the plain fork, byte for byte, and an engine never
   reseeded snapshots and hashes as it did.
2. A reseed changes the generators and nothing else: ``tf.agree`` between a
   control and a reseeded arm reads identical on every row but the generator
   state and the whole engine state.
3. A reseed changes the random future, not the world: the earnings calendar's
   dates are the parent's, and a report already begun keeps its draws.
4. The futures are a fair sample. Over 200 reseeded branches of one restored
   state, the 21-session index return has the distribution of 200 branches
   whose generators and keys were replaced by fresh engines' (two-sample KS,
   p > 0.01). The seeds are fixed and never re-drawn.
"""

from __future__ import annotations

import math
import os
import struct

import pytest

import tradefloor as tf
from tradefloor.manifest import market_digest

UNIVERSE = tf.Universe.random(12, seed=20261201)
SEED = 9601
MODEL = "pt-v22"
TICKS = 26


def fresh(seed=SEED):
    return tf.Engine(seed=seed, universe=UNIVERSE, model=MODEL)


def advance(engine, days):
    engine.run_days(days, ticks_per_day=TICKS, record=False)
    return engine


def canon(x):
    """A snapshot value with every float as its bits, so a NaN spare equals
    itself and two snapshots compare bit for bit."""
    if isinstance(x, float):
        return ("f", struct.pack("<d", x))
    if isinstance(x, dict):
        return {k: canon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [canon(v) for v in x]
    return x


def level(engine):
    return engine.index_level["level"]


@pytest.fixture(scope="module")
def parent():
    """Ten sessions in, between days."""
    return advance(fresh(), 10)


# --------------------------------------------------------------------------
# 1. The default is today's fork
# --------------------------------------------------------------------------


def test_a_plain_fork_is_unchanged(parent):
    plain = parent.fork(2)
    none = parent.fork(2, reseed=None)
    snap = parent.state_snapshot()
    assert "reseeds" not in snap
    for e in plain + none:
        assert canon(e.state_snapshot()) == canon(snap)
        assert e.state_hash() == parent.state_hash()
    advance(plain[0], 3)
    advance(none[0], 3)
    assert market_digest(plain[0]) == market_digest(none[0])


def test_a_reseeded_branch_snapshots_its_marks_and_round_trips(parent):
    branch, = parent.fork(1, reseed=11)
    snap = branch.state_snapshot()
    assert len(snap["reseeds"]) == 1
    assert branch.state_hash() != parent.state_hash()
    again = fresh()
    again.restore_state(snap)
    assert again.state_hash() == branch.state_hash()
    advance(branch, 5)
    advance(again, 5)
    # The state hash, not the digest: a restore carries state, not history
    # (the order log), and a plain fork's restore reads the same way.
    assert again.state_hash() == branch.state_hash()


def test_the_python_state_hash_reads_a_reseeded_snapshot_as_the_engine_does(parent):
    """`manifest.state_hash` mirrors the engine's hash, the reseeds block in
    the same place (before the population), so a RunManifest of a reseeded
    branch verifies. Once with one mark and once with a chain of two."""
    from tradefloor import manifest
    one, = parent.fork(1, reseed=21)
    two, = one.fork(1, reseed=22)
    for branch in (one, two):
        snap = branch.state_snapshot()
        assert manifest.state_hash(snap) == branch.state_hash()
    assert manifest.state_hash(parent.state_snapshot()) == parent.state_hash()


def test_the_python_state_hash_orders_the_reseeds_before_the_population():
    """With a population the reseeds block is no longer last: the engine
    hashes it before the population, and so must the mirror."""
    from tradefloor import manifest
    from tradefloor.population import Population
    engine = tf.Engine(seed=SEED, universe=UNIVERSE, model="pt-v20", population=Population.standard())
    advance(engine, 3)
    branch, = engine.fork(1, reseed=8)
    snap = branch.state_snapshot()
    assert "population" in snap and "reseeds" in snap
    assert manifest.state_hash(snap) == branch.state_hash()


# --------------------------------------------------------------------------
# 2. Only the generators move
# --------------------------------------------------------------------------


def test_agree_reads_only_the_generators_as_different():
    world = tf.World(seed=SEED, universe=UNIVERSE, model=MODEL,
                     agent=tf.baselines.BuyAndHold() if hasattr(tf, "baselines") else None)
    world.run(3)
    control, arm = world.fork("control", "arm")
    assert tf.agree(control, arm).identical
    arm.engine = arm.engine.fork(1, reseed=3)[0]
    agreement = tf.agree(control, arm)
    different = sorted(name for name, same, _ in agreement.checks if not same)
    assert different == ["generator state", "whole engine state"]


def test_the_snapshot_differs_only_in_generators_and_marks(parent):
    branch, = parent.fork(1, reseed=4)
    a, b = canon(parent.state_snapshot()), canon(branch.state_snapshot())
    differing = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    allowed = {"rng", "reseeds", "cycle_nowcast_rng", "derivatives_rng"}
    assert "rng" in differing and "reseeds" in differing
    assert set(differing) <= allowed, differing


# --------------------------------------------------------------------------
# 3. Different, reproducible futures
# --------------------------------------------------------------------------


def test_reseeded_branches_draw_different_futures(parent):
    branches = parent.fork(40, reseed=0)
    plain, = parent.fork(1)
    advance(plain, 3)
    levels = []
    for b in branches:
        advance(b, 3)
        levels.append(level(b))
    assert len(set(levels)) == len(levels)
    assert level(plain) not in levels


def test_a_reseed_is_reproducible_and_a_batch_is_a_loop(parent):
    batch = parent.fork(4, reseed=7)
    listed = parent.fork(4, reseed=[7, 8, 9, 10])
    for i, b in enumerate(batch):
        one, = parent.fork(1, reseed=7 + i)
        assert b.state_hash() == one.state_hash() == listed[i].state_hash()
    advance(batch[0], 2)
    one, = parent.fork(1, reseed=7)
    advance(one, 2)
    assert market_digest(one) == market_digest(batch[0])


def test_a_chained_reseed_moves_again(parent):
    first, = parent.fork(1, reseed=1)
    second, = first.fork(1, reseed=1)
    assert len(second.state_snapshot()["reseeds"]) == 2
    assert second.state_hash() != first.state_hash()


@pytest.mark.parametrize("bad", [-1, 2**64, 1.5, "3", True, [1, 2, 3]])
def test_a_bad_reseed_is_refused(parent, bad):
    with pytest.raises(tf.ValidationError):
        parent.fork(2, reseed=bad)


def test_a_reseed_that_runs_past_the_range_is_refused(parent):
    with pytest.raises(tf.ValidationError, match="past"):
        parent.fork(3, reseed=2**64 - 2)


# --------------------------------------------------------------------------
# 4. The calendar is the world
# --------------------------------------------------------------------------


def surprises(engine):
    raw = engine.earnings_surprises()
    return struct.unpack("<%dd" % (len(raw) // 8), raw)


def test_the_earnings_dates_are_the_parents_and_a_started_report_keeps_its_draws():
    """Forked mid-quarter, on a report's reaction day: that report's surprise
    is the parent's in every branch, every later report date is the
    parent's, and the later reports' surprises differ across branches."""
    base = fresh()
    calendar = base.earnings_calendar(126)
    assert calendar, "the preset runs the earnings calendar"
    target = next(r for r in calendar if 20 <= r["session"] <= 50)
    advance(base, target["session"])            # the reaction session is next
    base.open_market()                          # its opening print realises it
    started = surprises(base)
    assert any(x != 0.0 for x in started)
    dates = [(r["ticker"], r["session"]) for r in base.earnings_calendar(130)]
    branches = base.fork(20, reseed=500)
    later = {}
    for b in branches:
        assert surprises(b) == started
        assert [(r["ticker"], r["session"]) for r in b.earnings_calendar(130)] == dates
        b.run_session(9, 30, 3, TICKS)
        b.close_market()
        # Run to the next report and read its surprise.
        nxt = next(r for r in dates if r[1] > target["session"] + 1)
        advance(b, nxt[1] - target["session"] - 1)
        b.open_market()
        later.setdefault("s", []).append(surprises(b))
    assert len(set(later["s"])) > 1


# --------------------------------------------------------------------------
# 5. The KS test against fresh generators on the same state
# --------------------------------------------------------------------------

#: The fork's day: a quarter's first session, so arm F's key swap moves no
#: report date of the quarter in progress.
FORK_DAY = 63
HORIZON = 21
N = 200
#: Arm F's fresh seeds, from a range used nowhere else.
FRESH_SEEDS = range(7_700_000, 7_700_000 + N)
#: Arm R's reseeds.
RESEEDS = list(range(1000, 1000 + N))
#: The keyed blocks a snapshot carries as [level, key high word, key low word].
KEYED = ("oil_target_drift", "core_trend", "spread_noise", "term_premium", "skew_noise")


def ks_2samp(x, y):
    """The two-sample Kolmogorov-Smirnov statistic and its asymptotic
    p-value: the limiting Kolmogorov distribution at sqrt(nm / (n + m)) D,
    scipy.special.kolmogorov (scipy is not a test dependency, so it is
    written out here and pinned to scipy's values). scipy's ks_2samp reads
    the finite-n distribution instead and is a little stricter: at n = m =
    200 and D 0.085 it gives 0.441 where this gives 0.465."""
    x, y = sorted(x), sorted(y)
    n, m = len(x), len(y)
    i = j = 0
    d = 0.0
    while i < n and j < m:
        v = min(x[i], y[j])
        while i < n and x[i] == v:
            i += 1
        while j < m and y[j] == v:
            j += 1
        d = max(d, abs(i / n - j / m))
    en = math.sqrt(n * m / (n + m))
    lam = en * d
    if lam < 1e-3:
        return d, 1.0
    if lam < 1.18:
        # The series in its other form, which converges where this one doesn't.
        cdf = (math.sqrt(2 * math.pi) / lam) * sum(
            math.exp(-((2 * k - 1) ** 2) * math.pi ** 2 / (8 * lam * lam)) for k in range(1, 101))
        p = 1.0 - cdf
    else:
        p = 2.0 * sum((-1) ** (k - 1) * math.exp(-2.0 * k * k * lam * lam) for k in range(1, 101))
    return d, min(1.0, max(0.0, p))


def test_ks_helper_is_sane():
    assert ks_2samp([1, 2, 3], [1, 2, 3])[1] == 1.0
    # scipy 1.18.1's special.kolmogorov at 10 D (n = m = 200, D 0.085, 0.125,
    # 0.175).
    for d, want in ((0.08, 0.4653), (0.12, 0.0879), (0.17, 0.0044)):
        x = [i / 200 for i in range(200)]
        y = [v + d for v in x]
        assert abs(ks_2samp(x, y)[1] - want) < 5e-4, (d, ks_2samp(x, y))
    d, p = ks_2samp(list(range(100)), list(range(1000, 1100)))
    assert d == 1.0 and p < 1e-6


def fresh_generators(snap, seed):
    """`snap` with every generator and draw key replaced by those of a fresh
    engine built on `seed`: arm F, built from the snapshot API alone."""
    donor = fresh(seed).state_snapshot()
    out = dict(snap)
    out["rng"] = donor["rng"]
    for key in ("cycle_nowcast_rng", "derivatives_rng", "earnings_key"):
        if key in snap:
            out[key] = donor[key]
    for key in KEYED:
        if key in snap:
            # Three little-endian f64s: the level, then the key's two words.
            level_, = struct.unpack("<d", snap[key][:8])
            out[key] = struct.pack("<d", level_) + donor[key][8:24]
    if "cycle_publication" in snap.get("economy", {}):
        economy = dict(snap["economy"])
        economy["cycle_publication"] = dict(economy["cycle_publication"])
        economy["cycle_publication"]["key"] = donor["economy"]["cycle_publication"]["key"]
        out["economy"] = economy
    return out


@pytest.mark.skipif(os.environ.get("TF_SLOW") != "1",
                    reason="400 x 21 sessions, about six minutes on a desk: TF_SLOW=1 runs it")
def test_reseeded_futures_match_fresh_generators_on_the_same_state():
    base = advance(fresh(), FORK_DAY)
    snap = base.state_snapshot()
    start = level(base)

    restored = fresh()
    restored.restore_state(snap)
    reseeded = []
    for b in restored.fork(N, reseed=RESEEDS):
        advance(b, HORIZON)
        reseeded.append(math.log(level(b) / start))

    fresh_arm = []
    for seed in FRESH_SEEDS:
        e = fresh()
        e.restore_state(fresh_generators(snap, seed))
        advance(e, HORIZON)
        fresh_arm.append(math.log(level(e) / start))

    d, p = ks_2samp(reseeded, fresh_arm)
    mean = lambda xs: sum(xs) / len(xs)
    sd = lambda xs: math.sqrt(sum((v - mean(xs)) ** 2 for v in xs) / (len(xs) - 1))
    print(f"\nKS D {d:.4f} p {p:.4f}; reseeded mean {mean(reseeded):+.5f} sd {sd(reseeded):.5f}; "
          f"fresh mean {mean(fresh_arm):+.5f} sd {sd(fresh_arm):.5f}")
    assert len(set(reseeded)) == N
    assert p > 0.01, (d, p)
