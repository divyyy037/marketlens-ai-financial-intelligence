"""Bronze -> Silver transformations for the SEC Financial Statement Data Sets (PySpark).

Bronze = the raw text columns exactly as read from sub.txt / num.txt (all strings).
Silver = only our companies, real data types, no duplicates, standardized metrics.

Every function takes DataFrames and returns DataFrames, so the same code runs in a
Databricks notebook and in the local tests.

Background on the two source tables:
  sub.txt  one row per filing (adsh = accession number, cik, form, period, fy, fp, filed ...)
  num.txt  one row per reported number (adsh, tag, version, ddate, qtrs, uom, value ...)
  qtrs     0 = a point in time (balance sheet), 1 = three months, 4 = a full year
  version  'us-gaap/2025' for standard tags; a company's own filing id for custom tags
"""
from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

# (standard metric, us-gaap tag, priority). Lower priority number wins when a filing
# reports more than one tag for the same idea. A STARTER list: the coverage report
# (metric_coverage) shows where a company uses a tag we have not mapped yet.
METRIC_MAP: list[tuple[str, str, int]] = [
    ("revenue", "RevenueFromContractWithCustomerExcludingAssessedTax", 1),
    ("revenue", "Revenues", 2),
    ("revenue", "SalesRevenueNet", 3),
    ("revenue", "RevenueFromContractWithCustomerIncludingAssessedTax", 4),
    ("gross_profit", "GrossProfit", 1),
    ("operating_income", "OperatingIncomeLoss", 1),
    ("net_income", "NetIncomeLoss", 1),
    ("net_income", "ProfitLoss", 2),
    ("eps_diluted", "EarningsPerShareDiluted", 1),
    ("total_assets", "Assets", 1),
    ("current_assets", "AssetsCurrent", 1),
    ("total_liabilities", "Liabilities", 1),
    ("current_liabilities", "LiabilitiesCurrent", 1),
    ("equity", "StockholdersEquity", 1),
    ("equity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", 2),
    ("cash", "CashAndCashEquivalentsAtCarryingValue", 1),
    ("long_term_debt", "LongTermDebtNoncurrent", 1),
    ("long_term_debt", "LongTermDebt", 2),
    ("operating_cash_flow", "NetCashProvidedByUsedInOperatingActivities", 1),
    ("capex", "PaymentsToAcquirePropertyPlantAndEquipment", 1),
    ("capex", "PaymentsToAcquireProductiveAssets", 2),
]
METRICS = sorted({m for m, _, _ in METRIC_MAP})
NUM_KEY = ["adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg"]


def universe_df(spark: SparkSession, rows: list[tuple[str, str]]) -> DataFrame:
    """rows = [(ticker, cik_string), ...] -> DataFrame(ticker, cik:long)."""
    return spark.createDataFrame(rows, ["ticker", "cik"]).withColumn("cik", F.col("cik").cast("long"))


def try_cast(col: str, dtype: str) -> F.Column:
    """Cast that returns NULL for malformed text. Newer Spark versions run in ANSI mode,
    where a plain .cast('double') on the text 'abc' would crash the whole job."""
    return F.expr(f"try_cast(`{col}` as {dtype})")


def try_date(col: str, fmt: str = "yyyyMMdd") -> F.Column:
    return F.to_date(F.try_to_timestamp(F.col(col), F.lit(fmt)))


def _text_or_null(df: DataFrame, name: str) -> F.Column:
    if name not in df.columns:
        return F.lit(None).cast("string")
    return F.when(F.trim(F.col(name)) == "", None).otherwise(F.col(name))


def clean_sub(sub_raw: DataFrame, universe: DataFrame) -> DataFrame:
    """Keep only our companies' filings and give the columns proper types."""
    df = sub_raw.withColumn("cik", try_cast("cik", "bigint"))
    df = df.join(F.broadcast(universe), "cik", "inner")
    return df.select(
        "ticker", "cik", "adsh", "name", "form",
        _text_or_null(df, "fye").alias("fye"),  # fiscal year end as MMDD, e.g. 0930
        try_date("period").alias("period"),
        try_cast("fy", "int").alias("fy"),
        "fp",
        try_date("filed").alias("filed"),
        "quarter",
    ).dropDuplicates(["adsh"])


