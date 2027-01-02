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


def test_direct_sync(monkeypatch):
    import sys
    from datetime import date
    from decimal import Decimal
    from unittest.mock import MagicMock

    from marketlens.pipeline.load_financial_gold import read_databricks

    sdk = MagicMock()
    monkeypatch.setitem(sys.modules, "databricks", sdk)
    cursor = sdk.sql.connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
    fields = list(reversed(TYPES))
    cursor.description = [(key,) for key in fields]
    values = {
        "ticker": "AAPL",
        "adsh": "0000320193-26-000006",
        "qtrs": 1,
        "period": date(2025, 12, 31),
        "filed": date(2026, 1, 30),
        "revenue": Decimal("100.01"),
    }
    record = tuple(values.get(k) for k in fields)
    cursor.fetchall.return_value = [record]
    config = {
        "DATABRICKS_SERVER_HOSTNAME": "demo.cloud.databricks.com",
        "DATABRICKS_HTTP_PATH": "/sql/1.0/warehouses/1234",
    }
    result = read_databricks(config)
    assert result[0]["revenue"] == Decimal("100.01")
    assert result[0]["roe_pct"] is None
    assert result[0]["period"] == values["period"]
    assert sdk.sql.connect.call_args.kwargs["auth_type"] == "databricks-oauth"
    cursor.fetchall.return_value = [record, record]
    with pytest.raises(ValueError, match="Duplicate"):
        read_databricks(config)
