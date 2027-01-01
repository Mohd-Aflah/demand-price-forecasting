from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from demand import baselines
from demand.panel import Panel


def level_panel(levels, weeks=60) -> Panel:
    """Products that sell the same number of units every week."""
    units = np.repeat(np.array(levels, dtype=float)[:, None], weeks, axis=1)
    price = np.full(units.shape, 2.0)
    days = pd.date_range("2009-12-07", periods=weeks, freq="7D")
    codes = np.array([str(10000 + i) for i in range(len(units))])
    return Panel(codes, np.full(len(units), "THING"), days, units, price, price.copy())


def test_a_rule_that_is_always_right_gets_a_range_without_width():
    past = level_panel([4] * 20 + [19] * 20 + [99] * 20)
    ratios = baselines.miss_ratios(past, baselines.last_week, 1)
    # Sales of 4, 19 and 99 against a guess plus one: 4/5, 19/20 and 99/100, one row for each size of seller.
    assert ratios == pytest.approx(np.repeat([[0.8], [0.95], [0.99]], 7, axis=1))
    ranges = baselines.baseline_range(np.array([4.0, 19.0, 99.0]), ratios)
    assert ranges == pytest.approx(np.repeat([[4.0], [19.0], [99.0]], 7, axis=1))


def test_a_size_band_with_under_50_forecasts_borrows_the_range_of_all_products():
    # 51 weeks leave 25 earlier forecasts for each product.
    few = baselines.miss_ratios(level_panel([4] * 40 + [99], weeks=51), baselines.last_week, 1)
    assert few[2] == pytest.approx(np.full(7, 0.8))
    enough = baselines.miss_ratios(level_panel([4] * 40 + [99] * 2, weeks=51), baselines.last_week, 1)
    assert enough[2] == pytest.approx(np.full(7, 0.99))
    assert enough[1] == pytest.approx(enough[0])


def test_size_bands_start_at_10_and_at_50_units():
    table = np.array([[1.0], [2.0], [3.0]])
    ranges = baselines.baseline_range(np.array([9.9, 10, 49.9, 50]), table)
    assert ranges[:, 0] == pytest.approx([10.9, 22, 101.8, 153])


def test_a_range_is_learned_from_the_last_26_forecasts_and_nothing_older(panel):
    past = panel.first(90)
    usual = baselines.miss_ratios(past, baselines.last_week, 1)

    def with_week_tripled(*weeks):
        units = past.units.copy()
        units[:, list(weeks)] *= 3
        return baselines.miss_ratios(replace(past, units=units), baselines.last_week, 1)

    # The 26 forecasts were for weeks 64 to 89, and the oldest of them repeated the sales of week 63.
    assert np.array_equal(with_week_tripled(*range(63)), usual)
    assert not np.array_equal(with_week_tripled(63), usual)
    assert not np.array_equal(with_week_tripled(89), usual)


@pytest.mark.parametrize("ahead", [1, 4])
def test_the_rule_from_last_year_is_judged_once_a_year_of_sales_exists(panel, ahead):
    with pytest.raises(ValueError, match="not enough earlier weeks"):
        baselines.miss_ratios(panel.first(52), baselines.same_week_last_year, ahead)
    assert baselines.miss_ratios(panel.first(53), baselines.same_week_last_year, ahead).shape == (3, 7)


def test_no_range_can_be_learned_before_the_first_forecast_has_come_true(panel):
    with pytest.raises(ValueError, match="not enough earlier weeks"):
        baselines.miss_ratios(panel.first(26), baselines.last_week, 1)
    assert baselines.miss_ratios(panel.first(27), baselines.last_week, 1).shape == (3, 7)


def test_earlier_forecasts_are_paired_with_the_week_they_were_for():
    past = level_panel([1], weeks=30)
    past.units[0] = np.arange(30) + 1

    def found(ahead, start):
        return [
            (then.units.shape[1], truth.tolist())
            for then, _, truth in baselines.past_forecasts(past, ahead, start)
        ]

    assert found(1, 26) == [(26, [27]), (27, [28]), (28, [29]), (29, [30])]
    assert found(4, 26) == [(26, [30])]
    assert found(1, 29) == [(29, [30])]
    # A forecast needs 26 weeks behind it, so an earlier start changes nothing.
    assert found(1, 0) == found(1, 26)


def test_last_year_is_used_from_the_first_week_of_the_second_year(panel):
    panel.units[:] = np.arange(104) + 1
    assert baselines.same_week_last_year(panel.first(52), 1)[0] == 1
    assert baselines.same_week_last_year(panel.first(51), 1)[0] == pytest.approx(48.5)
    assert baselines.same_week_last_year(panel.first(49), 4)[0] == 1
