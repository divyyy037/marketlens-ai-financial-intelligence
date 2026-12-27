"""Generate an offline financial report from the Docker MySQL Gold table."""

import json
from html import escape
from pathlib import Path

import pandas as pd

from marketlens.pipeline.load_financial_gold import connect

METRICS = {
    "revenue": ("Revenue", "USD billions"),
    "net_margin_pct": ("Net margin", "%"),
    "revenue_growth_yoy_pct": ("Revenue growth", "% YoY"),
    "free_cash_flow": ("Free cash flow", "USD billions"),
    "roa_pct": ("Return on assets", "% for quarter"),
    "roe_pct": ("Return on equity", "% for quarter"),
    "current_ratio": ("Current ratio", "times"),
}


def quarters(df):
    return (
        df.loc[df.qtrs == 1]
        .sort_values(["period", "filed", "adsh"])
        .drop_duplicates(["ticker", "period"], keep="last")
    )


def chart(df, key, title, unit):
    values = df.set_index("ticker")[key].astype(float).sort_values(ascending=False)
    if unit == "USD billions":
        values /= 1e9
    low, high = min(0, values.min()), max(0, values.max())
    scale = 100 / (high - low or 1)
    bars = []
    for ticker, value in values.items():
        label = "—" if pd.isna(value) else f"{value:,.2f}"
        num = 0 if pd.isna(value) else value
        left = (min(0, num) - low) * scale
        color = "#bd5134" if num < 0 else "#00786c"
        bars.append(
            f'<div><b>{escape(ticker)}</b><i><em style="left:{left}%;'
            f'width:{abs(num) * scale}%;background:{color}"></em>'
            f'<span style="left:{-low * scale}%"></span></i>{label}</div>'
        )
    return f"<article><h2>{title}</h2><small>{unit}</small>{''.join(bars)}</article>"


def report(df):
    mapping = Path(__file__).resolve().parents[1] / "frontend/companies.json"
    names = json.loads(mapping.read_text(encoding="utf-8"))
    q = quarters(df).copy()
    q["ticker"] = q.ticker.replace(names)
    if q.empty:
        raise ValueError("No standalone quarters found")
    views = [("Latest per company", q.drop_duplicates("ticker", keep="last"))]
    views += [(str(day), group) for day, group in q.groupby("period", sort=False)][::-1]
    options, panels = [], []
    for idx, (label, rows) in enumerate(views):
        options.append(f'<option value="{idx}">{escape(label)} ({len(rows)})</option>')
        dates = " · ".join(
            f"{day}: {', '.join(sorted(g.ticker))}" for day, g in rows.groupby("period")
        )
        charts = "".join(chart(rows, key, *spec) for key, spec in METRICS.items())
        fields = [
            *METRICS,
            "gross_profit",
            "operating_income",
            "long_term_debt",
            "total_liabilities",
        ]
        gaps = rows[fields].isna().sum()
        missing = ", ".join(f"{key} ({n})" for key, n in gaps.items() if n) or "None"
        derived = ", ".join(sorted(rows.loc[rows.fcf_source == "derived", "ticker"])) or "None"
        panels.append(
            f"<section {'' if idx == 0 else 'hidden'}><p>{escape(dates)}</p>"
            f"<main>{charts}<article><h2>Coverage</h2><p>Missing values by field</p>"
            f"{missing}<p>Cash flow derived from cumulative figures</p>"
            f"{escape(derived)}</article></main></section>"
        )
    numeric = q[list(METRICS)].astype(float)
    corr = numeric.corr(min_periods=3).round(2)
    pairs = numeric.notna().astype(int)
    return (
        """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>MarketLens | Financial EDA</title><style>
    body{max-width:1100px;margin:3% auto;padding:0 4%;background:#f1f5f6;color:#15334a;
    font:16px/1.5 system-ui;font-variant-numeric:tabular-nums}h1{line-height:1.1}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,370px),1fr));gap:16px}
    article,details,select{background:white;border:1px solid #d6e1e5;border-radius:12px;padding:20px}
    h2{font-size:20px;margin:0}small{display:block;color:#506777;margin-bottom:16px}
    div{display:grid;grid-template-columns:44% 1fr 78px;text-align:right;margin:5px 0}
    b{text-align:left;overflow-wrap:anywhere;padding-right:6px}i{position:relative;background:#edf3f5;margin:5px 0}
    em,span{position:absolute;height:100%}span{width:1px;background:#627786}
    select{font:inherit;padding:9px}details{overflow:auto;margin-top:16px}
    td,th{padding:7px}td{background:#e0f3ef;text-align:right}summary{cursor:pointer}
    </style><b>MARKETLENS / FINANCIAL GOLD</b><h1>Quarterly performance</h1>
    <p>Latest available filing per company and period. Select a single end date for a
    matched comparison. Returns are not annualized. A dash means missing.</p>
    <label>Quarter end <select onchange="document.querySelectorAll('section').forEach(
    (s,i)=>s.hidden=i!==this.selectedIndex)">"""
        + "".join(options)
        + "</select></label>"
        + (
            "".join(panels)
            + f"<details><summary>Correlations across all {len(q)} company-quarters</summary>"
            "<p>Pearson correlations pool repeated companies across dates. Small samples limit "
            "interpretation. These tables stay fixed when the date changes.</p>"
            + corr.to_html(border=0, na_rep="—")
            + "<h2>Paired observations</h2>"
            + (pairs.T @ pairs).to_html(border=0)
            + "</details>"
        )
    )


if __name__ == "__main__":
    with connect() as db, db.cursor(dictionary=True) as cur:
        cur.execute("SELECT * FROM gold_financial_ratios")
        data = pd.DataFrame(cur.fetchall())
    output = Path(__file__).resolve().parents[1] / "data/gold/financial_eda.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report(data), encoding="utf-8")
    print(len(data), "Gold rows,", len(quarters(data)), "quarterly observations", output)
