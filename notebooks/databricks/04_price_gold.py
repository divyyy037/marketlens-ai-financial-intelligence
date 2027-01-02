# Databricks notebook source
# MAGIC %md
# MAGIC # 04 Price Gold
# MAGIC Run all to preview workspace.default.silver_prices. Table creation is disabled by default.

# COMMAND ----------
import sys
from pathlib import Path
from marketlens_config import table
sys.path.insert(0, str(Path.cwd().parents[1] / "src"))
from marketlens.pipeline.price_gold import build_price_gold

source = table("silver_prices")
target = table("gold_prices")
print(source, "->", target)
prices = spark.table(source)
gold_prices = build_price_gold(prices)
gold_prices.createOrReplaceTempView("price_gold_preview")

# COMMAND ----------
display(spark.sql("""
    SELECT ticker, MIN(date) AS first_day, MAX(date) AS last_day,
           COUNT(*) AS sessions, COUNT(return_1d_pct) AS daily_returns,
           COUNT(sma_20) AS averages_20, COUNT(sma_50) AS averages_50,
           COUNT(volatility_20d_annualized_pct) AS volatilities
    FROM price_gold_preview GROUP BY ticker ORDER BY ticker
"""))
display(gold_prices.orderBy(gold_prices.date.desc(), "ticker").limit(50))

# COMMAND ----------
CREATE_TABLE = False
if CREATE_TABLE:
    if gold_prices.count() != prices.count():
        raise ValueError("Gold and Silver row counts differ")
    spark.sql(f"CREATE TABLE {target} USING DELTA AS SELECT * FROM price_gold_preview")
    print(target, spark.table(target).count(), "rows saved")
else:
    print("Preview only. No Delta table written.")
