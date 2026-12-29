"""Download, check and clean the sales records. Copyright (c) 2026 Mohammed Aflah. MIT Licence."""

import hashlib
import json
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

SOURCE = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
WORKBOOK = "online_retail_II.xlsx"
MAX_BYTES = 100_000_000
COLUMNS = ["invoice", "code", "description", "quantity", "date", "price", "customer", "country"]

# The two sheets repeat 1 to 9 December 2010. The first sheet covers those days, so the second starts after.
SECOND_SHEET_STARTS = pd.Timestamp("2010-12-10")
FIRST_WEEK = pd.Timestamp("2009-12-07")
LAST_WEEK = pd.Timestamp("2011-11-28")

# One order for more than a gross (144) of a product is a trade deal, not everyday shelf demand.
BULK_UNITS = 144


@dataclass
class Rule:
    """One cleaning step, with the rows and units it took out."""

    name: str
    why: str
    rows: int
    units: int


def file_hash(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(path: Path) -> None:
    """Fetch the UCI file once and refuse it when its bytes differ from the version used here."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SOURCE, timeout=60) as response:
            content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError("The download is far larger than expected, so it was not saved")
        path.write_bytes(content)
    if file_hash(path) != SHA256:
        raise ValueError(f"{path} is not the expected version of the data. Delete it and try again")


def read_workbook(path: Path) -> pd.DataFrame:
    """Both yearly sheets as one table, with the sheet number kept so the repeated days can be dropped."""
    from openpyxl import load_workbook

    frames = []
    with zipfile.ZipFile(path) as archive, archive.open(WORKBOOK) as file:
        book = load_workbook(file, read_only=True)
        for number, sheet in enumerate(book.worksheets, start=1):
            rows = sheet.iter_rows(values_only=True)
            next(rows)
            frames.append(pd.DataFrame(rows, columns=COLUMNS).assign(sheet=number))
    return pd.concat(frames, ignore_index=True)


def monday(dates: pd.Series) -> pd.Series:
    return dates.dt.normalize() - pd.to_timedelta(dates.dt.day_of_week, unit="D")


def net_same_week_cancellations(sales: pd.DataFrame, cancelled: pd.DataFrame) -> pd.DataFrame:
    """Take cancelled units off the same customer's sale of the same product in the same week.

    A later return is left alone. On the day of the forecast nobody knew about it, so using it would let the
    future change the past.
    """
    keys = ["customer", "code", "week"]
    sales = sales.sort_values([*keys, "date"], ascending=[True, True, True, False], kind="stable")
    owed = -cancelled.groupby(keys)["quantity"].sum().rename("owed")
    owed_here = sales.join(owed, on=keys)["owed"].fillna(0)
    before = sales.groupby(keys, dropna=False)["quantity"].cumsum() - sales["quantity"]
    taken = (owed_here - before).clip(lower=0).clip(upper=sales["quantity"])
    return sales.assign(quantity=sales["quantity"] - taken.astype(int))


def clean(raw: pd.DataFrame, keep_bulk: bool = False) -> tuple[pd.DataFrame, list[Rule]]:
    """Everyday sales lines, and a ledger of what every rule removed. Bulk orders can be kept to compare."""
    rows = raw.assign(
        invoice=raw["invoice"].astype(str),
        code=raw["code"].astype(str).str.strip().str.upper(),
        week=monday(raw["date"]),
    )
    ledger: list[Rule] = []

    def drop(mask: pd.Series, name: str, why: str) -> None:
        nonlocal rows
        ledger.append(Rule(name, why, int(mask.sum()), int(rows.loc[mask, "quantity"].sum())))
        rows = rows[~mask]

    drop(
        (rows["sheet"] == 2) & (rows["date"] < SECOND_SHEET_STARTS),
        "Repeated days",
        "The two yearly sheets both contain 1 to 9 December 2010",
    )
    drop(
        ~rows["code"].str.fullmatch(r"\d{5}[A-Z]{0,2}"),
        "Not a product",
        "Postage, bank charges, gift vouchers, samples, tests and manual entries",
    )
    is_cancel = rows["invoice"].str.startswith("C")
    drop(
        ~is_cancel & ((rows["quantity"] <= 0) | (rows["price"] <= 0)),
        "Stock corrections",
        "No price or a negative quantity without a cancellation number: damage, losses, giveaways",
    )
    drop(
        (rows["week"] < FIRST_WEEK) | (rows["week"] > LAST_WEEK),
        "Part weeks",
        "The first week lacks its Monday and the last stops on a Friday",
    )
    is_cancel = rows["invoice"].str.startswith("C")
    cancelled = rows[is_cancel]
    drop(
        is_cancel,
        "Cancellation lines",
        "Read separately. They reduce a sale only when made in the same week",
    )
    before = rows["quantity"].sum()
    rows = net_same_week_cancellations(rows, cancelled)
    emptied = rows["quantity"] == 0
    ledger.append(
        Rule(
            "Sales cancelled the same week",
            "Same customer, product and week. Fully cancelled lines go, others shrink",
            int(emptied.sum()),
            int(before - rows["quantity"].sum()),
        )
    )
    rows = rows[~emptied]
    if keep_bulk:
        return rows, ledger
    order_units = rows.groupby(["invoice", "code"])["quantity"].transform("sum")
    drop(
        order_units > BULK_UNITS,
        "Bulk orders",
        f"One order for more than {BULK_UNITS} units of a product. Treated as a separate trade deal",
    )
    return rows, ledger


def usual_price(rows: pd.DataFrame) -> pd.Series:
    """The price most account customers paid that week. Ties go to the higher price.

    Orders without a customer number pay about double and large orders pay less, so an average price moves
    with who bought, even when the price list did not change. Weeks with no account customer stay empty.
    """
    known = rows[rows["customer"].notna()]
    lines = known.groupby(["code", "week", "price"]).size().rename("lines").reset_index()
    return lines.sort_values(["lines", "price"]).groupby(["code", "week"])["price"].last()


def weekly_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Units, usual price and average price for every product and week that had a sale."""
    grouped = rows.assign(value=rows["quantity"] * rows["price"]).groupby(["code", "week"])
    table = grouped.agg(units=("quantity", "sum"), value=("value", "sum"))
    table["usual_price"] = usual_price(rows)
    table["average_price"] = table["value"] / table["units"]
    return table.drop(columns="value").reset_index()


def product_names(rows: pd.DataFrame) -> pd.Series:
    """The description used most often for each code."""
    text = rows["description"].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    counts = rows.assign(name=text).groupby(["code", "name"]).size().rename("lines").reset_index()
    return counts.sort_values(["lines", "name"]).groupby("code")["name"].last()


def save_tables(raw: pd.DataFrame, folder: Path, ledger_file: Path) -> list[Rule]:
    """Write the weekly tables, with and without bulk orders, and the cleaning ledger."""
    folder.mkdir(parents=True, exist_ok=True)
    rows, ledger = clean(raw)
    packed = {"method": "gzip", "mtime": 0}
    weekly_table(rows).to_csv(folder / "weekly.csv.gz", index=False, compression=packed)
    product_names(rows).to_csv(folder / "products.csv")
    with_bulk = weekly_table(clean(raw, keep_bulk=True)[0])
    with_bulk.to_csv(folder / "weekly-with-bulk.csv.gz", index=False, compression=packed)
    record = {
        "source": SOURCE,
        "sha256": SHA256,
        "rows_read": len(raw),
        "rows_kept": len(rows),
        "units_kept": int(rows["quantity"].sum()),
        "rules": [asdict(rule) for rule in ledger],
    }
    ledger_file.parent.mkdir(parents=True, exist_ok=True)
    ledger_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    return ledger
