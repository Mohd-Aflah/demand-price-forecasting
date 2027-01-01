from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from demand import backtest, baselines
from demand.model import SETTINGS
from demand.panel import eligible, features, last_known, price_now, product_group, scale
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


def tiny_run() -> backtest.Replay:
    """Two products in two weeks, with numbers that are easy to check by hand."""
    return backtest.Replay(
        product=np.array([0, 1, 0, 1]),
        week=np.array([80, 80, 81, 81]),
        truth=np.array([10.0, 0.0, 20.0, 30.0]),
        price=np.array([2.0, 1.0, 2.0, 1.0]),
        points={"last_week": np.array([12.0, 0.5, 20.0, 24.0])},
        ranges={
            "model": np.array(
                [
                    [2, 4, 6, 8, 10, 12, 14.0],
                    [0, 0, 1, 2, 3, 4, 5.0],
                    [1, 2, 3, 4, 5, 19, 21.0],
                    [29, 31, 32, 33, 34, 35, 36.0],
                ]
            ),
            "last_week": np.zeros((4, 7)),
        },
        ratios={},
    )


def test_scores_of_a_replay_match_sums_done_by_hand():
    run = tiny_run()
    model = backtest.score(run, "model")
    # The model's guess is the middle of its range: 8, 2, 4 and 33 against sales of 10, 0, 20 and 30.
    assert model["wape"][0] == pytest.approx((2 + 2 + 16 + 3) / 60)
    # The 80% range runs from the second to the sixth number, the 90% range from the first to the last.
    assert model["inside_80"][0] == 0.5
    assert model["inside_90"][0] == 1
    assert model["at_or_below"] == [0.25, 0.5, 0.5, 0.5, 0.75, 0.75, 1]
    assert backtest.score(run, "model", run.product == 0)["wape"][0] == pytest.approx((2 + 16) / 30)

    rule = backtest.score(run, "last_week")
    # A simple rule is scored on its plain guess, not on the middle of its range, which is zero here.
    assert rule["wape"][0] == pytest.approx((2 + 0.5 + 0 + 6) / 60)
    # A range of zeros misses by all units sold at every level, and the levels average one half.
    assert rule["pinball"][0] == pytest.approx(0.5)

    gap = backtest.versus(run, "last_week")["wape"]
    assert gap["by_week"][0] == gap["by_product"][0] == pytest.approx((23 - 8.5) / 60)
    # The model was worse in both weeks, but for one product only. That is not enough to call it worse.
    assert gap["by_week"][1] > 0 > gap["by_product"][1]
    assert gap["verdict"] == "no clear difference"


def test_profit_of_each_way_of_ordering_matches_sums_done_by_hand():
    result = backtest.profits(tiny_run(), 0.5, 0.25)
    assert result["level"] == pytest.approx(2 / 3)
    # Two thirds is two thirds of the way from the 50% to the 75% level: orders of 9, 3, 5 and 34.
    # Week one earns 2 x 4.5 and loses 0.75. Week two earns 2 x 2.5, then 15 less 1 for four units left.
    assert result["profit"]["model"] == pytest.approx(9 - 0.75 + 5 + 14)
    assert result["profit"]["last_week"] == 0
    # Ordering the plain guess, with 0.5 rounded up to 1: 9.00 and -0.25, then 20 and 12.
    assert result["profit"]["last_week_as_is"] == pytest.approx(9 - 0.25 + 20 + 12)
    assert result["best_possible"] == pytest.approx(10 + 0 + 20 + 15)
    # The weekly leads are -0.5 and -13. With two weeks the 95% range is 12.706 times their difference.
    spread = 12.7062 * 12.5
    assert result["model_lead"]["last_week_as_is"] == pytest.approx((-13.5, -13.5 - spread, -13.5 + spread))
    spread = 12.7062 * 10.75
    assert result["model_lead"]["last_week"] == pytest.approx((27.25, 27.25 - spread, 27.25 + spread))


