from pathlib import Path
from runpy import run_path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
audit = run_path(str(SCRIPTS / "audit_history.py"))["audit"]
indicators = run_path(str(SCRIPTS / "refresh_prices.py"))["indicators"]


def test_no_same_day_financials_or_future_prices():
    prices = pd.DataFrame(
        {
            "date": ["2025-01-02", "2025-01-03", "2025-01-06"],
            "ticker": "AAPL",
            "adj_close": [80, 100, 110],
        }
    )
    daily = prices[["date", "ticker"]].assign(adsh=[None, "abc", "abc"])
    filings = pd.DataFrame(
        [
            {
                "ticker": "AAPL",
                "adsh": "abc",
                "filed": "2025-01-02",
                "base_date": "2025-01-03",
                "forward_1_pct": 10.0,
                "forward_5_pct": None,
                "forward_20_pct": None,
            }
        ]
    )
    assert len(audit(prices, filings, daily)) == 1
    daily.loc[0, "adsh"] = "abc"
    with pytest.raises(AssertionError):
        audit(prices, filings, daily)


def test_rolling_windows():
    raw = pd.DataFrame(
        {
            "ticker": "AAPL",
            "date": pd.date_range("2025-01-01", periods=50),
            "adj_close": range(1, 51),
            "open": 1,
            "high": 50,
            "low": 1,
            "close": 1,
            "volume": 100,
            "dividends": 0,
            "stock_splits": 0,
        }
    )
    result = indicators(raw)
    assert result.sma_50.count() == 1
    assert result.sma_50.iloc[-1] == 25.5
    assert result.volatility_20d_annualized_pct.count() == 30
    assert result.return_20d_pct.iloc[20] == 2000
    with pytest.raises(ValueError, match="Duplicate"):
        indicators(pd.concat([raw, raw]))


def test_review_queue():
    review = run_path(str(SCRIPTS / "audit_history.py"))["review_queue"]
    quarters = pd.DataFrame(
        [
            {
                "ticker": "A",
                "fy": 2024,
                "fp": "Q1",
                "adsh": "x",
                "free_cash_flow": 0,
                "roa_pct": None,
                "roe_pct": 1,
                "revenue_growth_yoy_pct": 0,
            }
        ]
    )
    annual = pd.DataFrame(
        [{"ticker": "A", "fy": 2024, "revenue_delta_usd": -10, "net_income_delta_usd": 0}]
    )
    matched = pd.DataFrame([{"adsh": "x", "date": None, "expected_20": None}])
    assert set(review(quarters, annual, matched).issue) == {
        "missing_roa_pct",
        "revenue_delta_usd",
        "no_price_baseline",
    }
    with pytest.raises(ValueError, match="Filing view"):
        review(quarters, annual, matched.iloc[:0])


def test_freshness_alerts():
    summarize = run_path(str(SCRIPTS / "check_freshness.py"))["summarize"]
    prices = pd.DataFrame(
        {"ticker": ["AAPL", "AMZN", "CAT"], "date": ["2026-12-25", "2026-12-24", "2026-12-31"]}
    )
    filings = pd.DataFrame({"ticker": ["AAPL"], "filed": ["2026-01-01"]})
    report = summarize(prices, filings, "2026-12-30")
    assert report.loc["AAPL", "date_status"] == "ok"
    assert report.loc["AAPL", "filed_status"] == "stale"
    assert report.loc["AMZN", "date_status"] == "stale"
    assert report.loc["CAT", "date_status"] == "future"
    assert report.loc["MSFT", "date_status"] == "missing"
