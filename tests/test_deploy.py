import pytest

from scripts.deploy import verify_coverage


def test_deploy_checks_every_filing_and_price():
    core = [{"ticker": str(i)} for i in range(10)]
    report = {
        "intelligence": {
            "rows": [{"ticker": str(i), "history": [{"adsh": str(i)}]} for i in range(64)]
        },
        "outlook": [{"ticker": str(i), "adsh": str(i)} for i in range(64)],
    }
    verify_coverage(core, core, report)
    with pytest.raises(ValueError, match="prices"):
        verify_coverage(core, core[:-1] + [core[0]], report)
    report["outlook"][63]["adsh"] = "stale"
    with pytest.raises(ValueError, match="Forecasts"):
        verify_coverage(core, core, report)
    report["intelligence"]["rows"][0]["history"] = []
    with pytest.raises(ValueError, match="history"):
        verify_coverage(core, core, report)


def test_monthly_cost_requires_calculation_and_matching_source():
    from scripts.deploy import verify_monthly_cost

    latest = {"adsh": "new", "period": "2025-12-31", "ticker": "NVDA"}
    report = {
        "intelligence": {"rows": [{"ticker": "NVDA", "history": [latest]}]},
        "quarterly": [dict(latest, revenue=9000000, operating_income=3000000)],
    }
    reply = {"calculated": True, "answer": "USD 2.00 million per month", "sources": ["SEC new"]}
    verify_monthly_cost(report, reply)
    for change in [{"calculated": False}, {"sources": ["SEC old"]}, {"answer": "USD 6.00 million"}]:
        with pytest.raises(ValueError, match="mismatch"):
            verify_monthly_cost(report, {**reply, **change})
