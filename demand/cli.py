"""The command line. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import argparse
import json
import sys
from pathlib import Path

from . import backtest, data
from .model import SETTINGS, QuantileModel, save_model
from .panel import load_panel
from .price import price_study


def write(path: Path, content: dict, indent: int | None = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    separators = None if indent else (",", ":")
    text = json.dumps(content, indent=indent, separators=separators, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def prepare(args: argparse.Namespace) -> None:
    zipped = args.data / "online_retail_ii.zip"
    data.download(zipped)
    for rule in data.save_tables(data.read_workbook(zipped), args.data, args.results / "cleaning.json"):
        print(f"{rule.name}: {rule.rows:,} rows, {rule.units:,} units")


def chosen_settings(results: Path) -> dict:
    """The settings picked on the tuning weeks, or the defaults when tuning has not been run."""
    path = results / "tuning.json"
    return json.loads(path.read_text(encoding="utf-8"))["best"] if path.exists() else dict(SETTINGS)


def tune(args: argparse.Namespace) -> None:
    result = backtest.tune(load_panel(args.data))
    write(args.results / "tuning.json", result)
    print("Best settings:", result["best"])


def run_backtest(args: argparse.Namespace) -> None:
    panel = load_panel(args.data)
    settings = chosen_settings(args.results)
    next_week = backtest.replay(panel, backtest.TEST_WEEKS, settings=settings)
    print("One week ahead done", flush=True)
    four_weeks = backtest.summary(panel, backtest.replay(panel, backtest.TEST_WEEKS, 4, settings))
    print("Four weeks ahead done", flush=True)
    bulk_panel = load_panel(args.data, "weekly-with-bulk.csv.gz")
    with_bulk = backtest.summary(
        bulk_panel, backtest.replay(bulk_panel, backtest.TEST_WEEKS, settings=settings)
    )
    report = {
        "test_weeks": backtest.TEST_WEEKS,
        "tuning_weeks": backtest.TUNING_WEEKS,
        "one_week": backtest.summary(panel, next_week),
        "four_weeks": four_weeks,
        "with_bulk": with_bulk,
        "price": price_study(panel),
    }
    write(args.results / "backtest.json", report)
    write(args.results / "products.json", backtest.product_history(panel, next_week), indent=None)
    for rival, result in report["one_week"]["versus"].items():
        print(
            f"Against {rival}: {result['pinball']['verdict']} on pinball, {result['wape']['verdict']} on WAPE"
        )


def train(args: argparse.Namespace) -> None:
    panel = load_panel(args.data)
    model = QuantileModel(args.ahead, chosen_settings(args.results)).fit(panel)
    card = save_model(model, args.model, data.SHA256, panel.weeks[-1])
    print(f"Saved version {card['version']}, trained to the week of {card['trained_to']}")


def export(args: argparse.Namespace) -> None:
    names = ("cleaning", "tuning", "backtest", "products")
    parts = {name: json.loads((args.results / f"{name}.json").read_text(encoding="utf-8")) for name in names}
    write(args.file, parts, indent=None)


def serve(args: argparse.Namespace) -> None:
    import uvicorn

    from .api import create_app

    uvicorn.run(create_app(args.data, args.model), host="127.0.0.1", port=args.port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="demand", description="Forecast weekly demand and choose stock.")
    parser.add_argument("--data", default="data", type=Path, help="folder for downloaded and cleaned data")
    parser.add_argument("--results", default="results", type=Path, help="folder for measured results")
    parser.add_argument("--model", default="model", type=Path, help="folder for the trained model")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="download, check and clean the data").set_defaults(run=prepare)
    commands.add_parser("tune", help="compare settings on the tuning weeks").set_defaults(run=tune)
    commands.add_parser("backtest", help="score the held-out weeks").set_defaults(run=run_backtest)
    training = commands.add_parser("train", help="train on every week and save the model")
    training.add_argument("--ahead", type=int, default=1, choices=range(1, 9), help="weeks ahead to forecast")
    training.set_defaults(run=train)
    exporting = commands.add_parser("export", help="join the results into one file for the page")
    exporting.add_argument("file", type=Path)
    exporting.set_defaults(run=export)
    serving = commands.add_parser("serve", help="start the forecast service on this computer")
    serving.add_argument("--port", type=int, default=8000)
    serving.set_defaults(run=serve)
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
