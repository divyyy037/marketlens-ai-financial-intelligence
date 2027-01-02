import csv
from unittest.mock import MagicMock

import pytest

from marketlens.pipeline.load_price_gold import COLUMNS, TICKERS, load, read_export


@pytest.fixture
def snapshot(tmp_path):
    path = tmp_path / "prices.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for symbol in sorted(TICKERS):
            writer.writerow([symbol, "2026-01-02", 1, 2, 1, 2, 2, 100, 0, 0] + ["null"] * 6)
    return path


def test_warmup_and_incomplete_export(snapshot):
    assert read_export(snapshot, 1)[0][-6:] == (None,) * 6
    with pytest.raises(ValueError, match="matching trading dates"):
        read_export(snapshot)


@pytest.mark.parametrize("old,new", [("100", "-1"), ("100", "nan"), ("null", "0")])
def test_invalid_values(snapshot, old, new):
    snapshot.write_text(snapshot.read_text().replace(old, new, 1))
    with pytest.raises(ValueError, match="CSV line 2"):
        read_export(snapshot, 1)


def test_duplicate(snapshot):
    snapshot.write_text(snapshot.read_text() + snapshot.read_text().splitlines()[1] + "\n")
    with pytest.raises(ValueError, match="Duplicate"):
        read_export(snapshot, 1)


def test_rollback_on_wrong_totals(snapshot):
    db = MagicMock()
    db.cursor.return_value.__enter__.return_value.fetchone.return_value = (11, 10)
    with pytest.raises(ValueError, match="Unexpected MySQL"):
        load(db, read_export(snapshot, 1))
    db.rollback.assert_called_once()
    db.commit.assert_not_called()
