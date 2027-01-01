"""The saved model and the service, with a stand-in for the trees so that no test here has to train them."""

import hashlib
import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
import sklearn
from fastapi.testclient import TestClient

from demand.api import create_app
from demand.model import load_model, save_model
from demand.panel import price_now

RANGE = [2.0, 4.0, 9.0, 15.0, 22.46, 40.0, 61.0]


class Fixed:
    """Gives every product the same range."""

    def __init__(self, ahead: int = 1):
        self.ahead, self.settings = ahead, {"made": "up"}

    def predict(self, past, rows):
        return np.tile(RANGE, (len(rows), 1))


def serve(panel, folder, ahead: int = 1) -> TestClient:
    """The service over a cleaned-data folder and a saved stand-in model."""
    stored = folder / "data"
    stored.mkdir(parents=True)
    table = pd.DataFrame(
        {
            "code": np.repeat(panel.codes, len(panel.weeks)),
            "week": np.tile(panel.weeks, len(panel.codes)),
            "units": panel.units.ravel(),
            "usual_price": panel.usual_price.ravel(),
            "average_price": panel.average_price.ravel(),
        }
    )
    table[table["units"] > 0].to_csv(stored / "weekly.csv.gz", index=False)
    pd.DataFrame({"code": panel.codes, "name": panel.names}).to_csv(stored / "products.csv", index=False)
    save_model(Fixed(ahead), folder / "model", "the data hash", panel.weeks[-1])
    return TestClient(create_app(stored, folder / "model"))


def test_the_record_of_a_saved_model_names_its_file_and_its_making(tmp_path):
    card = save_model(Fixed(4), tmp_path, "the data hash", pd.Timestamp("2011-11-28"))
    assert card == {
        "version": "1.0.0",
        "data_sha256": "the data hash",
        "model_sha256": hashlib.sha256((tmp_path / "model.joblib").read_bytes()).hexdigest(),
        "trained_to": "2011-11-28",
        "weeks_ahead": 4,
        "settings": {"made": "up"},
        "scikit_learn": sklearn.__version__,
    }
    model, read = load_model(tmp_path)
    assert read == card == json.loads((tmp_path / "model.json").read_text(encoding="utf-8"))
    assert model.ahead == 4


def test_a_model_made_with_another_scikit_learn_is_refused(tmp_path):
    card = save_model(Fixed(), tmp_path, "the data hash", pd.Timestamp("2011-11-28"))
    (tmp_path / "model.json").write_text(json.dumps(card | {"scikit_learn": "0.1"}), encoding="utf-8")
    with pytest.raises(ValueError, match=r"needs scikit-learn 0\.1"):
        load_model(tmp_path)


@pytest.mark.parametrize(("ahead", "week"), [(1, "2011-12-05"), (4, "2011-12-26")])
def test_the_forecast_is_for_the_week_the_model_looks_ahead_to(panel, tmp_path, ahead, week):
    # The first product stopped selling, so the products that are forecast no longer line up with the data.
    panel.units[0, -10:] = 0
    answer = serve(panel, tmp_path, ahead).post("/api/forecast", json={"code": "20003"}).json()
    assert answer["week"] == week
    assert (answer["code"], answer["name"]) == ("20003", "PLAIN THING 3")
    assert answer["price"] == price_now(panel)[3]
    assert answer["range"] == {"0.05": 2, "0.1": 4, "0.25": 9, "0.5": 15, "0.75": 22.5, "0.9": 40, "0.95": 61}
    # A margin of 50% and a leftover cost of 20% ask for enough in 5 of 7 weeks: 15 + 7.46 x 6/7 = 21.4.
    assert answer["stock_level"] == pytest.approx(5 / 7)
    assert answer["stock"] == 21
    assert (answer["model_version"], answer["data_sha256"]) == ("1.0.0", "the data hash")


def test_small_letters_in_a_code_find_the_product(panel, tmp_path):
    codes = panel.codes.copy().astype(object)
    codes[3] = "20003A"
    client = serve(replace(panel, codes=codes), tmp_path)
    assert client.post("/api/forecast", json={"code": "20003a"}).json()["code"] == "20003A"
    assert client.post("/api/forecast", json={"code": "20003"}).status_code == 404


def test_a_product_that_stopped_selling_gets_no_forecast(panel, tmp_path):
    panel.units[3, -7:] = 0
    answer = serve(panel, tmp_path).post("/api/forecast", json={"code": "20003"})
    assert answer.status_code == 404
    assert "20 of the last 26 weeks" in answer.json()["detail"]
    panel.units[3, -7] = 1
    assert serve(panel, tmp_path / "again").post("/api/forecast", json={"code": "20003"}).status_code == 200
