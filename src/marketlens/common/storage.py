"""Helpers for writing raw (Bronze) files together with a manifest.

The manifest is a log of every file we saved: where it came from, when, how big,
and a SHA-256 fingerprint. It lets us prove later exactly what we downloaded.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def append_manifest(bronze_dir: Path, entry: dict) -> None:
    bronze_dir.mkdir(parents=True, exist_ok=True)
    with (bronze_dir / "manifest.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def save_bytes(path: Path, data: bytes, bronze_dir: Path, source: str, url: str, ticker: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    append_manifest(
        bronze_dir,
        {
            "source": source,
            "ticker": ticker,
            "url": url,
            "path": str(path),
            "bytes": len(data),
            "sha256": sha256_hex(data),
            "fetched_at_utc": utc_now_iso(),
        },
    )
