import warnings

import numpy as np
import pandas as pd
import pytest

from demand.panel import Panel, build_panel, features, price_now, scale


def grid(units, start="2009-12-07", names=None) -> Panel:
    """A panel from rows of weekly units, with a price of 2.00 in every week."""
    units = np.array(units, dtype=float)
    price = np.full(units.shape, 2.0)
    weeks = pd.date_range(start, periods=units.shape[1], freq="7D")
    codes = np.array([str(10000 + i) for i in range(len(units))])
    return Panel(codes, np.array(names or ["PLAIN THING"] * len(units)), weeks, units, price, price.copy())


def test_forecast_inputs_match_sums_done_by_hand():
    rising = np.arange(60)
    steady = np.array([0] * 5 + [10] * 55)
    steady[9], steady[40] = 40, 0
    past = grid([rising, steady], names=["PLAIN THING", "CHRISTMAS TREE"])
    past.usual_price[0, -1] = 3.0
    table = features(past, 1)
    one, two = table.iloc[0], table.iloc[1]

    # A normal week is the mean of the last 8 weeks plus one unit: 55.5 + 1 and 10 + 1.
    assert scale(past).tolist() == [56.5, 11]
    assert one["size"] == pytest.approx(np.log(56.5))
    assert [one[f"lag_{k}"] for k in (1, 2, 3, 4)] == pytest.approx(
        [59 / 56.5, 58 / 56.5, 57 / 56.5, 56 / 56.5]
    )
    assert [one[f"mean_{k}"] for k in (4, 13, 26)] == pytest.approx([57.5 / 56.5, 53 / 56.5, 46.5 / 56.5])
    assert one["spread"] == pytest.approx(np.sqrt(14) / 56.5)
    assert (one["active"], two["active"]) == (1, 25 / 26)

    # 60 weeks are seen, so the week to forecast is number 60 and one year earlier is number 8.
    assert (one["last_year"], two["last_year"]) == pytest.approx((8 / 56.5, 10 / 11))
    assert two["near_last_year"] == pytest.approx((10 + 10 + 40) / 3 / 11)
    # The shop sold 18 in week 8, and 4, 15, 16 and 17 in the four weeks up to a year before the last one seen.
    assert one["shop_season"] == two["shop_season"] == pytest.approx(18 / 13)

    # The week to forecast starts on 31 January 2011: week 5 of the year, 328 days before Christmas.
    assert (one["week_of_year"], one["weeks_to_christmas"]) == (5, 46)
    assert (one["age"], two["age"]) == (59, 55)
    assert (one["price"], one["price_change"]) == pytest.approx((np.log(3), 1.5))
    assert (two["price"], two["price_change"]) == pytest.approx((np.log(2), 1))
    assert (one["christmas_item"], two["christmas_item"]) == (0, 1)


@pytest.mark.parametrize(
    ("week", "ahead", "weeks_to_christmas", "week_of_year"),
    [
        ("2010-12-20", 1, 0, 51),
        ("2010-12-27", 1, -1, 52),
        ("2011-01-03", 1, 50, 1),
        ("2011-01-03", 4, 50, 1),
    ],
)
def test_the_calendar_inputs_are_for_the_week_that_is_forecast(week, ahead, weeks_to_christmas, week_of_year):
    start = pd.Timestamp(week) - pd.Timedelta(weeks=29 + ahead)
    row = features(grid(np.ones((1, 30)), start=start), ahead).iloc[0]
    assert (row["weeks_to_christmas"], row["week_of_year"]) == (weeks_to_christmas, week_of_year)


def test_inputs_from_last_year_stay_empty_until_that_week_and_four_before_it_exist(panel):
    last_year = ["last_year", "near_last_year", "shop_season"]
    assert features(panel.first(55), 1)[last_year].isna().all().all()
    assert features(panel.first(56), 1)[last_year].notna().all().all()


@pytest.mark.parametrize(("ahead", "seen"), [(6, 51), (8, 49), (8, 51), (5, 52), (8, 52)])
def test_no_shop_season_without_the_week_a_year_before_the_last_one_seen(panel, ahead, seen):
    """Far ahead, the week to forecast can be a year old before the last week seen is."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        table = features(panel.first(seen), ahead)
    assert table["last_year"].notna().all()
    assert table["shop_season"].isna().all()


def test_age_counts_the_weeks_since_the_first_sale():
    never, new, old = [0] * 30, [0] * 29 + [3], [3] + [0] * 29
    assert features(grid([never, new, old]), 1)["age"].tolist() == [0, 1, 30]


def test_a_normal_week_uses_the_weeks_there_are():
    assert scale(grid([[4, 6], [0, 0]])).tolist() == [6, 1]
    assert scale(grid([[100] * 3 + [8] * 8])).tolist() == [9]


def test_a_week_without_sales_holds_zero_units_and_no_price():
    table = pd.DataFrame(
        {
            "code": ["10002", "10001", "10001"],
            "week": pd.to_datetime(["2010-03-01", "2010-03-01", "2010-03-15"]),
            "units": [4, 5, 7],
            "usual_price": [1.0, 2.0, np.nan],
            "average_price": [1.0, 2.0, 2.5],
        }
    )
    panel = build_panel(table, pd.Series({"10001": "CAKE STAND"}))
    assert panel.codes.tolist() == ["10001", "10002"]
    assert [str(day.date()) for day in panel.weeks] == ["2010-03-01", "2010-03-08", "2010-03-15"]
    assert panel.units.tolist() == [[5, 0, 7], [4, 0, 0]]
    assert np.isnan(panel.usual_price[0, 1:]).all() and np.isnan(panel.average_price[:, 1]).all()
    assert panel.names.tolist() == ["CAKE STAND", "Unnamed product"]
    # The last usual price counts, even when a later week has only an average price.
    assert price_now(panel).tolist() == [2.0, 1.0]
