"""Live filing monitor for SEC EDGAR.

EDGAR does not push events to you. Instead its submissions API is updated within
about a second of a filing being published (per the SEC's API documentation), so
the standard way to get "live" data is POLLING: ask every N seconds, and act only
on what is new. This module does exactly that for our companies.

Flow for every company on every poll:
  1. GET data.sec.gov/submissions/CIK##########.json  (the company's filing list)
  2. keep only the form types we care about (10-K, 10-Q, 8-K, ...)
  3. compare with the SQLite memory of filings we have already seen
  4. first time we see a company  -> save its history as a BACKFILL (not "news")
     afterwards                    -> every unseen filing is a LIVE event
  5. for live events: save the event, optionally download the document, and for
     10-K/10-Q take a fresh snapshot of the company's XBRL facts
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from marketlens.common.config import Settings, load_settings
from marketlens.common.logging_setup import setup_logging
from marketlens.common.storage import append_manifest, save_bytes, utc_now_iso
from marketlens.ingestion.sec_client import SecClient, SecRequestError
from marketlens.ingestion.state import SeenFilings
from marketlens.ingestion.universe import resolve_ciks

log = logging.getLogger(__name__)

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
PERIODIC_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A"}


@dataclass(frozen=True)
class Filing:
    ticker: str
    cik: str
    accession_no: str
    form: str
    filing_date: str
    report_date: str
    acceptance_datetime: str
    primary_document: str
    items: str
    is_xbrl: bool

    @property
    def url(self) -> str:
        """Link to the main document, e.g. the 10-K itself."""
        folder = self.accession_no.replace("-", "")
        return (
            f"https://www.sec.gov/Archives/edgar/data/{int(self.cik)}/{folder}/"
            f"{self.primary_document}"
        )


def parse_recent_filings(submissions: dict, ticker: str) -> list[Filing]:
    """The SEC stores filings as parallel lists ("columnar"): accessionNumber[0],
    form[0], filingDate[0] all describe filing number 0. We zip them into objects."""
    cik = str(submissions.get("cik", "")).zfill(10)
    recent = submissions.get("filings", {}).get("recent", {})
    accessions = recent.get("accessionNumber", [])
    n = len(accessions)

    def col(name: str, default=""):
        values = recent.get(name, [])
        return list(values) + [default] * (n - len(values))  # pad if a column is short

    forms, f_dates, r_dates = col("form"), col("filingDate"), col("reportDate")
    accepted, docs, items = col("acceptanceDateTime"), col("primaryDocument"), col("items")
    xbrl = col("isXBRL", 0)
    return [
        Filing(
            ticker=ticker, cik=cik, accession_no=accessions[i], form=forms[i],
            filing_date=f_dates[i], report_date=r_dates[i], acceptance_datetime=accepted[i],
            primary_document=docs[i], items=items[i], is_xbrl=bool(xbrl[i]),
        )
        for i in range(n)
    ]


@dataclass
class PollResult:
    new_live: list[Filing] = field(default_factory=list)
    backfilled: int = 0
    errors: int = 0


class LivePoller:
    def __init__(self, client, settings: Settings, ciks: dict[str, str], state: SeenFilings,
                 sleep=time.sleep):
        self.client, self.settings, self.ciks, self.state = client, settings, ciks, state
        self._sleep = sleep
        self.feed_dir = settings.bronze_dir / "sec" / "filings_feed"

    # ---- saving things to Bronze ------------------------------------------------
    def _save_backfill(self, ticker: str, filings: list[Filing]) -> None:
        path = self.feed_dir / "backfill" / f"{ticker}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = utc_now_iso()
        with path.open("a", encoding="utf-8") as f:
            for fl in filings:
                f.write(json.dumps({**asdict(fl), "detection": "backfill", "detected_at_utc": stamp}) + "\n")
        append_manifest(self.settings.bronze_dir, {
            "source": "sec_filings_backfill", "ticker": ticker, "path": str(path),
            "rows": len(filings), "fetched_at_utc": stamp,
        })

    def _save_live_event(self, filing: Filing) -> None:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        path = self.feed_dir / f"ingest_date={today}" / f"{filing.ticker}_{filing.accession_no}.json"
        record = {**asdict(filing), "url": filing.url, "detection": "live",
                  "detected_at_utc": utc_now_iso()}
        data = json.dumps(record, indent=2).encode("utf-8")
        save_bytes(path, data, self.settings.bronze_dir, "sec_filing_event",
                   SUBMISSIONS_URL.format(cik=filing.cik), filing.ticker)

    def _download_document(self, filing: Filing) -> None:
        path = (self.settings.bronze_dir / "sec" / "filing_docs" / filing.ticker
                / filing.accession_no / filing.primary_document)
        save_bytes(path, self.client.get_bytes(filing.url), self.settings.bronze_dir,
                   "sec_filing_document", filing.url, filing.ticker)

    def _snapshot_facts(self, ticker: str, cik: str) -> None:
        """Keep a timestamped copy of ALL XBRL facts, so history is never overwritten.
        The SEC says XBRL APIs usually update within a minute (longer at peak times),
        so a snapshot taken seconds after a filing may not contain it yet."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = (self.settings.bronze_dir / "sec" / "companyfacts" / ticker
                / f"fetched_at={stamp}.json")
        url = FACTS_URL.format(cik=cik)
        save_bytes(path, self.client.get_bytes(url), self.settings.bronze_dir,
                   "sec_companyfacts_snapshot", url, ticker)

    # ---- one polling round ------------------------------------------------------
    def poll_once(self, download_docs: bool = False, snapshot_facts: bool = True) -> PollResult:
        result = PollResult()
        wanted = set(self.settings.forms)
        for ticker, cik in self.ciks.items():
            try:
                submissions = self.client.get_json(SUBMISSIONS_URL.format(cik=cik))
            except SecRequestError as exc:
                log.error("Could not check %s: %s", ticker, exc)
                result.errors += 1
                continue  # one failing company must not stop the others

            filings = [f for f in parse_recent_filings(submissions, ticker) if f.form in wanted]
            unseen = [f for f in filings if not self.state.is_seen(f.accession_no)]
            first_time = not self.state.is_baselined(cik)

            if first_time:
                self._save_backfill(ticker, unseen)
                for f in unseen:
                    self.state.mark_seen(f.accession_no, cik, ticker, f.form, f.acceptance_datetime)
                self.state.mark_baselined(cik)
                result.backfilled += len(unseen)
                log.info("%s: first run, stored %d historical filings as backfill", ticker, len(unseen))
                continue

            unseen.sort(key=lambda f: f.acceptance_datetime)  # oldest first
            for f in unseen:
                self._save_live_event(f)
                self.state.mark_seen(f.accession_no, cik, ticker, f.form, f.acceptance_datetime)
                result.new_live.append(f)
                log.info("NEW %s %s filed %s %s", f.form, ticker, f.filing_date, f.url)
                if download_docs:
                    self._try(self._download_document, f)
            if snapshot_facts and any(f.form in PERIODIC_FORMS for f in unseen):
                self._try(self._snapshot_facts, ticker, cik)
        return result

    def _try(self, func, *args) -> None:
        try:
            func(*args)
        except SecRequestError as exc:
            log.warning("Optional download failed (%s); the filing event itself is saved", exc)

    # ---- the loop ---------------------------------------------------------------
    def run_loop(self, interval: int, max_cycles: int | None = None, **poll_kwargs) -> None:
        cycle = 0
        try:
            while max_cycles is None or cycle < max_cycles:
                cycle += 1
                r = self.poll_once(**poll_kwargs)
                log.info("Cycle %d done: %d new, %d backfilled, %d errors",
                         cycle, len(r.new_live), r.backfilled, r.errors)
                if max_cycles is not None and cycle >= max_cycles:
                    break
                self._sleep(interval)
        except KeyboardInterrupt:
            log.info("Stopped by user (Ctrl+C).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Live SEC EDGAR filing monitor")
    parser.add_argument("--once", action="store_true", help="poll one time and exit")
    parser.add_argument("--interval", type=int, help="seconds between polls (default: from config)")
    parser.add_argument("--max-cycles", type=int, help="stop after this many polls")
    parser.add_argument("--download-docs", action="store_true", help="also save each new filing document")
    parser.add_argument("--no-facts", action="store_true", help="skip XBRL facts snapshots")
    parser.add_argument("--status", action="store_true", help="show filings remembered per company")
    parser.add_argument("--forget-latest", type=int, metavar="N",
                        help="pretend the N newest filings are unseen (to practise detection)")
    args = parser.parse_args()

    setup_logging()
    settings = load_settings()
    state = SeenFilings(settings.state_dir / "seen_filings.db")

    if args.status:
        for t, n in state.counts_by_ticker().items():
            print(f"{t:6} {n} filings remembered")
        return 0
    if args.forget_latest:
        for a in state.forget_latest(args.forget_latest):
            print("forgot", a)
        return 0

    client = SecClient(settings.user_agent, settings.min_request_interval)
    ciks = resolve_ciks(client, settings.tickers)
    poller = LivePoller(client, settings, ciks, state)
    kwargs = {"download_docs": args.download_docs, "snapshot_facts": not args.no_facts}
    if args.once:
        r = poller.poll_once(**kwargs)
        print(f"new: {len(r.new_live)}  backfilled: {r.backfilled}  errors: {r.errors}")
        for f in r.new_live:
            print(f"  {f.form:7} {f.ticker:5} {f.filing_date}  {f.url}")
    else:
        poller.run_loop(args.interval or settings.poll_interval_seconds, args.max_cycles, **kwargs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
