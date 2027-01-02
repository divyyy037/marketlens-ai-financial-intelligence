"""Validate the sorted Price Gold CSV and optionally upsert it into local MySQL."""

import argparse
import csv
import math
from datetime import date
from pathlib import Path

from marketlens.pipeline.load_financial_gold import connect

TICKERS = {"AAPL", "AMZN", "CAT", "JNJ", "KO", "MSFT", "NVDA", "TSLA", "WMT", "XOM"}
WARMUP = {
    "return_1d_pct": 1,
    "return_20d_pct": 20,
    "sma_20": 19,
    "sma_50": 49,
    "avg_volume_20": 19,
    "volatility_20d_annualized_pct": 20,
}
COLUMNS = (
    "ticker",
    "date",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "dividends",
    "stock_splits",
    *WARMUP,
)


def read_export(path, sessions=2755):
    rows = []
    dates = {ticker: [] for ticker in TICKERS}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, []) != list(COLUMNS):
            raise ValueError("Use the 16 columns in sql/export_price_gold.sql")
        for line, fields in enumerate(reader, 2):
            try:
                raw = dict(zip(COLUMNS, fields, strict=True))
                ticker, day = raw["ticker"], date.fromisoformat(raw["date"])
                if ticker not in dates:
                    raise ValueError("Unexpected ticker")
                history = dates[ticker]
                if history and day <= history[-1]:
                    raise ValueError("Duplicate or out-of-order date")
                row = [ticker, day]
                for name in COLUMNS[2:]:
                    text = raw[name].strip()
                    if len(history) < WARMUP.get(name, 0):
                        if text.lower() not in ("null", ""):
                            raise ValueError(f"Expected missing {name}")
                        row.append(None)
                        continue
                    value = int(text) if name == "volume" else float(text)
                    if not math.isfinite(value):
                        raise ValueError(f"Non-finite {name}")
                    row.append(value)
                if row[6] <= 0 or row[7] < 0 or row[3] < row[4]:
                    raise ValueError("Invalid price range, adjusted close or volume")
                if row[-1] is not None and row[-1] < 0:
                    raise ValueError("Negative volatility")
                history.append(day)
                rows.append(tuple(row))
            except ValueError as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
    if sessions < 1 or any(len(d) != sessions or d != dates["AAPL"] for d in dates.values()):
        raise ValueError(f"Expected {sessions} matching trading dates for each of 10 tickers")
    return rows


def load(db, rows, *, expected_total=None):
    types = {"ticker": "VARCHAR(20)", "date": "DATE", "volume": "BIGINT"}
    fields = ", ".join(
        f"`{k}` {types.get(k, 'DOUBLE')}" + ("" if k in WARMUP else " NOT NULL") for k in COLUMNS
    )
    names = ", ".join(f"`{k}`" for k in COLUMNS)
    params = ", ".join(["%s"] * len(COLUMNS))
    updates = ", ".join(f"`{k}`=incoming.`{k}`" for k in COLUMNS[2:])
    with db.cursor() as cur:
        cur.execute(
            f"CREATE TABLE IF NOT EXISTS gold_prices ({fields}, "
            "PRIMARY KEY (ticker, `date`)) ENGINE=InnoDB"
        )
        try:
            for start in range(0, len(rows), 500):
                cur.executemany(
                    f"INSERT INTO gold_prices ({names}) VALUES ({params}) AS incoming "
                    f"ON DUPLICATE KEY UPDATE {updates}",
                    rows[start : start + 500],
                )
            cur.execute("SELECT COUNT(*), COUNT(DISTINCT ticker) FROM gold_prices")
            counts = cur.fetchone()
            if counts != (len(rows) if expected_total is None else expected_total, len(TICKERS)):
                raise ValueError("Unexpected MySQL totals. Rolling back the import.")
            db.commit()
            return counts
        except Exception:
            db.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--sessions", type=int, default=2755)
    parser.add_argument("--apply", action="store_true", help="Write validated rows to MySQL")
    args = parser.parse_args()
    try:
        rows = read_export(args.csv, args.sessions)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{len(rows)} rows, {len(TICKERS)} companies, {len(COLUMNS)} columns")
    if not args.apply:
        print("Dry run complete. No database changes.")
        return
    with connect() as db:
        count, companies = load(db, rows)
    print(f"MySQL gold_prices: {count} rows, {companies} companies")


if __name__ == "__main__":
    main()