def test_the_model_is_trained_again_every_four_weeks_on_finished_weeks_only(panel, monkeypatch):
    calls = []

    class Watched:
        def __init__(self, ahead, settings):
            pass

        def fit(self, past):
            calls.append(("fit", past.units.shape[1]))

        def predict(self, past, rows):
            calls.append(("predict", past.units.shape[1]))
            return np.ones((len(rows), 7))

    monkeypatch.setattr(backtest, "QuantileModel", Watched)
    run = backtest.replay(panel, SPAN)
    # The span is weeks 78 to 85. A forecast for week 78 may see weeks 0 to 77.
    assert [seen for call, seen in calls if call == "fit"] == [78, 82]
    assert [seen for call, seen in calls if call == "predict"] == list(range(78, 86))
    assert sorted(run.ratios["last_year"]) == sorted(set(run.week)) == list(range(78, 86))

    calls.clear()
    backtest.replay(panel, SPAN, 4)
    assert [seen for call, seen in calls if call == "fit"] == [75, 79]
    assert [seen for call, seen in calls if call == "predict"] == list(range(75, 83))


def test_the_errors_behind_the_choice_of_six_weeks_match_the_replay(panel, steady):
    errors = backtest.window_errors(panel)
    assert list(errors) == ["4", "6", "8", "13", "26"]
    run = backtest.replay(panel, backtest.TUNING_WEEKS)
    # The replay rounds each guess to one decimal, so the two agree closely but not to the last digit.
    assert errors["6"] == pytest.approx(backtest.score(run, "moving_average")["wape"][0], abs=5e-4)


def test_tuning_keeps_the_setting_with_the_lowest_range_error(panel, monkeypatch):
    class Biased:
        """Forecasts three times too much, unless it is given 31 leaves."""

        def __init__(self, ahead, settings):
            self.bias = 1 if settings["max_leaf_nodes"] == 31 else 3

        def fit(self, past):
            pass

        def predict(self, past, rows):
            return self.bias * scale(past)[rows, None] * np.array([0.4, 0.5, 0.7, 1, 1.3, 1.6, 1.8])

    monkeypatch.setattr(backtest, "QuantileModel", Biased)
    result = backtest.tune(panel)
    assert result["best"] == SETTINGS | {"max_leaf_nodes": 31}
    assert [row["settings"] for row in result["tried"]] == [SETTINGS | option for option in backtest.OPTIONS]
    assert result["weeks"] == backtest.TUNING_WEEKS
    assert list(result["simple_rules"]) == list(baselines.BASELINES)


def test_the_summary_counts_weeks_without_a_sale_and_puts_each_product_in_one_group(panel, steady):
    run = backtest.replay(panel, SPAN)
    run.truth[:] = 5
    run.truth[[0, 7, 9]] = 0
    whole = backtest.summary(panel, run)
    assert (whole["zero_weeks"], whole["weeks"], whole["products"]) == (3, 8, 60)
    # Every seventh invented product has Christmas in its name.
    assert [(g["group"], g["products"], g["forecasts"]) for g in whole["groups"]] == [
        ("Christmas", 9, 72),
        ("Everything else", 51, 408),
    ]
    assert [case["level"] for case in whole["profit"]] == pytest.approx([5 / 7, 1 / 2, 6 / 7])


def test_the_page_data_holds_every_forecast_once_in_week_order(panel, steady):
    run = backtest.replay(panel, SPAN)
    page = backtest.product_history(panel, run)
    assert sum(len(product["week"]) for product in page["products"]) == len(run.truth)
    last, mine = page["products"][-1], run.product == run.product.max()
    assert last["code"] == panel.codes[run.product.max()]
    assert last["week"] == list(range(78, 86))
    assert last["price"] == run.price[mine].tolist()
    assert last["range"] == run.ranges["model"][mine].tolist()
    assert last["points"]["last_year"] == run.points["last_year"][mine].tolist()
    assert (page["weeks"][78], page["weeks"][85]) == SPAN
    assert page["levels"] == [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]
    assert sorted(page["ratios"]["last_week"]) == [str(week) for week in range(78, 86)]
    assert np.shape(page["ratios"]["last_week"]["78"]) == (3, 7)
