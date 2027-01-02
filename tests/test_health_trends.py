import pandas as pd
import pytest

from marketlens.pipeline.health_trends import analyze


def sample():
    return pd.DataFrame(
        [
            {
                "company": "Apple",
                "ticker": "AAPL",
                "fp": "Q1",
                "fy": y,
                "period": f"{y}-01-01",
                "filed": f"{y}-02-01",
                "adsh": str(y),
                "annual_difference": False,
                "cash_basis": "total",
                "revenue": 100 * 1.1 ** (y - 2016),
                "net_income": 10,
                "free_cash_flow": 5,
                "net_margin_pct": 10,
                "operating_margin_pct": 10,
                "operating_cash_margin_pct": 10,
                "fcf_margin_pct": 5,
                "current_ratio": 1,
                "equity_to_assets_pct": 30,
                "health_score": 70,
            }
            for y in range(2016, 2022)
        ]
    )


def test_same_period_no_future_and_floor():
    d = sample()
    d.loc[4, "net_margin_pct"] = 15
    d.loc[5, "net_margin_pct"] = 100
    rows, alerts = analyze(pd.concat([d, d.assign(fp="Q2", net_margin_pct=70)]))
    assert alerts.fp.tolist() == ["Q1", "Q1"]
    assert alerts.history_count.tolist() == [4, 5]
    assert alerts.threshold.tolist() == [5, 5]
    assert analyze(d.iloc[:5])[1].iloc[0].equals(alerts.iloc[0])
    assert rows.iloc[0].metrics_checked == 0


def test_change_and_missing_comparisons():
    d = sample()
    d.loc[5, ["health_score", "net_income", "cash_basis"]] = [65, -1, "other"]
    last = analyze(d)[0].iloc[-1]
    assert last.score_trend == "Declining"
    assert last.revenue_cagr_5y_pct == pytest.approx(10)
    assert pd.isna(last.net_income_cagr_3y_pct)
    assert pd.isna(last.free_cash_flow_change_yoy)
    assert last.metrics_checked == 6
    assert analyze(d.drop(4))[0].iloc[-1].score_trend == "Unavailable"
    with pytest.raises(ValueError, match="fiscal keys"):
        analyze(pd.concat([d, d]))
