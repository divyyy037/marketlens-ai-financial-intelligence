from marketlens.pipeline.prices_silver import clean_prices

COLS = ["ticker", "date", "open", "high", "low", "close", "adj_close", "volume",
        "dividends", "stock_splits"]


def test_clean_prices_splits_good_and_bad_rows(spark):
    raw = spark.createDataFrame([
        ("AAA", "2026-01-02", "10", "12", "9", "11", "11", "1000", "0", "0"),
        ("AAA", "2026-01-02", "10", "12", "9", "11", "11", "1000", "0", "0"),  # duplicate
        ("AAA", "2026-01-05", "10", "8", "9", "9", "9", "500", "0", "0"),      # high < low
        ("AAA", "2026-01-06", "10", "12", "9", "-1", "-1", "500", "0", "0"),   # negative close
        ("BBB", "2026-01-02", "20", "21", "19", "20", "20", "0", "0", "0"),    # zero volume is allowed
    ], COLS)
    clean, rejects = clean_prices(raw)
    assert clean.count() == 2 and rejects.count() == 2
    assert dict(clean.dtypes)["date"] == "date" and dict(clean.dtypes)["volume"] == "bigint"
