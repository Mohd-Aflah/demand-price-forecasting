import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from demand import backtest
from demand.cli import main
from demand.panel import Panel
from demand.price import blocks, describe, naive_slope, price_steps, price_study
from demand.stock import profit, stock_at, target_level, total_with_range

CASES = Path(__file__).parents[1] / "web" / "src" / "stock.cases.json"
RANGE = [2.0, 4.0, 9.0, 15.0, 22.5, 40.0, 61.0]


def shared_cases() -> dict:
    """Worked examples that the page's own copy of these sums must match."""
    grid = [(m, c) for m in (0.05, 0.2, 0.5, 0.95) for c in (0.02, 0.2, 0.45, 1.0)]
    cases = []
    for margin, leftover in grid:
        level = target_level(margin, leftover)
        stock = float(stock_at(np.array([RANGE]), level)[0])
        earned = [float(profit(stock, sold, 2.55, margin, leftover)) for sold in (0, 15, 80)]
        cases.append(
            {"margin": margin, "leftover": leftover, "level": level, "stock": stock, "profit": earned}
        )
    weekly = [120.5, -30.0, 44.25, 80.0, 12.0, -5.5]
    return {"range": RANGE, "price": 2.55, "sold": [0, 15, 80], "cases": cases, "weekly": weekly} | {
        "total": list(total_with_range(np.array(weekly)))
    }


def test_shared_cases_are_current():
    saved = json.loads(CASES.read_text(encoding="utf-8"))
    fresh = shared_cases()
    assert saved["total"] == pytest.approx(fresh["total"])
    assert [c["stock"] for c in saved["cases"]] == [c["stock"] for c in fresh["cases"]]
    for old, new in zip(saved["cases"], fresh["cases"], strict=True):
        assert old["profit"] == pytest.approx(new["profit"])


def test_newsvendor_level_by_hand():
    assert target_level(0.5, 0.5) == pytest.approx(0.5)
    assert target_level(3, 1) == pytest.approx(0.75)
    for margin, leftover in ((0, 0.2), (0.5, 0), (-1, 0.2)):
        with pytest.raises(ValueError, match="above zero"):
            target_level(margin, leftover)


def test_newsvendor_order_earns_the_most():
    """With the true range known, no other order should earn more on average."""
    demand = np.random.default_rng(1).gamma(4, 10, 200_000)
    from demand.baselines import LEVELS

    ranges = np.quantile(demand, LEVELS)[None, :]
    chosen = stock_at(ranges, target_level(0.6, 0.2))[0]
    earned = {s: profit(s, demand, 1.0, 0.6, 0.2).mean() for s in (chosen - 8, chosen, chosen + 8)}
    assert max(earned, key=earned.get) == chosen


def test_stock_stays_inside_what_the_range_covers():
    ranges = np.array([RANGE])
    assert stock_at(ranges, 0.001)[0] == 2
    assert stock_at(ranges, 0.999)[0] == 61
    assert stock_at(ranges, 0.5)[0] == 15
    assert stock_at(ranges, 0.75)[0] == 23


def test_a_perfect_forecast_earns_the_best_possible_profit(panel, steady):
    run = backtest.replay(panel, ("2011-06-06", "2011-07-25"))
    run.ranges["model"] = np.repeat(run.truth[:, None], 7, axis=1)
    result = backtest.profits(run, 0.5, 0.2)
    assert result["profit"]["model"] == pytest.approx(result["best_possible"])
    assert all(lead[0] > 0 for lead in result["model_lead"].values())


def test_order_size_discounts_fool_the_simple_price_slope():
    """Demand here ignores price, but busy months carry trade orders at a lower average price."""
    rng = np.random.default_rng(2)
    units = rng.gamma(3, 30, (80, 26)) + 1
    average = 3 * (units / units.mean(axis=1, keepdims=True)) ** -0.2
    assert naive_slope(units, average)[2] < -1
    assert len(price_steps(units, np.full_like(units, 3.0), 3)) == 0


