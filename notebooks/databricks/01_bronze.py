# Databricks notebook source
# MAGIC %md
# MAGIC # 01 - Bronze layer
# MAGIC Loads the raw files you uploaded into Delta tables. **Bronze = raw data, kept as text,
# MAGIC nothing cleaned or dropped.** Cleaning happens in notebook 02 (Silver).
# MAGIC
# MAGIC Before running, upload into the volume (Catalog > your volume > Upload):
# MAGIC * `raw/fsds/`      the quarterly zip files, e.g. `2026q1.zip`
# MAGIC * `raw/prices/`    the CSV files from `data/bronze/prices/`
# MAGIC * `raw/universe/`  `universe.csv` from `data/bronze/sec/`

# COMMAND ----------
# Run this cell alone to show the dropdowns without starting the pipeline.
dbutils.widgets.dropdown("profile", "Divyansh", ["Divyansh", "Kunal"], "1. Dataset")
dbutils.widgets.dropdown(
    "action", "Preview",
    ["Preview", "Run Bronze for Divyansh", "Run Bronze for Kunal"],
    "2. Action",
)
print("Dataset:", dbutils.widgets.get("profile"), "| Action:", dbutils.widgets.get("action"))

# COMMAND ----------
import os
import zipfile

from pyspark.sql import functions as F

from marketlens_widgets import select_dataset

dataset = select_dataset(dbutils, "Bronze")
CATALOG = "workspace"
SCHEMA = "default"
VOLUME = dataset.volume

BASE = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"


table = dataset.table


# COMMAND ----------
# MAGIC %md ## Step 1 - Create the volume and folders (safe to re-run)

# COMMAND ----------
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{VOLUME}")
for folder in ("raw/fsds", "raw/prices", "raw/universe", "extracted/fsds"):
    os.makedirs(f"{BASE}/{folder}", exist_ok=True)
for folder in ("raw/fsds", "raw/prices", "raw/universe"):
    print(folder, "->", os.listdir(f"{BASE}/{folder}"))

# COMMAND ----------
# MAGIC %md ## Step 2 - Unzip sub.txt and num.txt from each quarter
# MAGIC Spark cannot read zip files directly, so we extract the two files we need.

# COMMAND ----------
def extract_quarter(zip_path: str, quarter: str) -> str:
    target = f"{BASE}/extracted/fsds/{quarter}"
    os.makedirs(target, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for member in ("sub.txt", "num.txt"):
            if not os.path.exists(f"{target}/{member}"):  # skip if already extracted
                zf.extract(member, target)
    return target


quarters = sorted(f[:-4] for f in os.listdir(f"{BASE}/raw/fsds") if f.endswith(".zip"))
print("quarters found:", quarters)
for q in quarters:
    extract_quarter(f"{BASE}/raw/fsds/{q}.zip", q)

# COMMAND ----------
# MAGIC %md ## Step 3 - Read the text files and save them as Bronze Delta tables
# MAGIC Re-running replaces only the quarter being loaded, so you never get duplicates.

# COMMAND ----------
def read_fsds_file(path: str, quarter: str):
    df = (spark.read
          .option("header", True)
          .option("sep", "\t")          # the files are tab-separated
          .option("quote", "")          # the SEC files do not use quote marks
          .option("inferSchema", False)  # Bronze keeps everything as text
          .csv(path))
    return (df.withColumn("quarter", F.lit(quarter))
              .withColumn("_source_file", F.col("_metadata.file_path"))
              .withColumn("_ingested_at", F.current_timestamp()))


def write_bronze(df, name: str, quarter: str) -> None:
    full = table(name)
    if spark.catalog.tableExists(full):
        (df.write.format("delta").mode("overwrite")
           .option("replaceWhere", f"quarter = '{quarter}'").saveAsTable(full))
    else:
        df.write.format("delta").partitionBy("quarter").saveAsTable(full)


for q in quarters:
    base = f"{BASE}/extracted/fsds/{q}"
    write_bronze(read_fsds_file(f"{base}/sub.txt", q), "bronze_fsds_sub", q)
    write_bronze(read_fsds_file(f"{base}/num.txt", q), "bronze_fsds_num", q)
    print("loaded", q)

# COMMAND ----------
# MAGIC %md ## Step 4 - Prices and the company list

# COMMAND ----------
prices = (spark.read.option("header", True).csv(f"{BASE}/raw/prices/*.csv")
          .withColumn("_source_file", F.col("_metadata.file_path"))
          .withColumn("_ingested_at", F.current_timestamp()))
prices.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(table("bronze_prices"))

universe = spark.read.option("header", True).csv(f"{BASE}/raw/universe/universe.csv")
universe.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(table("bronze_universe"))

# COMMAND ----------
# MAGIC %md ## Check your work
# MAGIC Compare with the numbers printed by `python -m marketlens.ingestion.fsds --summarize` on your laptop.
# MAGIC The total `num` rows per quarter should match **exactly** (for example 3,690,955 for 2026q1).

# COMMAND ----------
for name in ("bronze_fsds_sub", "bronze_fsds_num", "bronze_prices", "bronze_universe"):
    print(f"{name:18} {spark.table(table(name)).count():>12,} rows")
display(spark.table(table("bronze_fsds_num")).groupBy("quarter").count().orderBy("quarter"))
