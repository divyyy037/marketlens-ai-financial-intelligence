"""One Gold row per SEC filing and duration. Monetary amounts are USD."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyspark.sql import DataFrame


# Silver has already selected one tag per metric, date, duration and filing.
# A quarterly filing may contain trailing-year figures. Keep annual data in 10-Ks.
GOLD_SQL = """
WITH metrics AS (
    SELECT * FROM ml_metrics
    WHERE uom = 'USD' AND ddate = period
), flows AS (
    SELECT ticker, cik, adsh, form, filed, period, fy, fp, qtrs,
        MAX(CASE WHEN metric = 'revenue' THEN value END) AS revenue,
        MAX(CASE WHEN metric = 'net_income' THEN value END) AS net_income,
        MAX(CASE WHEN metric = 'operating_income' THEN value END) AS operating_income,
        MAX(CASE WHEN metric = 'gross_profit' THEN value END) AS gross_profit,
        MAX(CASE WHEN metric = 'operating_cash_flow' THEN value END) AS operating_cash_flow,
        MAX(CASE WHEN metric = 'capex' THEN value END) AS capex
    FROM metrics
    WHERE (form IN ('10-Q','10-Q/A') AND qtrs IN (1,2,3))
       OR (form IN ('10-K','10-K/A') AND qtrs = 4)
    GROUP BY ticker, cik, adsh, form, filed, period, fy, fp, qtrs
), balances AS (
    SELECT adsh, period,
        MAX(CASE WHEN metric = 'current_assets' THEN value END) AS current_assets,
        MAX(CASE WHEN metric = 'current_liabilities' THEN value END) AS current_liabilities,
        MAX(CASE WHEN metric = 'total_assets' THEN value END) AS total_assets,
        MAX(CASE WHEN metric = 'total_liabilities' THEN value END) AS total_liabilities,
        MAX(CASE WHEN metric = 'equity' THEN value END) AS equity,
        MAX(CASE WHEN metric = 'long_term_debt' THEN value END) AS long_term_debt
    FROM metrics WHERE qtrs = 0
    GROUP BY adsh, period
), costs AS (
    SELECT adsh, ddate, qtrs, MAX(tag) AS cost_tag, MAX(value) AS cost
    FROM ml_facts
    WHERE uom = 'USD' AND version LIKE 'us-gaap%'
      AND segments IS NULL AND coreg IS NULL
      AND tag IN ('CostOfRevenue', 'CostOfGoodsAndServicesSold')
    GROUP BY adsh, ddate, qtrs
    HAVING COUNT(*) = 1
)
SELECT f.*, b.current_assets, b.current_liabilities, b.total_assets,
       b.total_liabilities, b.equity, b.long_term_debt,
       CASE f.qtrs WHEN 1 THEN 'quarter' WHEN 2 THEN 'six_months'
                   WHEN 3 THEN 'nine_months' WHEN 4 THEN 'year' END AS duration,
       100.0 * net_income / NULLIF(revenue, 0) AS net_margin_pct,
       100.0 * operating_income / NULLIF(revenue, 0) AS operating_margin_pct,
       100.0 * gross_profit / NULLIF(revenue, 0) AS gross_margin_pct,
       1.0 * current_assets / NULLIF(current_liabilities, 0) AS current_ratio,
       1.0 * long_term_debt / NULLIF(equity, 0) AS long_term_debt_to_equity,
       operating_cash_flow - capex AS free_cash_flow,
       CASE WHEN gross_profit IS NULL THEN c.cost_tag END AS candidate_tag,
       CASE WHEN gross_profit IS NULL THEN revenue - c.cost END AS candidate_gross_profit
FROM flows f
LEFT JOIN balances b ON f.adsh = b.adsh AND f.period = b.period
LEFT JOIN costs c ON f.adsh = c.adsh AND f.period = c.ddate AND f.qtrs = c.qtrs
"""


def build_financial_gold(metrics: DataFrame, facts: DataFrame) -> DataFrame:
    """Bind Silver DataFrames as session-local views. The caller controls persistence."""
    metrics.createOrReplaceTempView("ml_metrics")
    facts.createOrReplaceTempView("ml_facts")
    return metrics.sparkSession.sql(GOLD_SQL)


def validate_gold(gold: DataFrame, expected: set[str]) -> None:
    """Check the filing keys and company coverage before publishing."""
    rows = gold.select("ticker", "adsh", "period", "filed", "qtrs").collect()
    if not rows or any(None in tuple(row) or row.filed < row.period for row in rows):
        raise ValueError("Empty Gold output, missing keys or filing before period end")
    if len({(row.adsh, row.qtrs) for row in rows}) != len(rows):
        raise ValueError("Duplicate filing and duration")
    diff = expected ^ {row.ticker for row in rows}
    if diff:
        raise ValueError(f"Unexpected or missing companies: {sorted(diff)}")
