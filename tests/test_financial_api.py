"""Exercise the API without requiring a running MySQL server."""

from datetime import date
from unittest.mock import Mock

import pytest

pytest.importorskip("httpx")
pytest.importorskip("mysql.connector")
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from marketlens.api import database, main


@pytest.fixture
def api(monkeypatch):
    fetch = Mock(return_value=[])
    monkeypatch.setattr(database, "fetch_rows", fetch)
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
    fetch.return_value = [
        {
            "ticker": "AAPL",
            "period": day,
            "internal": "private",
            "fy": 2026,
            "fp": "Q3",
            "filed": day,
            "adsh": "example",
            "revenue": 100,
            "net_income": 10,
            "net_margin_pct": 10,
            "operating_margin_pct": None,
            "gross_margin_pct": None,
            "roa_pct": None,
            "roe_pct": None,
            "revenue_growth_yoy_pct": None,
            "net_income_growth_yoy_pct": None,
            "current_assets": 30,
            "current_liabilities": 20,
            "current_ratio": 1.5,
            "long_term_debt_to_equity": None,
            "operating_cash_flow": 12,
            "capex": 2,
            "free_cash_flow": 10,
            "fcf_source": "reported_inputs",
            "company_count": 1,
            "margin_rank": 1,
            "roa_rank": None,
            "roe_rank": None,
            "working_capital": 10,
            "fcf_margin_pct": 10,
            "fcf_status": "Positive",
        }
    ]
    response = client.get("/api/v1/" + path)
    assert response.status_code == 200
    assert response.json()[0]["period"] == "2026-06-30"
    assert "internal" not in response.json()[0]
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


def test_invalid_database_response(api):
    from fastapi.exceptions import ResponseValidationError

    client, fetch = api
    fetch.return_value = [{"ticker": "AAPL", "period": "bad-date"}]
    with pytest.raises(ResponseValidationError):
        client.get("/api/v1/companies")


def test_database_error_is_sanitized(monkeypatch):
    monkeypatch.setattr(database, "connect", Mock(side_effect=database.Error("private details")))
    with TestClient(main.app) as client:
        for path in ["/health/db", "/api/v1/companies"]:
            response = client.get(path)
            assert response.status_code == 503
            assert response.json() == {"detail": "Financial database unavailable"}
        assert client.get("/health").status_code == 200


def test_documented_responses(api):
    client, _ = api
    paths = client.get("/openapi.json").json()["paths"]
    responses = paths["/api/v1/financials/{ticker}"]["get"]["responses"]
    assert {"200", "404", "422", "503"} <= responses.keys()
    schema = responses["200"]["content"]["application/json"]["schema"]
    assert schema["items"]["$ref"].endswith("/Financials")


def test_missing_returns(api):
    client, fetch = api
    fetch.return_value = [
        {
            "ticker": "MSFT",
            "period": day,
            "company_count": 2,
            "margin_rank": 1,
            "net_margin_pct": 47.32,
            "roa_pct": None,
            "roe_pct": None,
            "roa_rank": None,
            "roe_rank": None,
        }
    ]
    row = client.get("/api/v1/rankings").json()[0]
    assert row["roa_pct"] is None and row["roe_rank"] is None


def test_health_checks(api):
    client, fetch = api
    assert client.get("/health").json() == {"status": "healthy", "service": "marketlens-api"}
    fetch.assert_not_called()
    fetch.return_value = [{"companies": 10}]
    assert client.get("/health/db").json() == {"database": "connected", "companies": 10}
    assert "vw_latest_financials" in fetch.call_args.args[0]


def test_combined_cashflow_filters(api):
    client, fetch = api
    response = client.get("/api/v1/cashflow?period=2026-06-30&status=negative")
    assert response.status_code == 200
    assert fetch.call_args.args[1] == (day, day, "Negative", "Negative")
