SELECT ticker, date, open, high, low, close, adj_close, volume,
       dividends, stock_splits, return_1d_pct, return_20d_pct,
       sma_20, sma_50, avg_volume_20, volatility_20d_annualized_pct
FROM workspace.default.gold_prices
ORDER BY ticker, date;
