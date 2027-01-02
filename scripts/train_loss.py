"""Train and evaluate a separate loss classifier without changing reported forecasts."""

import argparse
import json

import pandas as pd

from marketlens.pipeline.intelligence import publish
from marketlens.pipeline.load_financial_gold import ROOT
from marketlens.pipeline.loss_risk import evaluate_loss, quarters, train
from marketlens.pipeline.loss_tracking import audit

if __package__:
    from .collect_history import filings
    from .news_outlook import record
else:
    from collect_history import filings
    from news_outlook import record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "data/loss_training"
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "universe.csv").write_bytes((ROOT / "configs/loss_training.csv").read_bytes())
    raw = filings(folder / "companyfacts", refresh=args.refresh, since="2015-01-01")
    extra = quarters(raw[raw.sec_fy.ge(2016)])
    core = pd.read_csv(ROOT / "data/health/quarterly.csv")
    if set(extra.ticker) != set(pd.read_csv(folder / "universe.csv").ticker) or set(
        core.ticker
    ) & set(extra.ticker):
        raise ValueError("Unexpected company coverage")
    panel = pd.concat([core[extra.columns], extra], ignore_index=True)
    if panel.ticker.nunique() < 50:
        raise ValueError("Expected at least 50 issuers")
    print(panel.assign(loss=panel.net_income.lt(0)).groupby("ticker").loss.agg(["size", "sum"]))
    out = train(panel, set(core.ticker))
    if out.loc[out.loss.notna(), "ticker"].nunique() < 50:
        raise ValueError("Too few companies with evaluated forecasts")
    report = evaluate_loss(out)
    print(report.to_string(index=False))
    print(audit(panel, folder).to_string(index=False))
    panel.to_csv(folder / "quarters.csv", index=False)
    out.to_csv(folder / "predictions.csv", index=False)
    report.to_csv(folder / "evaluation.csv", index=False)
    out[out.latest & out.core].to_csv(folder / "latest.csv", index=False)
    publish(panel, ROOT, raw, core)
    health = ROOT / "data/health"
    record(json.loads((health / "scores.json").read_text(encoding="utf8")), health)


if __name__ == "__main__":
    main()
