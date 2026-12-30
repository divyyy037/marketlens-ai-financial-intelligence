"""Read-only checks for the current MarketLens financial snapshot."""

import numpy as np
import pandas as pd

from marketlens.pipeline.load_financial_gold import ROOT, connect


def validate(data):
    q = data.loc[data.qtrs == 1].copy()
    print(f"{len(data)} rows, {len(q)} standalone quarters, {q.ticker.nunique()} companies")
    if q.empty or q.duplicated(["ticker", "period"]).any():
        raise ValueError("Missing quarters or repeated ticker and date. Review filings.")
    for key in [
        "revenue",
        "net_income",
        "current_assets",
        "current_liabilities",
        "opening_assets",
        "opening_equity",
        "total_assets",
        "equity",
        "prior_year_revenue",
    ]:
        q[key] = q[key].astype(float)
    expected = {
        "net_margin_pct": 100 * q.net_income / q.revenue.replace(0, np.nan),
        "current_ratio": q.current_assets / q.current_liabilities.replace(0, np.nan),
        "revenue_growth_yoy_pct": 100
        * (q.revenue / q.prior_year_revenue.where(q.prior_year_revenue > 0) - 1),
    }
    for name, start, end in [
        ("roa_pct", q.opening_assets, q.total_assets),
        ("roe_pct", q.opening_equity, q.equity),
    ]:
        expected[name] = 200 * q.net_income / (start + end).where((start > 0) & (end > 0))
    expected["free_cash_flow"] = q.operating_cash_flow.astype(float) - q.capex.astype(float)
    history = ROOT / "data/history/quarterly_history.csv"
    historical_ids = set()
    if history.exists():
        source = pd.read_csv(history).sort_values(["ticker", "period"])
        historical_ids = set(source.adsh)
        prior_tag = source.groupby("ticker").revenue_tag.shift(4)
        incompatible = source.loc[prior_tag.notna() & source.revenue_tag.ne(prior_tag), "adsh"]
        if "revenue_comparison_source" in source:
            incompatible = source.loc[source.revenue_comparison_source.eq("incompatible"), "adsh"]
        expected["revenue_growth_yoy_pct"].loc[q.adsh.isin(incompatible)] = np.nan
    for i, row in q.loc[q.fcf_source == "derived"].iterrows():
        cumulative = data.loc[
            (data.ticker == row.ticker) & (data.adsh == row.adsh) & (data.qtrs > 1)
        ]
        if cumulative.empty and row.adsh in historical_ids:
            continue  # Historical imports contain standalone rows only.
        cumulative = cumulative.squeeze(axis=0)
        prior = data.loc[
            (data.ticker == row.ticker)
            & (data.adsh == row.prior_cash_adsh)
            & (data.qtrs == cumulative.qtrs - 1)
        ]
        if prior.empty and row.adsh in historical_ids:
            continue
        prior = prior.squeeze(axis=0)
        expected["free_cash_flow"].at[i] = (
            float(cumulative.operating_cash_flow)
            - float(prior.operating_cash_flow)
            - float(cumulative.capex)
            + float(prior.capex)
        )
    for name, calc in expected.items():
        ok = np.isclose(q[name].astype(float), calc, atol=1e-6, rtol=0, equal_nan=True)
        print(name, int(ok.sum()), "matched including", int(calc.isna().sum()), "missing")
        if not ok.all():
            raise ValueError(q.loc[~ok, ["ticker", "period", name]])
    print(
        "Margin vs ROA correlation",
        round(q.net_margin_pct.astype(float).corr(q.roa_pct.astype(float)), 2),
    )
    print(
        q.loc[
            q.roa_pct.isna() | q.roe_pct.isna(),
            ["ticker", "period", "opening_assets", "opening_equity"],
        ]
    )


if __name__ == "__main__":
    with connect() as db, db.cursor(dictionary=True) as cur:
        cur.execute("SELECT * FROM gold_financial_ratios")
        validate(pd.DataFrame(cur.fetchall()))
