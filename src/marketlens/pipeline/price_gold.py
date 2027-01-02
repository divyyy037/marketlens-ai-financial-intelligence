"""Daily features use only the current and preceding observed trading sessions."""

PRICE_SQL = """
WITH prices AS (
  SELECT ticker, date, open, high, low, close, adj_close, volume, dividends, stock_splits,
         LAG(adj_close) OVER (PARTITION BY ticker ORDER BY date) AS previous_price,
         LAG(adj_close, 20) OVER (PARTITION BY ticker ORDER BY date) AS price_20
  FROM price_silver_input
), returns_daily AS (
  SELECT *,
         100.0 * (adj_close / NULLIF(previous_price, 0) - 1) AS return_1d_pct,
         100.0 * (adj_close / NULLIF(price_20, 0) - 1) AS return_20d_pct
  FROM prices
)
SELECT ticker, date, open, high, low, close, adj_close, volume, dividends, stock_splits,
       return_1d_pct, return_20d_pct,
       CASE WHEN COUNT(adj_close) OVER w20 = 20 THEN AVG(adj_close) OVER w20 END AS sma_20,
       CASE WHEN COUNT(adj_close) OVER w50 = 50 THEN AVG(adj_close) OVER w50 END AS sma_50,
       CASE WHEN COUNT(volume) OVER w20 = 20 THEN AVG(volume) OVER w20 END AS avg_volume_20,
       CASE WHEN COUNT(return_1d_pct) OVER w20 = 20 THEN
         STDDEV_SAMP(return_1d_pct) OVER w20 * SQRT(252.0)
       END AS volatility_20d_annualized_pct
FROM returns_daily
WINDOW w20 AS (PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW),
       w50 AS (PARTITION BY ticker ORDER BY date ROWS BETWEEN 49 PRECEDING AND CURRENT ROW)
"""


def build_price_gold(prices):
    """Reject ambiguous ordering or bad prices before computing rolling features."""
    prices.createOrReplaceTempView("price_silver_input")
    spark = prices.sparkSession
    invalid = spark.sql("""
        SELECT ticker, date FROM price_silver_input
        GROUP BY ticker, date
        HAVING ticker IS NULL OR trim(ticker) = '' OR date IS NULL OR COUNT(*) <> 1
            OR COUNT(adj_close) <> 1 OR MIN(adj_close) <= 0
            OR MAX(adj_close) >= CAST('Infinity' AS DOUBLE)
            OR COUNT(volume) <> 1 OR MIN(volume) < 0
        LIMIT 1
    """).collect()
    if invalid or not prices.take(1):
        raise ValueError(
            f"Empty or invalid Silver prices. Check ticker, date, adj_close and volume: {invalid}"
        )
    return spark.sql(PRICE_SQL)
