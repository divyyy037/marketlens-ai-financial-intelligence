import json
from pathlib import Path
from runpy import run_path
from unittest.mock import Mock

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
fetch = run_path(str(SCRIPTS / "refresh_prices.py"))["fetch_quotes"]
snapshot = run_path(str(SCRIPTS / "collect_history.py"))["company_snapshot"]


def quotes():
    return pd.DataFrame(
        {
            "ticker": "ABC",
            "date": pd.date_range("2025-01-01", periods=13).strftime("%Y-%m-%d"),
            "open": 10,
            "high": 11,
            "low": 8,
            "close": 10,
            "adj_close": 10,
            "volume": 100,
            "dividends": 0,
            "stock_splits": 0,
        }
    )


def raw(df):
    return df.drop(columns="ticker").set_index("date")


def test_window_and_correction():
    data = quotes()
    old = data.iloc[:12].copy()
    old.loc[11, "volume"] = 1
    download = Mock(return_value=raw(data.iloc[2:]))
    result = fetch("ABC", old, "2025-01-14", download=download)
    download.assert_called_once_with("ABC", "2025-01-03", "2025-01-14")
    pd.testing.assert_frame_equal(result, data)
    with pytest.raises(ValueError, match="omitted"):
        fetch("ABC", old, "2025-01-14", download=Mock(return_value=raw(data.iloc[3:])))


@pytest.mark.parametrize("column", ["dividends", "stock_splits", "adj_close"])
def test_adjustment_rebuild(column):
    data = quotes()
    updated = data.copy()
    updated.loc[10, column] = 2
    download = Mock(side_effect=[raw(updated.iloc[2:]), raw(updated)])
    result = fetch("ABC", data.iloc[:12], "2025-01-14", download=download)
    assert download.call_args.args[1] == "2016-01-01"
    pd.testing.assert_frame_equal(result, updated)


def facts(*keys):
    return json.dumps(
        {
            "cik": 1,
            "facts": {
                "us-gaap": {
                    "Assets": {"units": {"USD": [{"accn": k, "form": "10-Q"} for k in keys]}}
                }
            },
        }
    ).encode()


def test_sec_related_and_pending(tmp_path):
    path = tmp_path / "CIK1.json"
    path.write_bytes(facts("a"))
    client = Mock()
    client.get_json.return_value = {
        "cik": 1,
        "filings": {"recent": {"form": ["10-Q"], "accessionNumber": ["b"]}},
    }
    snapshot(client, path, 1, True, related={"b"})
    client.get_bytes.assert_not_called()
    client.get_bytes.return_value = facts("a")
    with pytest.raises(ValueError, match="missing recent"):
        snapshot(client, path, 1, True)
    assert path.read_bytes() == facts("a")
    client.get_bytes.return_value = facts("a", "b")
    snapshot(client, path, 1, True)
    assert path.read_bytes() == facts("a", "b")
