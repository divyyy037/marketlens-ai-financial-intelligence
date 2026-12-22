"""Exercise the API without requiring a running MySQL server."""

from datetime import date
from unittest.mock import Mock

import pytest

pytest.importorskip("httpx")
pytest.importorskip("mysql.connector")
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from marketlens.api import main


@pytest.fixture
def api(monkeypatch):
    fetch = Mock(return_value=[{"ticker": "AAPL", "period": date(2026, 6, 30)}])
    monkeypatch.setattr(main, "fetch_rows", fetch)
    with TestClient(main.app) as client:
        yield client, fetch


day = date(2026, 6, 30)


@pytest.mark.parametrize(
    "path,view,params",
    [
        ("financials", "vw_latest_financials", ()),
        ("financials/aapl", "vw_quarterly_financials", ("AAPL",)),
        ("rankings?period=2026-06-30", "vw_profitability_rankings", (day, day)),
        ("liquidity", "vw_liquidity_analysis", (None, None)),
        ("cashflow?status=positive", "vw_cashflow_analysis", (None, None, "Positive", "Positive")),
    ],
)
def test_view_and_parameters(api, path, view, params):
    client, fetch = api
    response = client.get("/api/v1/" + path)
    assert response.status_code == 200
    assert response.json() == [{"ticker": "AAPL", "period": "2026-06-30"}]
    sql, *args = fetch.call_args.args
    assert view in sql
    assert (args[0] if args else ()) == params


@pytest.mark.parametrize("path", ["rankings?period=bad", "cashflow?status=bad", "financials/A%20B"])
def test_invalid_input(api, path):
    client, fetch = api
    assert client.get("/api/v1/" + path).status_code == 422
    fetch.assert_not_called()


def test_no_data(api):
    client, fetch = api
    fetch.return_value = []
    assert client.get("/api/v1/financials/UNKNOWN").status_code == 404
    assert client.get("/api/v1/rankings?period=1990-01-01").json() == []
