from datetime import date
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Path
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


def fetch_rows(sql, params=()):
    try:
        with connect() as db, db.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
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


financial = APIRouter(prefix="/api/v1", tags=["Financials"])


@financial.get("/financials")
def latest_financials():
    """Latest standalone quarter per ticker. Dates can differ. Amounts are in USD."""
    return fetch_rows("SELECT * FROM vw_latest_financials ORDER BY ticker")


@financial.get("/financials/{ticker}")
def financial_history(ticker: str = Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{0,19}$")):
    """Standalone quarters for one company, newest first. Try AAPL."""
    rows = fetch_rows(
        "SELECT * FROM vw_quarterly_financials WHERE ticker = %s ORDER BY period DESC",
        (ticker.upper(),),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No quarterly financials for this ticker")
    return rows


@financial.get("/rankings")
def rankings(period: date | None = None):
    """Rank companies within each quarter end by net margin. Try 2026-06-30."""
    return fetch_rows(
        """SELECT * FROM vw_profitability_rankings
           WHERE (%s IS NULL OR period = %s)
           ORDER BY period DESC, margin_rank IS NULL, margin_rank, ticker""",
        (period, period),
    )


@financial.get("/liquidity")
def liquidity(period: date | None = None):
    """Current ratios and working capital in USD, highest ratio first per date."""
    return fetch_rows(
        """SELECT * FROM vw_liquidity_analysis
           WHERE (%s IS NULL OR period = %s)
           ORDER BY period DESC, current_ratio DESC, ticker""",
        (period, period),
    )


@financial.get("/cashflow")
def cashflow(
    period: date | None = None,
    status: Literal["positive", "negative", "zero", "missing"] | None = None,
):
    """Quarterly cash flows in USD. Filter by quarter end and free cash flow sign."""
    category = status.capitalize() if status else None
    return fetch_rows(
        """SELECT * FROM vw_cashflow_analysis
           WHERE (%s IS NULL OR period = %s) AND (%s IS NULL OR fcf_status = %s)
           ORDER BY period DESC, ticker""",
        (period, period, category, category),
    )


app.include_router(financial)
