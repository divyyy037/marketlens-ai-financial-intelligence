"""Refresh completed daily bars and rebuild adjusted indicators after corporate actions."""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from marketlens.ingestion.prices import default_downloader, normalize_history
from marketlens.pipeline.load_financial_gold import ROOT, connect
from marketlens.pipeline.load_price_gold import COLUMNS, TICKERS, load, read_export

STAGE = ROOT / "data/history/quotes"


def indicators(df):
    df = df.sort_values("date").copy()
    if df.date.duplicated().any() or df.ticker.nunique() != 1:
        raise ValueError("Duplicate session or mixed tickers")
    if df.isna().any().any() or (df.low <= 0).any() or (df.high < df.low).any():
        raise ValueError("Incomplete or invalid market data")
    price = df.adj_close
    df["return_1d_pct"] = price.pct_change(fill_method=None) * 100
    df["return_20d_pct"] = price.pct_change(20, fill_method=None) * 100
    df["sma_20"] = price.rolling(20).mean()
    df["sma_50"] = price.rolling(50).mean()
    df["avg_volume_20"] = df.volume.rolling(20).mean()
    df["volatility_20d_annualized_pct"] = df.return_1d_pct.rolling(20).std() * 252**0.5
    return df[list(COLUMNS)]


def fetch_quotes(ticker, old, end, full=False, download=default_downloader):
    start = "2016-01-01"
    if old is not None and not full:
        start = old.date.sort_values().iloc[-min(10, len(old))]
    raw = download(ticker, start, end)
    if raw.empty:
        raise ValueError("Empty response: " + ticker)
    fresh = normalize_history(raw, ticker)
    if fresh.date.duplicated().any() or fresh.date.min() < start or fresh.date.max() >= end:
        raise ValueError("Invalid date range: " + ticker)
    if old is None:
        return fresh
    if not old.ticker.eq(ticker).all() or old.date.duplicated().any():
        raise ValueError("Invalid prior cache: " + ticker)
    overlap = old[old.date >= start].set_index("date").sort_index()
    if not overlap.index.isin(fresh.date).all():
        raise ValueError("Download omitted cached sessions: " + ticker)
    if full:
        return fresh
    actions = ["dividends", "stock_splits"]
    shared = fresh.set_index("date").loc[overlap.index]
    changed = (shared[actions] != overlap[actions]).any().any()
    adjusted = (shared.adj_close / overlap.adj_close - 1).abs().gt(1e-6).any()
    new_action = fresh.loc[fresh.date > old.date.max(), actions].ne(0).any().any()
    if changed or adjusted or new_action:
        print(ticker, "adjustment detected, rebuilding full history")
        return fetch_quotes(ticker, old, end, True, download)
    print(ticker, start, len(fresh) - len(overlap), "new sessions")
    return pd.concat([old[old.date < start], fresh], ignore_index=True).sort_values("date")


def prepare(cached, full=False):
    STAGE.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=STAGE.parent) as folder:
        return stage_quotes(Path(folder), cached, full)


def stage_quotes(folder, cached, full):
    STAGE.mkdir(parents=True, exist_ok=True)
    end = datetime.now(timezone.utc).date().isoformat()
    frames = []
    for ticker in sorted(TICKERS):
        path = STAGE / (ticker + ".csv")
        converters = {c: float for c in COLUMNS[2:10] if c != "volume"}
        df = pd.read_csv(path, converters=converters) if path.exists() else None
        if not cached:
            df = fetch_quotes(ticker, df, end, full)
            df.to_csv(folder / path.name, index=False)
            time.sleep(0.35)
        if df is None:
            raise FileNotFoundError(path)
        if not df.ticker.eq(ticker).all() or df.date.max() >= end:
            raise ValueError("Unexpected quote snapshot: " + ticker)
        frames.append(indicators(df))
    combined = pd.concat(frames)
    dest = folder / "daily_price_gold.csv"
    combined.to_csv(dest, index=False)
    rows = read_export(dest, sessions=len(frames[0]))
    for path in folder.glob("*.csv"):
        path.replace((STAGE.parent if path == dest else STAGE) / path.name)
    print(len(rows), "validated prices through", combined.date.max())
    return rows


def publish(db, rows):
    with db.cursor() as cur:
        cur.execute("SELECT " + ",".join(f"`{c}`" for c in COLUMNS) + " FROM gold_prices")
        old = {r[:2]: r for r in cur.fetchall()}
    if not old or not set(old).issubset({r[:2] for r in rows}):
        raise ValueError("Missing existing sessions. No prices written.")
    delta = [r for r in rows if old.get(r[:2]) != r]
    print(len(delta), "new or changed MySQL price rows")
    if delta:
        print("Price rows and companies:", load(db, delta, expected_total=len(rows)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cached", action="store_true")
    mode.add_argument("--full", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    records = prepare(args.cached, args.full)
    if args.apply:
        with connect() as db:
            publish(db, records)
