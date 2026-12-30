"""Independently reconstruct the price/filing joins and check all forward horizons."""

import numpy as np
import pandas as pd

from marketlens.pipeline.load_financial_gold import ROOT, connect


def audit(prices, filings, daily):
    prices = prices.sort_values("date").copy()
    for df, col in [(prices, "date"), (filings, "filed"), (daily, "date")]:
        df[col] = pd.to_datetime(df[col])
    if prices.duplicated(["ticker", "date"]).any() or filings.adsh.duplicated().any():
        raise ValueError("Duplicate filing or price")
    for n in (1, 5, 20):
        prices[f"expected_{n}"] = 100 * (
            prices.groupby("ticker").adj_close.shift(-n) / prices.adj_close - 1
        )
    matched = pd.merge_asof(
        filings.sort_values("filed"),
        prices,
        by="ticker",
        left_on="filed",
        right_on="date",
        direction="forward",
        allow_exact_matches=False,
        tolerance=pd.Timedelta(days=7),
    )
    if not matched.date.equals(pd.to_datetime(matched.base_date)):
        raise ValueError("Incorrect price baseline")
    for n in (1, 5, 20):
        np.testing.assert_allclose(
            matched[f"forward_{n}_pct"].astype(float),
            matched[f"expected_{n}"].astype(float),
            atol=1e-7,
            equal_nan=True,
        )
    expected = pd.merge_asof(
        prices,
        filings.sort_values("filed")[["ticker", "filed", "adsh"]],
        by="ticker",
        left_on="date",
        right_on="filed",
        allow_exact_matches=False,
    )
    keys = ["ticker", "date"]
    pd.testing.assert_series_equal(
        expected.set_index(keys).adsh.sort_index().fillna(""),
        daily.set_index(keys).adsh.sort_index().fillna(""),
        check_dtype=False,
    )
    return matched


def review_queue(quarters, annual, matched):
    issues = []
    for column in ("free_cash_flow", "roa_pct", "roe_pct", "revenue_growth_yoy_pct"):
        rows = quarters.loc[quarters[column].isna(), ["ticker", "fy", "fp"]]
        issues.append(rows.assign(issue="missing_" + column))
    for column in ("revenue_delta_usd", "net_income_delta_usd"):
        rows = annual.loc[annual[column].abs().gt(0), ["ticker", "fy", column]]
        issues.append(rows.rename(columns={column: "delta_usd"}).assign(fp="FY", issue=column))
    events = quarters.merge(
        matched[["adsh", "date", "expected_20"]],
        on="adsh",
        validate="one_to_one",
        how="outer",
        indicator=True,
    )
    if not events["_merge"].eq("both").all():
        raise ValueError("Filing view does not cover the quarterly records")
    for mask, reason in [
        (events.date.isna(), "no_price_baseline"),
        (events.date.notna() & events.expected_20.isna(), "incomplete_20_sessions"),
    ]:
        issues.append(events.loc[mask, ["ticker", "fy", "fp"]].assign(issue=reason))
    return pd.concat(issues, ignore_index=True).sort_values(["ticker", "fy", "fp", "issue"])


if __name__ == "__main__":
    with connect() as db, db.cursor(dictionary=True) as cur:

        def read(sql):
            cur.execute(sql)
            return pd.DataFrame(cur.fetchall())

        prices = read("SELECT ticker,date,adj_close FROM gold_prices")
        filings = read("SELECT * FROM vw_filing_returns")
        daily = read("SELECT * FROM vw_daily_fundamentals")
        quarters = read("SELECT * FROM gold_financial_ratios WHERE qtrs=1")
    result = audit(prices, filings, daily)
    folder = ROOT / "data/history"
    review_queue(quarters, pd.read_csv(folder / "annual_reconciliation.csv"), result).to_csv(
        folder / "review_queue.csv", index=False
    )
    result.to_csv(folder / "filing_returns_audit.csv", index=False)
    daily.to_csv(folder / "daily_fundamentals.csv", index=False)
    print(
        len(result),
        "filings,",
        result.date.count(),
        "matched,",
        result.expected_20.count(),
        "complete horizons,",
        daily.adsh.count(),
        "daily matches of",
        len(daily),
    )
