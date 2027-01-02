import sqlite3
from pathlib import Path


def test_margin_preview():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("ATTACH ':memory:' AS market")
    db.executescript("""
        CREATE TABLE market.silver_metrics
          (ticker, adsh, form, filed, period, fy, fp, qtrs, ddate, uom, metric, value);
        CREATE TABLE market.silver_facts
          (adsh, ddate, qtrs, uom, version, segments, coreg, tag, value);
        INSERT INTO market.silver_facts VALUES
          ('a',6,1,'USD','us-gaap/2026',NULL,NULL,'CostOfRevenue',60),
          ('a',6,1,'USD','us-gaap/2026','part',NULL,'CostOfRevenue',15);
    """)
    db.executemany(
        "INSERT INTO market.silver_metrics VALUES "
        "('X','a','10-Q',7,6,2026,'Q2',?,?,'USD',?,?)",
        [(1, 6, 'revenue', 100), (1, 6, 'net_income', -5), (1, 3, 'revenue', 999),
         (2, 6, 'revenue', 0), (2, 6, 'net_income', 10), (2, 6, 'gross_profit', 20)],
    )
    sql = (Path(__file__).parents[1] / "sql/financial_margins.sql").read_text()
    quarter, half = db.execute(sql.replace("workspace.default.", "market.")).fetchall()
    assert quarter["net_margin_pct"] == -5
    assert quarter["gross_margin_pct"] is None
    assert quarter["candidate_gross_profit"] == 40
    assert half["net_margin_pct"] is None
    assert half["gross_profit"] == 20
    assert half["candidate_gross_profit"] is None
    db.close()
