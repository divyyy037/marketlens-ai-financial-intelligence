from pathlib import Path
from runpy import run_path

import pandas as pd

health = run_path(str(Path(__file__).resolve().parents[1] / "scripts/financial_health.py"))[
    "health"
]


def test_financial_health():
    d = pd.DataFrame(
        {
            "ticker": "AAPL",
            "fy": 2025,
            "fp": "FY",
            "period": [1, 2, 3],
            "filed": 4,
            "adsh": "a",
            "revenue": 100,
            "net_income": [5, 0, -4],
            "gross_profit": 50,
            "operating_income": 10,
            "operating_cash_flow": [-1, 0, None],
            "capex": 2,
            "equity": 0,
            "current_assets": 10,
            "current_liabilities": 5,
            "long_term_debt": 2,
            "cash_basis": "total",
        }
    )
    q = health(d)
    assert q.profitability.tolist() == ["Profit", "Break-even", "Loss"]
    assert q.net_margin_pct.tolist() == [5, 0, -4]
    assert q.long_term_debt_to_equity.isna().all()
    assert q.current_ratio.eq(2).all()
    assert q.free_cash_flow.iloc[0] == -3
    assert q.profit_with_negative_operating_cash.iloc[0]
    assert pd.isna(q.profit_with_negative_operating_cash.iloc[2])


def test_scoring_bounds_midpoints_and_missing():
    from marketlens.pipeline.health_score import score

    records = pd.DataFrame(
        {
            "revenue": 100,
            "net_income": [-20, 0, 30, 10],
            "net_margin_pct": [-20, 0, 30, 10],
            "operating_cash_flow": [-20, 0, 30, None],
            "free_cash_flow": [-20, 0, 30, None],
            "current_ratio": [0, 1, 3, 1],
            "equity": [-10, 25, 75, 10],
            "total_assets": 100,
            "working_capital": 0,
            "cash_basis": "total",
        }
    )
    out = score(records)
    assert out.health_score.iloc[:3].tolist() == [0, 50, 100]
    assert out.components_available.iloc[3] == 3 and pd.isna(out.health_score.iloc[3])
    assert out.net_margin_pct_points.iloc[3] == 75
    assert "Nonpositive equity" in out.observations.iloc[0]


def test_report_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from marketlens.api import main

    path = tmp_path / "scores.json"
    monkeypatch.setattr(main, "HEALTH_REPORT", path)
    client = TestClient(main.app)
    assert client.get("/api/v1/financial-health").status_code == 503
    path.write_text('{"annual":[]}')
    assert client.get("/api/v1/financial-health").json() == {"annual": []}
