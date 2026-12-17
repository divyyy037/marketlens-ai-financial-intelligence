import json

from marketlens.common.config import Settings
from marketlens.ingestion.live_poller import LivePoller, parse_recent_filings
from marketlens.ingestion.sec_client import SecRequestError
from marketlens.ingestion.state import SeenFilings

CIK = "0000320193"
URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"


def submissions(rows):
    """Build a fake SEC response in its columnar format. rows: (accession, form, accepted)."""
    return {
        "cik": "320193",
        "filings": {"recent": {
            "accessionNumber": [r[0] for r in rows],
            "form": [r[1] for r in rows],
            "filingDate": [r[2][:10] for r in rows],
            "reportDate": ["" for _ in rows],
            "acceptanceDateTime": [r[2] for r in rows],
            "primaryDocument": [f"doc{i}.htm" for i, _ in enumerate(rows)],
            "items": ["" for _ in rows],
            "isXBRL": [1 for _ in rows],
        }},
    }


class FakeClient:
    def __init__(self, payload):
        self.payload, self.calls = payload, []

    def get_json(self, url):
        self.calls.append(url)
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def get_bytes(self, url):
        self.calls.append(url)
        return b"{}"


def make_poller(tmp_path, payload, tickers=("AAPL",)):
    settings = Settings(user_agent="T t@e.com", data_dir=tmp_path, tickers=list(tickers),
                        forms=["10-K", "10-Q", "8-K"])
    state = SeenFilings(tmp_path / "state" / "seen.db")
    client = FakeClient(payload)
    sleeps = []
    poller = LivePoller(client, settings, {"AAPL": CIK}, state, sleep=sleeps.append)
    return poller, client, state, sleeps


BASE = [("0000320193-26-000001", "10-K", "2026-10-30T16:00:00.000Z"),
        ("0000320193-26-000002", "4", "2026-10-31T10:00:00.000Z")]  # Form 4: must be ignored


def test_parse_builds_filings_and_urls():
    filings = parse_recent_filings(submissions(BASE), "AAPL")
    assert [f.form for f in filings] == ["10-K", "4"]
    assert filings[0].cik == CIK
    assert filings[0].url == "https://www.sec.gov/Archives/edgar/data/320193/000032019326000001/doc0.htm"


def test_parse_survives_missing_columns():
    assert parse_recent_filings({"cik": "1", "filings": {"recent": {}}}, "X") == []


def test_first_run_is_backfill_not_news(tmp_path):
    poller, _, state, _ = make_poller(tmp_path, submissions(BASE))
    result = poller.poll_once()
    assert result.new_live == [] and result.backfilled == 1  # the Form 4 is filtered out
    assert state.count_for_cik(CIK) == 1
    assert (tmp_path / "bronze/sec/filings_feed/backfill/AAPL.jsonl").exists()


def test_new_filing_is_detected_once(tmp_path):
    poller, client, _, _ = make_poller(tmp_path, submissions(BASE))
    poller.poll_once()  # backfill
    client.payload = submissions(BASE + [("0000320193-26-000003", "8-K", "2026-11-20T21:00:00.000Z")])
    first = poller.poll_once()
    second = poller.poll_once()
    assert [f.accession_no for f in first.new_live] == ["0000320193-26-000003"]
    assert second.new_live == []  # idempotent: not reported twice
    saved = list((tmp_path / "bronze/sec/filings_feed").glob("ingest_date=*/AAPL_*.json"))
    assert len(saved) == 1
    assert json.loads(saved[0].read_text())["detection"] == "live"


def test_periodic_filing_triggers_facts_snapshot(tmp_path):
    poller, client, _, _ = make_poller(tmp_path, submissions(BASE))
    poller.poll_once()
    client.payload = submissions(BASE + [("0000320193-26-000004", "10-Q", "2026-11-21T21:00:00.000Z")])
    poller.poll_once()
    assert any("companyfacts" in c for c in client.calls)
    assert list((tmp_path / "bronze/sec/companyfacts/AAPL").glob("fetched_at=*.json"))


def test_eight_k_does_not_trigger_facts_snapshot(tmp_path):
    poller, client, _, _ = make_poller(tmp_path, submissions(BASE))
    poller.poll_once()
    client.payload = submissions(BASE + [("0000320193-26-000005", "8-K", "2026-11-22T21:00:00.000Z")])
    poller.poll_once()
    assert not any("companyfacts" in c for c in client.calls)


def test_forget_latest_lets_us_practise(tmp_path):
    poller, _, state, _ = make_poller(tmp_path, submissions(BASE))
    poller.poll_once()
    assert state.forget_latest(1) == ["0000320193-26-000001"]
    result = poller.poll_once()
    assert len(result.new_live) == 1


def test_one_failing_company_does_not_crash_the_poll(tmp_path):
    poller, _, _, _ = make_poller(tmp_path, SecRequestError("boom"))
    result = poller.poll_once()
    assert result.errors == 1 and result.new_live == []


def test_loop_runs_requested_cycles_and_sleeps_between(tmp_path):
    poller, client, _, sleeps = make_poller(tmp_path, submissions(BASE))
    poller.run_loop(interval=60, max_cycles=3)
    assert len(client.calls) == 3
    assert sleeps == [60, 60]  # sleeps between cycles, not after the last


def test_export_universe_csv(tmp_path):
    from marketlens.ingestion.universe import export_universe_csv

    class Client:
        def get_json(self, url):
            return {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple"},
                    "1": {"cik_str": 789019, "ticker": "MSFT", "title": "Microsoft"}}

    path = export_universe_csv(Client(), ["AAPL", "MSFT", "NOPE"], tmp_path / "u.csv",
                               extra_ciks={"MSFT": ["0000000005"]})
    assert path.read_text().splitlines() == [
        "ticker,cik", "AAPL,0000320193", "MSFT,0000789019", "MSFT,0000000005"]