def clean_num(num_raw: DataFrame, sub_silver: DataFrame) -> DataFrame:
    """Keep numbers that belong to our filings, type them, and remove exact duplicates."""
    df = num_raw
    for col in ("segments", "coreg"):  # 'segments' only exists in newer data sets
        df = df.withColumn(col, _text_or_null(num_raw, col))
    filings = sub_silver.select("adsh", "ticker", "cik", "form", "fy", "fp", "period", "filed")
    df = df.join(F.broadcast(filings), "adsh", "inner")
    df = df.select(
        "ticker", "cik", "adsh", "form", "fy", "fp", "period", "filed",
        "tag", "version",
        try_date("ddate").alias("ddate"),
        try_cast("qtrs", "int").alias("qtrs"),
        "uom", "segments", "coreg",
        try_cast("value", "double").alias("value"),
        "quarter",
    )
    return df.filter(F.col("value").isNotNull()).dropDuplicates(NUM_KEY)


def standardize_metrics(facts: DataFrame, spark: SparkSession) -> DataFrame:
    """Pick one value per company, filing, period and standard metric.

    Only company-wide numbers are used (no segment breakdowns, no co-registrants) and
    only standard us-gaap tags. When several tags describe the same metric, the one
    with the lowest priority number wins."""
    mapping = spark.createDataFrame(METRIC_MAP, ["metric", "tag", "priority"])
    base = facts.filter(
        F.col("segments").isNull() & F.col("coreg").isNull() & F.col("version").startswith("us-gaap")
    )
    joined = base.join(F.broadcast(mapping), "tag", "inner")
    window = Window.partitionBy("adsh", "ddate", "qtrs", "uom", "metric").orderBy("priority")
    ranked = joined.withColumn("rn", F.row_number().over(window)).filter("rn = 1")
    return ranked.select("ticker", "cik", "adsh", "form", "fy", "fp", "period", "filed",
                         "metric", "tag", "ddate", "qtrs", "uom", "value")


def metric_coverage(metrics: DataFrame) -> DataFrame:
    """Table of ticker x metric: how many filings reported it. Zeros reveal mapping gaps."""
    return (metrics.groupBy("ticker").pivot("metric", METRICS)
            .agg(F.countDistinct("adsh")).fillna(0).orderBy("ticker"))


def quality_checks(sub_silver: DataFrame, facts: DataFrame, metrics: DataFrame,
                   expected_tickers: list[str]) -> list[dict]:
    """Return a list of {check, status, detail}. Status is PASS, WARN or FAIL."""
    results: list[dict] = []

    def add(check: str, ok: bool, detail: str, severity: str = "FAIL") -> None:
        results.append({"check": check, "status": "PASS" if ok else severity, "detail": detail})

    n_sub, n_facts = sub_silver.count(), facts.count()
    add("filings exist", n_sub > 0, f"{n_sub} filings")
    add("facts exist", n_facts > 0, f"{n_facts} fact rows")

    present = {r["ticker"] for r in sub_silver.select("ticker").distinct().collect()}
    missing = sorted(set(expected_tickers) - present)
    add("every company has filings", not missing, f"missing: {missing}" if missing else "all present")

    null_keys = facts.filter(
        F.col("adsh").isNull() | F.col("tag").isNull() | F.col("ddate").isNull()
    ).count()
    add("no null keys in facts", null_keys == 0, f"{null_keys} rows with a null key")

    distinct_keys = facts.select(*NUM_KEY).distinct().count()
    add("no duplicate facts", distinct_keys == n_facts, f"{n_facts - distinct_keys} duplicates")

    have_revenue = {r["ticker"] for r in metrics.filter("metric = 'revenue'")
                    .select("ticker").distinct().collect()}
    no_rev = sorted(set(expected_tickers) - have_revenue)
    add("every company has a revenue metric", not no_rev,
        f"no revenue for: {no_rev}" if no_rev else "all present", severity="WARN")
    return results
