import json

import numpy as np
import pandas as pd
import pytest

from demand import backtest, cli, data
from demand.cli import main
from demand.model import SETTINGS
from demand.panel import load_panel


def store(panel, folder):
    """A cleaned-data folder, as `demand prepare` leaves it. The last product has bulk orders only."""
    folder.mkdir()
    table = pd.DataFrame(
        {
            "code": np.repeat(panel.codes, len(panel.weeks)),
            "week": np.tile(panel.weeks, len(panel.codes)),
            "units": panel.units.ravel(),
            "usual_price": panel.usual_price.ravel(),
            "average_price": panel.average_price.ravel(),
        }
    )
    sold = table[table["units"] > 0]
    sold[sold["code"] != panel.codes[-1]].to_csv(folder / "weekly.csv.gz", index=False)
    sold.to_csv(folder / "weekly-with-bulk.csv.gz", index=False)
    pd.DataFrame({"code": panel.codes, "name": panel.names}).to_csv(folder / "products.csv", index=False)
    return folder


def test_saved_results_use_plain_line_ends_and_refuse_a_missing_number(tmp_path):
    cli.write(tmp_path / "new" / "open.json", {"name": "café £5", "n": [1, 2]})
    wanted = '{\n  "name": "café £5",\n  "n": [\n    1,\n    2\n  ]\n}\n'
    assert (tmp_path / "new" / "open.json").read_bytes() == wanted.encode("utf-8")
    cli.write(tmp_path / "packed.json", {"n": [1, 2]}, indent=None)
    assert (tmp_path / "packed.json").read_bytes() == b'{"n":[1,2]}\n'
    with pytest.raises(ValueError):
        cli.write(tmp_path / "bad.json", {"n": float("nan")})


def test_the_tuned_settings_are_used_once_tuning_has_run(tmp_path):
    assert cli.chosen_settings(tmp_path) == SETTINGS
    (tmp_path / "tuning.json").write_text(json.dumps({"best": {"max_iter": 7}}), encoding="utf-8")
    assert cli.chosen_settings(tmp_path) == {"max_iter": 7}


def test_export_joins_the_four_result_files(tmp_path, capsys):
    results, report = tmp_path / "results", tmp_path / "page" / "report.json"
    results.mkdir()
    for name in ("cleaning", "tuning", "backtest"):
        (results / f"{name}.json").write_text(json.dumps({"is": name}), encoding="utf-8")
    assert main(["--results", str(results), "export", str(report)]) == 2
    assert "products.json" in capsys.readouterr().err
    assert not report.exists()

    (results / "products.json").write_text(json.dumps({"is": "products"}), encoding="utf-8")
    assert main(["--results", str(results), "export", str(report)]) == 0
    names = ("cleaning", "tuning", "backtest", "products")
    assert json.loads(report.read_text(encoding="utf-8")) == {name: {"is": name} for name in names}


def test_prepare_cleans_the_download_and_reports_each_rule(tmp_path, monkeypatch, capsys):
    day = pd.Timestamp("2010-03-02 10:00")
    lines = [
        ("500001", "22423", "CAKE STAND", 5, day, 2.0, 1.0, "France", 1),
        ("500002", "22423", "CAKE STAND", 200, day, 1.5, 2.0, "France", 1),
        ("500003", "POST", "POSTAGE", 1, day, 18.0, 1.0, "France", 1),
    ]
    asked = []
    monkeypatch.setattr(data, "download", asked.append)
    monkeypatch.setattr(
        data, "read_workbook", lambda path: pd.DataFrame(lines, columns=[*data.COLUMNS, "sheet"])
    )
    stored, results = tmp_path / "data", tmp_path / "results"
    assert main(["--data", str(stored), "--results", str(results), "prepare"]) == 0

    assert asked == [stored / "online_retail_ii.zip"]
    printed = capsys.readouterr().out.splitlines()
    assert "Not a product: 1 rows, 1 units" in printed
    assert "Bulk orders: 1 rows, 200 units" in printed
    assert len(printed) == 7
    assert load_panel(stored).units.tolist() == [[5]]
    assert load_panel(stored, "weekly-with-bulk.csv.gz").units.tolist() == [[205]]
    assert json.loads((results / "cleaning.json").read_text(encoding="utf-8"))["rows_kept"] == 1


def test_tune_saves_the_best_settings_for_the_next_commands(panel, steady, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(backtest, "OPTIONS", [{"max_iter": 50}, {}])
    stored, results = store(panel, tmp_path / "data"), tmp_path / "results"
    assert main(["--data", str(stored), "--results", str(results), "tune"]) == 0
    saved = json.loads((results / "tuning.json").read_text(encoding="utf-8"))
    assert saved["weeks"] == list(backtest.TUNING_WEEKS)
    assert len(saved["tried"]) == 2
    # The stand-in model ignores its settings, so the options tie and the first one is kept.
    assert saved["best"] == SETTINGS | {"max_iter": 50} == cli.chosen_settings(results)
    assert capsys.readouterr().out.startswith("Best settings:")


def test_backtest_saves_the_scores_and_every_forecast(panel, steady, tmp_path, capsys):
    stored, results = store(panel, tmp_path / "data"), tmp_path / "results"
    assert main(["--data", str(stored), "--results", str(results), "backtest"]) == 0
    report = json.loads((results / "backtest.json").read_text(encoding="utf-8"))
    page_text = (results / "products.json").read_text(encoding="utf-8")
    page = json.loads(page_text)

    assert list(report) == ["test_weeks", "tuning_weeks", "one_week", "four_weeks", "with_bulk", "price"]
    assert report["test_weeks"] == list(backtest.TEST_WEEKS)
    assert (report["one_week"]["weeks"], report["one_week"]["products"]) == (26, 59)
    assert report["with_bulk"]["products"] == 60
    # The page data comes from the one-week replay, packed on a single line.
    assert sum(len(product["week"]) for product in page["products"]) == report["one_week"]["forecasts"]
    assert page_text.count("\n") == 1
    # Repeating the last week is a worse guess four weeks ahead than one week ahead.
    one, four = (report[key]["scores"]["last_week"]["wape"] for key in ("one_week", "four_weeks"))
    assert four[1] > one[2]
    assert report["price"]["can_advise"] is False

    printed = capsys.readouterr().out.splitlines()
    assert printed[:2] == ["One week ahead done", "Four weeks ahead done"]
    verdict = report["one_week"]["versus"]["last_year"]
    wanted = (
        f"Against last_year: {verdict['pinball']['verdict']} on pinball, {verdict['wape']['verdict']} on WAPE"
    )
    assert printed[-1] == wanted
