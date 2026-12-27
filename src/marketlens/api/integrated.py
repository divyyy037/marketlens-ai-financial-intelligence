from datetime import date

from fastapi import APIRouter, HTTPException

from . import database
from .prices import Ticker
from .schemas import Company

integrated = APIRouter(prefix="/api/v1/filings", tags=["Financial and price data"])


class FilingReturn(Company):
    adsh: str
    filed: date
    revenue: float | None
    net_income: float | None
    revenue_growth_yoy_pct: float | None
    net_margin_pct: float | None
    free_cash_flow: float | None
    base_date: date | None
    base_price: float | None
    end_20: date | None
    forward_1_pct: float | None
    forward_5_pct: float | None
    forward_20_pct: float | None


@integrated.get("", response_model=list[FilingReturn])
def filings():
    """Standalone filings and subsequent adjusted returns from the next trading close."""
    return database.fetch_rows(
        "SELECT * FROM vw_filing_returns ORDER BY filed DESC, ticker, adsh DESC"
    )


@integrated.get("/{ticker}", response_model=list[FilingReturn])
def company_filings(ticker: Ticker):
    rows = database.fetch_rows(
        "SELECT * FROM vw_filing_returns WHERE ticker=%s ORDER BY filed DESC, adsh DESC",
        (ticker.upper(),),
    )
    if not rows:
        raise HTTPException(404, "No standalone filings for this company")
    return rows


@integrated.get("/{ticker}/{adsh}/prices")
def filing_prices(ticker: Ticker, adsh: str):
    """Baseline close and up to 20 subsequent trading sessions."""
    return database.fetch_rows(
        "SELECT p.date, p.adj_close, 100 * (p.adj_close / f.base_price - 1) AS change_pct "
        "FROM vw_filing_returns f JOIN gold_prices p "
        "ON p.ticker=f.ticker AND p.date>=f.base_date "
        "WHERE f.ticker=%s AND f.adsh=%s ORDER BY p.date LIMIT 21",
        (ticker.upper(), adsh),
    )
