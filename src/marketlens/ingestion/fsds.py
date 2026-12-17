"""Historical backfill from the SEC Financial Statement Data Sets (FSDS).

FSDS are quarterly ZIP files covering ALL public companies (XBRL numbers from the
primary financial statements). Inside each zip: sub.txt (one row per filing),
num.txt (one row per reported number), tag.txt and pre.txt. The files are tab-separated.
They are updated quarterly, so they are history, not live data. That is why we
pair them with the live poller.
"""
from __future__ import annotations

import argparse
import csv
import io
import logging
import re
import zipfile
from pathlib import Path

from marketlens.common.config import load_settings
from marketlens.common.logging_setup import setup_logging
from marketlens.ingestion.sec_client import SecClient
from marketlens.ingestion.universe import resolve_ciks

log = logging.getLogger(__name__)
FSDS_URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip"


def parse_quarter(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{4})q([1-4])", text.lower())
    if not m:
        raise ValueError(f"Quarter must look like 2025q3, got {text!r}")
    return int(m.group(1)), int(m.group(2))


def quarters_between(start: str, end: str) -> list[str]:
    (y, q), (y_end, q_end) = parse_quarter(start), parse_quarter(end)
    out = []
    while (y, q) <= (y_end, q_end):
        out.append(f"{y}q{q}")
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def download_quarters(client, quarters: list[str], dest_dir: Path, force: bool = False) -> list[Path]:
    paths = []
    for q in quarters:
        dest = dest_dir / f"{q}.zip"
        if dest.exists() and not force:
            log.info("already downloaded: %s", dest.name)
        else:
            log.info("downloading %s ...", q)
            size = client.download_to_file(FSDS_URL.format(q=q), dest)
            log.info("saved %s (%.1f MB)", dest.name, size / 1e6)
        paths.append(dest)
    return paths


def _rows(zf: zipfile.ZipFile, name: str):
    with zf.open(name) as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")
        yield from csv.DictReader(text, delimiter="\t", quoting=csv.QUOTE_NONE)


def summarize_quarter(zip_path: Path, ciks: set[str]) -> dict:
    """Count rows in the whole quarter and in our companies' slice (measured, not guessed)."""
    wanted = {int(c) for c in ciks}
    with zipfile.ZipFile(zip_path) as zf:
        sub_total, our_adsh = 0, set()
        for row in _rows(zf, "sub.txt"):
            sub_total += 1
            if int(row["cik"]) in wanted:
                our_adsh.add(row["adsh"])
        num_total = num_ours = 0
        for row in _rows(zf, "num.txt"):
            num_total += 1
            if row["adsh"] in our_adsh:
                num_ours += 1
    return {"quarter": zip_path.stem, "sub_rows": sub_total, "sub_rows_ours": len(our_adsh),
            "num_rows": num_total, "num_rows_ours": num_ours}


def main() -> int:
    parser = argparse.ArgumentParser(description="Download SEC Financial Statement Data Sets")
    parser.add_argument("--from", dest="start", required=True, help="first quarter, e.g. 2025q1")
    parser.add_argument("--to", dest="end", required=True, help="last quarter, e.g. 2026q3")
    parser.add_argument("--summarize", action="store_true", help="count rows after downloading")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    setup_logging()
    settings = load_settings()
    client = SecClient(settings.user_agent, settings.min_request_interval)
    dest = settings.bronze_dir / "sec" / "fsds"
    paths = download_quarters(client, quarters_between(args.start, args.end), dest, args.force)
    if args.summarize:
        ciks = set(resolve_ciks(client, settings.tickers).values())
        ciks |= {c for extra in settings.extra_ciks.values() for c in extra}
        print(f"{'quarter':8} {'sub_rows':>9} {'ours':>6} {'num_rows':>11} {'ours':>9}")
        for p in paths:
            s = summarize_quarter(p, ciks)
            print(f"{s['quarter']:8} {s['sub_rows']:>9} {s['sub_rows_ours']:>6} "
                  f"{s['num_rows']:>11} {s['num_rows_ours']:>9}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
