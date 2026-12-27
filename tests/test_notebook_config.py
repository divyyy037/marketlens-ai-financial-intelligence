import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "notebooks" / "databricks"


def test_shared_locations():
    config = runpy.run_path(str(FOLDER / "marketlens_config.py"))
    assert config["VOLUME"] == "marketlens"
    for name in ("bronze_prices", "silver_prices", "gold_prices", "gold_financial_ratios"):
        assert config["table"](name) == f"workspace.default.{name}"


@pytest.mark.parametrize("path", sorted(FOLDER.glob("0*.py")), ids=lambda p: p.stem)
def test_safe_run_all_defaults(path):
    source = path.read_text(encoding="utf-8")
    compile(source, str(path), "exec")
    assert "dbutils.widgets" not in source
    cells = source.split("# COMMAND ----------")
    if path.name.startswith(("01_", "02_")):
        utils = Mock()
        exec(cells[1], {"dbutils": utils})
        utils.notebook.exit.assert_called_once()
    else:
        spark = Mock()
        exec(cells[-1], {"spark": spark})
        spark.sql.assert_not_called()
