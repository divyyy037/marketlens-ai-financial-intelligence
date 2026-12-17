"""Bronze -> Silver for daily prices (PySpark): typed columns, no duplicates, rejects kept aside."""
from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

try:  # normal case: the project is importable as a package
    from marketlens.pipeline.fsds_silver import try_cast, try_date
except ImportError:  # fallback: fsds_silver.py was uploaded next to the notebook
    from fsds_silver import try_cast, try_date


def clean_prices(prices_raw: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Return (clean, rejects). Rejected rows are kept for inspection, never silently lost."""
    typed = prices_raw.select(
        "ticker",
        try_date("date", "yyyy-MM-dd").alias("date"),
        *[try_cast(c, "double").alias(c) for c in
          ("open", "high", "low", "close", "adj_close", "dividends", "stock_splits")],
        try_cast("volume", "bigint").alias("volume"),
    )
    # if the same ticker+date appears twice, keep one row (all columns are equally "latest" in Bronze)
    window = Window.partitionBy("ticker", "date").orderBy(F.col("close").desc_nulls_last())
    deduped = typed.withColumn("rn", F.row_number().over(window)).filter("rn = 1").drop("rn")

    valid = (
        F.col("date").isNotNull() & (F.col("close") > 0) & (F.col("high") >= F.col("low"))
        & F.col("volume").isNotNull() & (F.col("volume") >= 0)
    )
    clean = deduped.filter(valid)
    rejects = deduped.filter(~valid | valid.isNull())
    return clean, rejects
