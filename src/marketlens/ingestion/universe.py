"""Turn tickers (AAPL) into SEC company IDs (CIK, a 10-digit number)."""
from __future__ import annotations

import argparse
import csv
import logging
from pathlib import Path

log = logging.getLogger(__name__)

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def resolve_ciks(client, tickers: list[str]) -> dict[str, str]:
    """Return {ticker: 10-digit CIK string}. Unknown tickers are skipped with a warning."""
    data = client.get_json(TICKERS_URL)
    by_ticker = {row["ticker"].upper(): str(row["cik_str"]).zfill(10) for row in data.values()}
    result = {}
    for t in tickers:
        if t in by_ticker:
            result[t] = by_ticker[t]
        else:
            log.warning("Ticker %s not found in the SEC ticker list; skipping", t)
    if not result:
        raise ValueError("None of the configured tickers could be resolved to a CIK.")
    return result


def export_universe_csv(client, tickers: list[str], path: Path,
                        extra_ciks: dict[str, list[str]] | None = None) -> Path:
    """Write ticker,cik rows to a small CSV. Databricks reads this file to know which
    companies to keep when it filters the huge SEC data sets. A ticker can have more than
    one row when the company changed its CIK (see extra_ciks in configs/universe.yaml)."""
    ciks = resolve_ciks(client, tickers)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ticker", "cik"])
        for ticker, cik in ciks.items():
            writer.writerow([ticker, cik])
            for old in (extra_ciks or {}).get(ticker, []):
                if old != cik:
                    writer.writerow([ticker, old])
    return path


def main() -> int:
    from marketlens.common.config import load_settings
    from marketlens.common.logging_setup import setup_logging
    from marketlens.ingestion.sec_client import SecClient

    argparse.ArgumentParser(description="Write data/bronze/sec/universe.csv").parse_args()
    setup_logging()
    settings = load_settings()
    client = SecClient(settings.user_agent, settings.min_request_interval)
    out = export_universe_csv(client, settings.tickers, settings.bronze_dir / "sec" / "universe.csv",
                              settings.extra_ciks)
    print(f"Wrote {out}")
    print(out.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
