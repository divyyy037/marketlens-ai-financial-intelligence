from marketlens.api.early_warning import unified
from scripts.refresh_news import mentions


def test_avoid_symbols_in_ordinary_headlines():
    assert mentions("F rating for LOW sales") == []
    assert mentions("Ford raises costs") == ["F"]
    assert mentions("Google reports quarterly revenue") == ["GOOGL"]


def test_unified_uses_same_quarter_last_year_and_handles_stale_data():
    base = {
        "ticker": "F",
        "period": "2024-03-31",
        "fy": 2024,
        "fp": "Q1",
        "adsh": "a",
        "revenue": 100,
        "net_margin_pct": 12,
    }
    last = base | {
        "fy": 2025,
        "period": "2025-03-31",
        "adsh": "b",
        "revenue": 90,
        "net_margin_pct": 6,
    }
    report = {"quarterly": [last]}
    expanded = {
        "rows": [{"ticker": "F", "history": [base, last]}],
        "outlook": [{"ticker": "F"}],
        "backtest": {},
    }
    result = unified(report, expanded)
    assert round(result["quarterly"][-1]["revenue_growth_yoy_pct"]) == -10
    assert result["quarterly"][-1]["net_margin_pct_change_yoy"] == -6
    assert "coverage_notice" in unified({"quarterly": [last | {"adsh": "changed"}]}, expanded)
