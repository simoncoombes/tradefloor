"""curve_shock and rate_shock are the same scenario for equities on pt-v22.

Both carry the policy rate and the corporate yield 200 bp higher from day 50. curve_shock adds a 200 bp impulse to the
2-year and 10-year Treasury yields, and those do move: the Treasury indices price differently from day 50. But on pt-v22
an equity's discount rate is the corporate bond yield, or the policy rate where there is none (rust/src/fair_value.rs,
``discount_rate``), and no Treasury yield enters a stock's valuation. So the two scenarios give the same equity prices,
bit for bit, every day.

This is a REALISM GAP, recorded rather than fixed (docs/REALISM.md, the "Treasury curve and stocks" row): a term-premium
or long-end shock alone moves no stock. Giving the Treasury curve an equity channel is a model change for a future
preset. When one lands, this test fails, which is the point: it turns that change into a deliberate one, with the
scenario's description and the limits row updated beside it.
"""
from __future__ import annotations

import struct

import tradefloor as tf

MODEL = "pt-v22"
DAYS = 60
TICKS = 26
TREASURIES = ("UST2Y", "UST10Y")


def closes(name: str, seed: int = 3) -> list[dict[str, float]]:
    e = tf.Engine(seed=seed, universe=tf.Universe.random(8, seed=101, bonds=True), model=MODEL)
    scenario = tf.Scenario.load(name)
    out = []
    for d in range(DAYS):
        scenario.apply(e, d)
        e.open_market()
        e.run_session(9, 30, 3, TICKS)
        e.close_market()
        prices = struct.unpack("<%dd" % len(e.tickers), e.prices())
        out.append({**dict(zip(e.tickers, prices)), "index": e.index_level["level"]})
    return out


def test_curve_shock_moves_the_treasuries_and_no_stock():
    curve, rate = closes("curve_shock"), closes("rate_shock")
    bonds = set(TREASURIES) | {"IGCORP"}
    stocks = [t for t in curve[0] if t not in bonds and t != "index"]
    assert len(stocks) == 8
    # Not vacuous: the 2-year and 10-year legs reach the Treasury indices from day 50.
    for t in TREASURIES:
        assert curve[49][t] == rate[49][t], t
        assert curve[50][t] != rate[50][t], t
    # And they reach nothing an equity reads: every stock and the equity index, every day, bit for bit.
    for d in range(DAYS):
        for t in stocks + ["index"]:
            assert curve[d][t] == rate[d][t], (d, t, curve[d][t], rate[d][t])