def test_a_clean_price_step_is_measured_against_the_rest_of_the_shop():
    units, price = np.full((40, 26), 100.0), np.full((40, 26), 2.0)
    price[0, 13:], units[0, 13:] = 2.2, 50.0
    units *= np.linspace(1, 3, 26)
    steps = price_steps(units, price, 3)
    assert steps.shape == (1, 3)
    assert steps[0, 0] == pytest.approx(np.log(1.1))
    assert steps[0, 1] == pytest.approx(np.log(0.5), abs=0.05)


def test_no_price_advice_without_enough_price_changes(panel):
    study = price_study(panel)
    assert study["can_advise"] is False
    assert study["by_window"][0]["ordinary_rises"] == {"products": 0, "enough": False}


def test_missing_data_gives_a_short_message(tmp_path, capsys):
    assert main(["--data", str(tmp_path), "tune"]) == 2
    assert "demand prepare" in capsys.readouterr().err


def test_the_range_of_a_total_by_hand():
    # Three weeks of 1, 2 and 3 have a standard deviation of 1, and t for two degrees of freedom is 4.3027.
    total, low, high = total_with_range(np.array([1.0, 2.0, 3.0]))
    assert (total, low, high) == pytest.approx(
        (6, 6 - 4.3027 * np.sqrt(3), 6 + 4.3027 * np.sqrt(3)), abs=1e-3
    )


def test_the_page_holds_the_same_t_values_as_scipy():
    source = (CASES.parent / "stock.ts").read_text(encoding="utf-8")
    table = re.search(r"const T95 = \[(.*?)\];", source, re.DOTALL).group(1)
    values = [float(number) for number in re.findall(r"[\d.]+", table)]
    assert values == pytest.approx(stats.t.ppf(0.975, np.arange(1, 31)), abs=1e-8)


def flat(products: int, blocks: int = 26) -> tuple[np.ndarray, np.ndarray]:
    """Products that sell 100 units at a price of 2.00 in every block."""
    return np.full((products, blocks), 100.0), np.full((products, blocks), 2.0)


def test_a_price_step_counts_only_when_the_price_holds_on_both_sides():
    units, price = flat(4)
    price[0, 13:15], price[0, 15:] = 2.2, 2.6
    price[1, 13:] = 2.05
    price[2, 12], price[2, 13:] = np.nan, 2.2
    price[3, 10:20], price[3, 20:] = 2.2, 1.0
    # The first product's new price lasts two blocks. The second steps by under 3%. The third has a block
    # without an account customer before its step. The fourth steps cleanly, and its later cut is not used.
    assert price_steps(units, price, 2)[:, 0] == pytest.approx([np.log(1.1), np.log(1.1)])
    assert price_steps(units, price, 3)[:, 0] == pytest.approx([np.log(1.1)])
    assert price_steps(units, price, 4)[:, 0] == pytest.approx([np.log(1.1)])


def test_a_step_needs_room_before_and_after_it():
    units, price = flat(2)
    price[0, 5:] = 2.2
    price[1, 24:] = 2.2
    # Two blocks of trend and two of the old price fit before block 5, but not three and three.
    assert len(price_steps(units[:1], price[:1], 2)) == 1
    assert len(price_steps(units[:1], price[:1], 3)) == 0
    assert len(price_steps(units[1:], price[1:], 2)) == 1
    assert len(price_steps(units[1:], price[1:], 3)) == 0


def test_sales_before_and_after_a_step_are_compared_with_the_shop_by_hand():
    units, price = flat(41)
    price[0, 13:] = 2.2
    units[0, 10:13], units[0, 13:] = 200, 50
    change, after, before = price_steps(units, price, 3)[0]
    # The product is one of 41, so it moves the shop's own average by a 41st of its change.
    assert change == pytest.approx(np.log(1.1))
    assert after == pytest.approx(40 / 41 * np.log(51 / 201))
    assert before == pytest.approx(40 / 41 * np.log(201 / 101))


