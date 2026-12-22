"""Validate a complete Databricks CSV and optionally upsert it into local MySQL."""

import argparse
import csv
import os
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
TABLE = "gold_financial_ratios"
TYPES = {
    "ticker": "VARCHAR(20)",
    "cik": "BIGINT",
    "adsh": "CHAR(20)",
    "form": "VARCHAR(10)",
    "filed": "DATE",
    "period": "DATE",
    "fy": "INT",
    "fp": "VARCHAR(8)",
    "qtrs": "INT",
    "duration": "VARCHAR(16)",
    "fcf_source": "VARCHAR(24)",
    "prior_cash_adsh": "CHAR(20)",
    "candidate_tag": "VARCHAR(255)",
}
for col in [
    "revenue",
    "net_income",
    "operating_income",
    "gross_profit",
    "operating_cash_flow",
    "capex",
    "current_assets",
    "current_liabilities",
    "total_assets",
    "total_liabilities",
    "equity",
    "long_term_debt",
    "free_cash_flow",
    "opening_assets",
    "opening_equity",
    "prior_year_revenue",
    "prior_year_net_income",
    "candidate_gross_profit",
]:
    TYPES[col] = "DECIMAL(30,4)"
for col in [
    "net_margin_pct",
    "operating_margin_pct",
    "gross_margin_pct",
    "current_ratio",
    "long_term_debt_to_equity",
    "roa_pct",
    "roe_pct",
    "revenue_growth_yoy_pct",
    "net_income_growth_yoy_pct",
]:
    TYPES[col] = "DOUBLE"


def convert(name, raw):
    text = raw.strip()
    if text.lower() in ("", "null"):
        return None
    kind = TYPES[name]
    if kind == "DATE":
        return date.fromisoformat(text)
    if kind.endswith("INT"):
        return int(text)
    if "CHAR" in kind:
        return text
    number = Decimal(text)
    if not number.is_finite():
        raise ValueError(f"Non-finite {name}")
    return number


def read_export(path):
    rows = []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        if len(header) != len(TYPES) or set(header) != set(TYPES):
            raise ValueError(
                "Expected the full 40-column export from sql/export_financial_gold.sql"
            )
        for line, raw in enumerate(reader, 2):
            if None in raw or None in raw.values():
                raise ValueError(f"Wrong CSV width on line {line}")
            try:
                row = {k: convert(k, raw[k]) for k in TYPES}
            except (ValueError, InvalidOperation) as exc:
                raise ValueError(f"Invalid date or number on line {line}") from exc
            key = row["adsh"], row["qtrs"]
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", row["adsh"] or "") or (
                not row["ticker"]
                or row["qtrs"] not in range(1, 5)
                or not row["period"]
                or not row["filed"]
                or row["filed"] < row["period"]
            ):
                raise ValueError(f"Invalid filing on line {line}")
            if key in seen:
                raise ValueError(f"Duplicate filing and duration on line {line}")
            seen.add(key)
            rows.append(row)
    if not rows:
        raise ValueError("Empty export")
    return rows


def connect():
    import mysql.connector

    cfg = {**dotenv_values(ROOT / ".env"), **os.environ}
    return mysql.connector.connect(
        host=cfg.get("MYSQL_HOST", "127.0.0.1"),
        port=int(cfg.get("MYSQL_PORT", "3307")),
        database="marketlens",
        user="marketlens_app",
        password=cfg["MYSQL_PASSWORD"],
        connection_timeout=10,
    )


def load(db, rows, *, temporary=False):
    fields = ", ".join(f"`{k}` {v}" for k, v in TYPES.items())
    columns = ", ".join(f"`{k}`" for k in TYPES)
    params = ", ".join(["%s"] * len(TYPES))
    updates = ", ".join(f"`{k}`=incoming.`{k}`" for k in TYPES if k not in ("adsh", "qtrs"))
    with db.cursor() as cur:
        cur.execute(
            f"CREATE {'TEMPORARY' if temporary else ''} TABLE IF NOT EXISTS {TABLE} "
            f"({fields}, PRIMARY KEY (adsh,qtrs)) ENGINE=InnoDB"
        )
        try:
            for row in rows:
                cur.execute(
                    f"INSERT INTO {TABLE} ({columns}) VALUES ({params}) AS incoming "
                    f"ON DUPLICATE KEY UPDATE {updates}",
                    tuple(row[k] for k in TYPES),
                )
            cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ticker) FROM {TABLE}")
            counts = cur.fetchone()
            db.commit()
            return counts
        except Exception:
            db.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--apply", action="store_true", help="Write validated rows to MySQL")
    parser.add_argument("--expected-rows", type=int, default=42)
    args = parser.parse_args()
    rows = read_export(args.csv)
    companies = len({r["ticker"] for r in rows})
    print(f"{len(rows)} rows, {companies} companies, {len(TYPES)} columns")
    if len(rows) != args.expected_rows or companies != 10:
        parser.error("Unexpected snapshot size. Check your export before importing.")
    if not args.apply:
        print("Dry run complete. No database changes.")
        return
    with connect() as db:
        count, tickers = load(db, rows)
    print(f"MySQL {TABLE}: {count} rows, {tickers} companies")


if __name__ == "__main__":
    main()
