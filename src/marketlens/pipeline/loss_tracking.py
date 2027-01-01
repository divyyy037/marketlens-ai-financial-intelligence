"""Pandas reports and reproducible loss classifier audit."""

import hashlib
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .loss_risk import FEATURES, samples
from .model_review import CUTOFF

HOLDOUT = ["AAL", "AMD", "BMY", "CVX", "DIS", "INTC", "LYFT", "MRNA", "NKE", "RBLX", "SBUX", "ZM"]


def audit_split(panel):
    if (
        panel.ticker.nunique() < 50
        or panel[["ticker", "period", "filed", "revenue", "net_income"]].isna().any().any()
    ):
        raise ValueError("Incomplete panel")
    if (panel.revenue <= 0).any() or panel.duplicated(["ticker", "period"]).any():
        raise ValueError("Invalid quarter")
    resolved = samples(panel).dropna(subset=["resolved", "loss"])
    unseen = resolved.ticker.isin(HOLDOUT)
    fit = resolved[~unseen & resolved.resolved.lt(CUTOFF)]
    test = resolved[unseen & resolved.filed.ge(CUTOFF)]
    if set(test.ticker) != set(HOLDOUT) or fit.loss.nunique() != 2 or test.loss.nunique() != 2:
        raise ValueError("Incomplete holdout or missing class")
    return fit, test, resolved


def fit_loss(rows):
    return make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced")).fit(
        rows[FEATURES], rows.loss.astype(int)
    )


def measures(actual, pred):
    tn, fp, fn, tp = map(int, confusion_matrix(actual, pred, labels=[0, 1]).ravel())
    return {
        "cases": tn + fp + fn + tp,
        "true_negatives": tn,
        "false_alarms": fp,
        "missed": fn,
        "caught": tp,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


def audit(panel, folder):
    fit, test, resolved = audit_split(panel)
    if resolved.ticker.nunique() < 50:
        raise ValueError("Need at least 50 issuers with labeled examples")
    predicted = fit_loss(fit).predict(test[FEATURES])
    actual = test.loss.astype(int)
    report = pd.DataFrame(
        [
            {"model": "Logistic regression", **measures(actual, predicted)},
            {"model": "Repeat last quarter", **measures(actual, test.net_income.lt(0).astype(int))},
        ]
    )
    final = fit_loss(resolved)
    scaler, model = final.steps[0][1], final.steps[1][1]
    weights = pd.DataFrame(
        {
            "feature": FEATURES,
            "center": scaler.mean_,
            "scale": scaler.scale_,
            "weight": model.coef_[0],
        }
    )
    logits = (
        (test[FEATURES].to_numpy() - scaler.mean_) / scaler.scale_
    ) @ weights.weight.to_numpy() + model.intercept_[0]
    np.testing.assert_array_equal(logits > 0, final.predict(test[FEATURES]))
    metadata = {
        "intercept": float(model.intercept_[0]),
        "companies": int(resolved.ticker.nunique()),
        "labeled_rows": len(resolved),
        "holdout": HOLDOUT,
        "cutoff": CUTOFF,
        "snapshot": hashlib.sha256(
            panel.to_csv(index=False, lineterminator="\n").encode()
        ).hexdigest(),
    }
    folder.mkdir(exist_ok=True, parents=True)
    report.to_csv(folder / "unseen_evaluation.csv", index=False)
    test[["ticker", "filed", "resolved", "loss"]].assign(predicted=predicted).to_csv(
        folder / "unseen_predictions.csv", index=False
    )
    weights.to_csv(folder / "coefficients.csv", index=False)
    (folder / "model.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")
    return report
