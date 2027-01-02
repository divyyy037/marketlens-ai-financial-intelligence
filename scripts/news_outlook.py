"""Save dated scenarios and compare the first eligible one per target after filing."""

import json
from datetime import datetime, timezone

import pandas as pd

from marketlens.api.early_warning import unified, warnings_for
from marketlens.api.signals import VERSION, read_news, scenario
from marketlens.pipeline.load_financial_gold import ROOT

KEYS = ["ticker", "target_fy", "target_fp"]


def evaluate(history, actual):
    data = pd.DataFrame(history)
    data = data[data.version.eq(VERSION) & data.adjusted.notna()].sort_values("issued")
    data = data.drop_duplicates(KEYS)
    outcomes = actual[["ticker", "fy", "fp", "filed", "health_score"]].copy()
    outcomes.columns = KEYS + ["filed", "actual"]
    pairs = data.merge(outcomes, on=KEYS, validate="one_to_one").dropna(subset=["actual"])
    pairs = pairs[pairs.issued.str[:10] < pairs.filed].copy()
    for k in ("financial", "adjusted"):
        pairs[k + "_error"] = (pairs[k] - pairs.actual).abs()
    return pairs


def record(report, folder):
    comparison = folder / "intelligence.json"
    if comparison.is_file():
        report = unified(report, json.loads(comparison.read_text(encoding="utf8")))
    now = datetime.now(timezone.utc)
    feed = read_news(folder / "news.json", now)
    for row in report["outlook"]:
        row["signals"] = scenario(row, feed)
    warnings = warnings_for(report)
    if warnings:
        daily = folder / "warnings"
        daily.mkdir(exist_ok=True)
        target = daily / f"{now.date()}.json"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"issued": now.isoformat(), "warnings": warnings}), encoding="utf8"
        )
        tmp.replace(target)
    if feed is None:
        print("News unavailable or stale. No scenario recorded.")
        return
    archive = folder.parent / "news" / "scenarios"
    archive.mkdir(exist_ok=True, parents=True)
    rows = []
    for row in report["outlook"]:
        signals = row["signals"]
        if signals["status"] == "unavailable":
            continue
        rows.append(
            {k: row[k] for k in KEYS}
            | {
                "issued": now.isoformat(),
                "origin": row["origin"],
                "financial": row["health_score"],
                **signals,
            }
        )
    if not rows:
        return
    target = archive / (now.strftime("%Y%m%dT%H%M%S%f") + ".json")
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, allow_nan=False), encoding="utf8")
    tmp.replace(target)
    pd.json_normalize(rows).drop(columns=["evidence", "watch.items"]).to_csv(
        folder / "news_outlook.csv", index=False
    )
    history = [
        r for path in archive.glob("*.json") for r in json.loads(path.read_text(encoding="utf8"))
    ]
    pairs = evaluate(history, pd.DataFrame(report["quarterly"]))
    pairs.to_csv(folder / "news_evaluation.csv", index=False)
    print("Company scenarios", len(rows), "resolved pairs", len(pairs))
    if len(pairs):
        print(pairs[["financial_error", "adjusted_error"]].mean())


if __name__ == "__main__":
    folder = ROOT / "data/health"
    record(json.loads((folder / "scores.json").read_text(encoding="utf8")), folder)
