"""The learned forecast: boosted trees that give a range. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from .baselines import LEVELS, past_forecasts
from .panel import RECENT, Panel, features, scale

VERSION = "1.0.0"
SETTINGS = {"learning_rate": 0.05, "max_iter": 200, "max_leaf_nodes": 15, "min_samples_leaf": 100}


@dataclass
class QuantileModel:
    """One boosted-tree model for each point of the range, trained on sales relative to a normal week."""

    ahead: int
    settings: dict = field(default_factory=lambda: dict(SETTINGS))
    trees: list = field(default_factory=list)

    def fit(self, past: Panel) -> "QuantileModel":
        # Loaded only for training, so the simple rules, the stock sums and the page work without it.
        from sklearn.ensemble import HistGradientBoostingRegressor

        tables, targets, weights = [], [], []
        for then, rows, truth in past_forecasts(past, self.ahead, RECENT):
            size = scale(then)[rows]
            tables.append(features(then, self.ahead).iloc[rows])
            targets.append(truth / size)
            weights.append(size)
        if not tables:
            raise ValueError("There are not enough weeks of history to train on")
        table, target, weight = pd.concat(tables), np.concatenate(targets), np.concatenate(weights)
        self.trees = [
            HistGradientBoostingRegressor(
                loss="quantile", quantile=level, early_stopping=False, random_state=0, **self.settings
            ).fit(table, target, sample_weight=weight)
            for level in LEVELS
        ]
        return self

    def predict(self, past: Panel, rows: np.ndarray) -> np.ndarray:
        """Units at each level. Sorting keeps a higher level from ever falling below a lower one."""
        table = features(past, self.ahead).iloc[rows]
        raw = np.column_stack([tree.predict(table) for tree in self.trees])
        return np.sort(np.clip(raw, 0, None), axis=1) * scale(past)[rows, None]


def save_model(model: QuantileModel, folder: Path, data_hash: str, trained_to: pd.Timestamp) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "model.joblib"
    joblib.dump(model, path, compress=3)
    card = {
        "version": VERSION,
        "data_sha256": data_hash,
        "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "trained_to": str(trained_to.date()),
        "weeks_ahead": model.ahead,
        "settings": model.settings,
        "scikit_learn": sklearn.__version__,
    }
    (folder / "model.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    return card


def load_model(folder: Path) -> tuple[QuantileModel, dict]:
    """The hash is checked before the file is opened, because opening a joblib file can run code."""
    card = json.loads((folder / "model.json").read_text(encoding="utf-8"))
    path = folder / "model.joblib"
    if hashlib.sha256(path.read_bytes()).hexdigest() != card["model_sha256"]:
        raise ValueError("The model file does not match its record. Train it again")
    if card["scikit_learn"] != sklearn.__version__:
        raise ValueError(f"The model needs scikit-learn {card['scikit_learn']}. Train it again")
    return joblib.load(path), card
