-- Run once in MySQL 8. Existing objects are never replaced.
USE marketlens;

-- 1. Keep the newest filing for each standalone company-quarter.
CREATE SQL SECURITY INVOKER VIEW vw_quarterly_financials AS
WITH filings AS (
    SELECT g.*, ROW_NUMBER() OVER (
        PARTITION BY ticker, period ORDER BY filed DESC, adsh DESC
    ) AS filing_number
    FROM gold_financial_ratios AS g
    WHERE qtrs = 1
)
SELECT ticker, period, fy, fp, filed, adsh, revenue, net_income,
       net_margin_pct, operating_margin_pct, gross_margin_pct, roa_pct, roe_pct,
       revenue_growth_yoy_pct, net_income_growth_yoy_pct,
       current_assets, current_liabilities, current_ratio, long_term_debt_to_equity,
       operating_cash_flow, capex, free_cash_flow, fcf_source
FROM filings WHERE filing_number = 1;

-- 2. Dates can differ across companies.
CREATE SQL SECURITY INVOKER VIEW vw_latest_financials AS
SELECT q.*
FROM vw_quarterly_financials AS q
JOIN (
    SELECT ticker, MAX(period) AS period
    FROM vw_quarterly_financials GROUP BY ticker
) AS latest USING (ticker, period);

-- 3. Rank unrounded percentages within each reporting date. Ties share a rank.
CREATE SQL SECURITY INVOKER VIEW vw_profitability_rankings AS
SELECT ticker, period, net_margin_pct, roa_pct, roe_pct,
       COUNT(*) OVER (PARTITION BY period) AS company_count,
       CASE WHEN net_margin_pct IS NOT NULL THEN
           DENSE_RANK() OVER (PARTITION BY period ORDER BY net_margin_pct DESC)
       END AS margin_rank,
       CASE WHEN roa_pct IS NOT NULL THEN
           DENSE_RANK() OVER (PARTITION BY period ORDER BY roa_pct DESC)
       END AS roa_rank,
       CASE WHEN roe_pct IS NOT NULL THEN
           DENSE_RANK() OVER (PARTITION BY period ORDER BY roe_pct DESC)
       END AS roe_rank
FROM vw_quarterly_financials;

-- 4. Compare raw balances before rounding the ratio.
CREATE SQL SECURITY INVOKER VIEW vw_liquidity_analysis AS
SELECT ticker, period, current_assets, current_liabilities, current_ratio,
       current_assets - current_liabilities AS working_capital
FROM vw_quarterly_financials;

-- 5. Preserve the source flag and distinguish missing cash flow from zero.
CREATE SQL SECURITY INVOKER VIEW vw_cashflow_analysis AS
SELECT ticker, period, operating_cash_flow, capex, free_cash_flow, fcf_source,
       100 * free_cash_flow / NULLIF(revenue, 0) AS fcf_margin_pct,
       CASE WHEN free_cash_flow IS NULL THEN 'Missing'
            WHEN free_cash_flow < 0 THEN 'Negative'
            WHEN free_cash_flow > 0 THEN 'Positive'
            ELSE 'Zero' END AS fcf_status
FROM vw_quarterly_financials;
