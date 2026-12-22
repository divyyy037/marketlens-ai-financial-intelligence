from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Path

from . import database
from .schemas import CashFlow, Company, ErrorResponse, Financials, Liquidity, Ranking

financial = APIRouter(
    prefix="/api/v1",
    tags=["Financials"],
    responses={503: {"model": ErrorResponse, "description": "Database unavailable"}},
)


@financial.get("/companies", response_model=list[Company])
def companies():
    """List tickers and their latest available standalone quarter."""
    return database.fetch_rows("SELECT ticker, period FROM vw_latest_financials ORDER BY ticker")


@financial.get("/financials", response_model=list[Financials])
def latest_financials():
    """Latest standalone quarter per ticker. Dates can differ. Amounts are in USD."""
    return database.fetch_rows("SELECT * FROM vw_latest_financials ORDER BY ticker")


@financial.get(
    "/financials/{ticker}",
    response_model=list[Financials],
    responses={404: {"model": ErrorResponse, "description": "No quarterly financials"}},
)
def financial_history(ticker: str = Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{0,19}$")):
    """Standalone quarters for one company, newest first. Try AAPL."""
    rows = database.fetch_rows(
        "SELECT * FROM vw_quarterly_financials WHERE ticker = %s ORDER BY period DESC",
        (ticker.upper(),),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No quarterly financials for this ticker")
    return rows


@financial.get("/rankings", response_model=list[Ranking])
def rankings(period: date | None = None):
    """Rank companies within each quarter end by net margin. Try 2026-06-30."""
    return database.fetch_rows(
        """SELECT * FROM vw_profitability_rankings
           WHERE (%s IS NULL OR period = %s)
           ORDER BY period DESC, margin_rank IS NULL, margin_rank, ticker""",
        (period, period),
    )


@financial.get("/liquidity", response_model=list[Liquidity])
def liquidity(period: date | None = None):
    """Current ratios and working capital in USD, highest ratio first per date."""
    return database.fetch_rows(
        """SELECT * FROM vw_liquidity_analysis
           WHERE (%s IS NULL OR period = %s)
           ORDER BY period DESC, current_ratio DESC, ticker""",
        (period, period),
    )


@financial.get("/cashflow", response_model=list[CashFlow])
def cashflow(
    period: date | None = None,
    status: Literal["positive", "negative", "zero", "missing"] | None = None,
):
    """Quarterly cash flows in USD. Filter by quarter end and free cash flow sign."""
    category = status.capitalize() if status else None
    return database.fetch_rows(
        """SELECT * FROM vw_cashflow_analysis
           WHERE (%s IS NULL OR period = %s) AND (%s IS NULL OR fcf_status = %s)
           ORDER BY period DESC, ticker""",
        (period, period, category, category),
    )
