"""Expanding-window next-quarter projections from dated financial statements."""

import numpy as np
import pandas as pd

from .model_review import KEYS, LABELS, MODELS, candidates, ranges

MIN_TRAIN = 40
FIELDS = ["revenue", "net_income", "net_margin_pct", "health_score"]


def direction(score, prior):
    if pd.isna(score) or pd.isna(prior):
        return None
    delta = round(score - prior, 1)
    return "Improving" if delta >= 5 else "Declining" if delta <= -5 else "Stable"


def profit(value):
    return "Profit" if value > 0 else "Loss" if value < 0 else "Break-even"


def forecast(frame):
    d = frame.copy()
    if not d.fp.isin(["Q1", "Q2", "Q3", "Q4"]).all() or not d.revenue.gt(0).all():
        raise ValueError("Expected quarterly statements with positive revenue")
    d["seq"] = d.fy.astype(int) * 4 + d.fp.str[1].astype(int) - 1
    d["filed"] = pd.to_datetime(d.filed, errors="raise").dt.strftime("%Y-%m-%d")
    d = d.sort_values(["ticker", "seq"]).reset_index(drop=True)
    g = d.groupby("ticker")
    if (
        d.filed.isna().any()
        or d.duplicated(["ticker", "seq"]).any()
        or (d.filed <= g.filed.shift()).any()
    ):
        raise ValueError("Expected unique chronological filings")
    base = g.shift(3)  # same quarter as the target, one year earlier
    prev = g.shift(4)
    nxt = g.shift(-1)
    consecutive = d.seq.eq(prev.seq + 4)
    observed = nxt.seq.eq(d.seq + 1)
    x = np.column_stack(
        [
            np.log(d.revenue / prev.revenue),
            np.log(d.revenue / base.revenue),
            d.net_margin_pct,
            base.net_margin_pct,
            d.net_margin_pct - prev.net_margin_pct,
        ]
    )
    hx = np.column_stack([x, d.health_score, base.health_score, d.health_score - prev.health_score])
    outputs = []
    targets = [
        (x, np.log(nxt.revenue / base.revenue)),
        (x, nxt.net_margin_pct - base.net_margin_pct),
        (hx, nxt.health_score - base.health_score),
    ]
    cache = {}
    for i, r in d[consecutive].sort_values("filed").iterrows():
        latest = i == g.indices[r.ticker][-1]
        details = {}
        b = base.loc[i]
        known = consecutive & observed & nxt.filed.lt(r.filed)
        predictions = []
        counts = []
        for j, (features, y) in enumerate(targets):
            mask = known.to_numpy() & np.isfinite(features).all(axis=1) & np.isfinite(y.to_numpy())
            counts.append(int(mask.sum()))
            k = KEYS[j]
            winner = "Forest"
            details["model_" + k] = winner
            values = np.full((len(MODELS), 1), np.nan)
            if mask.sum() >= MIN_TRAIN and np.isfinite(features[i]).all():
                key = (j, r.filed[:4], (int(r.filed[5:7]) - 1) // 3)
                values = candidates(
                    cache, key, features[mask], y.to_numpy()[mask], features[i], latest
                )
                if j == 0:
                    values = b.revenue * np.exp(values)
                elif j == 1:
                    values = b.net_margin_pct + values
                else:
                    values = np.round(np.clip(b.health_score + values, 0, 100), 1)
            for m, v in zip(MODELS, values, strict=True):
                details[m + "_" + k] = v[0]
            chosen = values[MODELS.index(winner)]
            predictions.append(chosen[0])
            if latest and len(chosen) > 1:
                effects = chosen[0] - chosen[1:]
                top = np.argmax(abs(effects))
                if abs(effects[top]) > 1e-8:
                    details["driver_" + k] = LABELS[top]
                    details["effect_" + k] = effects[top]
        revenue, margin, score = predictions
        if not np.isfinite([revenue, margin]).all():
            continue
        for m in MODELS:
            details[m + "_net_income"] = (
                details[m + "_revenue"] * details[m + "_net_margin_pct"] / 100
            )
        result = dict(zip(FIELDS, [revenue, revenue * margin / 100, margin, score], strict=True))
        result.update(details)
        result.update(
            company=r.company,
            ticker=r.ticker,
            origin=r.filed,
            adsh=r.adsh,
            target_fy=(r.seq + 1) // 4,
            target_fp=f"Q{(r.seq + 1) % 4 + 1}",
            training_rows=counts[0],
            health_training_rows=counts[2],
            profitability=profit(result["net_income"]),
            direction=direction(score, b.health_score),
            target_filed=nxt.filed[i] if observed[i] else None,
            latest=i == g.indices[r.ticker][-1],
        )
        for key in FIELDS:
            result["baseline_" + key] = b[key]
            result["actual_" + key] = nxt.loc[i, key] if observed[i] else np.nan
        ranges(outputs, result)
        outputs.append(result)
    return pd.DataFrame(outputs)


def evaluate(results):
    """Compare against repeating the target quarter's prior-year results."""
    test = results.dropna(subset=["target_filed"])
    metrics = {}
    metrics["detected"] = {}
    for k in FIELDS:
        t = test.dropna(subset=[k, "actual_" + k, "baseline_" + k])
        if t.empty:
            continue
        actual = t["actual_" + k]
        naive = t["baseline_" + k]
        metrics[k] = [
            len(t),
            float((t[k] - actual).abs().mean()),
            float((naive - actual).abs().mean()),
        ]
        if k == "net_income":
            labels = actual.map(profit)
            metrics["always_profit"] = float((labels == "Profit").mean())
            losses = labels.eq("Loss")
            metrics["detected"]["Loss"] = [
                int(t.profitability[losses].eq("Loss").sum()),
                int(losses.sum()),
            ]
            metrics["profitability"] = [
                len(t),
                float((labels == t.profitability).mean()),
                float((labels == naive.map(profit)).mean()),
            ]
        if k == "health_score":
            labels = pd.Series(
                [direction(a, b) for a, b in zip(actual, naive, strict=True)], index=t.index
            )
            metrics["direction"] = [
                len(t),
                float((labels == t.direction).mean()),
                float((labels == "Stable").mean()),
            ]
            for name in ("Declining", "Improving"):
                subset = labels.eq(name)
                metrics["detected"][name] = [
                    int(t.direction[subset].eq(name).sum()),
                    int(subset.sum()),
                ]
    return metrics
