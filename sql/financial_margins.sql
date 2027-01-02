-- Read-only preview. Each row represents one duration in one filing.
WITH flows AS (
    SELECT ticker, adsh, form, filed, period, fy, fp, qtrs,
           MAX(CASE WHEN metric = 'revenue' THEN value END) AS revenue,
           MAX(CASE WHEN metric = 'net_income' THEN value END) AS net_income,
           MAX(CASE WHEN metric = 'operating_income' THEN value END) AS operating_income,
           MAX(CASE WHEN metric = 'gross_profit' THEN value END) AS gross_profit
    FROM workspace.default.silver_metrics
    WHERE ddate = period AND uom = 'USD'
      AND form IN ('10-Q', '10-K', '10-Q/A', '10-K/A')
      AND qtrs IN (1, 2, 3, 4)
      AND metric IN ('revenue', 'net_income', 'operating_income', 'gross_profit')
    GROUP BY ticker, adsh, form, filed, period, fy, fp, qtrs
), costs AS (
    SELECT adsh, ddate, qtrs, MAX(tag) AS cost_tag,
           CASE WHEN COUNT(*) = 1 THEN MAX(value) END AS cost
    FROM workspace.default.silver_facts
    WHERE uom = 'USD' AND version LIKE 'us-gaap%'
      AND segments IS NULL AND coreg IS NULL
      AND tag IN ('CostOfRevenue', 'CostOfGoodsAndServicesSold')
    GROUP BY adsh, ddate, qtrs
)
SELECT f.*,
       CASE f.qtrs WHEN 1 THEN 'quarter' WHEN 2 THEN 'six_months'
                   WHEN 3 THEN 'nine_months' WHEN 4 THEN 'year' END AS duration,
       100.0 * net_income / NULLIF(revenue, 0) AS net_margin_pct,
       100.0 * operating_income / NULLIF(revenue, 0) AS operating_margin_pct,
       100.0 * gross_profit / NULLIF(revenue, 0) AS gross_margin_pct,
       -- Review cost scope against the filing before accepting this estimate.
       CASE WHEN gross_profit IS NULL AND c.cost IS NOT NULL THEN c.cost_tag END AS candidate_tag,
       CASE WHEN gross_profit IS NULL THEN revenue - c.cost END AS candidate_gross_profit
FROM flows f
LEFT JOIN costs c ON f.adsh = c.adsh AND f.period = c.ddate AND f.qtrs = c.qtrs
ORDER BY f.ticker, f.period, f.filed, f.adsh, f.qtrs;
