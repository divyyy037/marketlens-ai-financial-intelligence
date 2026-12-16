"""Turn tickers (AAPL) into SEC company IDs (CIK, a 10-digit number)."""
from __future__ import annotations

import logging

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
