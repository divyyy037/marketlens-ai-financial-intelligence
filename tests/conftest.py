import importlib.util
import shutil

import pytest

# The Spark tests need PySpark (and Java). Many laptops do not have them, and that is fine:
# the Spark code runs on Databricks. Without PySpark these files are simply not collected.
collect_ignore = []
if importlib.util.find_spec("pyspark") is None:
    collect_ignore += ["test_fsds_silver.py", "test_prices_silver.py"]


@pytest.fixture(scope="session")
def spark():
    """A tiny local Spark session. Skipped automatically if Java is missing."""
    pytest.importorskip("pyspark")
    if shutil.which("java") is None:
        pytest.skip("Java is not installed; Spark tests skipped")
    from pyspark.sql import SparkSession

    session = (SparkSession.builder.master("local[1]").appName("marketlens-tests")
               .config("spark.ui.enabled", "false")
               .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    yield session
    session.stop()
