"""Model selection on earlier outcomes, followed by rolling evaluation."""

import numpy as np
from sklearn.ensemble import RandomForestRegressor

CUTOFF = "2024-01-01"
MODELS = ("Forest", "Seasonal")
LABELS = [
    "Revenue growth YoY",
    "Revenue relative to seasonal quarter",
    "Current net margin",
    "Seasonal net margin",
    "Net margin change YoY",
    "Current health",
    "Seasonal health",
    "Health change YoY",
]
KEYS = ("revenue", "net_margin_pct", "health_score")


def candidates(cache, key, x, y, query, explain):
    if key not in cache:
        cache[key] = [
            RandomForestRegressor(
                n_estimators=40, min_samples_leaf=5, max_features=0.8, random_state=47
            ).fit(x, y),
        ]
    queries = query[None, :]
    if explain:
        neutral = np.tile(query, (len(query), 1))
        np.fill_diagonal(neutral, np.median(x, axis=0))
        queries = np.vstack([queries, neutral])
    return np.vstack(
        [
            *(model.predict(queries) for model in cache[key]),
            np.zeros(len(queries)),
        ]
    )


def ranges(rows, r):
    # Calibrate on previously resolved predictions only, including earlier years.
    for k in (*KEYS, "net_income"):
        if not np.isfinite(r[k]):
            continue
        amount = k in ("revenue", "net_income")

        def scale(row, amount=amount):
            return row["baseline_revenue"] if amount else 1

        errors = [
            abs(p[k] - p["actual_" + k]) / scale(p)
            for p in rows
            if p["target_filed"]
            and p["target_filed"] < r["origin"]
            and np.isfinite(p[k])
            and np.isfinite(p["actual_" + k])
        ]
        if len(errors) < 40:
            continue
        width = np.quantile(errors, 0.8, method="higher") * scale(r)
        r["low_" + k] = max(0 if k in ("revenue", "health_score") else -np.inf, r[k] - width)
        r["high_" + k] = min(100 if k == "health_score" else np.inf, r[k] + width)


def compare(results):
    test = results[results.origin.ge(CUTOFF) & results.target_filed.notna()]
    report = {}
    for k in (*KEYS, "net_income"):
        t = test.dropna(subset=[k, "actual_" + k])
        if t.empty:
            continue
        actual = t["actual_" + k]
        errors = {m: float((t[m + "_" + k] - actual).abs().mean()) for m in MODELS}
        interval = t.dropna(subset=["low_" + k, "high_" + k]) if "low_" + k in t else t.iloc[:0]
        if len(interval):
            inside = interval["actual_" + k].between(interval["low_" + k], interval["high_" + k])
            errors.update(coverage=float(inside.mean()), cases=len(interval))
            if k in ("health_score", "net_income"):
                if k == "health_score":
                    limit = interval.baseline_health_score - 5
                    warning = interval.low_health_score <= limit
                    occurred = interval.actual_health_score <= limit
                else:
                    warning = interval.low_net_income < 0
                    occurred = interval.actual_net_income < 0
                errors.update(
                    warnings=int(warning.sum()),
                    hits=int((warning & occurred).sum()),
                    events=int(occurred.sum()),
                )
        report[k] = errors
    return report
