# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Silver layer
# MAGIC Turns raw Bronze text into clean, typed tables **for our 10 companies only**.
# MAGIC The transformation code lives in `src/marketlens/pipeline/` (tested on a laptop);
# MAGIC this notebook just runs it. Silver tables are rebuilt from Bronze every time, so re-running is safe.

# COMMAND ----------
# Run this cell alone to show the dropdowns without starting the pipeline.
dbutils.widgets.dropdown("profile", "Divyansh", ["Divyansh", "Kunal"], "1. Dataset")
dbutils.widgets.dropdown(
    "action", "Preview",
    ["Preview", "Run Silver for Divyansh", "Run Silver for Kunal"],
    "2. Action",
)
print("Dataset:", dbutils.widgets.get("profile"), "| Action:", dbutils.widgets.get("action"))

# COMMAND ----------
import os
import sys

from marketlens_widgets import select_dataset


dataset = select_dataset(dbutils, "Silver")
table = dataset.table


# COMMAND ----------
# MAGIC %md ## Step 1 - Make the project code importable
# MAGIC Option A (best): in Databricks create a **Git folder** from your GitHub repo, then run this notebook from it.
# MAGIC Option B: upload `fsds_silver.py` and `prices_silver.py` into the same workspace folder as this notebook.

# COMMAND ----------
try:
    from marketlens.pipeline import fsds_silver as fs
    from marketlens.pipeline import prices_silver as ps
except ImportError:
    repo_src = os.path.abspath(os.path.join(os.getcwd(), "..", "..", "src"))  # notebooks/databricks -> repo/src
    if os.path.isdir(repo_src):
        sys.path.insert(0, repo_src)
        from marketlens.pipeline import fsds_silver as fs
        from marketlens.pipeline import prices_silver as ps
    else:  # Option B
        import fsds_silver as fs
        import prices_silver as ps
print("code loaded from:", fs.__file__)

# COMMAND ----------
# MAGIC %md ## Step 2 - Filings and facts for our companies

# COMMAND ----------
universe_rows = [(r["ticker"], r["cik"]) for r in spark.table(table("bronze_universe")).collect()]
universe = fs.universe_df(spark, universe_rows)
tickers = [t for t, _ in universe_rows]
print("companies:", tickers)

sub_silver = fs.clean_sub(spark.table(table("bronze_fsds_sub")), universe)
facts = fs.clean_num(spark.table(table("bronze_fsds_num")), sub_silver)
metrics = fs.standardize_metrics(facts, spark)


def save(df, name: str) -> None:
    df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(table(name))


save(sub_silver, "silver_filings")
save(facts, "silver_facts")
save(metrics, "silver_metrics")

# COMMAND ----------
# MAGIC %md ## Step 3 - Quality checks and the coverage report
# MAGIC `silver_facts` should be close to the total of the "ours" `num_rows` column from your latest laptop summary run.
# MAGIC Zeros in the coverage table are not errors; they tell you which company uses a tag we have not mapped yet.

# COMMAND ----------
results = fs.quality_checks(spark.table(table("silver_filings")), spark.table(table("silver_facts")),
                            spark.table(table("silver_metrics")), tickers)
for r in results:
    print(f"{r['status']:5} {r['check']:38} {r['detail']}")
assert not any(r["status"] == "FAIL" for r in results), "A quality check FAILED - read the list above"

display(fs.metric_coverage(spark.table(table("silver_metrics"))))

# COMMAND ----------
# MAGIC %md ## Step 4 - Look at real numbers
# MAGIC Revenue by period for one company. `qtrs` = 4 is a full year, 1 is one quarter.

# COMMAND ----------
display(spark.table(table("silver_metrics"))
        .filter("ticker = 'AAPL' and metric = 'revenue'").orderBy("ddate", "qtrs"))

# COMMAND ----------
# MAGIC %md ## Step 5 - Prices

# COMMAND ----------
clean, rejects = ps.clean_prices(spark.table(table("bronze_prices")))
save(clean, "silver_prices")
save(rejects, "silver_prices_rejects")
print("clean rows:", spark.table(table("silver_prices")).count(),
      "| rejected rows:", spark.table(table("silver_prices_rejects")).count())
display(spark.table(table("silver_prices_rejects")).limit(20))

# COMMAND ----------
# MAGIC %md ## Step 6 - Inspect the selected dataset

# COMMAND ----------
display(spark.table(table("silver_prices")).limit(20))
for name in ("bronze_universe", "bronze_fsds_sub", "bronze_fsds_num", "bronze_prices"):
    print(table(name), spark.table(table(name)).count(), "rows")
