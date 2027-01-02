import numpy as np
import pandas as pd
import pytest

from marketlens.pipeline.outlook import direction, evaluate, forecast


def statements():
    i = np.arange(56)
    return pd.DataFrame(
        {
            "ticker": "A",
            "company": "Alpha",
            "fy": 2000 + i // 4,
            "fp": ["Q1", "Q2", "Q3", "Q4"] * 14,
            "filed": pd.date_range("2000-04-01", periods=len(i), freq="QS"),
            "adsh": i,
            "revenue": 100 * 1.02**i,
            "net_income": 10 * 1.02**i,
            "net_margin_pct": 10.0,
            "health_score": 70.0,
        }
    )


def test_walk_forward_and_rollover():
    d = statements()
    report = forecast(d)
    last = report.iloc[-1]
    assert (last.target_fy, last.target_fp) == (2014, "Q1")
    assert last.revenue == pytest.approx(100 * 1.02**56)
    assert last.net_income == pytest.approx(last.revenue / 10)
    assert last.direction == "Stable"
    assert last.latest and pd.isna(last.target_filed)
    assert evaluate(report)["revenue"][0] == len(report) - 1
    d.loc[55, ["revenue", "health_score", "net_margin_pct"]] = [1, 0, -50]
    before = forecast(d).iloc[-2]
    assert before.revenue == report.iloc[-2].revenue
    assert before.health_score == report.iloc[-2].health_score
    assert before.net_income == report.iloc[-2].net_income
    assert before.actual_health_score == 0


def test_missing_health_or_quarter():
    d = statements()
    d.loc[55, "health_score"] = np.nan
    row = forecast(d).iloc[-1]
    assert pd.isna(row.direction) and row.profitability == "Profit"
    assert not forecast(d.drop(54)).latest.any()
    assert direction(65, 70) == "Declining"
    assert direction(75, 70) == "Improving"
    with pytest.raises(ValueError):
        forecast(pd.concat([d, d]))


def test_selection_and_ranges_ignore_unresolved_outcomes():
    from marketlens.pipeline.model_review import CUTOFF, KEYS, MODELS, ranges

    row = {"target_filed": "2023-06-01", "baseline_revenue": 100}
    for k in (*KEYS, "net_income"):
        row[k] = 10
        row["actual_" + k] = 12
        for i, name in enumerate(MODELS):
            row[name + "_" + k] = 11 + i
    rows = [row] * 40 + [dict(row, target_filed=CUTOFF, actual_revenue=1000)] * 100
    current = dict(row, origin=CUTOFF, baseline_revenue=200)
    ranges(rows, current)
    assert current["low_revenue"] == 6
    assert current["high_net_income"] == 14
    assert current["low_health_score"] == 8


def test_sensitivity_uses_single_input_resets():
    from marketlens.pipeline.model_review import candidates

    x = np.arange(80.0).reshape(40, 2)
    values = candidates({}, 0, x, x[:, 0], x[-1], True)
    assert values.shape == (2, 3)
    assert values[0, 1] < values[0, 0]
    assert np.all(values[1] == 0)
