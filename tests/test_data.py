import hashlib

import pandas as pd
import pytest

from demand import data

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
