"""Replays the past: forecast each held-out week from earlier weeks only, then score it.

Copyright (c) 2026 Mohammed Aflah. MIT Licence.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .baselines import BASELINES, LEVELS, MIDDLE, baseline_range, miss_ratios
from .model import SETTINGS, QuantileModel
from .panel import Panel, eligible, price_now, product_group
from .scores import inside, pinball, resampled_ratio
from .stock import profit, stock_at, target_level, total_with_range

# Settings were chosen on the first span. The second was not looked at until they were fixed.
TUNING_WEEKS = ("2011-01-31", "2011-05-30")
TEST_WEEKS = ("2011-06-06", "2011-11-28")
REFIT_EVERY = 4
OPTIONS = [
    {},
    {"max_iter": 100},
    {"max_iter": 400},
    {"max_leaf_nodes": 7, "max_iter": 300},
    {"max_leaf_nodes": 31},
    {"min_samples_leaf": 400},
]
MODEL = "model"
SCENARIOS = [(0.5, 0.2), (0.3, 0.3), (0.6, 0.1)]


@dataclass
class Replay:
    """One entry per product and held-out week. `product` and `week` are positions in the panel."""

    product: np.ndarray
    week: np.ndarray
    truth: np.ndarray
    price: np.ndarray
    points: dict[str, np.ndarray]
    ranges: dict[str, np.ndarray]
    ratios: dict[str, dict[int, np.ndarray]]


def week_positions(panel: Panel, span: tuple[str, str]) -> range:
    first, last = (panel.weeks.get_loc(pd.Timestamp(day)) for day in span)
    return range(first, last + 1)


def replay(panel: Panel, span: tuple[str, str], ahead: int = 1, settings: dict | None = None) -> Replay:
    """Walk forward one week at a time. Only `past` is ever passed on, never the full panel."""
    parts: dict[str, list] = {key: [] for key in ("product", "week", "truth", "price")}
    points: dict[str, list] = {name: [] for name in BASELINES}
    ranges: dict[str, list] = {name: [] for name in [MODEL, *BASELINES]}
    ratios: dict[str, dict] = {name: {} for name in BASELINES}
    model = QuantileModel(ahead, settings or dict(SETTINGS))
    for step, week in enumerate(week_positions(panel, span)):
        past = panel.first(week - ahead + 1)
        rows = eligible(past)
        if step % REFIT_EVERY == 0:
            model.fit(past)
        ranges[MODEL].append(model.predict(past, rows).round(1))
        for name, rule in BASELINES.items():
            ratios[name][week] = miss_ratios(past, rule, ahead).round(3)
            points[name].append(rule(past, ahead)[rows].round(1))
            ranges[name].append(baseline_range(points[name][-1], ratios[name][week]))
        parts["product"].append(rows)
        parts["week"].append(np.full(len(rows), week))
        parts["price"].append(price_now(past)[rows].round(2))
        parts["truth"].append(panel.units[rows, week])
    joined = {key: np.concatenate(value) for key, value in parts.items()}
    return Replay(
        **joined,
        points={name: np.concatenate(value) for name, value in points.items()},
        ranges={name: np.concatenate(value) for name, value in ranges.items()},
        ratios=ratios,
    )


def middle(run: Replay, name: str) -> np.ndarray:
    """The single best guess. Simple rules are scored as people use them, without their range."""
    return run.ranges[name][:, MIDDLE] if name == MODEL else run.points[name]


def score(run: Replay, name: str, pick: np.ndarray | slice = slice(None)) -> dict:
    """Errors as a share of units sold, and how often the range held the truth. Ranges resample products."""
    truth, ranges, product = run.truth[pick], run.ranges[name][pick], run.product[pick]
    miss = np.abs(truth - middle(run, name)[pick])
    return {
        "wape": resampled_ratio(miss, truth, product),
        "pinball": resampled_ratio(pinball(truth, ranges), truth, product),
        "inside_80": resampled_ratio(inside(truth, ranges, 1, 5).astype(float), np.ones(len(truth)), product),
        "inside_90": resampled_ratio(inside(truth, ranges, 0, 6).astype(float), np.ones(len(truth)), product),
        "at_or_below": [float((truth <= ranges[:, i]).mean()) for i in range(len(LEVELS))],
    }


def versus(run: Replay, rival: str, pick: np.ndarray | slice = slice(None)) -> dict:
    """Model error minus the rival's, as a share of units sold. Below zero means the model was better."""
    truth, out = run.truth[pick], {}
    miss = np.abs(truth - middle(run, MODEL)[pick]) - np.abs(truth - middle(run, rival)[pick])
    loss = pinball(truth, run.ranges[MODEL][pick]) - pinball(truth, run.ranges[rival][pick])
    for measure, gap in (("wape", miss), ("pinball", loss)):
        by_week = resampled_ratio(gap, truth, run.week[pick])
        by_product = resampled_ratio(gap, truth, run.product[pick])
        low, high = min(by_week[1], by_product[1]), max(by_week[2], by_product[2])
        verdict = "better" if high < 0 else "worse" if low > 0 else "no clear difference"
        out[measure] = {"by_week": by_week, "by_product": by_product, "verdict": verdict}
    return out


