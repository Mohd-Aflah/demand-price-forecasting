from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from demand import backtest, baselines
from demand.panel import eligible, features, last_known, price_now, product_group
from demand.scores import inside, pinball, resampled_ratio

SPAN = ("2011-06-06", "2011-07-25")


def with_other_future(panel, seen):
    """The same past, but every week after `seen` replaced with nonsense."""
    units, price = panel.units.copy(), panel.usual_price.copy()
    units[:, seen:] = 9999
    price[:, seen:] = 0.01
    return replace(panel, units=units, usual_price=price, average_price=price)


def forecasts_until(run, last_week):
    kept = run.week <= last_week
    return [run.product[kept], run.price[kept], *(values[kept] for values in run.ranges.values())]


def same(one, two):
    return all(np.array_equal(a, b) for a, b in zip(one, two, strict=True))


@pytest.mark.parametrize("ahead", [1, 4])
def test_changing_the_future_never_changes_an_earlier_forecast(panel, steady, ahead):
    seen = 81
    original = backtest.replay(panel, SPAN, ahead)
    changed = backtest.replay(with_other_future(panel, seen), SPAN, ahead)
    last_safe = seen + ahead - 1
    assert same(forecasts_until(original, last_safe), forecasts_until(changed, last_safe))
    assert not same(forecasts_until(original, last_safe + 1), forecasts_until(changed, last_safe + 1))


@pytest.mark.trees
def test_the_trained_model_cannot_see_the_future(panel):
    span = ("2011-06-06", "2011-07-11")
    original = backtest.replay(panel, span)
    changed = backtest.replay(with_other_future(panel, 80), span)
    assert same(forecasts_until(original, 80), forecasts_until(changed, 80))
    assert not same(forecasts_until(original, 81), forecasts_until(changed, 81))


def test_the_leak_check_catches_a_rule_that_peeks(panel, steady, monkeypatch):
    monkeypatch.setitem(backtest.BASELINES, "last_week", lambda past, ahead: panel.units[:, 90])
    original = backtest.replay(panel, SPAN)
    panel.units[:, 81:] = 9999
    changed = backtest.replay(panel, SPAN)
    assert not same(forecasts_until(original, 81), forecasts_until(changed, 81))


def test_forecast_inputs_use_only_weeks_already_seen(panel):
    other = with_other_future(panel, 70)
    for ahead in (1, 4):
        pd.testing.assert_frame_equal(features(panel.first(70), ahead), features(other.first(70), ahead))


def test_simple_rules_point_at_the_right_week(panel):
    panel.units[:] = np.arange(104)
    past = panel.first(80)
    assert baselines.last_week(past, 1)[0] == 79
    assert baselines.moving_average(past, 1)[0] == pytest.approx(76.5)
    # The first unseen week is number 80, so one year earlier is 28. Four weeks ahead it is 31.
    assert baselines.same_week_last_year(past, 1)[0] == 28
    assert baselines.same_week_last_year(past, 4)[0] == 31


def test_new_products_fall_back_to_the_moving_average(panel):
    panel.units[0, :60] = 0
    past = panel.first(80)
    assert baselines.same_week_last_year(past, 1)[0] == baselines.moving_average(past, 1)[0]


def test_only_regular_sellers_are_forecast(panel):
    panel.units[0, 54:61] = 0
    panel.units[1, 54:60] = 0
    rows = eligible(panel.first(80))
    assert 0 not in rows and 1 in rows


def test_price_falls_back_when_no_account_customer_bought(panel):
    panel.usual_price[0] = np.nan
    panel.usual_price[1, 5:] = np.nan
    prices = price_now(panel)
    assert prices[0] == panel.average_price[0, -1]
    assert prices[1] == panel.usual_price[1, 4]
    assert np.isnan(last_known(np.array([[np.nan, np.nan]]))[0])


def test_scores_match_sums_done_by_hand():
    ranges = np.array([[1, 2, 3, 4, 5, 6, 7.0]])
    expected = sum(
        max(q * (10 - r), (q - 1) * (10 - r)) for q, r in zip(baselines.LEVELS, ranges[0], strict=True)
    )
    assert pinball(np.array([10.0]), ranges)[0] == pytest.approx(expected / 7)
    assert inside(np.array([2.0]), ranges, 1, 5)[0] and not inside(np.array([1.9]), ranges, 1, 5)[0]


def test_bootstrap_range_reflects_whole_clusters():
    truth = np.ones(200)
    miss = np.repeat([0.0, 1.0], 100)
    middle, low, high = resampled_ratio(miss, truth, np.arange(200))
    assert middle == pytest.approx(0.5) and low > 0.4 and high < 0.6
    _, low, high = resampled_ratio(miss, truth, np.repeat([0, 1], 100))
    assert (low, high) == pytest.approx((0, 1))


def test_verdict_needs_both_weeks_and_products_to_agree(panel, steady):
    run = backtest.replay(panel, SPAN)
    truth = run.truth[:, None]
    run.ranges["model"] = np.repeat(truth, 7, axis=1)
    assert backtest.versus(run, "moving_average")["wape"]["verdict"] == "better"
    run.ranges["model"] = np.repeat(truth * 9 + 50, 7, axis=1)
    assert backtest.versus(run, "moving_average")["wape"]["verdict"] == "worse"
    run.ranges["model"] = np.repeat(run.points["moving_average"][:, None], 7, axis=1)
    assert backtest.versus(run, "moving_average")["wape"]["verdict"] == "no clear difference"


def test_summary_and_page_data_agree_with_the_replay(panel, steady):
    run = backtest.replay(panel, SPAN)
    whole = backtest.summary(panel, run)
    assert whole["forecasts"] == sum(g["forecasts"] for g in whole["groups"]) == len(run.truth)
    page = backtest.product_history(panel, run)
    first = page["products"][0]
    assert [first["units"][w] for w in first["week"]] == run.truth[run.product == run.product.min()].tolist()


def test_groups_come_from_whole_word_starts():
    assert product_group("SET OF 6 CHRISTMAS TEA LIGHTS") == "Christmas"
    assert product_group("LUNCH BAG RED") == "Bags"
    assert product_group("CABBAGE") == "Everything else"
