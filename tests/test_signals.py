import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from marketlens.api.news_policy import POLICY
from marketlens.api.signals import VERSION, read_news, scenario
from scripts.news_outlook import evaluate

NOW = datetime(2026, 1, 10, tzinfo=timezone.utc)
ROW = {"ticker": "AAPL", "origin": "2026-01-01", "health_score": 75, "baseline_health_score": 70}


def signal(tmp_path, overrides=None, watch=None):
    path = tmp_path / "feed.json"
    item = {
        "first_seen": NOW.isoformat(),
        "published": NOW.isoformat(),
        "title": "Apple costs surge",
        "url": "https://www.marketwatch.com/story/costs",
        "source_class": "Approved newsroom",
        "publisher": "MarketWatch",
        "tickers": ["AAPL"],
        "scores": {"positive": 0, "neutral": 0, "negative": 1},
    }
    data = {
        "policy": POLICY,
        "generated": NOW.isoformat(),
        "articles": [item | (overrides or {})] * 2,
        "watchlist": [item | watch] if watch else [],
    }
    path.write_text(json.dumps(data))
    return scenario(ROW, read_news(path, NOW))


def test_scenario_is_separate(tmp_path):
    s = signal(tmp_path)
    assert s["adjusted"] == 74 and s["direction"] == "Stable" and len(s["evidence"]) == 1
    r = signal(
        tmp_path,
        watch={
            "url": "https://www.tikr.com/blog/sale",
            "title": "Apple takeover rumour",
            "publisher": "TIKR",
        },
    )
    assert r["watch"]["attention"] == "Monitor"
    assert r["adjusted"] == s["adjusted"]
    assert ROW["health_score"] == 75
    assert (
        signal(tmp_path, {"published": (NOW - timedelta(days=3)).isoformat()})["adjusted"] == 74.4
    )
    assert read_news(tmp_path / "feed.json", NOW + timedelta(days=2)) is None


@pytest.mark.parametrize(
    "override",
    [
        {"title": "Apple stock falls"},
        {"tickers": ["AAPL", "MSFT"]},
        {"publisher": "Unknown"},
        {"first_seen": (NOW + timedelta(seconds=1)).isoformat()},
        {"scores": {"positive": 2, "negative": -1, "neutral": 0}},
    ],
)
def test_reject_unusable(tmp_path, override):
    assert signal(tmp_path, override)["adjusted"] is None


def test_comparison_uses_only_first_pre_filing_scenario():
    item = {
        "version": VERSION,
        "ticker": "AAPL",
        "target_fy": 2026,
        "target_fp": "Q1",
        "financial": 75,
        "adjusted": 74,
        "issued": NOW.isoformat(),
    }
    actual = pd.DataFrame(
        [{"ticker": "AAPL", "fy": 2026, "fp": "Q1", "filed": "2026-01-11", "health_score": 73}]
    )
    later = item | {"issued": "2026-01-11T02:00:00+00:00", "adjusted": 73}
    assert evaluate([later], actual).empty
    result = evaluate([later, item, item], actual)
    assert result.adjusted_error.tolist() == [1]
