import pandas as pd

from marketlens.pipeline.loss_risk import quarters, samples, train


def panel():
    return pd.DataFrame(
        [
            {
                "ticker": ticker,
                "period": str(day.date()),
                "filed": str((day + pd.Timedelta(days=25)).date()),
                "fy": day.year,
                "fp": "Q" + str(day.quarter),
                "revenue": 100,
                "net_income": -5 if i % cycle == 0 else 5,
            }
            for ticker, cycle in [("A", 4), ("B", 2)]
            for i, day in enumerate(pd.date_range("2020-03-31", periods=20, freq="QE"))
        ]
    )


def test_loss_training_respects_filing_cutoff():
    d = panel()
    a = train(d, {"A"})
    last = a[a.latest]
    assert (last.expanded_rows == 2 * last.original_rows).all()
    assert last.loss.isna().all()
    d.loc[d.period == "2024-12-31", "net_income"] = -900
    b = train(d, {"A"})
    assert a.loc[~a.latest, "expanded"].equals(b.loc[~b.latest, "expanded"])
    assert not samples(d.drop(16)).query("ticker=='A' and fy==2024").shape[0]


def test_q4_requires_comparable_ytd():
    d = panel().iloc[2:4].copy()
    d["sec_fp"] = ["Q3", "FY"]
    d["sec_fy"] = 2020
    d["adsh"] = ["a", "b"]
    for k in ["net_income", "revenue"]:
        d[k + "_start"] = "2020-01-01"
        d[k + "_tag"] = k
        d[k + "_direct"] = None
    d["revenue"] = [300, 410]
    d["net_income"] = [5, -2]
    assert quarters(d).net_income.tolist() == [-7]
    d.loc[d.sec_fp == "FY", "net_income_tag"] = "other"
    assert quarters(d).empty
