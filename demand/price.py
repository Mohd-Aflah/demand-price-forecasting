"""Did sales move when the price moved? Correlation only. Copyright (c) 2026 Mohammed Aflah. MIT Licence.

Average price is a trap here: large orders get a lower price, so big weeks look cheap even when nothing on
the price list changed. The careful version uses only products whose usual price stepped once and then held.
"""

from collections.abc import Callable

import numpy as np

from .panel import Panel

BLOCK = 4
SMALL = np.log(1.2)
LARGE = np.log(2)
MIN_PRODUCTS = 30


def blocks(panel: Panel) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Units, usual price and average price in four-week blocks, for products sold in 20 or more blocks."""
    count = panel.units.shape[1] // BLOCK
    shape = (len(panel.units), count, BLOCK)

    def middle(values: np.ndarray) -> np.ndarray:
        cut = values[:, : count * BLOCK].reshape(shape)
        out = np.full(shape[:2], np.nan)
        filled = ~np.isnan(cut).all(axis=2)
        out[filled] = np.nanmedian(cut[filled], axis=1)
        return out

    units = panel.units[:, : count * BLOCK].reshape(shape).sum(axis=2)
    keep = (units > 0).sum(axis=1) >= 20
    return units[keep], middle(panel.usual_price)[keep], middle(panel.average_price)[keep]


def resample(size: int, statistic: Callable[[np.ndarray], float], rounds: int = 2000) -> tuple:
    """A statistic of products with its 95% range, drawing products again and again."""
    rng = np.random.default_rng(0)
    draws = [statistic(rng.integers(0, size, size)) for _ in range(rounds)]
    low, high = np.quantile(draws, [0.025, 0.975])
    return float(statistic(np.arange(size))), float(low), float(high)


def naive_slope(units: np.ndarray, price: np.ndarray) -> tuple:
    """Percent change in units for a 1% higher average price, within a product and against the shop's month."""
    used = (units > 0) & ~np.isnan(price)
    x, y = (np.log(np.where(used, values, np.nan)) for values in (price, units))
    for _ in range(50):
        x, y = (v - np.nanmean(v, axis=1, keepdims=True) for v in (x, y))
        x, y = (v - np.nanmean(v, axis=0, keepdims=True) for v in (x, y))
    top, bottom = np.nansum(x * y, axis=1), np.nansum(x * x, axis=1)
    return resample(len(top), lambda pick: top[pick].sum() / bottom[pick].sum())


def price_steps(units: np.ndarray, price: np.ndarray, side: int) -> np.ndarray:
    """Clean steps as rows of (price change, sales change after, sales change before the step).

    The price must hold for `side` blocks before and after. Sales are measured against the whole shop, so
    Christmas does not count as a price effect. One step per product, the first.
    """
    sales = np.log(units + 1)
    sales = sales - sales.mean(axis=0)
    logs, found = np.log(price), []
    for own, sold in zip(logs, sales, strict=True):
        for at in range(2 * side, len(own) - side + 1):
            before, after = own[at - side : at], own[at : at + side]
            held = np.ptp(before) < 0.01 and np.ptp(after) < 0.01
            if held and abs(after[0] - before[0]) > 0.03:
                now, then = sold[at - side : at].mean(), sold[at - 2 * side : at - side].mean()
                found.append((after[0] - before[0], sold[at : at + side].mean() - now, now - then))
                break
    return np.array(found).reshape(-1, 3)


def describe(steps: np.ndarray) -> dict:
    """Typical change in price and sales, as shares. The trend before the step shows what was already moving."""
    if len(steps) < MIN_PRODUCTS:
        return {"products": len(steps), "enough": False}

    def share(column: int) -> tuple:
        logs = resample(len(steps), lambda pick: steps[pick, column].mean())
        return tuple(float(np.exp(value) - 1) for value in logs)

    return {
        "products": len(steps),
        "enough": True,
        "price_change": share(0)[0],
        "sales_change": share(1),
        "trend_before": share(2),
    }


def price_study(panel: Panel) -> dict:
    units, usual, average = blocks(panel)
    study = {"products": len(units), "naive_slope": naive_slope(units, average), "by_window": []}
    for side in (2, 3, 4):
        steps = price_steps(units, usual, side)
        change = steps[:, 0]
        study["by_window"].append(
            {
                "weeks_each_side": side * BLOCK,
                "ordinary_rises": describe(steps[(change > 0) & (change < SMALL)]),
                "ordinary_cuts": describe(steps[(change < 0) & (change > -SMALL)]),
                "clearance_cuts": describe(steps[change < -LARGE]),
            }
        )
    ranges = [
        w["ordinary_rises"]["sales_change"] for w in study["by_window"] if w["ordinary_rises"]["enough"]
    ]
    same_way = all(high < 0 for _, _, high in ranges) or all(low > 0 for _, low, _ in ranges)
    study["can_advise"] = bool(ranges) and same_way
    return study
