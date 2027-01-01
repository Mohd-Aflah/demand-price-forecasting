import hashlib
import json
import zipfile
from datetime import datetime

import pandas as pd
import pytest

from demand import data
from demand.panel import load_panel

DAY = "2010-03-02 10:00"
LATER_WEEK = "2010-03-10 10:00"


def line(invoice="500001", code="22423", quantity=5, date=DAY, price=2.0, customer=1.0, sheet=1):
    return (invoice, code, "CAKE STAND", quantity, pd.Timestamp(date), price, customer, "France", sheet)


def cleaned(*lines, **options):
    return data.clean(pd.DataFrame(lines, columns=[*data.COLUMNS, "sheet"]), **options)


def removed(ledger):
    return {rule.name: (rule.rows, rule.units) for rule in ledger if rule.rows or rule.units}


@pytest.mark.parametrize(
    ("bad", "rule"),
    [
        (line(date="2010-12-03", sheet=2), "Repeated days"),
        (line(code="POST"), "Not a product"),
        (line(price=0), "Stock corrections"),
        (line(quantity=-5), "Stock corrections"),
        (line(date="2011-12-06", sheet=2), "Part weeks"),
        (line(date="2009-12-02"), "Part weeks"),
        (line(invoice="500009", quantity=145), "Bulk orders"),
    ],
)
def test_each_rule_removes_its_row_and_nothing_else(bad, rule):
    rows, ledger = cleaned(line(), bad)
    assert len(rows) == 1
    assert removed(ledger) == {rule: (1, bad[3])}


def test_a_gross_is_the_most_an_everyday_order_can_be():
    assert len(cleaned(line(quantity=144))[0]) == 1
    split = [line(quantity=100), line(quantity=100)]
    assert len(cleaned(*split)[0]) == 0
    assert len(cleaned(*split, keep_bulk=True)[0]) == 2


def test_same_week_cancellation_reduces_the_sale():
    rows, ledger = cleaned(line(quantity=8), line(invoice="C500002", quantity=-3))
    assert rows["quantity"].tolist() == [5]
    assert removed(ledger)["Sales cancelled the same week"] == (0, 3)


def test_later_return_does_not_rewrite_the_past():
    rows, _ = cleaned(line(quantity=8), line(invoice="C500002", quantity=-8, date=LATER_WEEK))
    assert rows["quantity"].tolist() == [8]


def test_cancellation_never_takes_more_than_was_sold_or_from_someone_else():
    rows, _ = cleaned(line(quantity=4), line(customer=2.0, quantity=6), line(invoice="C5", quantity=-9))
    assert rows["quantity"].tolist() == [6]


def test_code_case_is_ignored():
    rows, _ = cleaned(line(code="85123a"), line(code="85123A "))
    assert rows["code"].unique().tolist() == ["85123A"]


def test_usual_price_ignores_trade_discounts_and_orders_without_an_account():
    rows, _ = cleaned(
        line(price=2.95),
        line(price=2.95),
        line(price=2.55, quantity=100),
        *[line(price=5.91, customer=None)] * 3,
    )
    week = data.weekly_table(rows).iloc[0]
    assert week["usual_price"] == pytest.approx(2.95)
    assert week["average_price"] == pytest.approx((2.95 * 10 + 255 + 5.91 * 15) / 125)


def test_changed_download_is_refused(tmp_path, monkeypatch):
    path = tmp_path / "file.zip"
    path.write_bytes(b"not the data")
    with pytest.raises(ValueError, match="not the expected version"):
        data.download(path)
    monkeypatch.setattr(data, "SHA256", hashlib.sha256(b"not the data").hexdigest())
    data.download(path)


@pytest.mark.parametrize(
    ("date", "sheet", "kept"),
    [
        ("2009-12-06 23:59", 1, 0),
        ("2009-12-07 00:00", 1, 1),
        ("2011-12-04 23:59", 2, 1),
        ("2011-12-05 00:00", 2, 0),
        ("2010-12-09 23:59", 1, 1),
        ("2010-12-09 23:59", 2, 0),
        ("2010-12-10 00:00", 2, 1),
    ],
)
def test_the_first_and_last_moments_that_are_kept(date, sheet, kept):
    rows, _ = cleaned(line(date=date, sheet=sheet))
    assert len(rows) == kept


@pytest.mark.parametrize(
    ("code", "kept"),
    [("15056BL", 1), ("22423 ", 1), ("DCGS0076", 0), ("2242", 0), ("224234", 0), ("22423ABC", 0), ("M", 0)],
)
def test_a_product_code_is_five_digits_and_up_to_two_letters(code, kept):
    rows, _ = cleaned(line(code=code))
    assert len(rows) == kept


def test_a_cancellation_comes_off_the_latest_sale_of_the_week_first():
    rows, ledger = cleaned(
        line(quantity=5, date="2010-03-01 09:00"),
        line(quantity=3, date="2010-03-03 09:00"),
        line(invoice="C500002", quantity=-6, date="2010-03-04 09:00"),
    )
    assert rows[["date", "quantity"]].to_numpy().tolist() == [[pd.Timestamp("2010-03-01 09:00"), 2]]
    assert removed(ledger)["Sales cancelled the same week"] == (1, 6)


def test_the_week_of_a_cancellation_runs_from_monday_to_sunday():
    rows, _ = cleaned(
        line(quantity=5, date="2010-03-07 23:59"),
        line(invoice="C500002", quantity=-5, date="2010-03-08 00:00"),
    )
    assert rows["quantity"].tolist() == [5]
    rows, _ = cleaned(
        line(quantity=5, date="2010-03-01 00:00"),
        line(invoice="C500002", quantity=-5, date="2010-03-07 23:59"),
    )
    assert len(rows) == 0


