"""Check the published Phase 4 reports without fetching data or writing to MySQL."""

import json
from pathlib import Path

import pandas as pd

from marketlens.api.early_warning import unified, warnings_for


def validate(root):
    folder = root / "data/health"
    expanded = json.loads((folder / "intelligence.json").read_text(encoding="utf8"))
    core = json.loads((folder / "scores.json").read_text(encoding="utf8"))
    report = unified(core, expanded)
    expected = set(pd.read_csv(root / "configs/peers.csv").ticker)
    for rows in (expanded["rows"], report["outlook"], warnings_for(report)):
        if len(rows) != len(expected) or {r["ticker"] for r in rows} != expected:
            raise ValueError("Company coverage mismatch")
    history = pd.DataFrame(report["quarterly"])
    if history.duplicated(["ticker", "fy", "fp"]).any() or (history.period > history.filed).any():
        raise ValueError("Invalid fiscal quarter or filing date")
    if not history.components_available.eq(4).equals(history.health_score.notna()):
        raise ValueError("Score published with inconsistent inputs")
    latest = history.sort_values("period").groupby("ticker").tail(1).set_index("ticker")
    outlook = pd.DataFrame(report["outlook"]).set_index("ticker").reindex(latest.index)
    if not latest.filed.eq(outlook.origin).all() or not latest.adsh.eq(outlook.adsh).all():
        raise ValueError("Forecast and latest filing disagree")
    if not (
        outlook.revenue.gt(0)
        & outlook.net_income.notna()
        & outlook.health_score.between(0, 100)
        & latest.health_score.between(0, 100)
    ).all():
        raise ValueError("Missing current score or forecast")
    if any(r.get("flag") is None or r.get("priority") is None for r in expanded["rows"]):
        raise ValueError("Missing loss warning")
    print(
        len(expected),
        "companies,",
        len(history),
        "quarters,",
        history.health_score.count(),
        "scores",
    )
    gaps = history[history.health_score.isna()]
    print("Unscored quarters by company", gaps.groupby("ticker").size().to_dict())



if __name__ == "__main__":
    validate(Path(__file__).resolve().parents[1])
