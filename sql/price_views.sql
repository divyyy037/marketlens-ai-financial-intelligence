CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_price_history AS
SELECT ticker, date, adj_close, return_1d_pct, return_20d_pct, sma_20, sma_50,
       volume, avg_volume_20, volatility_20d_annualized_pct,
       volume / NULLIF(avg_volume_20, 0) AS relative_volume,
       100 * (adj_close / MAX(adj_close) OVER (
           PARTITION BY ticker ORDER BY date ROWS UNBOUNDED PRECEDING
       ) - 1) AS drawdown_pct
FROM gold_prices;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_latest_prices AS
SELECT p.*
FROM vw_price_history p
JOIN (SELECT ticker, MAX(date) AS date FROM gold_prices GROUP BY ticker) last_day
USING (ticker, date);

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_monthly_prices AS
WITH ends AS (
    SELECT ticker, MAX(date) AS date, COUNT(*) AS sessions, SUM(volume) AS total_volume
    FROM gold_prices GROUP BY ticker, EXTRACT(YEAR_MONTH FROM date)
)
SELECT ticker, date, sessions, total_volume, adj_close,
       100 * (adj_close / LAG(adj_close) OVER (PARTITION BY ticker ORDER BY date) - 1)
           AS monthly_return_pct
FROM ends JOIN gold_prices USING (ticker, date);
