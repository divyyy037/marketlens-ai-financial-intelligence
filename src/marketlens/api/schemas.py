"""Response contracts. Nullable fields must still be present in query results."""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class Home(BaseModel):
    project: str
    message: str
    version: str


class Health(BaseModel):
    status: str
    service: str


class DatabaseHealth(BaseModel):
    database: str
    companies: int


class Company(BaseModel):
    ticker: str
    period: date


class Financials(Company):
    """Standalone quarter. Amounts in USD and percentages in percentage points."""

    fy: int | None
    fp: str | None
    filed: date
    adsh: str
    revenue: float | None
    net_income: float | None
    net_margin_pct: float | None
    operating_margin_pct: float | None
    gross_margin_pct: float | None
    roa_pct: float | None
    roe_pct: float | None
    revenue_growth_yoy_pct: float | None
    net_income_growth_yoy_pct: float | None
    current_assets: float | None
    current_liabilities: float | None
    current_ratio: float | None
    long_term_debt_to_equity: float | None
    operating_cash_flow: float | None
    capex: float | None
    free_cash_flow: float | None
    fcf_source: str


class Ranking(Company):
    net_margin_pct: float | None
    roa_pct: float | None
    roe_pct: float | None
    company_count: int
    margin_rank: int | None
    roa_rank: int | None
    roe_rank: int | None


class Liquidity(Company):
    current_assets: float | None
    current_liabilities: float | None
    current_ratio: float | None
    working_capital: float | None


class CashFlow(Company):
    operating_cash_flow: float | None
    capex: float | None
    free_cash_flow: float | None
    fcf_source: str
    fcf_margin_pct: float | None
    fcf_status: Literal["Positive", "Negative", "Zero", "Missing"]


class ErrorResponse(BaseModel):
    detail: str
