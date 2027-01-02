"""Company fundamentals from SEC disclosures, independent of share prices."""

import json
from datetime import datetime, timezone

import pandas as pd

from marketlens.pipeline.health_score import ANCHORS, score
from marketlens.pipeline.health_trends import analyze
from marketlens.pipeline.load_financial_gold import ROOT
from marketlens.pipeline.load_price_gold import TICKERS
from marketlens.pipeline.model_review import CUTOFF, compare
from marketlens.pipeline.outlook import evaluate, forecast

NAMES = {
    "AAPL": "Apple",
    "AMZN": "Amazon",
    "CAT": "Caterpillar",
    "JNJ": "Johnson & Johnson",
    "KO": "Coca-Cola",
    "MSFT": "Microsoft",
    "NVDA": "Nvidia",
    "TSLA": "Tesla",
    "WMT": "Walmart",
    "XOM": "Exxon Mobil",
}


def health(frame):
    d = frame.copy()
    if (
        d.duplicated(["ticker", "period"]).any()
        or d[["revenue", "net_income"]].isna().any().any()
        or (d.revenue <= 0).any()
    ):
        raise ValueError("Invalid or duplicate statement")
    d["company"] = d.ticker.map(NAMES)
    d["profitability"] = d.net_income.map(
        lambda n: "Profit" if n > 0 else "Loss" if n < 0 else "Break-even"
    )
    d["free_cash_flow"] = d.operating_cash_flow - d.capex
    for field, metric in [
        ("net_income", "net"),
        ("operating_income", "operating"),
        ("gross_profit", "gross"),
        ("free_cash_flow", "fcf"),
    ]:
        d[metric + "_margin_pct"] = 100 * d[field] / d.revenue
    d["current_ratio"] = d.current_assets / d.current_liabilities.where(d.current_liabilities > 0)
    d["long_term_debt_to_equity"] = d.long_term_debt / d.equity.where(d.equity > 0)
    d["working_capital"] = d.current_assets - d.current_liabilities
    d["profit_with_negative_operating_cash"] = (
        (d.net_income.gt(0) & d.operating_cash_flow.lt(0))
        .astype("boolean")
        .where(d.operating_cash_flow.notna())
    )
    cols = [
        "company",
        "ticker",
        "fy",
        "fp",
        "period",
        "filed",
        "adsh",
        "profitability",
        "revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "net_margin_pct",
        "gross_margin_pct",
        "operating_margin_pct",
        "operating_cash_flow",
        "capex",
        "free_cash_flow",
        "fcf_margin_pct",
        "working_capital",
        "current_ratio",
        "long_term_debt_to_equity",
        "profit_with_negative_operating_cash",
        "cash_basis",
    ]
    d["total_assets"] = d.get("total_assets", d.get("assets", float("nan")))
    return score(d[cols + ["total_assets", "equity"]]).sort_values(["company", "period"])


def main():
    folder = ROOT / "data/history"
    annual = pd.read_csv(folder / "annual_reports.csv")
    quarters = pd.read_csv(folder / "quarterly_history.csv")
    if (
        set(annual.ticker) != TICKERS
        or set(quarters.ticker) != TICKERS
        or not annual.form.eq("10-K").all()
        or not quarters.qtrs.eq(1).all()
    ):
        raise ValueError("Unexpected financial coverage")
    annual = annual.assign(
        fp="FY",
        cash_basis=annual.cash_basis.fillna("total").where(
            annual.operating_cash_flow.notna(), "missing"
        ),
    )
    a = health(annual)
    q = health(quarters).join(
        quarters[["revenue_growth_yoy_pct", "net_income_growth_yoy_pct", "roa_pct", "roe_pct"]]
    )
    differences = pd.read_csv(folder / "annual_reconciliation.csv")
    flagged = differences[["revenue_delta_usd", "net_income_delta_usd"]].abs().gt(0).any(axis=1)
    issues = set(
        zip(differences.loc[flagged, "ticker"], differences.loc[flagged, "fy"], strict=True)
    )
    for frame in (a, q):
        frame["annual_difference"] = [
            pair in issues for pair in zip(frame.ticker, frame.fy, strict=True)
        ]
    tags = ["revenue_tag", "net_income_tag"]
    a, annual_events = analyze(a.join(annual[tags]))
    q, quarterly_events = analyze(q.join(quarters[tags]))
    events = pd.concat([annual_events, quarterly_events], ignore_index=True).sort_values(
        ["company", "filed", "metric"]
    )
    latest = (
        q.groupby("ticker")
        .tail(1)
        .merge(
            a.groupby("ticker").tail(1),
            on=["company", "ticker"],
            suffixes=("_quarter", "_annual"),
            validate="one_to_one",
        )
    )
    output = ROOT / "data/health"
    output.mkdir(exist_ok=True, parents=True)
    for name, df in [("annual", a), ("quarterly", q), ("latest", latest)]:
        df.to_csv(output / (name + ".csv"), index=False)
        print(name, len(df))
    events.to_csv(output / "anomalies.csv", index=False)
    print(len(events), "metric alerts")
    results = forecast(q)
    results.to_csv(output / "forecast_history.csv", index=False)
    outlook = results[results.latest]
    outlook.to_csv(output / "outlook.csv", index=False)
    metrics = evaluate(results[results.origin >= CUTOFF])
    metrics["comparison"] = compare(results)
    metrics["start"] = CUTOFF
    print(len(outlook), "outlooks", metrics)
    snapshot = {
        "version": 4,
        "outlook": json.loads(outlook.to_json(orient="records")),
        "backtest": metrics,
        "anomalies": json.loads(events.to_json(orient="records")),
        "generated": datetime.now(timezone.utc).isoformat(),
        "anchors": ANCHORS,
        "annual": json.loads(a.to_json(orient="records")),
        "quarterly": json.loads(q.to_json(orient="records")),
    }
    temp = output / "scores.json.tmp"
    temp.write_text(json.dumps(snapshot, allow_nan=False), encoding="utf-8")
    temp.replace(output / "scores.json")


if __name__ == "__main__":
    main()
