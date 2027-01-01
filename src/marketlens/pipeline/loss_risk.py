"""Walk-forward loss screening on a separate, deliberately enriched issuer panel."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .model_review import CUTOFF

FEATURES = ["margin", "prior_margin", "seasonal_margin", "loss_share", "growth"]


def quarters(filings):
    d = filings.sort_values(["ticker", "period"]).copy()
    if d.duplicated(["ticker", "period"]).any() or (d.filed < d.period).any():
        raise ValueError("Invalid filing dates or duplicate period")
    d["fp"] = d.sec_fp.replace({"FY": "Q4"})
    d["fy"] = d.sec_fy
    prior = d.groupby("ticker").shift()
    for k in ("revenue", "net_income"):
        same = (
            d[k + "_start"].eq(prior[k + "_start"])
            & d[k + "_tag"].eq(prior[k + "_tag"])
            & (pd.to_datetime(d.period) - pd.to_datetime(prior.period)).dt.days.between(75, 107)
            & d.filed.gt(prior.filed)
        )
        derived = (d[k] - prior[k]).where(same)
        d[k] = d[k].where(d.fp.eq("Q1"), d[k + "_direct"].fillna(derived))
    return d.loc[
        d.revenue.gt(0) & d.net_income.notna(),
        ["ticker", "fy", "fp", "period", "filed", "adsh", "revenue", "net_income"],
    ]


def samples(frame):
    d = frame.sort_values(["ticker", "period"]).reset_index(drop=True)
    d["seq"] = 4 * d.fy + d.fp.str[1].astype(int)
    g = d.groupby("ticker")
    if (
        d.duplicated(["ticker", "seq"]).any()
        or (d.filed <= g.filed.shift()).any()
        or (d.seq <= g.seq.shift()).any()
    ):
        raise ValueError("Invalid quarter order")
    d["margin"] = np.arcsinh(10 * d.net_income / d.revenue)
    d["prior_margin"] = g.margin.shift()
    d["seasonal_margin"] = g.margin.shift(3)
    d["loss_share"] = sum(g.margin.shift(i).lt(0).astype(float) for i in range(4)) / 4
    d["growth"] = np.log(d.revenue / g.revenue.shift(4))
    valid = g.seq.shift(-1).eq(d.seq + 1)
    d["resolved"] = g.filed.shift(-1).where(valid)
    d["loss"] = g.net_income.shift(-1).lt(0).where(valid)
    d["latest"] = g.seq.shift(-1).isna()
    return d[d.seq.eq(g.seq.shift(4) + 4)].copy()


def train(frame, core):
    d = samples(frame)
    d["core"] = d.ticker.isin(core)
    out = d[d.filed.ge(CUTOFF) & (d.latest | d.resolved.notna())].copy()
    for origin, query in out.groupby("filed"):
        known = d[d.resolved.notna() & d.resolved.lt(origin)]
        for name, subset in [("original", known[known.core]), ("expanded", known)]:
            y = subset.loss.astype(int)
            if y.nunique() != 2:
                continue
            model = make_pipeline(
                StandardScaler(), LogisticRegression(class_weight="balanced")
            )
            model.fit(subset[FEATURES], y)
            out.loc[query.index, name] = model.predict(query[FEATURES])
            out.loc[query.index, name + "_rows"] = len(y)
            out.loc[query.index, name + "_losses"] = int(y.sum())
    out["repeat"] = out.net_income.lt(0)
    return out


def evaluate_loss(out):
    test = out.dropna(subset=["loss", "expanded", "original"])
    rows = []
    for segment, t in [
        ("all", test),
        ("dashboard", test[test.core]),
        ("additional", test[~test.core]),
        ("new_loss", test[~test.repeat]),
    ]:
        for model in ("original", "expanded", "repeat"):
            actual = t.loss.astype(bool)
            flag = t[model].astype(bool)
            hits = int((actual & flag).sum())
            rows.append(
                {
                    "segment": segment,
                    "model": model,
                    "cases": len(t),
                    "losses": int(actual.sum()),
                    "caught": hits,
                    "false_alarms": int((flag & ~actual).sum()),
                    "recall": hits / actual.sum() if actual.any() else None,
                    "precision": hits / flag.sum() if flag.any() else None,
                }
            )
    return pd.DataFrame(rows)
