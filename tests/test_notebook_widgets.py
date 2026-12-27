import ast
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

FOLDER = Path(__file__).parents[1] / "notebooks" / "databricks"
select_dataset = runpy.run_path(str(FOLDER / "marketlens_widgets.py"))["select_dataset"]


@pytest.mark.parametrize("file,layer", [
    ("01_bronze", "Bronze"), ("02_silver", "Silver"), ("03_financial_gold", "Financial Gold"), ("04_price_gold", "Price Gold"),
])
def test_first_cell_only_registers_widgets(file, layer):
    cell = (FOLDER / f"{file}.py").read_text(encoding="utf8").split("# COMMAND ----------")[1]
    profile, action, preview = ast.parse(cell).body
    for statement in (profile, action):
        assert ast.unparse(statement.value.func) == "dbutils.widgets.dropdown"
    assert [ast.literal_eval(arg) for arg in profile.value.args[:3]] == [
        "profile", "Divyansh", ["Divyansh", "Kunal"],
    ]
    assert [ast.literal_eval(arg) for arg in action.value.args[:3]] == ["action", "Preview", [
        "Preview", f"Run {layer} for Divyansh", f"Run {layer} for Kunal",
    ]]
    assert ast.unparse(preview.value.func) == "print"


@pytest.mark.parametrize("layer", ["Bronze", "Silver", "Financial Gold", "Price Gold"])
@pytest.mark.parametrize("name,volume,prefix", [
    ("Divyansh", "marketlens", ""),
    ("Kunal", "marketlens1", "kunal_"),
])
def test_dataset(layer, name, volume, prefix):
    utils = Mock()
    settings = {"profile": name, "action": f"Run {layer} for {name}"}
    utils.widgets.get.side_effect = settings.__getitem__
    dataset = select_dataset(utils, layer)
    utils.notebook.exit.assert_not_called()
    assert dataset.volume == volume
    for base in ("bronze_prices", "silver_metrics", "gold_financial_ratios"):
        assert dataset.table(base) == f"workspace.default.{prefix}{base}"


@pytest.mark.parametrize("action", ["Preview", "Run Bronze for Divyansh", "Run Silver for Kunal"])
def test_preview_or_mismatch_stops(action):
    utils = Mock()
    utils.widgets.get.side_effect = {"profile": "Kunal", "action": action}.__getitem__
    utils.notebook.exit.side_effect = SystemExit
    with pytest.raises(SystemExit):
        select_dataset(utils, "Bronze")
