"""A polite HTTP client for the SEC.

Rules of the SEC "fair access" policy that this class enforces for us:
  * every request must carry a User-Agent that identifies you (name + email)
  * at most 10 requests per second (we stay at 5)
It also retries temporary failures with exponential backoff (1s, 2s, 4s, ...).
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)


class SecRequestError(RuntimeError):
    """Raised when a request fails for good (after retries)."""


class SecClient:
    def __init__(
        self,
        user_agent: str,
        min_interval: float = 0.2,
        max_retries: int = 4,
        session: requests.Session | None = None,
        sleep=time.sleep,
        clock=time.monotonic,
    ):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.min_interval = min_interval
        self.max_retries = max_retries
        self._sleep = sleep
        self._clock = clock
        self._last_request = float("-inf")

    def _wait_turn(self) -> None:
        wait = self.min_interval - (self._clock() - self._last_request)
        if wait > 0:
            self._sleep(wait)
        self._last_request = self._clock()

    def _request(self, url: str, stream: bool = False) -> requests.Response:
        last_problem = "unknown"
        for attempt in range(self.max_retries):
            self._wait_turn()
            try:
                resp = self.session.get(url, timeout=30, stream=stream)
            except requests.RequestException as exc:  # network trouble: try again
                last_problem = str(exc)
            else:
                if resp.status_code == 200:
                    return resp
                if resp.status_code in (403, 404):  # retrying will not help
                    raise SecRequestError(
                        f"HTTP {resp.status_code} for {url}. "
                        "403 usually means a bad or missing User-Agent; 404 means the URL is wrong."
                    )
                last_problem = f"HTTP {resp.status_code}"  # 429/5xx: temporary
            delay = 2**attempt
            log.warning("Request failed (%s) for %s; retrying in %ss", last_problem, url, delay)
            self._sleep(delay)
        raise SecRequestError(f"Giving up on {url}: {last_problem}")

    def get_bytes(self, url: str) -> bytes:
        return self._request(url).content

    def get_json(self, url: str) -> dict:
        return self._request(url).json()

    def download_to_file(self, url: str, dest: Path, chunk_size: int = 1 << 20) -> int:
        """Stream a big file to disk without loading it all into memory."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        written = 0
        with self._request(url, stream=True) as resp, tmp.open("wb") as f:
            for chunk in resp.iter_content(chunk_size):
                f.write(chunk)
                written += len(chunk)
        tmp.replace(dest)  # only now does the file get its real name
        return written
