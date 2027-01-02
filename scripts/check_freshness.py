"""Check local snapshot ages in calendar days, independently of refresh run time."""

import argparse
from datetime import datetime, timezone

import pandas as pd

from marketlens.pipeline.load_financial_gold import ROOT
from marketlens.pipeline.load_price_gold import TICKERS


def summarize(prices, filings, today):
    result = pd.DataFrame(index=pd.Index(sorted(TICKERS), name="ticker"))
    for frame, field, limit in [(prices, "date", 5), (filings, "filed", 135)]:
        dates = pd.to_datetime(frame[field], errors="raise")
        latest = dates.groupby(frame.ticker).max()
        result[field] = latest
        age = (pd.Timestamp(today) - result[field]).dt.days
        result[field + "_age_days"] = age
        result[field + "_status"] = "ok"
        for mask, label in [(age.isna(), "missing"), (age < 0, "future"), (age > limit, "stale")]:
            result.loc[mask, field + "_status"] = label
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "data/history"
    report = summarize(
        pd.read_csv(folder / "daily_price_gold.csv", usecols=["ticker", "date"]),
        pd.read_csv(folder / "financial_history_gold.csv", usecols=["ticker", "filed"]),
        datetime.now(timezone.utc).date(),
    )
    report.to_csv(folder / "freshness.csv")
    print(report.to_string())
    if report[["date_status", "filed_status"]].ne("ok").any().any():
        print("Warning: review data/history/freshness.csv")
        if args.strict:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
