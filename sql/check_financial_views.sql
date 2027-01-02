USE marketlens;

SELECT 'quarterly' AS view_name, COUNT(*) AS row_count FROM vw_quarterly_financials
UNION ALL SELECT 'latest', COUNT(*) FROM vw_latest_financials
UNION ALL SELECT 'profitability', COUNT(*) FROM vw_profitability_rankings
UNION ALL SELECT 'liquidity', COUNT(*) FROM vw_liquidity_analysis
UNION ALL SELECT 'cashflow', COUNT(*) FROM vw_cashflow_analysis;

SELECT ticker, period, ROUND(revenue / 1e9, 2) AS revenue_billions
FROM vw_latest_financials ORDER BY period DESC, ticker;

SELECT ticker, margin_rank, ROUND(net_margin_pct, 2) AS margin_pct, roa_rank, roe_rank
FROM vw_profitability_rankings WHERE period = '2026-06-30'
ORDER BY margin_rank IS NULL, margin_rank, ticker;

SELECT ticker, ROUND(current_ratio, 3) AS liquidity_ratio,
       ROUND(working_capital / 1e9, 3) AS working_capital_billions
FROM vw_liquidity_analysis WHERE period = '2026-06-30' ORDER BY current_ratio DESC;

SELECT ticker, ROUND(free_cash_flow / 1e9, 3) AS fcf_billions, fcf_source
FROM vw_cashflow_analysis WHERE period = '2026-06-30' AND fcf_status = 'Negative'
ORDER BY free_cash_flow;
