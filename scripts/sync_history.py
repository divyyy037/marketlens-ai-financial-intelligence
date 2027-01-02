"""Prepare a typed Databricks snapshot and append missing SEC quarters to MySQL."""

import argparse

import pandas as pd

from marketlens.pipeline.load_financial_gold import ROOT, TYPES, connect, validate_rows
from marketlens.pipeline.load_price_gold import TICKERS

HISTORY = ROOT / "data/history"


def prepare():
    df = pd.read_csv(HISTORY / "quarterly_history.csv", dtype={"cik": str})
    base = df[df.fy.between(2016, 2025)]
    if (
        base.groupby("ticker").size().to_dict() != dict.fromkeys(TICKERS, 40)
        or set(df.ticker) != TICKERS
        or df.duplicated(["ticker", "fy", "fp"]).any()
        or df[["net_income", "revenue", "total_assets", "equity"]].isna().any().any()
        or not df.qtrs.eq(1).all()
        or not df.revenue.gt(0).all()
    ):
        raise ValueError("Incomplete or duplicated financial snapshot")
    export = df.reindex(columns=list(TYPES))
    rows = validate_rows(
        list(TYPES), export.astype(object).fillna("").astype(str).to_dict("records")
    )
    export.to_csv(HISTORY / "financial_history_gold.csv", index=False)
    return rows


def append(db, rows):
    with db.cursor() as cur:
        cur.execute("SELECT adsh,qtrs,ticker,fy,fp FROM gold_financial_ratios")
        before = cur.fetchall()
        keys = {(a, n) for a, n, *_ in before}
        periods = {(t, y, p) for _, n, t, y, p in before if n == 1}
        new = [r for r in rows if (r["adsh"], 1) not in keys]
        if any((r["ticker"], r["fy"], r["fp"]) in periods for r in new):
            raise ValueError("A revised filing needs review before insertion")
        cols = ", ".join(f"`{k}`" for k in TYPES)
        params = ", ".join(["%s"] * len(TYPES))
        try:
            if new:
                cur.executemany(
                    f"INSERT INTO gold_financial_ratios ({cols}) VALUES ({params})",
                    [tuple(r.values()) for r in new],
                )
            cur.execute("SELECT COUNT(*),SUM(qtrs=1) FROM gold_financial_ratios")
            count, quarters = cur.fetchone()
            if count != len(before) + len(new):
                raise ValueError("Unexpected post-import count")
            db.commit()
            print(f"Added {len(new)} quarters. {quarters} standalone, {count} total.")
        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    records = prepare()
    print(len(records), "validated standalone quarters")
    if args.apply:
        with connect() as db:
            append(db, records)
