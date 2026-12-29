"""From a forecast range to an order, and what the order earned. Copyright (c) 2026 Mohammed Aflah. MIT.

The page repeats this in web/src/stock.ts. A test there checks both give the same answers.
"""

import numpy as np
from scipy import stats

from .baselines import LEVELS


def target_level(margin: float, leftover: float) -> float:
    """The newsvendor rule: stock up to the point where one more unit is as likely to lose as to earn.

    Both are money per unit, or both are shares of the price. The result is how often stock should last.
    """
    if margin <= 0 or leftover <= 0:
        raise ValueError("Margin and leftover cost must both be above zero")
    return margin / (margin + leftover)


def stock_at(ranges: np.ndarray, level: float) -> np.ndarray:
    """Read the range at a level, joining known points with straight lines, and round to whole units.

    Beyond the outer points the forecast says nothing, so the outer point is used.
    """
    level = float(np.clip(level, LEVELS[0], LEVELS[-1]))
    high = int(np.searchsorted(LEVELS, level))
    low = max(high - 1, 0)
    step = 0 if high == low else (level - LEVELS[low]) / (LEVELS[high] - LEVELS[low])
    return np.floor(ranges[:, low] + (ranges[:, high] - ranges[:, low]) * step + 0.5)


def profit(stock: np.ndarray, sold: np.ndarray, price: np.ndarray, margin: float, leftover: float):
    """Margin on what sells, less the cost of what is left. Margin and leftover cost are shares of the price."""
    return price * (margin * np.minimum(stock, sold) - leftover * np.maximum(stock - sold, 0))


def total_with_range(weekly: np.ndarray) -> tuple[float, float, float]:
    """The sum over weeks and its 95% range, treating the weeks as a sample (Student's t)."""
    n = len(weekly)
    spread = stats.t.ppf(0.975, n - 1) * weekly.std(ddof=1) * np.sqrt(n)
    return float(weekly.sum()), float(weekly.sum() - spread), float(weekly.sum() + spread)
