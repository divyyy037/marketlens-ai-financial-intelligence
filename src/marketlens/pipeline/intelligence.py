"""Chronological two-quarter loss screen and descriptive peer comparisons."""

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .expanded_health import statements
from .loss_risk import FEATURES, samples
from .model_review import CUTOFF

NAMES = [
    "Latest margin",
    "Previous margin",
    "Seasonal margin",
    "Recent loss frequency",
    "Revenue growth",
]


def examples(panel):
    d = samples(panel)
    g = d.groupby("ticker")
    valid = g.seq.shift(-2).eq(d.seq + 2)
    d["known"] = g.filed.shift(-2).where(valid)
    d["event"] = (g.net_income.shift(-1).lt(0) & g.net_income.shift(-2).lt(0)).where(valid)
    return d


def evaluate(d):
    test = d[d.filed.ge(CUTOFF) & d.known.notna()].copy()
    for quarter, subset in test.groupby(pd.to_datetime(test.filed).dt.to_period("Q")):
        fit(d[d.known.fillna("9999").lt(str(quarter.start_time.date()))], subset, test)
    test = test.dropna(subset=["flag"]) if "flag" in test else test.iloc[:0]
    actual = test.event.astype(bool)

    def metrics(flag):
        return {"caught": int((flag & actual).sum()), "false": int((flag & ~actual).sum())}

    return {
        "cases": len(test),
        "events": int(actual.sum()),
        "start": CUTOFF,
        "model": metrics(test.flag.eq(1) if len(test) else actual),
        "repeat": metrics(test.net_income.lt(0)),
    }


def fit(train, query, result):
    if train.event.nunique() < 2:
        return
    scale = StandardScaler()
    model = LogisticRegression(class_weight="balanced")
    model.fit(scale.fit_transform(train[FEATURES]), train.event.astype(int))
    x = scale.transform(query[FEATURES])
    likelihood = model.predict_proba(x)[:, 1]
    result.loc[query.index, "flag"] = (likelihood >= 0.5).astype(int)
    result.loc[query.index, "priority"] = (likelihood >= 0.9).astype(int)
    result.loc[query.index, NAMES] = x * model.coef_[0]


def build(panel, peers):
    if peers.ticker.duplicated().any() or set(panel.ticker) - set(peers.ticker):
        raise ValueError("Review peer mapping")
    d = examples(panel)
    latest = d[d.latest].copy()
    for date, subset in latest.groupby("filed"):
        fit(d[d.known.fillna("9999").lt(date)], subset, latest)
    latest = latest.join(peers.set_index("ticker"), on="ticker")
    latest["margin_pct"] = 100 * latest.net_income / latest.revenue
    latest["growth_pct"] = 100 * np.expm1(latest.growth)
    rows = []
    for _, r in latest.sort_values("name").iterrows():
        gap = (pd.to_datetime(latest.period) - pd.Timestamp(r.period)).dt.days.abs()
        others = latest[latest.group.eq(r.group) & latest.ticker.ne(r.ticker) & gap.le(45)]
        row = {
            key: r[key]
            for key in (
                "ticker",
                "name",
                "group",
                "period",
                "filed",
                "revenue",
                "net_income",
                "growth_pct",
                "margin_pct",
            )
        }
        row["peers"] = sorted(others.name)
        row["median"] = float(others.margin_pct.median()) if len(others) >= 2 else None
        row["flag"] = None if pd.isna(r.get("flag")) else bool(r.flag)
        row["priority"] = None if row["flag"] is None else bool(r.priority)
        row["drivers"] = []
        if row["flag"] is not None:
            for name in sorted(NAMES, key=lambda n: -abs(r[n]))[:2]:
                row["drivers"].append({"name": name, "effect": round(float(r[name]), 3)})
        rows.append(row)
    return {
        "generated": datetime.now(timezone.utc).isoformat(),
        "rows": rows,
        "evaluation": evaluate(d),
    }


def enrich(result, panel, raw, core):
    history = statements(raw, panel, core)
    for row in result["rows"]:
        ticker = row["ticker"]
        company = history[history.ticker.eq(ticker)]
        if company.empty or company.iloc[-1].period != row["period"]:
            raise ValueError("Stale quarter for " + ticker)
        row["history"] = json.loads(company.to_json(orient="records", double_precision=12))
        comparable = [p["ticker"] for p in result["rows"] if p["name"] in row["peers"]]
        scores = history.groupby("ticker").tail(1)
        scores = scores.loc[scores.ticker.isin(comparable), "health_score"].dropna()
        row["peer_score"] = float(scores.median()) if len(scores) >= 2 else None
    return history


def projections(result, history, path):
    from .model_review import CUTOFF, compare
    from .outlook import evaluate, forecast

    names = {r["ticker"]: r["name"] for r in result["rows"]}
    if history.duplicated(["ticker", "period"]).any() or (history.filed < history.period).any():
        raise ValueError("Duplicate reporting period or premature filing")
    if not history.health_score.notna().eq(history.components_available.eq(4)).all():
        raise ValueError("Incomplete health inputs")
    forecasts = forecast(history.assign(company=history.ticker.map(names)))
    latest = forecasts[forecasts.latest]
    if set(latest.ticker) != set(names) or latest.ticker.duplicated().any():
        raise ValueError("Check missing or duplicate company forecasts")
    metrics = evaluate(forecasts[forecasts.origin >= CUTOFF])
    metrics.update(comparison=compare(forecasts), start=CUTOFF)
    result["backtest"] = metrics
    result["outlook"] = json.loads(latest.to_json(orient="records"))
    forecasts.to_csv(path.with_name("expanded_forecasts.csv"), index=False)


def publish(panel, root, raw, core):
    result = build(panel, pd.read_csv(root / "configs/peers.csv"))
    history = enrich(result, panel, raw, core)
    path = root / "data/health/intelligence.json"
    projections(result, history, path)
    history.to_csv(path.with_name("expanded_quarterly.csv"), index=False)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, allow_nan=False), encoding="utf8")
    tmp.replace(path)
    print(len(result["rows"]), "companies", result["evaluation"])
