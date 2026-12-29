"""The forecast service. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

from pathlib import Path
from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .baselines import LEVELS
from .model import load_model
from .panel import eligible, load_panel, price_now
from .stock import stock_at, target_level

PAGE = Path("web/dist")


class Question(BaseModel):
    """Margin and leftover cost are shares of the selling price, so 0.4 means 40%."""

    model_config = ConfigDict(extra="forbid")
    code: Annotated[str, Field(pattern=r"^\d{5}[A-Za-z]{0,2}$", examples=["22423"])]
    margin: Annotated[float, Field(gt=0, le=0.95)] = 0.5
    leftover: Annotated[float, Field(gt=0, le=1)] = 0.2


class Forecast(BaseModel):
    code: str
    name: str
    week: str
    price: float
    range: dict[str, float]
    stock_level: float
    stock: int
    model_version: str
    data_sha256: str


def create_app(data_folder: Path, model_folder: Path) -> FastAPI:
    """Loads the model once. Forecasts are for the week after the last one in the data."""
    model, card = load_model(model_folder)
    panel = load_panel(data_folder)
    rows = eligible(panel)
    position = {str(panel.codes[row]): i for i, row in enumerate(rows)}
    ranges, prices = model.predict(panel, rows), price_now(panel)[rows]
    week = panel.weeks[-1] + pd.Timedelta(weeks=model.ahead)
    app = FastAPI(title="Demand forecasts", version=card["version"])

    @app.get("/api/model")
    def model_card() -> dict:
        return card

    @app.post("/api/forecast")
    def forecast(question: Question) -> Forecast:
        code = question.code.upper()
        if code not in position:
            raise HTTPException(404, "This product did not sell in at least 20 of the last 26 weeks")
        at, level = position[code], target_level(question.margin, question.leftover)
        return Forecast(
            code=code,
            name=str(panel.names[rows[at]]),
            week=str(week.date()),
            price=float(prices[at]),
            range={
                f"{share:g}": round(float(units), 1) for share, units in zip(LEVELS, ranges[at], strict=True)
            },
            stock_level=level,
            stock=int(stock_at(np.atleast_2d(ranges[at]), level)[0]),
            model_version=card["version"],
            data_sha256=card["data_sha256"],
        )

    if PAGE.is_dir():
        app.mount("/", StaticFiles(directory=PAGE, html=True))
    return app
