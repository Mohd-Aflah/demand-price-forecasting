"""How wrong the forecasts were, and how sure we can be. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import numpy as np

from .baselines import LEVELS


def pinball(truth: np.ndarray, ranges: np.ndarray) -> np.ndarray:
    """Average pinball loss over the levels for each forecast, in units. Lower is better."""
    gap = truth[:, None] - ranges
    return np.maximum(LEVELS * gap, (LEVELS - 1) * gap).mean(axis=1)


def inside(truth: np.ndarray, ranges: np.ndarray, low: int, high: int) -> np.ndarray:
    return (truth >= ranges[:, low]) & (truth <= ranges[:, high])


def resampled_ratio(top: np.ndarray, bottom: np.ndarray, cluster: np.ndarray, rounds: int = 2000) -> tuple:
    """A ratio of sums with its 95% range, drawing whole clusters (products or weeks) again and again."""
    _, index = np.unique(cluster, return_inverse=True)
    count = index.max() + 1
    tops, bottoms = np.bincount(index, top, count), np.bincount(index, bottom, count)
    draws = np.random.default_rng(0).multinomial(count, np.full(count, 1 / count), size=rounds)
    ratios = (draws @ tops) / (draws @ bottoms)
    low, high = np.quantile(ratios, [0.025, 0.975])
    return float(tops.sum() / bottoms.sum()), float(low), float(high)
