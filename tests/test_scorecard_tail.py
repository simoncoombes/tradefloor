"""The scorecard's tail figures (the user-feedback plan's P1-9, engine half): Sortino, 5% expected shortfall, win rate and profit
factor, each against a value worked by hand on a fixed equity curve, to 1e-12. They are read-only properties off the daily returns, as
``sharpe`` is, so ``as_dict()`` and every known answer stay as they were."""
import math

import pytest

from tradefloor import harness

TOL = 1e-12


def card(curve, start=100.0):
    """A card whose net worth went from ``start`` through ``curve`` (one value per close)."""
    end = curve[-1] if curve else start
    return harness.Scorecard(
        name="x", pnl=end - start, return_pct=(end / start - 1) * 100, trades=1, turnover=0.0, impact_bps=0.0,
        max_leverage=0.0, rejected=0, explanations=[], explanation_accuracy=None, final_net_worth=end, errors=[],
        equity_curve=list(curve))


#: 100 -> 110 -> 99 -> 108.9 -> 98.01 -> 107.811: the daily returns are +10%, -10%, +10%, -10%, +10%, and the moves in money
#: +10, -11, +9.9, -10.89, +9.801.
SWING = [110.0, 99.0, 108.9, 98.01, 107.811]


def test_sortino_by_hand():
    # mean 0.02; downside deviation sqrt((0.01 + 0.01) / 5) = sqrt(0.004); 0.02 / sqrt(0.004) x sqrt(252) = sqrt(0.1 x 252) = sqrt(25.2)
    assert card(SWING).sortino == pytest.approx(math.sqrt(25.2), abs=TOL)
    assert math.sqrt(25.2) == pytest.approx(5.019960159204453, abs=TOL)


def test_expected_shortfall_by_hand():
    # 5 days: the worst ceil(0.25) = 1 day, -10%, so a 10% loss
    assert card(SWING).expected_shortfall_pct == pytest.approx(10.0, abs=TOL)
    # 40 days: the worst ceil(2.0) = 2 days, -3% and -5%: a 4% loss
    r = [0.01] * 19 + [-0.03] + [0.01] * 19 + [-0.05]
    curve, w = [], 100.0
    for x in r:
        w *= 1 + x
        curve.append(w)
    assert card(curve).expected_shortfall_pct == pytest.approx(4.0, abs=TOL)
    # 41 days: ceil(2.05) = 3 days, -3%, -5% and the worst +1%: (3 + 5 - 1) / 3
    curve.append(curve[-1] * 1.01)
    assert card(curve).expected_shortfall_pct == pytest.approx((3.0 + 5.0 - 1.0) / 3, abs=TOL)


def test_win_rate_by_hand():
    assert card(SWING).win_rate == pytest.approx(3 / 5, abs=TOL)
    # a day that didn't move counts as neither: 2 up, 1 down, 1 flat
    assert card([101.0, 101.0, 100.0, 102.0]).win_rate == pytest.approx(2 / 3, abs=TOL)


def test_profit_factor_by_hand():
    # gains 10 + 9.9 + 9.801 = 29.701; losses 11 + 10.89 = 21.89
    assert card(SWING).profit_factor == pytest.approx(29.701 / 21.89, abs=TOL)
    assert 29.701 / 21.89 == pytest.approx(1.3568296025582458, abs=TOL)


def test_undefined_cases_are_none():
    up = card([101.0, 102.0, 103.0])
    assert up.sortino is None and up.profit_factor is None          # no losing day
    assert up.win_rate == 1.0
    # gains of 1/100, 1/101 and 1/102: the worst day is the last, +0.980%, so the "loss" is negative
    assert up.expected_shortfall_pct == pytest.approx(-(103 / 102 - 1) * 100, abs=TOL)
    flat = card([100.0, 100.0, 100.0])
    assert flat.win_rate is None and flat.profit_factor is None and flat.sortino is None
    one = card([105.0])
    assert one.sortino is None and one.expected_shortfall_pct is None
    ruined = card([50.0, -1.0, 10.0])
    assert (ruined.sortino, ruined.expected_shortfall_pct, ruined.win_rate, ruined.profit_factor) == (None, None, None, None)
    empty = card([])
    assert (empty.sortino, empty.expected_shortfall_pct, empty.win_rate, empty.profit_factor) == (None, None, None, None)


def test_the_tail_figures_stay_out_of_as_dict_and_are_read_only():
    c = card(SWING)
    keys = set(c.as_dict())
    for name in ("sortino", "expected_shortfall_pct", "win_rate", "profit_factor"):
        assert name not in keys, name
        with pytest.raises(AttributeError):
            setattr(c, name, 1.0)
