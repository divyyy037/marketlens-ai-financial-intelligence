from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from . import database

prices = APIRouter(prefix="/api/v1/prices", tags=["Prices"])
Ticker = Annotated[str, Path(pattern=r"^[a-zA-Z0-9.-]{1,20}$")]


@prices.get("")
def latest_prices():
    return database.fetch_rows("SELECT * FROM vw_latest_prices ORDER BY ticker")


def history(view, ticker, limit):
    rows = database.fetch_rows(
        f"SELECT * FROM {view} WHERE ticker=%s ORDER BY date DESC LIMIT %s",
        (ticker.upper(), limit),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No prices for this ticker")
    return rows[::-1]


@prices.get("/{ticker}")
def daily_prices(ticker: Ticker, sessions: int = Query(252, ge=1, le=5000)):
    """Trading sessions in ascending order. Drawdown uses all available history."""
    return history("vw_price_history", ticker, sessions)


@prices.get("/{ticker}/monthly")
def monthly_prices(ticker: Ticker, months: int = Query(12, ge=1, le=240)):
    """Last observed price per month. The latest month can be partial."""
    return history("vw_monthly_prices", ticker, months)
