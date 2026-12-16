"""Remember which filings we have already seen.

This small SQLite database is what makes the poller *idempotent*: running it ten
times in a row never records the same filing twice.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from marketlens.common.storage import utc_now_iso


class SeenFilings:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS seen_filings (
                   accession_no TEXT PRIMARY KEY,
                   cik TEXT NOT NULL,
                   ticker TEXT NOT NULL,
                   form TEXT,
                   acceptance_datetime TEXT,
                   first_seen_utc TEXT NOT NULL
               )"""
        )
        self.conn.execute("CREATE TABLE IF NOT EXISTS baselined (cik TEXT PRIMARY KEY)")
        self.conn.commit()

    def is_baselined(self, cik: str) -> bool:
        """Has this company's history already been stored as a backfill?"""
        row = self.conn.execute("SELECT 1 FROM baselined WHERE cik = ?", (cik,)).fetchone()
        return row is not None

    def mark_baselined(self, cik: str) -> None:
        self.conn.execute("INSERT OR IGNORE INTO baselined VALUES (?)", (cik,))
        self.conn.commit()

    def is_seen(self, accession_no: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM seen_filings WHERE accession_no = ?", (accession_no,)
        ).fetchone()
        return row is not None

    def mark_seen(self, accession_no, cik, ticker, form, acceptance_datetime) -> bool:
        """Returns True if this filing was new, False if we already knew it."""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO seen_filings VALUES (?, ?, ?, ?, ?, ?)",
            (accession_no, cik, ticker, form, acceptance_datetime, utc_now_iso()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def count_for_cik(self, cik: str) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM seen_filings WHERE cik = ?", (cik,)
        ).fetchone()[0]

    def counts_by_ticker(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT ticker, COUNT(*) FROM seen_filings GROUP BY ticker ORDER BY ticker"
        ).fetchall()
        return dict(rows)

    def forget_latest(self, n: int) -> list[str]:
        """Learning tool: pretend the n newest filings were never seen, so the next
        poll detects them again as if they had just been published."""
        rows = self.conn.execute(
            "SELECT accession_no FROM seen_filings "
            "ORDER BY acceptance_datetime DESC LIMIT ?", (n,)
        ).fetchall()
        accessions = [r[0] for r in rows]
        self.conn.executemany(
            "DELETE FROM seen_filings WHERE accession_no = ?", [(a,) for a in accessions]
        )
        self.conn.commit()
        return accessions

    def close(self) -> None:
        self.conn.close()
