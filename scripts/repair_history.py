"""Apply reviewed, field-limited corrections to existing standalone quarters."""

import argparse
import csv
import math
from datetime import datetime, timezone

import pandas as pd
from validate_financial_eda import validate

from marketlens.pipeline.load_financial_gold import ROOT, connect, read_export

HISTORY = ROOT / "data/history"


def changes(old, new):
    for key in ("ticker", "period", "fy", "fp", "filed", "net_income"):
        if old[key] != new[key]:
            raise ValueError(f"Identity or income mismatch: {old['adsh']} {key}")
    keys = []
    if old["ticker"] == "WMT" and old["fy"] <= 2019:
        keys.extend(["revenue", "net_margin_pct", "operating_margin_pct"])
    if (
        old["revenue_growth_yoy_pct"] is None or (old["ticker"] == "WMT" and old["fy"] <= 2020)
    ) and new["revenue_growth_yoy_pct"] is not None:
        keys.extend(["prior_year_revenue", "revenue_growth_yoy_pct"])
    if (
        old["operating_cash_flow"] is None
        and new["free_cash_flow"] is not None
        and old["capex"] == new["capex"]
    ):
        keys.extend(["operating_cash_flow", "free_cash_flow", "fcf_source", "prior_cash_adsh"])
    for start, end, ratio in [
        ("opening_assets", "total_assets", "roa_pct"),
        ("opening_equity", "equity", "roe_pct"),
    ]:
        if old[start] is None and old[end] == new[end] and new[ratio] is not None:
            keys.extend([start, ratio])
    return {
        k: new[k]
        for k in keys
        if old[k] != new[k]
        and not (
            isinstance(old[k], float)
            and new[k] is not None
            and math.isclose(old[k], new[k], rel_tol=1e-12)
        )
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    snapshot = {
        row["adsh"]: row
        for row in read_export(HISTORY / "financial_history_gold.csv")
        if row["qtrs"] == 1
    }
    with connect() as db, db.cursor(dictionary=True) as cur:
        cur.execute("SELECT * FROM gold_financial_ratios FOR UPDATE")
        rows = cur.fetchall()
        plan = []
        for row in rows:
            if row["qtrs"] == 1 and (row["fy"] <= 2025 or row["opening_assets"] is None):
                patch = changes(row, snapshot[row["adsh"]])
                if patch:
                    plan.append((row["adsh"], patch))
        print(len(plan), "quarters with changes")
        if not args.apply or not plan:
            db.rollback()
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        with (HISTORY / f"mysql_before_repair_{stamp}.csv").open("x", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        for adsh, patch in plan:
            fields = ", ".join(f"`{k}`=%s" for k in patch)
            cur.execute(
                f"UPDATE gold_financial_ratios SET {fields} WHERE adsh=%s AND qtrs=1",
                [*patch.values(), adsh],
            )
            if cur.rowcount != 1:
                raise ValueError(adsh)
        cur.execute("SELECT * FROM gold_financial_ratios")
        validate(pd.DataFrame(cur.fetchall()))
        db.commit()


if __name__ == "__main__":
    main()
