"""Shared Databricks locations for the MarketLens notebooks."""

CATALOG = "workspace"
SCHEMA = "default"
VOLUME = "marketlens"


def table(name: str) -> str:
    return f"{CATALOG}.{SCHEMA}.{name}"
