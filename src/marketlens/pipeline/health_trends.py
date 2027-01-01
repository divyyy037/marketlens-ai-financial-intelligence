"""Backward-looking comparisons and robust, same-fiscal-period anomaly checks."""

import numpy as np
import pandas as pd

# Minimum distance from the historical median in native units.
RULES = {
    "revenue_growth_yoy_pct": ("Revenue growth", "%", 15),
    "net_margin_pct": ("Net margin", "%", 5),
    "operating_margin_pct": ("Operating margin", "%", 5),
    "operating_cash_margin_pct": ("Operating cash margin", "%", 8),
    "fcf_margin_pct": ("Free cash flow margin", "%", 8),
    "current_ratio": ("Current ratio", "×", 0.3),
    "equity_to_assets_pct": ("Equity / assets", "%", 8),
    "health_score": ("Health score", " pts", 10),
}
WINDOW = 5
MIN_HISTORY = 4


def analyze(frame):
    """Return enriched statements and one evidence row per flagged metric."""
    keys = ["ticker", "fp"]
    d = frame.sort_values([*keys, "fy"]).reset_index(drop=True).copy()
    if d.duplicated([*keys, "fy"]).any() or d[[*keys, "fy", "filed"]].isna().any().any():
        raise ValueError("Invalid fiscal keys")
    groups = d.groupby(keys)
    prev = groups.shift()
    if (pd.to_datetime(d.filed) <= pd.to_datetime(prev.filed)).any():
        raise ValueError("Nonchronological filings")
    consecutive = d.fy.eq(prev.fy + 1)
    for metric in (
        "revenue",
        "net_income",
        "free_cash_flow",
        "net_margin_pct",
        "health_score",
        "current_ratio",
        "equity_to_assets_pct",
    ):
        valid = consecutive.copy()
        if metric == "free_cash_flow":
            valid &= d.cash_basis.eq(prev.cash_basis)
        if metric in ("net_income", "revenue") and metric + "_tag" in d:
            valid &= d[metric + "_tag"].eq(prev[metric + "_tag"])
        d[metric + "_change_yoy"] = (d[metric] - prev[metric]).where(valid)
        if metric in ("revenue", "net_income"):
            growth = 100 * d[metric + "_change_yoy"] / prev[metric].where(prev[metric] > 0)
            col = metric + "_growth_yoy_pct"
            # Retain comparable prior-year amounts from the quarterly pipeline.
            if col not in d:
                d[col] = growth
            for n in (3, 5):
                base = groups[metric].shift(n)
                ok = d.fy.eq(groups.fy.shift(n) + n) & base.gt(0) & d[metric].gt(0)
                tag = metric + "_tag"
                if tag in d:
                    ok &= d[tag].eq(groups[tag].shift(n))
                d[f"{metric}_cagr_{n}y_pct"] = 100 * (
                    (d[metric].where(ok) / base.where(ok)) ** (1 / n) - 1
                )
    delta = d.health_score_change_yoy.round(1)
    d["score_trend"] = np.select(
        [delta.isna(), delta.ge(5), delta.le(-5)],
        ["Unavailable", "Improving", "Declining"],
        default="Stable",
    )
    d["metrics_checked"] = 0
    d["alert_count"] = 0
    events = []
    for key, (label, unit, floor) in RULES.items():
        by = keys + (
            ["cash_basis"] if key in ("operating_cash_margin_pct", "fcf_margin_pct") else []
        )
        # Use calendar years, so an absent year never extends the window.
        lagged = []
        values = d.set_index([*by, "fy"])[key]
        for n in range(1, WINDOW + 1):
            lookup = pd.MultiIndex.from_frame(d[by].assign(fy=d.fy - n))
            lagged.append(values.reindex(lookup).to_numpy(dtype=float))
        history = pd.DataFrame(np.array(lagged).T, index=d.index)
        count = history.count(axis=1)
        median = history.median(axis=1)
        mad = history.sub(median, axis=0).abs().median(axis=1)
        threshold = (3.5 * 1.4826 * mad).clip(lower=floor)
        eligible = count.ge(MIN_HISTORY) & d[key].notna()
        flagged = eligible & (d[key] - median).abs().ge(threshold)
        d["metrics_checked"] += eligible.astype(int)
        d["alert_count"] += flagged.astype(int)
        evidence = d.loc[
            flagged,
            ["company", "ticker", "fy", "fp", "period", "filed", "adsh", "annual_difference"],
        ].copy()
        evidence["metric"] = label
        evidence["unit"] = unit
        evidence["value"] = d.loc[flagged, key]
        evidence["median"] = median[flagged]
        evidence["distance"] = (d[key] - median)[flagged]
        evidence["threshold"] = threshold[flagged]
        evidence["history_count"] = count[flagged]
        events.append(evidence)
    return d.sort_values(["company", "period"]), pd.concat(events, ignore_index=True)
