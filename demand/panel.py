"""The weekly sales grid and what a forecaster could know. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

YEAR = 52
RECENT = 26
# A product is forecast when it sold in at least 20 of the 26 weeks before the forecast.
MIN_ACTIVE = 20

GROUPS = {
    "Christmas": ("CHRISTMAS", "XMAS", "ADVENT", "SANTA", "REINDEER", "SNOW", "NOEL", "BAUBLE", "STOCKING"),
    "Bags": ("BAG", "SHOPPER", "PURSE", "RUCKSACK", "LUGGAGE"),
    "Lights and candles": ("LIGHT", "CANDLE", "LANTERN", "LAMP", "INCENSE"),
    "Kitchen and table": (
        *("CAKE", "MUG", "CUP", "PLATE", "BOWL", "JAR", "TEA", "COFFEE", "LUNCH", "BAKING", "SPOON"),
        *("CUTLERY", "NAPKIN", "APRON", "JELLY", "BOTTLE", "KITCHEN", "TIN", "PANTRY", "GLASS", "TRAY"),
    ),
    "Cards, paper and craft": (
        *("CARD", "WRAP", "PAPER", "STICKER", "TISSUE", "RIBBON", "NOTEBOOK", "PENCIL", "SKETCHBOOK"),
        *("CHALK", "SEWING", "KNITTING", "TAPE", "GIFT TAG", "PARTY"),
    ),
    "Home decoration": (
        *("SIGN", "FRAME", "HEART", "HOOK", "CLOCK", "CUSHION", "DOORMAT", "DRAWER", "HANGING", "HOLDER"),
        *("MIRROR", "WREATH", "BUNTING", "DECORATION", "CABINET", "BOX", "ORNAMENT", "GARLAND"),
    ),
}
OTHER = "Everything else"


def product_group(name: str) -> str:
    """The data has no categories, so the first keyword found in the name decides."""
    words = f" {name.upper()}"
    return next((group for group, keys in GROUPS.items() if any(f" {k}" in words for k in keys)), OTHER)


@dataclass(frozen=True)
class Panel:
    """Units and prices by product (rows) and week (columns). Weeks with no sale hold zero units."""

    codes: np.ndarray
    names: np.ndarray
    weeks: pd.DatetimeIndex
    units: np.ndarray
    usual_price: np.ndarray
    average_price: np.ndarray

    def first(self, seen: int) -> Panel:
        """Only the first `seen` weeks. Every forecast starts here, so later weeks cannot leak in."""
        return replace(
            self,
            weeks=self.weeks[:seen],
            units=self.units[:, :seen],
            usual_price=self.usual_price[:, :seen],
            average_price=self.average_price[:, :seen],
        )


def build_panel(table: pd.DataFrame, names: pd.Series) -> Panel:
    weeks = pd.date_range(table["week"].min(), table["week"].max(), freq="7D")
    codes = np.sort(table["code"].unique())

    def grid(column: str) -> np.ndarray:
        wide = table.pivot(index="code", columns="week", values=column)
        return wide.reindex(index=codes, columns=weeks).to_numpy(float)

    return Panel(
        codes=codes,
        names=names.reindex(codes).fillna("Unnamed product").to_numpy(str),
        weeks=weeks,
        units=np.nan_to_num(grid("units")),
        usual_price=grid("usual_price"),
        average_price=grid("average_price"),
    )


def load_panel(folder: Path, table_name: str = "weekly.csv.gz") -> Panel:
    if not (folder / table_name).exists():
        raise ValueError("The cleaned data is missing. Run: demand prepare")
    table = pd.read_csv(folder / table_name, dtype={"code": str}, parse_dates=["week"])
    names = pd.read_csv(folder / "products.csv", dtype=str).set_index("code")["name"]
    return build_panel(table, names)


def eligible(past: Panel) -> np.ndarray:
    """Row numbers of products that sell regularly, judged only on weeks already seen."""
    return np.flatnonzero((past.units[:, -RECENT:] > 0).sum(axis=1) >= MIN_ACTIVE)


def last_known(values: np.ndarray) -> np.ndarray:
    """The latest filled value in each row, or NaN when there is none."""
    filled = ~np.isnan(values)
    last = values.shape[1] - 1 - np.argmax(filled[:, ::-1], axis=1)
    return np.where(filled.any(axis=1), values[np.arange(len(values)), last], np.nan)


def price_now(past: Panel) -> np.ndarray:
    """The latest usual price, or the latest average price where no account customer ever bought."""
    usual = last_known(past.usual_price)
    return np.where(np.isnan(usual), last_known(past.average_price), usual)


def scale(past: Panel) -> np.ndarray:
    """The size of a normal week for each product: the mean of the last 8 weeks, plus one unit."""
    return past.units[:, -8:].mean(axis=1) + 1


def features(past: Panel, ahead: int) -> pd.DataFrame:
    """What is known about each product when forecasting the week `ahead` weeks after the last one seen."""
    units, seen = past.units, past.units.shape[1]
    size = scale(past)
    target_week = past.weeks[-1] + pd.Timedelta(weeks=ahead)
    share = {f"lag_{k}": units[:, -k] / size for k in (1, 2, 3, 4)}
    share |= {f"mean_{k}": units[:, -k:].mean(axis=1) / size for k in (4, 13, 26)}

    blank = np.full(len(units), np.nan)
    year_ago = seen + ahead - 1 - YEAR
    last_year, near_last_year, season = blank, blank, np.nan
    if year_ago >= 4:
        last_year = units[:, year_ago] / size
        # Weeks around the same time last year. All of them are at least 50 weeks old, so already seen.
        near_last_year = units[:, year_ago - 1 : year_ago + 2].mean(axis=1) / size
        shop = units.sum(axis=0)
        # The four weeks up to a year before the last week seen. Far ahead, that week can lie before the data.
        year_before = year_ago - ahead
        then = shop[max(0, year_before - 3) : year_before + 1].mean() if year_before >= 0 else 0
        season = shop[year_ago] / then if then else np.nan

    price = price_now(past)
    usual = pd.DataFrame(past.usual_price[:, -RECENT:]).median(axis=1).to_numpy()
    first_sale = np.where(units.any(axis=1), np.argmax(units > 0, axis=1), seen)
    christmas = pd.Timestamp(year=target_week.year, month=12, day=25)
    return pd.DataFrame(
        {
            **share,
            "size": np.log(size),
            "spread": units[:, -13:].std(axis=1) / size,
            "active": (units[:, -RECENT:] > 0).mean(axis=1),
            "last_year": last_year,
            "near_last_year": near_last_year,
            "shop_season": season,
            "weeks_to_christmas": (christmas - target_week).days // 7,
            "week_of_year": target_week.isocalendar().week,
            "age": seen - first_sale,
            "price": np.log(price),
            "price_change": price / usual,
            "christmas_item": [product_group(n) == "Christmas" for n in past.names],
        }
    ).astype(float)
