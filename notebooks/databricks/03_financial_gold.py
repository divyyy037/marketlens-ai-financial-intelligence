# Databricks notebook source
# MAGIC %md
# MAGIC # 03 Financial Gold
# MAGIC Run from notebooks/databricks in your financial branch Git folder.
# MAGIC Preview first. The last cell only creates a table when explicitly enabled.

# COMMAND ----------
# Run this cell alone to show the dropdowns without starting the pipeline.
dbutils.widgets.dropdown("profile", "Divyansh", ["Divyansh", "Kunal"], "1. Dataset")
dbutils.widgets.dropdown(
    "action", "Preview",
    ["Preview", "Run Financial Gold for Divyansh", "Run Financial Gold for Kunal"],
    "2. Action",
)
print("Dataset:", dbutils.widgets.get("profile"), "| Action:", dbutils.widgets.get("action"))

# COMMAND ----------
import sys
from pathlib import Path

from marketlens_widgets import select_dataset

dataset = select_dataset(dbutils, "Financial Gold")
table = dataset.table

if Path("financial_gold.py").is_file():
    # Manual upload: put the Python module beside this notebook.
    sys.path.insert(0, str(Path.cwd()))
    from financial_gold import build_financial_gold, validate_gold
else:
    sys.path.insert(0, str(Path.cwd().parents[1] / "src"))
    from marketlens.pipeline.financial_gold import build_financial_gold, validate_gold

target = table("gold_financial_ratios")
gold = build_financial_gold(
    spark.table(table("silver_metrics")), spark.table(table("silver_facts"))
)

# COMMAND ----------
expected = {r.ticker for r in spark.table(table("bronze_universe")).select("ticker").collect()}
validate_gold(gold, expected)
gold.createOrReplaceTempView("financial_preview")
display(spark.sql("""
    SELECT qtrs, duration, COUNT(*) AS periods, COUNT(net_margin_pct) AS net_margins,
           COUNT(current_ratio) AS liquidity_ratios, COUNT(free_cash_flow) AS cash_flows,
           COUNT(candidate_gross_profit) AS estimates,
           SUM(CASE WHEN fcf_source = 'derived' THEN 1 ELSE 0 END) AS derived_fcf,
           COUNT(roa_pct) AS roa_rows, COUNT(roe_pct) AS roe_rows,
           COUNT(revenue_growth_yoy_pct) AS revenue_growth_rows,
           COUNT(net_income_growth_yoy_pct) AS income_growth_rows
    FROM financial_preview GROUP BY qtrs, duration ORDER BY qtrs
"""))
display(spark.sql("""
    SELECT ticker, fy, fp, period, fcf_source, free_cash_flow,
           roa_pct, roe_pct, revenue_growth_yoy_pct, net_income_growth_yoy_pct
    FROM financial_preview WHERE qtrs = 1 ORDER BY ticker, period
"""))
display(gold.orderBy("ticker", "period", "filed", "qtrs"))

# COMMAND ----------
# Change to True after checking the preview. Existing tables are never overwritten.
CREATE_TABLE = False
if CREATE_TABLE:
    validate_gold(gold, expected)
    gold.createOrReplaceTempView("financial_preview")
    spark.sql(f"CREATE TABLE {target} USING DELTA AS SELECT * FROM financial_preview")
    print(target, spark.table(target).count(), "rows saved")
else:
    print("Preview only. No Delta table written.")

