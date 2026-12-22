# Phase 3.17C — MySQL financial views

Connect to MarketLens Docker in Workbench. On a new database, load
gold_financial_ratios first. Open [the creation script](../sql/financial_views.sql)
and run it once from top to bottom. The last four views depend on the first.
If a view already exists, inspect its definition before changing it.
Refresh Schemas and expand marketlens > Views.

Open [the checks](../sql/check_financial_views.sql) and run each SELECT separately.
The checks can be repeated after each load. The views read the underlying table
at query time. Callers need read access to the underlying objects.

## Reading the results

- The quarterly view selects qtrs = 1 and keeps the newest filing by filed date
  and accession number per ticker and period. Historical amendments can change
  results. For backtesting, filter by filing availability before choosing a filing.
- The latest view returns each company's newest standalone quarter. In this
  snapshot MSFT ends in March, seven companies in June and two in July 2026.
- Profitability ranks compare companies ending on the same date. Equal values
  share a rank. Missing returns remain unranked. Returns are quarterly.
- Liquidity includes working capital in USD. Cash flow includes the source,
  sign and FCF as a percentage of revenue. Dollar amounts are unscaled in views.

## Verified snapshot

42 Gold rows yielded 21 standalone quarters and 10 latest rows. Each analytical
view had 21 rows. Counts will change as filings arrive.

Among seven companies ending June 30, 2026, KO led net margin at 33.07%.
AAPL ranked first in ROA and ROE. AAPL's current ratio rounded to 1.00 at
two decimals, yet working capital was positive by USD 492 million.
AMZN and TSLA had negative free cash flow of USD 8.821 billion and USD 1.092
billion respectively. TSLA also had the highest current ratio (1.941).
The ratio describes balances at quarter end while cash flow covers the quarter.
