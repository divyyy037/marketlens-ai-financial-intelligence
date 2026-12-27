# Databricks notebook source
# MAGIC %md
# MAGIC # 04 Price Gold
# MAGIC Run the widget cell, select your profile and matching action, then run all to preview.

# COMMAND ----------
dbutils.widgets.dropdown("profile", "Divyansh", ["Divyansh", "Kunal"], "1. Dataset")
dbutils.widgets.dropdown(
    "action", "Preview",
    ["Preview", "Run Price Gold for Divyansh", "Run Price Gold for Kunal"],
    "2. Action",
)
print("Dataset:", dbutils.widgets.get("profile"), "| Action:", dbutils.widgets.get("action"))

# COMMAND ----------
import sys
from pathlib import Path
from marketlens_widgets import select_dataset

dataset = select_dataset(dbutils, "Price Gold")
sys.path.insert(0, str(Path.cwd().parents[1] / "src"))
from marketlens.pipeline.price_gold import build_price_gold

source = dataset.table("silver_prices")
target = dataset.table("gold_prices")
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
    if select_dataset(dbutils, "Price Gold") != dataset:
        raise ValueError("Profile changed. Run the notebook again.")
    if gold_prices.count() != prices.count():
        raise ValueError("Gold and Silver row counts differ")
    spark.sql(f"CREATE TABLE {target} USING DELTA AS SELECT * FROM price_gold_preview")
    print(target, spark.table(target).count(), "rows saved")
else:
    print("Preview only. No Delta table written.")
