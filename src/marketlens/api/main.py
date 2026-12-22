from fastapi import FastAPI, HTTPException
from mysql.connector import Error

from marketlens.pipeline.load_financial_gold import connect

app = FastAPI(
    title="MarketLens API",
    description="AI-Powered Financial Intelligence Platform",
    version="0.1.0",
)


@app.get("/")
def home():
    return {
        "project": "MarketLens",
        "message": "Welcome to MarketLens API",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "marketlens-api",
    }


def fetch_rows(sql):
    try:
        with connect() as db, db.cursor(dictionary=True) as cursor:
            cursor.execute(sql)
            return cursor.fetchall()
    except (Error, KeyError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Financial database unavailable") from exc


@app.get("/health/db")
def database_health():
    """Check that MySQL can read the latest financials view."""
    rows = fetch_rows("SELECT COUNT(*) AS companies FROM vw_latest_financials")
    return {"database": "connected", "companies": rows[0]["companies"]}


@app.get("/api/v1/companies")
def companies():
    """List tickers and their latest available standalone quarter."""
    return fetch_rows("SELECT ticker, period FROM vw_latest_financials ORDER BY ticker")
