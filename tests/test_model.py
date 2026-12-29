import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from demand import data
from demand.api import create_app
from demand.cli import main
from demand.model import QuantileModel, load_model, save_model
from demand.panel import eligible

pytestmark = pytest.mark.trees


@pytest.fixture
def folders(panel, tmp_path):
    """A cleaned-data folder and a trained model, as the command line would leave them."""
    stored = tmp_path / "data"
    stored.mkdir()
    rows = [
        (code, day.date(), units, price, price)
        for code, sold, prices in zip(panel.codes, panel.units, panel.usual_price, strict=True)
        for day, units, price in zip(panel.weeks, sold, prices, strict=True)
        if units
    ]
    table = "code,week,units,usual_price,average_price\n" + "\n".join(",".join(map(str, r)) for r in rows)
    import gzip

    (stored / "weekly.csv.gz").write_bytes(gzip.compress(table.encode()))
    names = "\n".join(f"{c},{n}" for c, n in zip(panel.codes, panel.names, strict=True))
    (stored / "products.csv").write_text("code,name\n" + names)
    assert main(["--data", str(stored), "--model", str(tmp_path / "model"), "train"]) == 0
    return stored, tmp_path / "model"


def test_range_is_ordered_and_learns_the_level(panel):
    past = panel.first(100)
    rows = eligible(past)
    ranges = QuantileModel(1).fit(past).predict(past, rows)
    assert (np.diff(ranges, axis=1) >= 0).all() and (ranges >= 0).all()
    truth = panel.units[rows, 100]
    assert np.abs(ranges[:, 3] - truth).sum() / truth.sum() < 0.35


def test_too_little_history_is_refused(panel):
    with pytest.raises(ValueError, match="not enough weeks"):
        QuantileModel(1).fit(panel.first(20))


def test_saved_model_carries_its_history_and_gives_the_same_answer(panel, tmp_path):
    model = QuantileModel(1).fit(panel)
    save_model(model, tmp_path, data.SHA256, panel.weeks[-1])
    loaded, card = load_model(tmp_path)
    assert card["data_sha256"] == data.SHA256 and card["trained_to"] == "2011-11-28"
    rows = eligible(panel)
    assert np.array_equal(loaded.predict(panel, rows), model.predict(panel, rows))


def test_altered_model_file_is_never_opened(panel, tmp_path):
    save_model(QuantileModel(1).fit(panel), tmp_path, data.SHA256, panel.weeks[-1])
    with (tmp_path / "model.joblib").open("ab") as file:
        file.write(b"x")
    with pytest.raises(ValueError, match="does not match its record"):
        load_model(tmp_path)


def test_service_gives_a_forecast_and_an_order(folders):
    client = TestClient(create_app(*folders))
    careful = client.post("/api/forecast", json={"code": "20003", "margin": 0.2, "leftover": 0.6}).json()
    bold = client.post("/api/forecast", json={"code": "20003", "margin": 0.6, "leftover": 0.1}).json()
    assert careful["week"] == "2011-12-05"
    assert careful["stock_level"] == pytest.approx(0.25)
    assert careful["stock"] < bold["stock"]
    assert list(careful["range"]) == ["0.05", "0.1", "0.25", "0.5", "0.75", "0.9", "0.95"]
    assert json.loads((folders[1] / "model.json").read_text()) == client.get("/api/model").json()


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"code": "99999"}, 404),
        ({"code": "../../etc"}, 422),
        ({"code": "20003", "margin": 0}, 422),
        ({"code": "20003", "leftover": 1.5}, 422),
        ({"code": "20003", "discount": 0.5}, 422),
        ({}, 422),
    ],
)
def test_bad_questions_are_refused(folders, body, status):
    assert TestClient(create_app(*folders)).post("/api/forecast", json=body).status_code == status
