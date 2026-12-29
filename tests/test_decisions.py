import json
from pathlib import Path

import numpy as np
import pytest

from demand import backtest
from demand.cli import main
from demand.price import naive_slope, price_steps, price_study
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
