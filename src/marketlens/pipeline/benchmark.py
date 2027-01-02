"""Offline, point-in-time benchmarking. Never edits live prediction thresholds."""

import json
from datetime import datetime, timezone
from importlib.metadata import version

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    auc,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
)

from .intelligence import examples
from .loss_risk import FEATURES
from .loss_selection import MODELS
from .model_review import CUTOFF

LABELS = [
    "Profit margin",
    "Previous margin",
    "Margin three quarters ago",
    "Recent losses",
    "Sales growth",
    "Current health",
    "Health three quarters ago",
    "Health change over a year",
]


def datasets(panel):
    frame = panel.sort_values(["ticker", "period"]).copy()
    group = frame.groupby("ticker")
    frame["seasonal_health"] = group.health_score.shift(3)
    frame["health_change"] = frame.health_score - group.health_score.shift(4)
    frame["future"] = group.health_score.shift(-1)
    d = examples(frame)
    decline = d.copy()
    decline["known"] = d.resolved
    delta = (d.future - d.seasonal_health).round(1)
    decline["event"] = delta.le(-5).where(delta.notna())
    return {
        "loss": (d, FEATURES),
        "decline": (decline, [*FEATURES, "health_score", "seasonal_health", "health_change"]),
    }


def candidates():
    from catboost import CatBoostClassifier
    from lightgbm import LGBMClassifier
    from xgboost import XGBClassifier

    for name, model in MODELS.items():
        yield name, None, model
    for depth in (2, 4):
        common = {
            "n_estimators": 80,
            "learning_rate": 0.06,
            "max_depth": depth,
            "n_jobs": 1,
            "random_state": 42,
        }
        yield "XGBoost", depth, XGBClassifier(**common, tree_method="hist")
        yield "LightGBM", depth, LGBMClassifier(**common, num_leaves=2**depth, verbosity=-1)
        yield (
            "CatBoost",
            depth,
            CatBoostClassifier(
                iterations=80,
                learning_rate=0.06,
                depth=depth,
                random_seed=42,
                thread_count=1,
                verbose=False,
                allow_writing_files=False,
            ),
        )


def contributions(model, name, x):
    if name == "CatBoost":
        from catboost import Pool

        values = model.get_feature_importance(Pool(x), type="ShapValues", thread_count=1)
    elif name == "LightGBM":
        values = model.booster_.predict(x, pred_contrib=True, num_threads=1)
    elif name == "XGBoost":
        from xgboost import DMatrix

        values = model.get_booster().predict(DMatrix(x, nthread=1), pred_contribs=True)
    else:
        return None
    if not np.allclose(
        1 / (1 + np.exp(-values.sum(axis=1))), model.predict_proba(x)[:, 1], atol=1e-5
    ):
        raise ValueError("Contribution totals differ from model output")
    return np.abs(values[:, :-1])


def folds(frame, query):
    for quarter, part in query.groupby(pd.to_datetime(query.filed).dt.to_period("Q")):
        train = frame[frame.known.lt(str(quarter.start_time.date()))]
        if train.event.nunique() != 2:
            raise ValueError("Need both outcomes in each training period")
        yield train, part


def rolling(d, query, features, name, model, explain=False):
    scores = pd.Series(index=query.index, dtype=float)
    impact = []
    for train, part in folds(d, query):
        fitted = clone(model).fit(train[features], train.event.astype(int))
        x = part[features]
        scores.loc[part.index] = fitted.predict_proba(x)[:, 1]
        if explain:
            values = contributions(fitted, name, x)
            if values is not None:
                impact.append(values)
    if scores.isna().any():
        raise ValueError("Incomplete predictions")
    drivers = []
    if impact:
        averages = np.vstack(impact).mean(axis=0)
        drivers = (
            [
                {"name": LABELS[i], "share": float(averages[i] / averages.sum())}
                for i in np.argsort(-averages)[:3]
            ]
            if averages.sum()
            else []
        )
    return scores.to_numpy(), drivers


def cutoff(y, p):
    precision, recall, threshold = precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    i = np.argmax(f1[:-1])
    return float(f1[i]), float(threshold[i])


def logit(p):
    clipped = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped)).reshape(-1, 1)


def metrics(y, p, flag):
    tn, fp, fn, tp = confusion_matrix(y, flag, labels=[0, 1]).ravel().tolist()
    prec, rec, _ = precision_recall_curve(y, p)
    return {
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "accuracy": (tp + tn) / len(y),
        "precision": tp / max(1, tp + fp),
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
        "roc": float(roc_auc_score(y, p)),
        "pr": float(auc(rec, prec)),
        "ap": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
    }


def benchmark(frame, features):
    d = frame.dropna(subset=[*features, "event", "known"])
    val = d[d.filed.ge("2021-01-01") & d.known.lt(CUTOFF)]
    test = d[d.filed.ge(CUTOFF)]
    y = val.event.astype(int)
    actual = test.event.astype(int)
    if y.nunique() != 2 or actual.nunique() != 2:
        raise ValueError("Evaluation requires both outcomes")
    picked = {}
    for name, depth, model in candidates():
        p, _ = rolling(d, val, features, name, model)
        quality, cut = cutoff(y, p)
        if name not in picked or quality > picked[name][0]:
            picked[name] = (quality, cut, depth, model, p)
    rows = []
    predictions = test[["ticker", "filed", "known", "event"]].copy()
    for name, (quality, cut, depth, model, p) in picked.items():
        raw, drivers = rolling(d, test, features, name, model, True)
        calibrator = LogisticRegression().fit(logit(p), y)
        calibrated = calibrator.predict_proba(logit(raw))[:, 1]
        predictions[name] = raw
        predictions[name + "_calibrated"] = calibrated
        rows.append(
            dict(
                name=name,
                depth=depth,
                threshold=cut,
                validation_f1=quality,
                drivers=drivers,
                calibrated=float(brier_score_loss(actual, calibrated)),
                **metrics(actual, raw, raw >= cut),
            )
        )
        print(name, rows[-1]["tp"], rows[-1]["fp"], flush=True)
    return {
        "cases": len(test),
        "events": int(actual.sum()),
        "validation": len(val),
        "companies": test.ticker.nunique(),
        "first": test.filed.min(),
        "last": test.filed.max(),
        "models": rows,
    }, predictions


def run(folder):
    path = folder / "expanded_quarterly.csv"
    panel = pd.read_csv(path)
    report = {
        "versions": {k: version(k) for k in ("xgboost", "lightgbm", "catboost", "scikit-learn")}
    }
    for task, (frame, features) in datasets(panel).items():
        print(task, flush=True)
        report[task], predictions = benchmark(frame, features)
        predictions.to_csv(folder / f"benchmark_{task}.csv", index=False)
    report["generated"] = datetime.now(timezone.utc).isoformat()
    tmp = folder / "benchmark.json.tmp"
    tmp.write_text(json.dumps(report, allow_nan=False, default=int), encoding="utf8")
    tmp.replace(folder / "benchmark.json")


if __name__ == "__main__":
    from .load_financial_gold import ROOT

    run(ROOT / "data/health")
