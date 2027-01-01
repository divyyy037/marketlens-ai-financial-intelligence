"""Extend quarterly statement scores using same-filing balances and standalone flows."""

import pandas as pd

from .health_score import score

FIELDS = [
    "ticker",
    "period",
    "filed",
    "adsh",
    "fy",
    "fp",
    "revenue",
    "net_income",
    "net_margin_pct",
    "total_assets",
    "equity",
    "operating_cash_flow",
    "free_cash_flow",
    "current_ratio",
    "long_term_debt_to_equity",
    "health_score",
    "components_available",
    "observations",
    "equity_to_assets_pct",
    "operating_cash_margin_pct",
]


def statements(raw, panel, core):
    d = raw.sort_values(["ticker", "period"]).copy()
    if "continuing_cash_only" in d:
        partial = d.operating_cash_flow.isna() & d.continuing_cash_only.notna()
        d.loc[partial, "operating_cash_flow"] = d.loc[partial, "continuing_cash_only"]
        d.loc[partial, "operating_cash_flow_tag"] = (
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"
        )
        d.loc[partial, "cash_basis"] = "continuing"
    prev = d.groupby("ticker").shift()
    gap = (pd.to_datetime(d.period) - pd.to_datetime(prev.period)).dt.days
    for k in ["operating_cash_flow", "capex"]:
        valid = (
            d[k + "_start"].eq(prev[k + "_start"])
            & d[k + "_tag"].eq(prev[k + "_tag"])
            & gap.between(75, 107)
            & d.filed.gt(prev.filed)
        )
        d[k] = d[k].where(d.sec_fp.eq("Q1"), d[k + "_direct"].fillna((d[k] - prev[k]).where(valid)))
    keys = ["ticker", "period", "adsh", "filed"]
    extra = panel[~panel.ticker.isin(core.ticker)].merge(
        d[
            keys
            + [
                "assets",
                "equity",
                "current_assets",
                "current_liabilities",
                "long_term_debt",
                "cash_basis",
                "operating_cash_flow",
                "capex",
            ]
        ],
        on=keys,
        how="left",
        validate="1:1",
    )
    extra["total_assets"] = extra.assets
    extra["net_margin_pct"] = 100 * extra.net_income / extra.revenue
    extra["free_cash_flow"] = (extra.operating_cash_flow - extra.capex).mask(
        extra.cash_basis.eq("continuing")
    )
    extra["current_ratio"] = extra.current_assets / extra.current_liabilities.where(
        extra.current_liabilities > 0
    )
    extra["working_capital"] = extra.current_assets - extra.current_liabilities
    extra["long_term_debt_to_equity"] = extra.long_term_debt / extra.equity.where(extra.equity > 0)
    history = pd.concat([core[FIELDS], score(extra)[FIELDS]], ignore_index=True)
    return history.sort_values(["ticker", "period"])
