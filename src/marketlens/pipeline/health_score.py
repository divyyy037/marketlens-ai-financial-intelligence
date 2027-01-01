"""Transparent statement-based scoring. Anchors are project choices, not industry norms."""

import numpy as np

# Each tuple specifies the raw values at 0, 50 and 100 points.
ANCHORS = {
    "net_margin_pct": (-10, 0, 20),
    "operating_cash_margin_pct": (-10, 0, 25),
    "current_ratio": (0.5, 1, 2),
    "equity_to_assets_pct": (0, 25, 60),
}


def score(frame):
    d = frame.copy()
    d["operating_cash_margin_pct"] = 100 * d.operating_cash_flow / d.revenue.where(d.revenue > 0)
    d["equity_to_assets_pct"] = 100 * d.equity / d.total_assets.where(d.total_assets > 0)
    parts = []
    for metric, anchors in ANCHORS.items():
        column = metric + "_points"
        parts.append(column)
        values = d[metric].astype(float)
        if np.isinf(values).any():
            raise ValueError("Nonfinite " + metric)
        d[column] = np.interp(values, anchors, [0, 50, 100]).round(2)
    d["components_available"] = d[parts].count(axis=1)
    d["health_score"] = d[parts].mean(axis=1, skipna=False).round(1)
    flags = [
        ("Net loss", d.net_income.lt(0)),
        ("Negative operating cash flow", d.operating_cash_flow.lt(0)),
        ("Negative free cash flow", d.free_cash_flow.lt(0)),
        ("Current liabilities exceed current assets", d.working_capital.lt(0)),
        ("Nonpositive equity", d.equity.le(0)),
        ("Operating cash flow covers continuing operations only", d.cash_basis.eq("continuing")),
    ]
    d["observations"] = [
        " | ".join(label for (label, _), active in zip(flags, row, strict=True) if active)
        for row in zip(*(mask.fillna(False) for _, mask in flags), strict=True)
    ]
    return d
