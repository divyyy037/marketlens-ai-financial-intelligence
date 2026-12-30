"""Fiscal-quarter calculations on original filing snapshots, including a warm-up year."""

import numpy as np
import pandas as pd

FLOWS = (
    "revenue",
    "net_income",
    "operating_income",
    "gross_profit",
    "operating_cash_flow",
    "capex",
)


def build_history(raw, *, include_recent=False):
    d = raw.sort_values(["ticker", "period"]).reset_index(drop=True)
    years = d.groupby(["ticker", "fy"])
    sequence = years.sec_fp.agg(" ".join)
    complete = sequence.eq("Q1 Q2 Q3 FY")
    if include_recent:
        last = sequence.groupby(level=0).tail(1).index
        complete.loc[last] |= sequence.loc[last].isin(["Q1", "Q1 Q2", "Q1 Q2 Q3"])
    if not complete.all():
        raise ValueError("Incomplete fiscal year")
    if d.duplicated(["ticker", "period"]).any() or (d.filed < d.period).any():
        raise ValueError("Invalid filing dates or repeated periods")
    q = d[
        [
            "ticker",
            "cik",
            "adsh",
            "period",
            "filed",
            "fy",
            "form",
            "equity",
            "assets",
            "current_assets",
            "current_liabilities",
            "total_liabilities",
            "long_term_debt",
        ]
    ].copy()
    q = q.rename(columns={"assets": "total_assets"})
    q["fp"] = d.sec_fp.replace({"FY": "Q4"})
    q["qtrs"] = 1
    for key in FLOWS:
        tag = key + "_tag"
        same_start = d[key + "_start"].eq(years[key + "_start"].shift())
        valid = same_start & d[tag].eq(years[tag].shift())
        # The original Exxon annual XBRL confirms the sales basis used for the Q3 bridge.
        if key == "revenue":
            # NVIDIA transitioned to the contract revenue tag at year end.
            bridge = same_start & d.ticker.eq("NVDA") & d.fy.isin([2021, 2022]) & d.sec_fp.eq("FY")
            valid |= bridge
            valid |= same_start & d.ticker.eq("XOM") & d.fy.isin([2016, 2017]) & d.sec_fp.eq("FY")
            q["revenue_tag_bridge"] = valid & d[tag].ne(years[tag].shift())
        difference = years[key].diff().where(valid)
        direct = d.get(key + "_direct", pd.Series(np.nan, index=d.index)).where(
            d.sec_fp != "Q1", d[key]
        )
        q[key] = direct.fillna(difference)
        q[tag] = d[tag].where(direct.isna() | d.sec_fp.eq("Q1"), d.get(key + "_direct_tag"))
        q[key + "_source"] = np.select(
            [direct.notna(), difference.notna()], ["reported", "derived"], default="missing"
        )
    if "cash_basis" in d:
        q["cash_basis"] = d.cash_basis.fillna("total").where(
            q.operating_cash_flow.notna(), "missing"
        )
    q["free_cash_flow"] = q.operating_cash_flow - q.capex
    q["fcf_source"] = np.select(
        [
            q.free_cash_flow.isna(),
            q.operating_cash_flow_source.eq("reported") & q.capex_source.eq("reported"),
        ],
        ["missing", "reported_inputs"],
        default="derived",
    )
    for name, field in [
        ("net", "net_income"),
        ("operating", "operating_income"),
        ("gross", "gross_profit"),
        ("fcf", "free_cash_flow"),
    ]:
        q[name + "_margin_pct"] = 100 * q[field] / q.revenue.where(q.revenue > 0)
    q["current_ratio"] = q.current_assets / q.current_liabilities.where(q.current_liabilities > 0)
    q["long_term_debt_to_equity"] = q.long_term_debt / q.equity.where(q.equity > 0)
    company = q.groupby("ticker")
    previous = company.shift()
    q["prior_cash_adsh"] = previous.adsh.where(q.fcf_source.eq("derived"))
    q["prior_year_revenue"] = company.revenue.shift(4)
    q["prior_year_net_income"] = company.net_income.shift(4)
    q["revenue_comparison_source"] = "prior_quarter_last_year"
    changed = q.revenue_tag.ne(company.revenue_tag.shift(4))
    q.loc[changed, "revenue_comparison_source"] = "incompatible"
    if "comparison_revenue" in d:
        usable = (
            changed
            & d.comparison_period.eq(company.period.shift(4))
            & d.comparison_tag.eq(q.revenue_tag)
            & d.comparison_revenue.gt(0)
        )
        q.loc[usable, "prior_year_revenue"] = d.loc[usable, "comparison_revenue"]
        q.loc[usable, "revenue_comparison_source"] = "same_filing"
    q["duration"] = "quarter"
    if (previous.filed.dropna() >= q.loc[previous.filed.notna(), "filed"]).any():
        raise ValueError("Nonchronological filings")
    for key, short, out in [("total_assets", "assets", "roa_pct"), ("equity", "equity", "roe_pct")]:
        q["opening_" + short] = previous[key]
        valid = (previous[key] > 0) & (q[key] > 0)
        q[out] = 200 * q.net_income / (previous[key] + q[key]).where(valid)
    for key in ("revenue", "net_income", "operating_cash_flow", "free_cash_flow"):
        for offset, label in [(1, "qoq"), (4, "yoy")]:
            base = company[key].shift(offset)
            valid = base.gt(0)
            if key != "free_cash_flow":
                valid &= q[key + "_tag"].eq(company[key + "_tag"].shift(offset))
            else:
                valid &= q.capex_tag.eq(company.capex_tag.shift(offset))
            if key == "revenue" and offset == 4:
                base = q.prior_year_revenue
                valid = base.gt(0) & q.revenue_comparison_source.ne("incompatible")
            q[key + "_growth_" + label + "_pct"] = 100 * (q[key] - base) / base.where(valid)
    result = q[q.fy.ge(2016)] if include_recent else q[q.fy.between(2016, 2025)]
    if np.isinf(result.select_dtypes("number")).any().any():
        raise ValueError("Infinite ratio")
    return result


def reconcile(quarters, reports):
    keys = ["ticker", "fy"]
    annual = reports[reports.sec_fp == "FY"].set_index(keys)
    comparison = pd.DataFrame(index=annual.index)
    for field in FLOWS:
        total = quarters.groupby(keys)[field].sum(min_count=4)
        comparison[field + "_delta_usd"] = total - annual[field]
    return comparison


def trace_differences(quarters, reports):
    """Locate differences between original standalone and cumulative disclosures."""
    keys = ["ticker", "fy", "adsh"]
    rows = []
    for metric in ("revenue", "net_income"):
        data = (
            reports[keys + ["period", "filed", metric]]
            .merge(
                quarters[keys + ["fp", metric]],
                on=keys,
                validate="one_to_one",
                suffixes=("_ytd", "_quarter"),
            )
            .sort_values(["ticker", "period"])
        )
        previous = data.groupby(["ticker", "fy"])[metric + "_ytd"].shift()
        implied = data[metric + "_ytd"] - previous.where(data.fp.ne("Q1"), 0)
        delta = data[metric + "_quarter"] - implied
        rows.append(
            data[keys + ["period", "filed", "fp"]]
            .assign(
                metric=metric,
                standalone=data[metric + "_quarter"],
                implied=implied,
                delta_usd=delta,
            )
            .loc[delta.abs().gt(0)]
        )
    return pd.concat(rows, ignore_index=True)
