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
    WHERE uom = 'USD' AND ddate <= period
), flows AS (
    SELECT ticker, cik, adsh, form, filed, period, fy, fp, qtrs, ddate,
        MAX(CASE WHEN metric = 'revenue' THEN tag END) AS revenue_tag,
        MAX(CASE WHEN metric = 'net_income' THEN tag END) AS income_tag,
        MAX(CASE WHEN metric = 'capex' THEN tag END) AS capex_tag,
        MAX(CASE WHEN metric = 'revenue' THEN value END) AS revenue,
        MAX(CASE WHEN metric = 'net_income' THEN value END) AS net_income,
        MAX(CASE WHEN metric = 'operating_income' THEN value END) AS operating_income,
        MAX(CASE WHEN metric = 'gross_profit' THEN value END) AS gross_profit,
        MAX(CASE WHEN metric = 'operating_cash_flow' THEN value END) AS operating_cash_flow,
        MAX(CASE WHEN metric = 'capex' THEN value END) AS capex
    FROM metrics
    WHERE (form IN ('10-Q','10-Q/A') AND qtrs IN (1,2,3))
       OR (form IN ('10-K','10-K/A') AND qtrs = 4)
    GROUP BY ticker, cik, adsh, form, filed, period, fy, fp, qtrs, ddate
), balances AS (
    SELECT ticker, cik, adsh, filed, period, ddate,
        MAX(CASE WHEN metric = 'equity' THEN tag END) AS equity_tag,
        MAX(CASE WHEN metric = 'current_assets' THEN value END) AS current_assets,
        MAX(CASE WHEN metric = 'current_liabilities' THEN value END) AS current_liabilities,
        MAX(CASE WHEN metric = 'total_assets' THEN value END) AS total_assets,
        MAX(CASE WHEN metric = 'total_liabilities' THEN value END) AS total_liabilities,
        MAX(CASE WHEN metric = 'equity' THEN value END) AS equity,
        MAX(CASE WHEN metric = 'long_term_debt' THEN value END) AS long_term_debt
    FROM metrics WHERE qtrs = 0
    GROUP BY ticker, cik, adsh, filed, period, ddate
), current_flows AS (
    SELECT * FROM flows WHERE ddate = period
), opening_candidates AS (
    -- Prefer the comparative balance in this filing, then the latest prior filing.
    SELECT f.adsh, f.qtrs, b.metric, b.tag, b.value,
           ROW_NUMBER() OVER (PARTITION BY f.adsh, f.qtrs, b.metric ORDER BY
               CASE WHEN b.adsh = f.adsh THEN 0 ELSE 1 END, b.filed DESC, b.adsh DESC
           ) AS rn
    FROM current_flows f
    JOIN balances closing ON closing.adsh = f.adsh AND closing.ddate = f.period
    JOIN metrics b
      ON b.ticker = f.ticker AND b.cik = f.cik
     AND b.qtrs = 0 AND b.metric IN ('total_assets','equity')
     AND (b.metric = 'total_assets' OR b.tag = closing.equity_tag)
     AND b.ddate = last_day(add_months(f.period, -3 * f.qtrs))
     AND (b.adsh = f.adsh OR (b.filed < f.filed AND b.period = b.ddate))
), openings AS (
    SELECT adsh, qtrs,
           MAX(CASE WHEN metric = 'total_assets' THEN value END) AS total_assets,
           MAX(CASE WHEN metric = 'equity' THEN value END) AS equity
    FROM opening_candidates WHERE rn = 1 GROUP BY adsh, qtrs
), cash_deltas AS (
    -- Use only the preceding fiscal YTD available before this filing.
    SELECT y.adsh, p.adsh AS prior_cash_adsh,
           y.operating_cash_flow - p.operating_cash_flow AS ocf_delta,
           CASE WHEN y.capex_tag = p.capex_tag THEN y.capex - p.capex END AS capex_delta,
           ROW_NUMBER() OVER (PARTITION BY y.adsh ORDER BY p.filed DESC, p.adsh DESC) AS rn
    FROM current_flows y JOIN current_flows p
      ON y.ticker = p.ticker AND y.cik = p.cik AND y.fy = p.fy
     AND p.period = last_day(add_months(y.period, -3)) AND p.filed < y.filed
     AND p.qtrs = y.qtrs - 1
    WHERE (y.fp = 'Q2' AND y.qtrs = 2 AND p.fp = 'Q1')
       OR (y.fp = 'Q3' AND y.qtrs = 3 AND p.fp = 'Q2')
), enriched AS (
    SELECT f.*,
           CASE WHEN f.qtrs = 1 THEN d.prior_cash_adsh END AS prior_cash_adsh,
           CASE WHEN f.qtrs = 1 AND f.operating_cash_flow IS NULL
                THEN d.ocf_delta ELSE f.operating_cash_flow END AS effective_ocf,
           CASE WHEN f.qtrs = 1 AND f.capex IS NULL THEN d.capex_delta ELSE f.capex END
                AS effective_capex
    FROM current_flows f LEFT JOIN cash_deltas d ON f.adsh = d.adsh AND d.rn = 1
), costs AS (
    SELECT adsh, ddate, qtrs, MAX(tag) AS cost_tag, MAX(value) AS cost
    FROM ml_facts
    WHERE uom = 'USD' AND version LIKE 'us-gaap%'
      AND segments IS NULL AND coreg IS NULL
      AND tag IN ('CostOfRevenue', 'CostOfGoodsAndServicesSold')
    GROUP BY adsh, ddate, qtrs
    HAVING COUNT(*) = 1
)
SELECT f.ticker, f.cik, f.adsh, f.form, f.filed, f.period, f.fy, f.fp, f.qtrs,
       f.revenue, f.net_income, f.operating_income, f.gross_profit,
       f.effective_ocf AS operating_cash_flow, f.effective_capex AS capex,
       b.current_assets, b.current_liabilities, b.total_assets,
       b.total_liabilities, b.equity, b.long_term_debt,
       CASE f.qtrs WHEN 1 THEN 'quarter' WHEN 2 THEN 'six_months'
                   WHEN 3 THEN 'nine_months' WHEN 4 THEN 'year' END AS duration,
       100.0 * f.net_income / NULLIF(f.revenue, 0) AS net_margin_pct,
       100.0 * f.operating_income / NULLIF(f.revenue, 0) AS operating_margin_pct,
       100.0 * f.gross_profit / NULLIF(f.revenue, 0) AS gross_margin_pct,
       1.0 * current_assets / NULLIF(current_liabilities, 0) AS current_ratio,
       1.0 * b.long_term_debt / NULLIF(b.equity, 0) AS long_term_debt_to_equity,
       f.effective_ocf - f.effective_capex AS free_cash_flow,
       CASE WHEN f.effective_ocf IS NULL OR f.effective_capex IS NULL THEN 'missing'
            WHEN f.operating_cash_flow IS NULL OR f.capex IS NULL THEN 'derived'
            ELSE 'reported_inputs' END AS fcf_source,
       f.prior_cash_adsh,
       o.total_assets AS opening_assets, o.equity AS opening_equity,
       CASE WHEN o.total_assets > 0 AND b.total_assets > 0
            THEN 200.0 * f.net_income / (o.total_assets + b.total_assets) END AS roa_pct,
       CASE WHEN o.equity > 0 AND b.equity > 0
            THEN 200.0 * f.net_income / (o.equity + b.equity) END AS roe_pct,
       y.revenue AS prior_year_revenue, y.net_income AS prior_year_net_income,
       CASE WHEN y.revenue > 0 AND y.revenue_tag = f.revenue_tag
            THEN 100.0 * (f.revenue - y.revenue) / y.revenue END AS revenue_growth_yoy_pct,
       CASE WHEN y.net_income > 0 AND y.income_tag = f.income_tag
            THEN 100.0 * (f.net_income - y.net_income) / y.net_income END AS net_income_growth_yoy_pct,
       CASE WHEN f.gross_profit IS NULL THEN c.cost_tag END AS candidate_tag,
       CASE WHEN f.gross_profit IS NULL THEN f.revenue - c.cost END AS candidate_gross_profit
FROM enriched f
LEFT JOIN flows y ON y.adsh = f.adsh AND y.qtrs = f.qtrs
                 AND y.ddate = last_day(add_months(f.period, -12))
LEFT JOIN openings o ON o.adsh = f.adsh AND o.qtrs = f.qtrs
LEFT JOIN balances b ON f.adsh = b.adsh AND f.period = b.ddate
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
