"""Simple forecasts to beat, each with a range learned from its own misses.

Copyright (c) 2026 Mohammed Aflah. MIT Licence.
"""

import numpy as np

from .panel import RECENT, YEAR, Panel, eligible

LEVELS = np.array([0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95])
MIDDLE = 3
# Small, medium and large sellers miss by different proportions, so each band gets its own range.
BANDS = (10, 50)


def last_week(past: Panel, ahead: int) -> np.ndarray:
    return past.units[:, -1]


def moving_average(past: Panel, ahead: int) -> np.ndarray:
    """The last 6 weeks. Of 4, 6, 8, 13 and 26 weeks, 6 did best before the held-out weeks began."""
    return past.units[:, -6:].mean(axis=1)


def same_week_last_year(past: Panel, ahead: int) -> np.ndarray:
    """Last year's sales, or the moving average for products that had not been sold by then."""
    year_ago = past.units.shape[1] + ahead - 1 - YEAR
    if year_ago < 0:
        return moving_average(past, ahead)
    on_sale = past.units[:, : year_ago + 1].any(axis=1)
    return np.where(on_sale, past.units[:, year_ago], moving_average(past, ahead))


BASELINES = {
    "moving_average": moving_average,
    "last_week": last_week,
    "last_year": same_week_last_year,
}


def past_forecasts(past: Panel, ahead: int, start: int):
    """Every earlier forecast whose week has already happened: (weeks seen then, rows, true units)."""
    for seen in range(max(RECENT, start), past.units.shape[1] - ahead + 1):
        then = past.first(seen)
        rows = eligible(then)
        if len(rows):
            yield then, rows, past.units[rows, seen + ahead - 1]


def miss_ratios(past: Panel, rule, ahead: int) -> np.ndarray:
    """How far sales ran above or below a simple rule over the last 26 forecasts, as a range per size band."""
    guesses, truths = [], []
    seen_now = past.units.shape[1]
    first = YEAR + 1 - ahead if rule is same_week_last_year else RECENT
    for then, rows, truth in past_forecasts(past, ahead, max(first, seen_now - ahead - RECENT + 1)):
        guesses.append(rule(then, ahead)[rows])
        truths.append(truth)
    if not guesses:
        raise ValueError("There are not enough earlier weeks to learn a range from")
    guess, truth = np.concatenate(guesses), np.concatenate(truths)
    band, ratio = np.digitize(guess, BANDS), truth / (guess + 1)
    whole = np.quantile(ratio, LEVELS)
    return np.array(
        [np.quantile(ratio[band == b], LEVELS) if (band == b).sum() >= 50 else whole for b in range(3)]
    )


def baseline_range(guess: np.ndarray, ratios: np.ndarray) -> np.ndarray:
    return (guess[:, None] + 1) * ratios[np.digitize(guess, BANDS)]
