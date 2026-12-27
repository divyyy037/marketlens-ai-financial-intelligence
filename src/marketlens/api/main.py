from fastapi import FastAPI

from . import database
from .financial import financial
from .integrated import integrated
from .prices import prices
from .schemas import DatabaseHealth, ErrorResponse, Health, Home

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
