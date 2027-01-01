from pathlib import Path
from runpy import run_path
from unittest.mock import Mock

import pandas as pd
import pytest

from marketlens.pipeline.load_price_gold import TICKERS, WARMUP

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("news_failed", [False, True])
def test_schedule(tmp_path, monkeypatch, failed, news_failed):
    main = run_path(str(SCRIPTS / "daily_refresh.py"))["main"]
    monkeypatch.setitem(main.__globals__, "ROOT", tmp_path)
    run = Mock(
        side_effect=[
            OSError("feed offline") if news_failed else Mock(),
            Mock(returncode=1),
            Mock(),
            OSError("offline") if failed else Mock(),
            Mock(),
            Mock(returncode=0),
        ]
    )
    monkeypatch.setattr("subprocess.run", run)
    assert main() == int(failed)
    assert run.call_args_list[0].args[0][-1] == "scripts/refresh_news.py"
    assert run.call_args_list[1].args[0][:2] == ("docker", "info")
    assert run.call_args_list[2].args[0] == ("docker", "desktop", "start")
    assert run.call_count == (4 if failed else 6)
    if not failed:
        assert run.call_args_list[-1].args[0][-2:] == ("scripts/train_loss.py", "--refresh")
    assert (
        "News refresh failed" in (tmp_path / "data/history/daily.log").read_text()
    ) == news_failed
    assert ("Failed" if failed else "Completed") in (
        tmp_path / "data/history/daily.log"
    ).read_text()


def test_coverage():
    coverage = run_path(str(SCRIPTS / "check_coverage.py"))["coverage"]
    daily = pd.DataFrame(
        {
            "ticker": sorted(TICKERS),
            "adsh": sorted(TICKERS),
            "date": "2026-03-02",
            "filed": "2026-03-01",
            "revenue": 1,
            "net_income": 0,
            "net_margin_pct": 0,
            "free_cash_flow": 0,
            "revenue_growth_yoy_pct": None,
            **dict.fromkeys(WARMUP, 1),
        }
    )
    events = daily.assign(
        base_date="2026-03-02", forward_1_pct=0, forward_5_pct=0, forward_20_pct=None
    )
    report = coverage(daily, events)
    assert report.core_available.sum() == 10
    assert (
        report.all_available.sum()
        == report.complete_windows.sum()
        == report.missing_cash_after_filing.sum()
        == 0
    )
    with pytest.raises(ValueError, match="availability"):
        coverage(daily.assign(filed=daily.date), events)
    with pytest.raises(ValueError, match="windows"):
        coverage(daily, events.assign(forward_1_pct=None))
