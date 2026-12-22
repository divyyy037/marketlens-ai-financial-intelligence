import csv

import pytest

from marketlens.pipeline.load_financial_gold import TYPES, read_export


def test_preview_is_rejected(tmp_path):
    path = tmp_path / "preview.csv"
    path.write_text("ticker,fy,fp\nAAPL,2026,Q1\n")
    with pytest.raises(ValueError, match="full 40-column"):
        read_export(path)


def test_export_preserves_keys_and_nulls(tmp_path):
    path = tmp_path / "gold.csv"
    row = {
        "ticker": "AAPL",
        "adsh": "0000320193-26-000006",
        "qtrs": 1,
        "period": "2025-12-31",
        "filed": "2026-01-30",
        "roa_pct": "null",
        "net_income": "0",
    }
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(TYPES))
        writer.writeheader()
        writer.writerow(row)
    (record,) = read_export(path)
    assert record["adsh"] == row["adsh"]
    assert record["roa_pct"] is None and record["net_income"] == 0
    with path.open("a", newline="") as stream:
        csv.DictWriter(stream, fieldnames=list(TYPES)).writerow(row)
    with pytest.raises(ValueError, match="Duplicate"):
        read_export(path)
