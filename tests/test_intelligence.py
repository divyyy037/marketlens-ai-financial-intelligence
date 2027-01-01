import pandas as pd

from marketlens.pipeline.intelligence import build, examples


def fixture():
    return pd.DataFrame(
        [
            {
                "ticker": t,
                "period": str(q.end_time.date()),
                "filed": str((q.end_time + pd.Timedelta(days=30)).date()),
                "fy": q.year,
                "fp": f"Q{q.quarter}",
                "net_income": income,
                "revenue": 100,
            }
            for t, income in zip("ABC", [-10, 20, 30], strict=True)
            for q in pd.period_range("2022Q1", periods=14, freq="Q")
        ]
    )


def test_labels_require_consecutive_quarters():
    panel = fixture()
    d = examples(panel)
    a = d[d.ticker == "A"]
    assert a.event.iloc[0] and a.known.iloc[0] == a.filed.iloc[2]
    assert a.event.tail(2).isna().all()
    assert pd.isna(examples(panel.drop(index=6)).iloc[0].event)


def test_peer_exclusion_and_screen():
    peers = pd.DataFrame({"ticker": list("ABC"), "group": "Example", "name": list("ABC")})
    result = build(fixture(), peers)
    first = result["rows"][0]
    assert first["median"] == 25 and first["peers"] == ["B", "C"]
    assert first["flag"] and len(first["drivers"]) == 2
    assert result["evaluation"]["events"] == 5
    peers.loc[0, "group"] = "Other"
    assert build(fixture(), peers)["rows"][0]["median"] is None