def test_a_cancellation_without_a_customer_number_matches_no_sale():
    rows, ledger = cleaned(line(customer=None), line(invoice="C500002", quantity=-5, customer=None))
    assert rows["quantity"].tolist() == [5]
    assert removed(ledger) == {"Cancellation lines": (1, -5)}


def test_a_tie_for_the_usual_price_goes_to_the_higher_price():
    rows, _ = cleaned(line(price=2.0), line(price=3.0), line(code="22424", price=2.5, customer=None))
    table = data.weekly_table(rows).set_index("code")
    assert table.loc["22423", "usual_price"] == 3.0
    # Nobody with an account bought the second product, so it has an average price and no usual price.
    assert pd.isna(table.loc["22424", "usual_price"])
    assert table.loc["22424", "average_price"] == 2.5


def described(name, code="22423"):
    return (*line(code=code)[:2], name, *line()[3:])


def test_the_name_is_the_description_used_most_with_spaces_tidied():
    rows, _ = cleaned(
        described("CAKE  STAND "),
        described("CAKE STAND"),
        described("WRONG NAME"),
        described(None, code="22424"),
        described("A", code="22425"),
        described("B", code="22425"),
    )
    assert data.product_names(rows).to_dict() == {"22423": "CAKE STAND", "22425": "B"}


def everything() -> pd.DataFrame:
    """One line for every rule, and two sales that stay."""
    lines = [
        line(),
        line(invoice="500002", quantity=200),
        line(code="POST"),
        line(price=0),
        line(date="2009-12-02"),
        line(date="2010-12-03", sheet=2),
        line(code="85123A", quantity=8),
        line(invoice="C500003", code="85123A", quantity=-3),
    ]
    return pd.DataFrame(lines, columns=[*data.COLUMNS, "sheet"])


def test_the_ledger_accounts_for_every_row_and_every_unit(tmp_path):
    raw = everything()
    ledger = data.save_tables(raw, tmp_path / "data", tmp_path / "results" / "cleaning.json")
    record = json.loads((tmp_path / "results" / "cleaning.json").read_text(encoding="utf-8"))
    assert [rule["name"] for rule in record["rules"]] == [rule.name for rule in ledger]
    assert (record["rows_read"], record["rows_kept"], record["units_kept"]) == (8, 2, 10)
    assert record["rows_read"] == record["rows_kept"] + sum(rule["rows"] for rule in record["rules"])
    assert record["units_kept"] == raw["quantity"].sum() - sum(rule["units"] for rule in record["rules"])


def test_saved_tables_can_be_read_back_with_and_without_bulk_orders(tmp_path):
    data.save_tables(everything(), tmp_path, tmp_path / "cleaning.json")
    everyday, with_bulk = load_panel(tmp_path), load_panel(tmp_path, "weekly-with-bulk.csv.gz")
    assert everyday.codes.tolist() == with_bulk.codes.tolist() == ["22423", "85123A"]
    assert everyday.names.tolist() == ["CAKE STAND", "CAKE STAND"]
    assert [str(day.date()) for day in everyday.weeks] == ["2010-03-01"]
    assert everyday.units.tolist() == [[5], [5]]
    assert with_bulk.units.tolist() == [[205], [5]]


def test_both_yearly_sheets_are_read_and_numbered(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    head = [
        "Invoice",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "Price",
        "Customer ID",
        "Country",
    ]
    first = [500001, 22423, "CAKE STAND", 5, datetime(2010, 3, 2, 10), 2.0, 13085, "France"]
    second = ["C500002", "85123A", "HEART", -1, datetime(2011, 3, 2, 10), 2.95, None, "Spain"]
    for sheet, row in ((book.active, first), (book.create_sheet(), second)):
        sheet.append(head)
        sheet.append(row)
    book.save(tmp_path / data.WORKBOOK)
    with zipfile.ZipFile(tmp_path / "file.zip", "w") as archive:
        archive.write(tmp_path / data.WORKBOOK, data.WORKBOOK)

    raw = data.read_workbook(tmp_path / "file.zip")
    assert raw.columns.tolist() == [*data.COLUMNS, "sheet"]
    assert raw[["quantity", "sheet"]].to_numpy().tolist() == [[5, 1], [-1, 2]]
    # Excel holds the first invoice and code as numbers. Cleaning reads them as text.
    rows, ledger = data.clean(raw)
    assert rows[["invoice", "code", "quantity"]].to_numpy().tolist() == [["500001", "22423", 5]]
    assert removed(ledger) == {"Cancellation lines": (1, -1)}


class Answer:
    """Stands in for the web server, so no test needs the network."""

    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def read(self, limit):
        return self.content[:limit]


def test_the_file_is_fetched_once_and_then_checked(tmp_path, monkeypatch):
    asked = []

    def fetch(address, timeout):
        asked.append(address)
        return Answer(b"the data")

    monkeypatch.setattr(data.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(data, "SHA256", hashlib.sha256(b"the data").hexdigest())
    path = tmp_path / "new folder" / "file.zip"
    data.download(path)
    data.download(path)
    assert path.read_bytes() == b"the data"
    assert asked == [data.SOURCE]


def test_a_download_that_is_far_too_large_is_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "MAX_BYTES", 10)
    monkeypatch.setattr(data.urllib.request, "urlopen", lambda address, timeout: Answer(b"x" * 11))
    with pytest.raises(ValueError, match="far larger than expected"):
        data.download(tmp_path / "file.zip")
    assert not (tmp_path / "file.zip").exists()

    monkeypatch.setattr(data.urllib.request, "urlopen", lambda address, timeout: Answer(b"x" * 10))
    with pytest.raises(ValueError, match="not the expected version"):
        data.download(tmp_path / "file.zip")
    assert (tmp_path / "file.zip").read_bytes() == b"x" * 10
