"""Build a standalone Databricks source notebook for the ten-year snapshot."""

import base64
import gzip
import hashlib
import json
from itertools import product

from marketlens.pipeline.load_financial_gold import ROOT, TYPES, read_export
from marketlens.pipeline.load_price_gold import TICKERS

FOLDER = ROOT / "data/history"


def validate(rows):
    expected = set(product(TICKERS, range(2016, 2026), ("Q1", "Q2", "Q3", "Q4")))
    if len(rows) != len(expected) or {(r["ticker"], r["fy"], r["fp"]) for r in rows} != expected:
        raise ValueError("Expected every fiscal quarter exactly once")
    if len({(r["ticker"], r["period"]) for r in rows}) != len(rows):
        raise ValueError("Repeated period")
    for r in rows:
        if r["qtrs"] != 1 or not r["revenue"] or r["revenue"] <= 0 or r["net_income"] is None:
            raise ValueError("Invalid financial record")


def build():
    rows = [
        r for r in read_export(FOLDER / "financial_history_gold.csv") if 2016 <= r["fy"] <= 2025
    ]
    validate(rows)
    payload = json.dumps(rows, default=str).encode()
    digest = hashlib.sha256(payload).hexdigest()
    encoded = base64.b64encode(gzip.compress(payload, mtime=0)).decode()
    schema = {k: ("STRING" if "CHAR" in v else v) for k, v in TYPES.items()}
    source = f'''# Databricks notebook source
# MAGIC %md
# MAGIC # MarketLens financial history FY2016–2025
# MAGIC Run all to validate, insert missing quarters and verify all 40 fields.
# COMMAND ----------
import base64, gzip, hashlib, json
from datetime import date
from decimal import Decimal
payload = gzip.decompress(base64.b64decode("{encoded}"))
if hashlib.sha256(payload).hexdigest() != "{digest}":
    raise ValueError("Snapshot checksum mismatch")
schema = {schema!r}
def typed(v, kind):
    if v is None:
        return None
    if kind == "DATE":
        return date.fromisoformat(v)
    if kind.startswith("DECIMAL"):
        return Decimal(v)
    if kind == "DOUBLE":
        return float(v)
    return v
records = [tuple(typed(r[k], t) for k,t in schema.items()) for r in json.loads(payload)]
history = spark.createDataFrame(records, ", ".join("`"+k+"` "+t for k,t in schema.items()))
target = "workspace.default.gold_financial_history"
'''
    template = (ROOT / "notebooks/databricks/05_history.py").read_text()
    source += template[template.index("history.createOrReplaceTempView") :]
    source = source.replace("PUBLISH = False", "PUBLISH = True")
    compile(source, "history", "exec")
    path = FOLDER / "MarketLens_FY2016_2025.py"
    path.write_text(source, encoding="utf-8")
    print(path, len(rows), digest)


if __name__ == "__main__":
    build()
