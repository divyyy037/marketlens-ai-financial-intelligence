from fastapi.testclient import TestClient

from marketlens.api import database
from marketlens.api.main import app

client = TestClient(app)


def test_price_routes(monkeypatch):
    def fetch(sql, params=()):
        if "vw_latest_prices" in sql:
            return [{"ticker": "AAPL"}]
        assert params == ("AAPL", 2)
        return [{"date": "2026-02-01"}, {"date": "2026-01-01"}]

    monkeypatch.setattr(database, "fetch_rows", fetch)
    assert client.get("/api/v1/prices").json() == [{"ticker": "AAPL"}]
    for path in ("aapl?sessions=2", "aapl/monthly?months=2"):
        assert client.get("/api/v1/prices/" + path).json()[0]["date"] == "2026-01-01"


def test_price_errors(monkeypatch):
    monkeypatch.setattr(database, "fetch_rows", lambda *args: [])
    assert client.get("/api/v1/prices/UNKNOWN").status_code == 404
    for path in ("AAPL?sessions=5001", "AAPL/monthly?months=0", "bad!"):
        assert client.get("/api/v1/prices/" + path).status_code == 422
