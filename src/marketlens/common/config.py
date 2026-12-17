"""Project settings.

Secrets (your SEC identity) come from the .env file.
Choices (companies, form types) come from configs/universe.yaml.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

# config.py -> common -> marketlens -> src -> project root
PROJECT_ROOT = Path(os.environ.get("MARKETLENS_ROOT", Path(__file__).resolve().parents[3]))


@dataclass(frozen=True)
class Settings:
    user_agent: str
    data_dir: Path
    tickers: list[str]
    forms: list[str]
    poll_interval_seconds: int = 120
    extra_ciks: dict[str, list[str]] = field(default_factory=dict)  # older CIKs of the same company
    min_request_interval: float = 0.2  # 5 requests/second; the SEC allows 10

    @property
    def bronze_dir(self) -> Path:
        return self.data_dir / "bronze"

    @property
    def state_dir(self) -> Path:
        return self.data_dir / "state"


def load_settings(config_path: Path | None = None) -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")
    user_agent = os.environ.get("SEC_USER_AGENT", "").strip().strip('"')
    if "@" not in user_agent:
        raise ValueError(
            'SEC_USER_AGENT is missing. Put a line like SEC_USER_AGENT="Your Name you@email.com" '
            "in the .env file (see .env.example)."
        )
    path = config_path or PROJECT_ROOT / "configs" / "universe.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Settings(
        user_agent=user_agent,
        data_dir=Path(os.environ.get("MARKETLENS_DATA_DIR", PROJECT_ROOT / "data")),
        tickers=[t.upper() for t in cfg["tickers"]],
        forms=list(cfg["forms"]),
        poll_interval_seconds=int(cfg.get("poll_interval_seconds", 120)),
        extra_ciks={t.upper(): [str(c).zfill(10) for c in ciks]
                    for t, ciks in (cfg.get("extra_ciks") or {}).items()},
    )
