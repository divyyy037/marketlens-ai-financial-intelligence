from pyspark.sql.types import StringType, StructField, StructType

from marketlens.pipeline.fsds_silver import (
    METRICS,
    clean_num,
    clean_sub,
    metric_coverage,
    quality_checks,
    standardize_metrics,
    universe_df,
)


def all_strings(names):
    """Raw Bronze columns are all text, so build test data the same way."""
    return StructType([StructField(n, StringType(), True) for n in names])


SUB_COLS = ["adsh", "cik", "name", "form", "fye", "period", "fy", "fp", "filed", "quarter"]
NUM_COLS = ["adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg", "value", "quarter"]


def make(spark):
    universe = universe_df(spark, [("AAA", "0000000001"), ("BBB", "0000000002")])
    sub = spark.createDataFrame([
        ("a-1", "1", "Alpha Inc", "10-K", "0930", "20250930", "2025", "FY", "20251101", "2025q4"),
        ("b-1", "2", "Beta Corp", "10-Q", "1231", "20250630", "2025", "Q2", "20250801", "2025q3"),
        ("z-1", "999", "Other Ltd", "10-K", "1231", "20241231", "2024", "FY", "20250201", "2025q1"),
    ], all_strings(SUB_COLS))
    num = spark.createDataFrame([
        ("a-1", "Revenues", "us-gaap/2025", "20250930", "4", "USD", None, None, "100", "2025q4"),
        ("a-1", "RevenueFromContractWithCustomerExcludingAssessedTax", "us-gaap/2025", "20250930",
         "4", "USD", None, None, "110", "2025q4"),  # higher priority than Revenues
        ("a-1", "Revenues", "us-gaap/2025", "20250930", "4", "USD", None, None, "100", "2025q4"),  # duplicate
        ("a-1", "Revenues", "us-gaap/2025", "20250930", "4", "USD", "Segment=Cloud", None, "40", "2025q4"),
        ("a-1", "Assets", "a-1", "20250930", "0", "USD", None, None, "500", "2025q4"),  # custom tag version
        ("b-1", "Assets", "us-gaap/2025", "20250630", "0", "USD", None, None, "900", "2025q3"),
        ("b-1", "NetIncomeLoss", "us-gaap/2025", "20250630", "1", "USD", None, None, "abc", "2025q3"),  # bad value
        ("z-1", "Revenues", "us-gaap/2024", "20241231", "4", "USD", None, None, "7", "2025q1"),
    ], all_strings(NUM_COLS))
    return universe, sub, num


def test_clean_sub_keeps_only_our_companies_and_types_columns(spark):
    universe, sub, _ = make(spark)
    out = clean_sub(sub, universe)
    rows = {r["adsh"]: r for r in out.collect()}
    assert set(rows) == {"a-1", "b-1"}
    assert str(rows["a-1"]["period"]) == "2025-09-30" and rows["a-1"]["fy"] == 2025
    assert rows["a-1"]["ticker"] == "AAA" and rows["a-1"]["fye"] == "0930"


def test_clean_num_filters_dedupes_and_drops_unparseable_values(spark):
    universe, sub, num = make(spark)
    facts = clean_num(num, clean_sub(sub, universe))
    assert facts.filter("ticker = 'AAA' and tag = 'Revenues' and segments is null").count() == 1
    assert facts.filter("adsh = 'z-1'").count() == 0           # not our company
    assert facts.filter("tag = 'NetIncomeLoss'").count() == 0  # value 'abc' became null, dropped
    assert dict(facts.dtypes)["value"] == "double" and dict(facts.dtypes)["ddate"] == "date"


def test_standardize_uses_priority_and_ignores_segments_and_custom_tags(spark):
    universe, sub, num = make(spark)
    facts = clean_num(num, clean_sub(sub, universe))
    metrics = standardize_metrics(facts, spark)
    revenue = metrics.filter("ticker = 'AAA' and metric = 'revenue'").collect()
    assert len(revenue) == 1 and revenue[0]["value"] == 110.0 and revenue[0]["qtrs"] == 4
    assert metrics.filter("ticker = 'AAA' and metric = 'total_assets'").count() == 0  # custom version
    assert metrics.filter("ticker = 'BBB' and metric = 'total_assets'").count() == 1


def test_coverage_shows_zero_where_metric_missing(spark):
    universe, sub, num = make(spark)
    metrics = standardize_metrics(clean_num(num, clean_sub(sub, universe)), spark)
    cov = {r["ticker"]: r.asDict() for r in metric_coverage(metrics).collect()}
    assert cov["AAA"]["revenue"] == 1 and cov["AAA"]["total_assets"] == 0
    assert set(METRICS) <= set(cov["AAA"])


def test_quality_checks_flag_missing_company_and_revenue(spark):
    universe, sub, num = make(spark)
    sub_s = clean_sub(sub, universe)
    facts = clean_num(num, sub_s)
    metrics = standardize_metrics(facts, spark)
    by_name = {r["check"]: r for r in quality_checks(sub_s, facts, metrics, ["AAA", "BBB", "CCC"])}
    assert by_name["every company has filings"]["status"] == "FAIL"
    assert by_name["no duplicate facts"]["status"] == "PASS"
    assert by_name["every company has a revenue metric"]["status"] == "WARN"
