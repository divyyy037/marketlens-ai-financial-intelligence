"""Report integrated coverage without filling unavailable metrics or future outcomes."""

import pandas as pd

from marketlens.pipeline.load_financial_gold import ROOT
from marketlens.pipeline.load_price_gold import TICKERS, WARMUP


def coverage(daily, events):
    for frame, key in [(daily, "date"), (events, "adsh")]:
        if (
            set(frame.ticker) != TICKERS
            or frame[key].isna().any()
            or frame.duplicated(["ticker", key]).any()
        ):
            raise ValueError(f"Invalid {key} keys or company coverage")
    matched = daily.adsh.notna()
    filed = pd.to_datetime(daily.filed)
    if not matched.equals(filed.notna()) or (filed >= pd.to_datetime(daily.date)).any():
        raise ValueError("Invalid filing availability")
    if daily.loc[matched, ["revenue", "net_income", "net_margin_pct"]].isna().any().any():
        raise ValueError("Missing core financial values")
    ready = daily[list(WARMUP)].notna().all(axis=1)
    flags = pd.DataFrame(
        {
            "sessions": 1,
            "no_prior_filing": ~matched,
            "indicator_warmup": ~ready,
            "core_available": matched & ready,
            "missing_growth_after_filing": matched & daily.revenue_growth_yoy_pct.isna(),
            "missing_cash_after_filing": matched & daily.free_cash_flow.isna(),
            "all_available": matched
            & ready
            & daily.revenue_growth_yoy_pct.notna()
            & daily.free_cash_flow.notna(),
        }
    )
    returns = events[["forward_1_pct", "forward_5_pct", "forward_20_pct"]].notna()
    if (returns.iloc[:, 1] & ~returns.iloc[:, 0]).any() or (
        returns.iloc[:, 2] & ~returns.iloc[:, 1]
    ).any():
        raise ValueError("Inconsistent forward windows")
    windows = pd.DataFrame(
        {
            "filings": 1,
            "no_baseline": events.base_date.isna(),
            "complete_windows": returns.all(axis=1),
        }
    )
    return flags.groupby(daily.ticker).sum().join(windows.groupby(events.ticker).sum())


if __name__ == "__main__":
    folder = ROOT / "data/history"
    report = coverage(
        pd.read_csv(folder / "daily_fundamentals.csv"),
        pd.read_csv(folder / "filing_returns_audit.csv"),
    )
    report.to_csv(folder / "integrated_coverage.csv")
    print(report.sum().to_string())
