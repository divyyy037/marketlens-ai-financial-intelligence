import pandas as pd
import pytest

from marketlens.pipeline.historical_ratios import FLOWS, build_history, reconcile


def sample():
    rows = []
    for year in (2015, 2016):
        for n, fp in enumerate(["Q1", "Q2", "Q3", "FY"], 1):
            row = {
                "ticker": "ABC",
                "cik": "1",
                "adsh": f"{year}-{fp}",
                "fy": year,
                "sec_fp": fp,
                "form": "10-K" if n == 4 else "10-Q",
                "period": f"{year}-{3 * n:02d}-20",
                "filed": f"{year}-{3 * n:02d}-25",
                "equity": 50,
                "assets": 100,
                "current_assets": 20,
                "current_liabilities": 10,
                "total_liabilities": 50,
                "long_term_debt": 15,
            }
            for field in FLOWS:
                row[field] = n * {
                    "revenue": 100 if year == 2015 else 120,
                    "operating_cash_flow": 20,
                    "capex": 4,
                }.get(field, 10)
                row[field + "_start"] = f"{year}-01-01"
                row[field + "_tag"] = field
            rows.append(row)
    return pd.DataFrame(rows)


def test_quarterly_history():
    raw = sample()
    q = build_history(raw)
    assert list(q.fp) == ["Q1", "Q2", "Q3", "Q4"]
    assert q.free_cash_flow.eq(16).all()
    assert q.revenue_growth_yoy_pct.eq(20).all()
    assert q.current_ratio.eq(2).all()
    assert q.roa_pct.eq(10).all() and q.roe_pct.eq(20).all()
    assert reconcile(q, raw.tail(4)).eq(0).all().all()


def test_direct_values_and_gaps():
    raw = sample()
    raw.loc[5, "revenue_direct"] = 125
    raw.loc[5, "revenue_direct_tag"] = "revenue"
    raw.loc[6, "capex_tag"] = "changed"
    raw.loc[4, "current_liabilities"] = 0
    raw.loc[0, "net_income"] = -1
    q = build_history(raw)
    assert q.loc[5, "revenue"] == 125
    assert pd.isna(q.loc[4, "net_income_growth_yoy_pct"])
    assert pd.isna(q.loc[4, "current_ratio"])
    assert pd.isna(q.loc[6, "free_cash_flow"])
    with pytest.raises(ValueError, match="Incomplete"):
        build_history(raw.drop(5))


def test_comparison_must_match_period_and_basis():
    raw = sample()
    raw.loc[4:, "revenue_tag"] = "sales"
    raw.loc[4:, "comparison_tag"] = "sales"
    raw.loc[4:, "comparison_revenue"] = 80
    raw.loc[4:, "comparison_period"] = raw.loc[0, "period"]
    q = build_history(raw)
    assert q.revenue_growth_yoy_pct.iloc[0] == 50
    assert q.revenue_growth_yoy_pct.iloc[1:].isna().all()
    raw.loc[4, "comparison_tag"] = "other"
    assert build_history(raw).revenue_growth_yoy_pct.isna().all()


def test_trace_keeps_original_disclosures():
    from marketlens.pipeline.historical_ratios import trace_differences

    raw = sample()
    raw.loc[5, "revenue_direct"] = 125
    raw.loc[5, "revenue_direct_tag"] = "revenue"
    q = build_history(raw)
    breaks = trace_differences(q, raw.tail(4))
    assert breaks.delta_usd.tolist() == [5]
    assert breaks.adsh.tolist() == ["2016-Q2"]
