"""Build and verify an existing MarketLens data installation on localhost."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data/models/qwen2.5-3b-instruct-q4_k_m.gguf"


def compose(*args):
    return subprocess.check_output(
        ["docker", "compose", *args], cwd=ROOT, encoding="utf-8", errors="replace"
    ).strip()


def verify_coverage(financials, prices, report):
    core = {r["ticker"] for r in financials}
    if (
        len(core) != 10
        or len(financials) != 10
        or len(prices) != 10
        or {r["ticker"] for r in prices} != core
    ):
        raise ValueError("Expected matching financials and prices for 10 companies")
    rows = report.get("intelligence", {}).get("rows", [])
    forecasts = report.get("outlook", [])
    latest = {r["ticker"]: r["history"][-1]["adsh"] for r in rows if r.get("history")}
    if len(latest) != 64 or len(rows) != 64 or not core.issubset(latest):
        raise ValueError("Expected 64 companies with financial history")
    if len(forecasts) != 64 or latest != {r["ticker"]: r["adsh"] for r in forecasts}:
        raise ValueError("Forecasts do not match the latest 64 filings")


def verify_monthly_cost(report, reply):
    """Check the original NVIDIA question against the same filing served by the API."""
    company = next((c for c in report["intelligence"]["rows"] if c["ticker"] == "NVDA"), None)
    if not company or not company["history"]:
        raise ValueError("Missing NVIDIA history")
    latest = company["history"][-1]
    row = next((r for r in report.get("quarterly", [])
                if r["ticker"] == "NVDA" and r["adsh"] == latest["adsh"]
                and r["period"] == latest["period"]), latest)
    if row.get("revenue") is None or row.get("operating_income") is None:
        raise ValueError("Missing NVIDIA cost inputs")
    expected = (row["revenue"] - row["operating_income"]) / 3 / 1e6
    if (not reply.get("calculated")
            or f"USD {expected:,.2f} million per month" not in reply.get("answer", "")
            or not any(s.endswith("SEC " + latest["adsh"]) for s in reply.get("sources", []))):
        raise ValueError("Monthly operating cost or filing reference mismatch")


def check(base, research):
    def read(path, body=None):
        req = Request(
            base + path,
            headers={"Content-Type": "application/json"},
            data=json.dumps(body).encode() if body else None,
        )
        with urlopen(req, timeout=115 if body else 20) as response:
            return response.read().decode()

    page = read("/")
    asset = re.search(r'src="(/assets/[\w.-]+\.js)"', page)
    if not asset or "research" not in read(asset[1]).lower():
        raise ValueError("Missing dashboard or research route")
    print("Dashboard JavaScript served through Nginx")
    financials, prices, report = [
        json.loads(read("/api/v1/" + route))
        for route in ("financials", "prices", "financial-health")
    ]
    verify_coverage(financials, prices, report)
    print("10 companies with prices and statements, 64 forecasts matched to filings")
    news = json.loads(read("/api/v1/news"))
    print(len(news["articles"]), "screened headlines available")
    costs = json.loads(read("/api/v1/research", {
        "tickers": ["NVDA"], "question": "1 month operational cost",
    }))
    verify_monthly_cost(report, costs)
    print("NVIDIA monthly operating cost matched the latest quarterly filing")
    if research:
        reply = json.loads(
            read(
                "/api/v1/research",
                {
                    "tickers": ["AAPL"],
                    "question": "Explain the latest free cash flow in one sentence.",
                },
            )
        )
        if not reply["answer"].strip() or not any("SEC " in s for s in reply["sources"]):
            raise ValueError("Research response missing an answer or filing reference")
        print("Local AI returned an answer with a filing reference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", action="store_true", help="Include local AI")
    parser.add_argument("--check-only", action="store_true", help="Do not rebuild or restart")
    args = parser.parse_args()
    if not args.check_only:
        required = [
            ROOT / "data/health" / f"{name}.json" for name in ("scores", "intelligence", "news")
        ]
        if args.research:
            required.append(MODEL)
        for path in required:
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Missing {path}. See docs/deployment.md")
        profile = ["--profile", "research"] if args.research else []
        compose(*profile, "config", "--quiet")
        compose(*profile, "up", "-d", "--build", "--wait", "--wait-timeout", "240")
    address = compose("port", "frontend", "80")
    if not re.fullmatch(r"127\.0\.0\.1:\d+", address):
        raise ValueError("Expected a local frontend port")
    base = "http://" + address
    check(base, args.research)
    print("Verified", base + "/#research")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Deployment check failed — {exc}. See docs/deployment.md") from exc
