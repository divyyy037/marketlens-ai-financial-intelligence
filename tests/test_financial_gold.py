"""Run the same SQL locally without requiring a JVM."""
import sqlite3
from collections import namedtuple
from unittest.mock import Mock

import pytest

from marketlens.pipeline.financial_gold import GOLD_SQL, build_financial_gold, validate_gold

SCHEMA = """
CREATE TABLE ml_metrics(ticker,cik,adsh,form,filed,period,fy,fp,qtrs,ddate,uom,metric,value);
CREATE TABLE ml_facts(adsh,ddate,qtrs,uom,version,segments,coreg,tag,value);
"""


def sample(db):
    db.executescript(SCHEMA)
    db.executemany(
        "INSERT INTO ml_metrics VALUES ('X',1,'a','10-Q',7,6,2026,'Q2',?,6,'USD',?,?)",
        [(1, 'revenue', 100), (1, 'net_income', -5), (4, 'net_income', 400),
         (2, 'revenue', 0), (2, 'gross_profit', 42), (2, 'operating_cash_flow', 50),
         (2, 'capex', 12), (0, 'current_assets', 75), (0, 'current_liabilities', 50),
         (0, 'long_term_debt', 10), (0, 'equity', 0)],
    )
    db.execute("INSERT INTO ml_facts VALUES "
               "('a',6,1,'USD','us-gaap/2026',NULL,NULL,'CostOfRevenue',60)")


def test_same_period_and_missing_values():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    sample(db)
    quarter, half = db.execute(GOLD_SQL + " ORDER BY f.qtrs").fetchall()
    db.close()
    assert quarter["net_margin_pct"] == -5
    assert quarter["current_ratio"] == half["current_ratio"] == 1.5
    assert quarter["long_term_debt_to_equity"] is None
    assert quarter["gross_margin_pct"] is None
    assert quarter["candidate_gross_profit"] == 40
    assert quarter["free_cash_flow"] is None
    assert half["free_cash_flow"] == 38
    assert half["gross_margin_pct"] is None
    assert half["candidate_gross_profit"] is None


def test_validation():
    row = namedtuple("Key", "ticker adsh period filed qtrs")("X", "a", 6, 7, 1)
    df = Mock()
    df.select.return_value.collect.return_value = [row]
    validate_gold(df, {"X"})
    with pytest.raises(ValueError, match="companies"):
        validate_gold(df, {"X", "Y"})
    df.select.return_value.collect.return_value = [row, row]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_gold(df, {"X"})


def test_spark_gold(spark):
    db = sqlite3.connect(":memory:")
    sample(db)

    def frame(table, schema):
        return spark.createDataFrame(db.execute(f"SELECT * FROM {table}").fetchall(), schema)

    metrics = frame("ml_metrics", "ticker string,cik int,adsh string,form string,filed int,"
                    "period int,fy int,fp string,qtrs int,ddate int,uom string,metric string,"
                    "value int")
    facts = frame("ml_facts", "adsh string,ddate int,qtrs int,uom string,version string,"
                  "segments string,coreg string,tag string,value int")
    db.close()
    gold = build_financial_gold(metrics, facts)
    validate_gold(gold, {"X"})
    assert [r.free_cash_flow for r in gold.orderBy("qtrs").collect()] == [None, 38]
