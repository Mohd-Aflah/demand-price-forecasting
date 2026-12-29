import numpy as np
import pandas as pd
import pytest

from demand import backtest
from demand.panel import Panel, scale


@pytest.fixture
def panel() -> Panel:
    """60 invented products over the same 104 weeks as the real data, with a year-end peak."""
    rng = np.random.default_rng(3)
    weeks = pd.date_range("2009-12-07", periods=104, freq="7D")
    season = 1 + 0.6 * np.cos(2 * np.pi * (np.arange(104) + 3) / 52)
    size = rng.uniform(3, 80, 60)[:, None]
    units = rng.poisson(size * season).astype(float)
    price = np.repeat(rng.uniform(1, 9, 60).round(2)[:, None], 104, axis=1)
    names = np.array([f"{'CHRISTMAS' if i % 7 == 0 else 'PLAIN'} THING {i}" for i in range(60)])
    codes = np.array([str(20000 + i) for i in range(60)])
    return Panel(codes, names, weeks, units, price, price * rng.uniform(0.9, 1, price.shape))


class SteadyModel:
    """Stands in for the trees where a test is about the replay, not about learning."""

    def __init__(self, ahead: int, settings: dict):
        self.ahead = ahead

    def fit(self, past: Panel) -> "SteadyModel":
        self.lift = past.units[:, -4:].sum() / past.units[:, -8:-4].sum()
        return self

    def predict(self, past: Panel, rows: np.ndarray) -> np.ndarray:
        return self.lift * scale(past)[rows, None] * np.array([0.4, 0.5, 0.7, 1, 1.3, 1.6, 1.8])


@pytest.fixture
def steady(monkeypatch):
    monkeypatch.setattr(backtest, "QuantileModel", SteadyModel)