def stock_choices(run: Replay, level: float) -> dict[str, np.ndarray]:
    """What each way of ordering would put on the shelf."""
    choices = {name: stock_at(run.ranges[name], level) for name in run.ranges}
    return choices | {f"{name}_as_is": np.floor(run.points[name] + 0.5) for name in run.points}


def profits(run: Replay, margin: float, leftover: float) -> dict:
    """Simulated profit for each way of ordering, and the model's lead with a range from the weekly leads."""
    level, week = target_level(margin, leftover), run.week - run.week.min()
    weekly = {
        name: np.bincount(week, profit(stock, run.truth, run.price, margin, leftover))
        for name, stock in stock_choices(run, level).items()
    }
    return {
        "margin": margin,
        "leftover": leftover,
        "level": level,
        "best_possible": float((run.price * margin * run.truth).sum()),
        "profit": {name: float(total.sum()) for name, total in weekly.items()},
        "model_lead": {
            name: total_with_range(weekly[MODEL] - total) for name, total in weekly.items() if name != MODEL
        },
    }


def summary(panel: Panel, run: Replay) -> dict:
    """All scores for one replay, overall and by product group."""
    groups = np.array([product_group(name) for name in panel.names])[run.product]
    names = [MODEL, *BASELINES]
    return {
        "forecasts": len(run.truth),
        "products": len(np.unique(run.product)),
        "weeks": len(np.unique(run.week)),
        "zero_weeks": int((run.truth == 0).sum()),
        "scores": {name: score(run, name) for name in names},
        "versus": {name: versus(run, name) for name in BASELINES},
        "groups": [
            {
                "group": group,
                "products": len(np.unique(run.product[groups == group])),
                "forecasts": int((groups == group).sum()),
                "model": score(run, MODEL, groups == group),
                "moving_average": score(run, "moving_average", groups == group),
                "versus": versus(run, "moving_average", groups == group),
            }
            for group in sorted(set(groups))
        ],
        "profit": [profits(run, *scenario) for scenario in SCENARIOS],
    }


def window_errors(panel: Panel) -> dict[str, float]:
    """WAPE of a plain average over the last few weeks, on the tuning weeks, for several lengths."""
    errors = {}
    for length in (4, 6, 8, 13, 26):
        miss = sold = 0.0
        for week in week_positions(panel, TUNING_WEEKS):
            past = panel.first(week)
            rows = eligible(past)
            truth = panel.units[rows, week]
            miss += np.abs(truth - past.units[rows, -length:].mean(axis=1)).sum()
            sold += truth.sum()
        errors[str(length)] = float(miss / sold)
    return errors


def tune(panel: Panel) -> dict:
    """Try each setting on the tuning weeks only and keep the lowest pinball loss."""
    tried = []
    for option in OPTIONS:
        settings = SETTINGS | option
        run = replay(panel, TUNING_WEEKS, settings=settings)
        tried.append(
            {"settings": settings, **{k: score(run, MODEL)[k] for k in ("pinball", "wape", "at_or_below")}}
        )
    simple = {name: {k: score(run, name)[k] for k in ("pinball", "wape")} for name in BASELINES}
    best = min(tried, key=lambda row: row["pinball"][0])
    return {
        "weeks": TUNING_WEEKS,
        "tried": tried,
        "best": best["settings"],
        "simple_rules": simple,
        "average_of_weeks": window_errors(panel),
    }


def product_history(panel: Panel, run: Replay) -> dict:
    """What the page needs to redraw every product and redo the stock sums."""
    order = np.lexsort((run.week, run.product))
    products = []
    for product in np.unique(run.product):
        at = order[run.product[order] == product]
        name = str(panel.names[product])
        products.append(
            {
                "code": str(panel.codes[product]),
                "name": name,
                "group": product_group(name),
                "units": panel.units[product].astype(int).tolist(),
                "week": run.week[at].tolist(),
                "price": run.price[at].tolist(),
                "range": run.ranges[MODEL][at].tolist(),
                "points": {rule: values[at].tolist() for rule, values in run.points.items()},
            }
        )
    return {
        "weeks": [str(day.date()) for day in panel.weeks],
        "levels": LEVELS.tolist(),
        "ratios": {
            rule: {str(week): table.tolist() for week, table in tables.items()}
            for rule, tables in run.ratios.items()
        },
        "products": products,
    }
