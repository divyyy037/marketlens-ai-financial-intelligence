"""Refresh local MarketLens snapshots. Default runs validation without database writes."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone

from marketlens.pipeline.load_financial_gold import ROOT


def run(script, *args):
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / (script + ".py")), *args], cwd=ROOT, check=True
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Redownload all company facts and quotes")
    mode.add_argument(
        "--cached", action="store_true", help="Reuse downloaded filings and quote files"
    )
    parser.add_argument(
        "--apply", action="store_true", help="Publish to local MySQL and refresh reports"
    )
    args = parser.parse_args()
    status = ROOT / "data/history/last_refresh.json"
    status.parent.mkdir(parents=True, exist_ok=True)
    state = {
        "started": datetime.now(timezone.utc).isoformat(),
        "cached": args.cached,
        "full": args.full,
        "apply": args.apply,
    }
    try:
        run("collect_history", *([] if args.cached else ["--full" if args.full else "--refresh"]))
        run("sync_history")
        run("refresh_prices", *(["--cached"] if args.cached else (["--full"] if args.full else [])))
        run("check_freshness")
        if args.apply:
            run("sync_history", "--apply")
            run("refresh_prices", "--cached", "--apply")
            run("validate_financial_eda")
            run("audit_history")
            run("check_coverage")
            run("financial_eda")
            run("price_eda")
            run("financial_health")
            if not args.cached:
                run("news_outlook")
        state["result"] = "published" if args.apply else "validated"
    except Exception:
        state["result"] = "failed"
        raise
    finally:
        state["finished"] = datetime.now(timezone.utc).isoformat()
        status.write_text(json.dumps(state, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
