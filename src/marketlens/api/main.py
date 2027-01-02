import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from . import database
from .early_warning import unified, warnings_for
from .financial import financial
from .integrated import integrated
from .news_policy import POLICY, source_class, watchlist
from .prices import prices
from .relevance import relevance
from .research import Question, explain, operating_costs, retrieve
from .schemas import DatabaseHealth, ErrorResponse, Health, Home
from .signals import read_news, scenario

app = FastAPI(
    title="MarketLens API",
    description="AI-Powered Financial Intelligence Platform",
    version="0.1.0",
)


@app.get("/", response_model=Home)
def home():
    return {
        "project": "MarketLens",
        "message": "Welcome to MarketLens API",
        "version": "0.1.0",
    }


@app.get("/health", response_model=Health)
def health_check():
    return {
        "status": "healthy",
        "service": "marketlens-api",
    }


@app.get("/health/db", response_model=DatabaseHealth, responses={503: {"model": ErrorResponse}})
def database_health():
    """Check that MySQL can read the latest financials view."""
    rows = database.fetch_rows("SELECT COUNT(*) AS companies FROM vw_latest_financials")
    return {"database": "connected", "companies": rows[0]["companies"]}


app.include_router(financial)
app.include_router(prices)
app.include_router(integrated)

HEALTH_REPORT = Path(__file__).resolve().parents[3] / "data/health/scores.json"


@app.get("/api/v1/financial-health", response_class=JSONResponse)
def financial_health():
    """Latest generated statement scores, component values and fiscal history."""
    if not HEALTH_REPORT.is_file():
        raise HTTPException(503, "Financial health report has not been generated")
    report = json.loads(HEALTH_REPORT.read_text(encoding="utf8"))
    comparison = HEALTH_REPORT.with_name("intelligence.json")
    view = report
    if comparison.is_file():
        expanded = json.loads(comparison.read_text(encoding="utf8"))
        view = unified(report, expanded)
        if not report.get("coverage_notice"):
            report["intelligence"] = {
                k: v for k, v in expanded.items() if k in ("generated", "rows")
            }
            report["outlook"] = view.get("outlook", [])
    report.pop("backtest", None)
    inputs = read_news(HEALTH_REPORT.with_name("news.json"), datetime.now(timezone.utc))
    for row in report.get("outlook", []):
        row["signals"] = scenario(row, inputs)
    if view.get("quarterly"):
        report["warnings"] = warnings_for(view)
    return JSONResponse(report, headers={"Cache-Control": "no-store"})


@app.post("/api/v1/research")
def research(query: Question):
    data = json.loads(financial_health().body)
    companies = {c["ticker"]: c for c in data.get("intelligence", {}).get("rows", [])}
    if any(t not in companies for t in query.tickers):
        raise HTTPException(404, "Company history unavailable")
    costs = operating_costs(query, companies, data.get("quarterly", []))
    if costs is not None:
        return {**costs, "calculated": True}
    try:
        articles = json.loads(news().body)["articles"]
    except HTTPException:
        articles = []
    facts, sources = [], []
    for ticker in dict.fromkeys(query.tickers):
        company = companies.get(ticker)
        if not company or not company.get("history"):
            raise HTTPException(404, "Company history unavailable")
        context, refs = retrieve(company, query.question, data.get("outlook", []), articles)
        if re.search(r"\b(price|prices|share|shares|stock|volatility|trading)\b", query.question, re.IGNORECASE):
            try:
                prices_found = database.fetch_rows(
                    "SELECT date, adj_close, return_1d_pct, return_20d_pct "
                    "FROM vw_latest_prices WHERE ticker=%s", (ticker,)
                )
            except HTTPException:
                prices_found = []
            if prices_found:
                snapshot = {k: str(v) for k, v in prices_found[0].items() if v is not None}
                context["Latest saved share price (USD, not live)"] = snapshot
                refs.append(f"{company['name']} · MarketLens price history · {snapshot['date']}")
        facts.append(context)
        sources.extend(refs)
    if not sources:
        return {"answer": "No filings found for that fiscal period.", "sources": []}
    try:
        reply = explain(query.question, facts)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        raise HTTPException(503, "Local language model unavailable") from exc
    return {"answer": reply, "sources": sources, "records": facts}


@app.get("/api/v1/news", response_class=JSONResponse)
def news():
    """Last successful seven-day headline snapshot."""
    path = HEALTH_REPORT.with_name("news.json")
    if not path.is_file():
        raise HTTPException(503, "News snapshot unavailable")
    report = json.loads(path.read_text(encoding="utf8"))
    if report.get("policy") != POLICY:
        raise HTTPException(503, "Screened news unavailable")
    now = datetime.now(timezone.utc)
    report["articles"] = [
        dict(r, relevance=rating)
        for r in report["articles"]
        if r.get("source_class")
        and (rating := relevance(r["title"], r["tickers"]))
        and source_class(r["title"], r["url"], r["publisher"]) == r["source_class"]
        and now - timedelta(days=7) <= datetime.fromisoformat(r["published"]) <= now
    ]
    report["watchlist"] = watchlist(report.get("watchlist", []), report["articles"], now)
    return JSONResponse(report, headers={"Cache-Control": "no-store"})