def test_typical_changes_are_geometric_means_and_need_thirty_products():
    falls = np.tile([np.log(0.5), np.log(0.8)], 15)
    steps = np.column_stack([np.full(30, np.log(1.1)), falls, np.zeros(30)])
    assert describe(steps[:29]) == {"products": 29, "enough": False}
    found = describe(steps)
    assert (found["products"], found["enough"]) == (30, True)
    assert found["price_change"] == pytest.approx(0.1)
    # Halving and a fall of 20% average to a fall of 36.8%, not of 35%.
    middle, low, high = found["sales_change"]
    assert middle == pytest.approx(np.sqrt(0.4) - 1)
    assert -0.5 < low < middle < high < -0.2
    assert found["trend_before"] == (0, 0, 0)


def test_the_price_study_works_in_four_week_blocks():
    units = np.ones((3, 83))
    units[1, 76:] = 0
    units[2, 12:] = 0
    usual = np.full((3, 83), np.nan)
    usual[0, :3] = [2.0, 2.0, 9.0]
    usual[0, 8:12] = [1.0, 2.0, 3.0, 4.0]
    weeks = pd.date_range("2009-12-07", periods=83, freq="7D")
    shop = Panel(
        np.array(["1", "2", "3"]), np.array(["A", "B", "C"]), weeks, units, usual, np.full((3, 83), 3.0)
    )
    sold, usual_price, average_price = blocks(shop)
    # 83 weeks make 20 whole blocks. Only the first product sold in all 20; the second sold in 19.
    assert sold.tolist() == [[4] * 20]
    # The price of a block is the middle of the weeks that have one. A block without any stays empty.
    assert usual_price[0, 0] == 2 and np.isnan(usual_price[0, 1]) and usual_price[0, 2] == 2.5
    assert average_price.tolist() == [[3] * 20]


def stepped_shop(sales_after) -> Panel:
    """80 products over two years. Half of them raise their price by 10% after one year."""
    units, price = np.full((80, 104), 100.0), np.full((80, 104), 2.0)
    price[:40, 52:] = 2.2
    units[:40, 52:] = np.asarray(sales_after, dtype=float)[:, None]
    weeks = pd.date_range("2009-12-07", periods=104, freq="7D")
    codes = np.array([str(10000 + i) for i in range(80)])
    return Panel(codes, np.full(80, "THING"), weeks, units, price, price.copy())


def test_price_advice_needs_sales_to_move_one_way_in_every_window():
    study = price_study(stepped_shop(np.linspace(40, 79, 40)))
    assert study["can_advise"] is True
    assert [w["weeks_each_side"] for w in study["by_window"]] == [8, 12, 16]
    for window in study["by_window"]:
        rises = window["ordinary_rises"]
        assert (rises["products"], rises["enough"]) == (40, True)
        assert rises["price_change"] == pytest.approx(0.1)
        assert rises["sales_change"][2] < 0
        assert window["ordinary_cuts"] == window["clearance_cuts"] == {"products": 0, "enough": False}

    # Half of the products now sell more after the rise and half sell less, so nothing can be said.
    mixed = price_study(stepped_shop(np.tile([50, 200], 20)))
    assert mixed["can_advise"] is False
    assert all(
        w["ordinary_rises"]["sales_change"][1] < 0 < w["ordinary_rises"]["sales_change"][2]
        for w in mixed["by_window"]
    )


def test_a_cut_of_more_than_half_is_a_clearance_and_a_small_cut_is_ordinary():
    units, price = np.full((80, 104), 100.0), np.full((80, 104), 2.0)
    price[:35, 52:] = 0.9
    price[35:70, 52:] = 1.8
    weeks = pd.date_range("2009-12-07", periods=104, freq="7D")
    shop = Panel(
        np.array([str(i) for i in range(80)]), np.full(80, "THING"), weeks, units, price, price.copy()
    )
    window = price_study(shop)["by_window"][0]
    assert window["clearance_cuts"]["products"] == window["ordinary_cuts"]["products"] == 35
    assert window["clearance_cuts"]["price_change"] == pytest.approx(-0.55)
    assert window["ordinary_cuts"]["price_change"] == pytest.approx(-0.1)
    assert window["ordinary_rises"] == {"products": 0, "enough": False}
