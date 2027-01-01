import pandas as pd

from marketlens.pipeline.expanded_health import FIELDS, statements
from marketlens.pipeline.loss_selection import backtest


def test_cash_diff_and_missing_score():
    raw = pd.DataFrame(
        {
            "ticker": ["X"] * 3,
            "period": ["2024-03-31", "2024-06-30", "2024-09-30"],
            "filed": ["2024-04-15", "2024-07-15", "2024-10-15"],
            "adsh": ["a", "b", "c"],
            "sec_fp": ["Q1", "Q2", "Q3"],
            "assets": 100,
            "equity": 50,
            "current_assets": 50,
            "current_liabilities": 25,
            "long_term_debt": 10,
            "cash_basis": None,
        }
    )
    for k in ("operating_cash_flow", "capex"):
        raw[k + "_direct"] = float("nan")
        raw[k + "_start"] = "2024-01-01"
        raw[k + "_tag"] = ["same", "same", "different"]
    raw["operating_cash_flow"] = [10, 35, 50]
    raw["capex"] = [2, 6, 9]
    panel = raw[["ticker", "period", "filed", "adsh"]].assign(
        fy=2024, fp=raw.sec_fp, revenue=100, net_income=20
    )
    result = statements(raw, panel, pd.DataFrame(columns=FIELDS))
    assert result.iloc[1].free_cash_flow == 21
    assert result.iloc[1].operating_cash_margin_pct == 25
    assert pd.isna(result.iloc[2].health_score)
    raw["continuing_cash_only"] = [10, 35, None]
    raw.loc[:1, "operating_cash_flow"] = float("nan")
    result = statements(raw, panel, pd.DataFrame(columns=FIELDS))
    assert result.iloc[1].operating_cash_flow == 25
    assert "continuing operations" in result.iloc[1].observations
    assert pd.isna(result.iloc[1].free_cash_flow)
    assert pd.isna(result.iloc[2].operating_cash_flow)


def test_training_labels_must_precede_quarter(monkeypatch):
    data = pd.DataFrame(
        {
            "filed": ["2023-01-01"] * 3 + ["2024-02-15"],
            "known": ["2023-10-01", "2023-12-31", "2024-01-01", "2024-08-01"],
            "event": [0, 1, 1, 0],
        }
    )

    def fake(train, query, name):
        assert train.index.tolist() == [0, 1]
        return 0.5

    monkeypatch.setattr("marketlens.pipeline.loss_selection.predict", fake)
    assert len(backtest(data, data.tail(1))) == 1
