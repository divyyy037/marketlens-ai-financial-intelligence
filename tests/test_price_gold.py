"""Check the same window SQL locally and in the Spark CI job."""

import math
import sqlite3
from statistics import stdev

import pytest

from marketlens.pipeline.price_gold import PRICE_SQL, build_price_gold


class SampleDeviation:
    def __init__(self):
        self.values = []

    def step(self, x):
        if x is not None:
            self.values.append(x)

    def inverse(self, x):
        if x is not None:
            self.values.remove(x)

    def value(self):
        return stdev(self.values) if len(self.values) >= 2 else None

    finalize = value


def calculate(frame):
    with sqlite3.connect(":memory:") as db:
        db.create_function("SQRT", 1, math.sqrt)
        db.create_window_function("STDDEV_SAMP", 1, SampleDeviation)
        frame.to_sql("price_silver_input", db, index=False)
        import pandas as pd

        return pd.read_sql_query(PRICE_SQL, db).sort_values(["ticker", "date"])


@pytest.mark.skipif(
    not hasattr(sqlite3.Connection, "create_window_function"), reason="Python 3.11+"
)
def test_windows():
    import pandas as pd

    frame = pd.DataFrame(
        [
            (ticker, day, 1.0, 1.0, 1.0, 1.0, float(day), day, 0.0, 0.0)
            for day in range(52, 0, -1)
            for ticker in ("A", "B")
        ],
        columns=[
            "ticker",
            "date",
            "open",
            "high",
            "low",
            "close",
            "adj_close",
            "volume",
            "dividends",
            "stock_splits",
        ],
    )
    result = calculate(frame)
    assert len(result) == 104
    for _, rows in result.groupby("ticker"):
        assert pd.isna(rows.iloc[0].return_1d_pct)
        assert rows.iloc[1].return_1d_pct == 100
        assert rows.iloc[19].sma_20 == 10.5
        assert rows.iloc[20].return_20d_pct == 2000
        assert rows.iloc[49].sma_50 == 25.5
        assert rows.iloc[51].avg_volume_20 == 42.5
        assert rows.volatility_20d_annualized_pct.count() == 32
        assert rows.iloc[51].volatility_20d_annualized_pct == pytest.approx(
            stdev(100 / i for i in range(32, 52)) * 252**0.5
        )


def test_spark_prices(spark):
    frame = spark.createDataFrame(
        [("A", i, 1.0, 1.0, 1.0, 1.0, float(i), 100, 0.0, 0.0) for i in range(1, 52)],
        [
            "ticker",
            "date",
            "open",
            "high",
            "low",
            "close",
            "adj_close",
            "volume",
            "dividends",
            "stock_splits",
        ],
    )
    rows = build_price_gold(frame).orderBy("date").collect()
    assert rows[49].sma_50 == 25.5
    with pytest.raises(ValueError):
        build_price_gold(frame.union(frame))
    with pytest.raises(ValueError):
        build_price_gold(frame.withColumn("adj_close", frame.adj_close * 0))
