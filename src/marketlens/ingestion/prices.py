"""Daily stock prices (Yahoo Finance through the yfinance library).

Licensing note: Yahoo's data is for personal / research use. Keep these files local
(the data/ folder is gitignored) and do not publish them in the public repository.

Incremental logic: if a ticker's CSV already exists we only ask for the days since its
last date, merge, and keep the newest copy of each date. One catch worth knowing:
adjusted close (adj_close) is recalculated by Yahoo whenever a dividend or split happens,
so old adj_close values in an incrementally updated file can go stale. Use --full to
rebuild a file from scratch when you need exact adjusted prices.
"""
from __future__ import annotations

import argparse
import io
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from marketlens.common.storage import save_bytes

log = logging.getLogger(__name__)

COLUMNS = ["ticker", "date", "open", "high", "low", "close", "adj_close", "volume",
           "dividends", "stock_splits"]


def normalize_history(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Turn yfinance output into a tidy table: snake_case names, plain dates, a ticker column."""
    out = df.reset_index()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    first = out.columns[0]  # the date column is called Date or Datetime
    dates = pd.to_datetime(out[first])
    if dates.dt.tz is not None:
        dates = dates.dt.tz_localize(None)
    out["date"] = dates.dt.strftime("%Y-%m-%d")
    out["ticker"] = ticker
    for col in COLUMNS:
        if col not in out.columns:
            out[col] = pd.NA
    return out[COLUMNS]


def default_downloader(ticker: str, start: str, end: str | None) -> pd.DataFrame:
    import yfinance as yf  # imported here so the tests do not need the library

    return yf.Ticker(ticker).history(start=start, end=end, auto_adjust=False)


def update_ticker(path: Path, ticker: str, start: str, downloader=default_downloader,
                  full: bool = False, bronze_dir: Path | None = None) -> tuple[int, int]:
    """Create or extend one ticker's CSV. Returns (rows_before, rows_after)."""
    existing = None
    if path.exists() and not full:
        existing = pd.read_csv(path, dtype={"date": str})
        start = str(existing["date"].max())  # re-fetch the last day to pick up corrections
    fresh = downloader(ticker, start, None)
    if fresh is None or fresh.empty:
        log.warning("%s: no price data returned (start=%s)", ticker, start)
        before = 0 if existing is None else len(existing)
        return before, before
    new_rows = normalize_history(fresh, ticker)
    combined = new_rows if existing is None else pd.concat([existing, new_rows], ignore_index=True)
    combined = (combined.drop_duplicates(subset=["ticker", "date"], keep="last")
                .sort_values("date").reset_index(drop=True))
    buffer = io.StringIO()
    combined.to_csv(buffer, index=False)
    save_bytes(path, buffer.getvalue().encode("utf-8"), bronze_dir or path.parent.parent,
               "yfinance", f"yfinance:history:{ticker}", ticker)
    return (0 if existing is None else len(existing)), len(combined)


def main() -> int:
    from marketlens.common.config import load_settings
    from marketlens.common.logging_setup import setup_logging

    parser = argparse.ArgumentParser(description="Download or update daily prices")
    parser.add_argument("--start", default="2016-01-01", help="first date for new files")
    parser.add_argument("--full", action="store_true", help="rebuild files from scratch")
    args = parser.parse_args()
    setup_logging()
    settings = load_settings()
    out_dir = settings.bronze_dir / "prices"
    print(f"{'ticker':7} {'before':>7} {'after':>7}")
    for ticker in settings.tickers:
        try:
            before, after = update_ticker(out_dir / f"{ticker}.csv", ticker, args.start,
                                          full=args.full, bronze_dir=settings.bronze_dir)
            print(f"{ticker:7} {before:>7} {after:>7}")
        except Exception as exc:  # noqa: BLE001  network or library problems must not stop other tickers
            log.error("%s failed: %s", ticker, exc)
    print("Prices cover up to", date.today().isoformat(), "(markets close on weekends/holidays)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
