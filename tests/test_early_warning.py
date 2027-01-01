from marketlens.api.early_warning import assess, warnings_for

BASE = {
    "ticker": "AAPL",
    "filed": "2026-05-01",
    "period": "2026-03-31",
    "equity": 1,
    "current_ratio": 1,
    "net_income": 0,
    "operating_cash_flow": 1,
    "free_cash_flow": 0,
    "long_term_debt_to_equity": 1.5,
    "revenue_growth_yoy_pct": 0,
    "net_margin_pct_change_yoy": 0,
}


def test_attention_and_forecast_do_not_change_priority():
    result = assess(
        BASE,
        {
            "signals": {"watch": {"attention": "Elevated"}},
            "direction": "Declining",
            "net_income": -1,
        },
    )
    assert result["priority"] == "Clear"
    assert result["attention"] == "Elevated" and len(result["forecast"]) == 2


def test_overlapping_cash_warnings():
    cash = BASE | {"operating_cash_flow": -1, "free_cash_flow": -2}
    assert assess(cash, {})["areas"] == 1
    assert assess(cash | {"net_income": -1}, {})["priority"] == "High"
    assert (
        assess(cash | {"current_ratio": 0.8, "revenue_growth_yoy_pct": -5}, {})["priority"]
        == "High"
    )


def test_missing_debt_and_equity():
    assert assess(BASE | {"long_term_debt_to_equity": None}, {})["priority"] == "Partial"
    assert assess(BASE | {"equity": 0}, {})["priority"] == "High"
    assert assess(BASE | {"long_term_debt_to_equity": 2}, {})["priority"] == "Review"


def test_latest_and_unmatched_forecast():
    old = BASE | {"period": "2025-12-31", "filed": "2026-02-01", "equity": -1}
    result = warnings_for(
        {
            "quarterly": [BASE, old],
            "outlook": [{"ticker": "AAPL", "origin": old["filed"], "direction": "Declining"}],
        }
    )
    assert len(result) == 1 and result[0]["priority"] == "Clear"
    assert not result[0]["forecast_available"] and not result[0]["forecast"]
