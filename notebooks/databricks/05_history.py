# Databricks notebook source
# MAGIC %md
# MAGIC # Historical financials
# MAGIC Upload financial_history_gold.csv to /Volumes/workspace/default/marketlens/history/.
# MAGIC Preview first. Enable publication only after checking the quarter counts.

# COMMAND ----------
from marketlens_config import CATALOG, SCHEMA, VOLUME, table

source = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}/history/financial_history_gold.csv"
target = table("gold_financial_history")
schema = spark.table(table("gold_financial_ratios")).schema
raw = spark.read.option("header", True).option("mode", "FAILFAST").csv(source)
if set(raw.columns) != set(schema.fieldNames()) or len(raw.columns) != len(schema):
    raise ValueError("Expected the Financial Gold columns")
history = raw.selectExpr(
    *[f"CAST(`{f.name}` AS {f.dataType.simpleString()}) AS `{f.name}`" for f in schema]
)
history = history.where("fy BETWEEN 2016 AND 2025")
history.createOrReplaceTempView("history_preview")
display(
    spark.sql("""
    SELECT ticker, COUNT(*) AS quarters, MIN(period) AS first_period, MAX(period) AS last_period
    FROM history_preview GROUP BY ticker ORDER BY ticker
""")
)
bad = spark.sql("""
    SELECT * FROM history_preview
    WHERE ticker IS NULL OR adsh IS NULL OR period IS NULL OR filed IS NULL OR filed < period
       OR revenue IS NULL OR revenue <= 0 OR net_income IS NULL OR qtrs IS NULL OR qtrs <> 1
""")
if bad.take(1) or history.select("adsh").distinct().count() != history.count():
    raise ValueError("Invalid or duplicate filing")
if history.select("ticker", "period").distinct().count() != history.count():
    raise ValueError("Duplicate reporting period")
coverage = history.where("fy BETWEEN 2016 AND 2025").groupBy("ticker", "fy").count()
if coverage.count() != 100 or coverage.where("count <> 4").take(1):
    raise ValueError("Incomplete ten-year coverage")


# COMMAND ----------
def compare_existing():
    existing = spark.table(target).where("fy BETWEEN 2016 AND 2025").select(*history.columns)
    if existing.exceptAll(history).take(1):
        raise ValueError("Existing history differs or has duplicates. Review before publication.")
    return history.exceptAll(existing).count()


if history.count() != 400 or history.select("ticker", "fy", "fp").distinct().count() != 400:
    raise ValueError("Expected 400 unique fiscal quarters")
# COMMAND ----------
PUBLISH = False
if PUBLISH:
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {target} USING DELTA AS SELECT * FROM history_preview WHERE false"
    )
    missing = compare_existing()
    if missing:
        spark.sql(f"""MERGE INTO {target} t USING history_preview s
            ON s.adsh = t.adsh AND s.qtrs = t.qtrs
            WHEN NOT MATCHED THEN INSERT *""")
    if compare_existing():
        raise ValueError("Incomplete history after merge")
    print(target, "Verified 400 quarters across 10 companies. Previously missing:", missing)
else:
    print("Preview only. No tables changed.")
