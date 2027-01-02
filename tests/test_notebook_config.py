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
def test_safe_run_all_defaults(path, tmp_path):
    source = path.read_text(encoding="utf-8")
    compile(source, str(path), "exec")
    assert "dbutils.widgets" not in source
    cells = source.split("# COMMAND ----------")
    cell = tmp_path / "guard.py"
    if path.name.startswith(("01_", "02_")):
        utils = Mock()
        cell.write_text(cells[1], encoding="utf-8")
        runpy.run_path(str(cell), init_globals={"dbutils": utils})
        utils.notebook.exit.assert_called_once()
    else:
        spark = Mock()
        cell.write_text(cells[-1], encoding="utf-8")
        runpy.run_path(str(cell), init_globals={"spark": spark})
        spark.sql.assert_not_called()
