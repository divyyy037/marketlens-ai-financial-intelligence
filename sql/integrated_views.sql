-- MySQL 8.4. Date-only SEC filings are available from the next observed session.
-- Keep each standalone filing, including later revisions, at its own publication date.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_filing_returns AS
WITH sessions AS (
    SELECT ticker, date, adj_close,
           LEAD(adj_close, 1) OVER w AS price_1,
           LEAD(adj_close, 5) OVER w AS price_5,
           LEAD(adj_close, 20) OVER w AS price_20,
           LEAD(date, 20) OVER w AS end_20
    FROM gold_prices
    WINDOW w AS (PARTITION BY ticker ORDER BY date)
)
SELECT f.ticker, f.adsh, f.period, f.filed, f.revenue, f.net_income,
       f.revenue_growth_yoy_pct, f.net_margin_pct, f.free_cash_flow,
       p.date AS base_date, p.adj_close AS base_price, p.end_20,
       100 * (p.price_1 / NULLIF(p.adj_close, 0) - 1) AS forward_1_pct,
       100 * (p.price_5 / NULLIF(p.adj_close, 0) - 1) AS forward_5_pct,
       100 * (p.price_20 / NULLIF(p.adj_close, 0) - 1) AS forward_20_pct
FROM gold_financial_ratios f
LEFT JOIN sessions p ON p.ticker = f.ticker AND p.date = (
    SELECT MIN(g.date) FROM gold_prices g WHERE g.ticker = f.ticker AND g.date > f.filed
    AND g.date <= DATE_ADD(f.filed, INTERVAL 7 DAY)
)
WHERE f.qtrs = 1;

-- Historical features only. Never include future return labels in this view.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_daily_fundamentals AS
SELECT p.*, f.adsh, f.period, f.filed, f.revenue, f.net_income,
       f.revenue_growth_yoy_pct, f.net_margin_pct, f.free_cash_flow
FROM gold_prices p
LEFT JOIN gold_financial_ratios f ON f.qtrs = 1 AND f.adsh = (
    SELECT g.adsh FROM gold_financial_ratios g
    WHERE g.ticker = p.ticker AND g.qtrs = 1 AND g.filed < p.date
    ORDER BY g.period DESC, g.filed DESC, g.adsh DESC LIMIT 1
);
