import warnings

import pytest

from demand.panel import features


@pytest.mark.parametrize(("ahead", "seen"), [(6, 51), (8, 49), (8, 51), (5, 52), (8, 52)])
def test_no_shop_season_without_the_week_a_year_before_the_last_one_seen(panel, ahead, seen):
    """Far ahead, the week to forecast can be a year old before the last week seen is."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        table = features(panel.first(seen), ahead)
    assert table["last_year"].notna().all()
    assert table["shop_season"].isna().all()
