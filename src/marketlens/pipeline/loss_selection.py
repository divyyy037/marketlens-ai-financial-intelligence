"""Choose a sustained-loss screen on outcomes known before 2024."""

import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .loss_risk import FEATURES
from .model_review import CUTOFF

MODELS = {
    "Logistic": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced")),
    "Random forest": RandomForestClassifier(n_estimators=80, min_samples_leaf=5, random_state=42),
    "Gradient boosting": GradientBoostingClassifier(n_estimators=60, max_depth=2, random_state=42),
}


def predict(train, query, name):
    from sklearn.base import clone

    model = clone(MODELS[name]).fit(train[FEATURES], train.event.astype(int))
    return model.predict_proba(query[FEATURES])[:, 1]


def backtest(d, query):
    out = query.copy()
    for quarter, group in query.groupby(pd.to_datetime(query.filed).dt.to_period("Q")):
        train = d[d.known.fillna("9999").lt(str(quarter.start_time.date()))]
        if train.event.nunique() < 2:
            continue
        for name in MODELS:
            out.loc[group.index, name] = predict(train, group, name)
    return out.reindex(columns=[*query.columns, *MODELS]).dropna(subset=list(MODELS))


def optimize(d):
    val = backtest(d, d[d.filed.ge("2021") & d.known.fillna("9999").lt(CUTOFF)])
    if val.event.nunique() < 2:
        return None
    options = []
    for name in MODELS:
        for threshold in range(10, 91, 5):
            flag = val[name].ge(threshold / 100)
            options.append((f1_score(val.event.astype(int), flag), name, threshold / 100))
    quality, winner, threshold = max(options)
    test = backtest(d, d[d.filed.ge(CUTOFF) & d.known.notna()])
    actual = test.event.astype(bool)
    results = []
    votes = pd.Series(0, index=test.index)
    cuts = {}
    for name in MODELS:
        _, _, cut = max(o for o in options if o[1] == name)
        flag = test[name].ge(cut)
        cuts[name] = cut
        votes += flag.astype(int)
        results.append(
            {
                "name": name,
                "threshold": cut,
                "caught": int((actual & flag).sum()),
                "false": int((~actual & flag).sum()),
            }
        )
    agreed = votes.ge(2)
    return {
        "cuts": cuts,
        "agreement": {
            "caught": int((actual & agreed).sum()),
            "false": int((~actual & agreed).sum()),
        },
        "winner": winner,
        "threshold": threshold,
        "validation": len(val),
        "f1": round(quality, 3),
        "results": results,
        "cases": len(test),
        "events": int(actual.sum()),
    }
