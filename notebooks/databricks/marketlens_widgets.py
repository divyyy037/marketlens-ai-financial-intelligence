"""Shared notebook settings. This is a Python file alongside the notebooks."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Dataset:
    volume: str
    prefix: str

    def table(self, name):
        return f"workspace.default.{self.prefix}{name}"


DATASETS = {
    "Divyansh": Dataset("marketlens", ""),
    "Kunal": Dataset("marketlens1", "kunal_"),
}


def select_dataset(dbutils, layer):
    widgets = dbutils.widgets
    widgets.dropdown("profile", "Divyansh", list(DATASETS), "1. Dataset")
    actions = [f"Run {layer} for {name}" for name in DATASETS]
    widgets.dropdown("action", "Preview", ["Preview", *actions], "2. Action")
    name = widgets.get("profile")
    dataset = DATASETS[name]
    print("Dataset:", name, "| Volume:", dataset.volume)
    for base in ("bronze_prices", "silver_prices", "gold_financial_ratios"):
        print(dataset.table(base))
    if widgets.get("action") != f"Run {layer} for {name}":
        dbutils.notebook.exit("Preview only. Select the matching action to run.")
    return dataset
