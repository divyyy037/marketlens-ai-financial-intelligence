from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from marketlens.api import main
from marketlens.api.research import retrieve

company = {
    "ticker": "EX",
    "name": "Example",
    "history": [
        {"fy": 2024, "fp": "Q1", "period": "2024-03-31", "adsh": "a", "revenue": 1e6},
        {"fy": 2025, "fp": "Q1", "period": "2025-03-31", "adsh": "b", "net_income": -2e6},
    ],
}


def test_fiscal_filter_excludes_later_information():
    context, refs = retrieve(company, "Q1 FY2024", [], [])
    assert len(refs) == 1 and "SEC a" in refs[0]
    assert context["quarterly results"][0]["revenue"] == "USD 1.00 million"
    assert "net_income" not in context["quarterly results"][0]


def test_sources_and_stale_forecasts():
    context, refs = retrieve(
        company, "why", [{"ticker": "EX", "adsh": "a"}], [{"tickers": ["EX"], "rumour": True}]
    )
    assert len(refs) == 2
    assert "Next quarter estimate only" not in context and "Headlines only" not in context


def test_endpoint(monkeypatch):
    client = TestClient(main.app)
    monkeypatch.setattr(
        main, "financial_health", lambda: JSONResponse({"intelligence": {"rows": [company]}})
    )
    monkeypatch.setattr(main, "news", lambda: JSONResponse({"articles": []}))
    monkeypatch.setattr(main, "explain", lambda q, facts: facts[0]["company"])
    monkeypatch.setattr(
        main.database, "fetch_rows", lambda *args: [{"date": "2025-05-01", "adj_close": 42}]
    )
    query = {"tickers": ["EX"], "question": "What is its share price?"}
    response = client.post("/api/v1/research", json=query).json()
    assert response["answer"] == "Example"
    assert "2025-05-01" in response["sources"][-1]
    assert client.post("/api/v1/research", json={**query, "tickers": ["OTHER"]}).status_code == 404

    def offline(*args):
        raise TimeoutError

    monkeypatch.setattr(main, "explain", offline)
    assert client.post("/api/v1/research", json=query).status_code == 503


def test_current_ratio_uses_latest_and_correct_units():
    from marketlens.api.research import explain

    sample = dict(
        company,
        history=[
            dict(company["history"][0], current_ratio=0.89),
            dict(company["history"][1], current_ratio=1.0232),
        ],
    )
    question = "Can it cover short-term bills?"
    facts, refs = retrieve(sample, question, [], [])
    reply = explain(question, [facts])
    assert len(refs) == 1 and "SEC b" in refs[0]
    assert "$1.02 in short-term assets" in reply and "0.89" not in reply


def test_operating_costs_use_matching_quarter_and_no_ai(monkeypatch):
    client = TestClient(main.app)
    report = {
        "intelligence": {"rows": [company]},
        "quarterly": [
            dict(
                company["history"][-1],
                ticker="EX",
                revenue=115844000000,
                gross_profit=86676000000,
                operating_income=77520000000,
            )
        ],
    }
    monkeypatch.setattr(main, "financial_health", lambda: JSONResponse(report))

    def ask(q):
        return client.post("/api/v1/research", json={"tickers": ["EX"], "question": q}).json()

    for query in ["1 month operational cost", "monthly operating expenses", "OPEX per month"]:
        reply = ask(query)
        assert reply["calculated"] and "SEC b" in reply["sources"][0]
        assert "3,052.00 million" in reply["answer"]
        assert "12,774.67 million" in reply["answer"]
    assert "Individual months" in ask("operating costs in March")["answer"]
    assert "9,156.00 million" in ask("operating expenses Q1 FY2025")["answer"]
    report["quarterly"][0]["adsh"] = "wrong"
    assert "missing" in ask("monthly operating costs")["answer"]
