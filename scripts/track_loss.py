"""Reproduce the issuer audit locally and prepare a portable pandas notebook."""

import json
from pathlib import Path

import pandas as pd

from marketlens.pipeline import loss_risk, loss_tracking
from marketlens.pipeline.model_review import CUTOFF

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/loss_training"


def build_notebook(panel):
    cells = []

    def add(source, kind="code"):
        cell = {"cell_type": kind, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add(
        "# MarketLens quarterly loss screen\nLocal SEC snapshot. Run in order with pandas and scikit-learn. The final cell writes CSV reports and model coefficients in marketlens_reports.",
        "markdown",
    )
    add(
        "from pathlib import Path\nimport io\nimport pandas as pd\npanel=pd.read_csv(io.StringIO("
        + repr(panel.to_csv(index=False, lineterminator="\n"))
        + "))\nprint(len(panel),panel.ticker.nunique())"
    )
    for module in (loss_risk, loss_tracking):
        source = Path(module.__file__).read_text(encoding="utf8")
        source = source.replace("from .model_review import CUTOFF", f"CUTOFF = {CUTOFF!r}").replace(
            "from .loss_risk import FEATURES, samples", ""
        )
        add(source)
    add("audit(panel, Path('marketlens_reports'))")
    target = DATA / "MarketLens_loss_screen.ipynb"
    target.write_text(
        json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 4,
                "metadata": {
                    "kernelspec": {
                        "display_name": "Python 3",
                        "language": "python",
                        "name": "python3",
                    }
                },
                "cells": cells,
            }
        ),
        encoding="utf8",
    )
    return target


if __name__ == "__main__":
    panel = pd.read_csv(DATA / "quarters.csv")
    print(loss_tracking.audit(panel, DATA))
    print(build_notebook(panel))
