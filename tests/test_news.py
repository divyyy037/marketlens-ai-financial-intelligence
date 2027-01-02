import json
from datetime import datetime, timezone

from scripts import refresh_news as news

NOW = datetime(2026, 1, 10, tzinfo=timezone.utc)


def headline(
    title="Apple and Microsoft report earnings",
    date="2026-01-09T10:00:00Z",
    url="https://www.marketwatch.com/story/apple",
):
    return news.parse((title, url, date, "MarketWatch"), NOW)


def test_filter_and_aliases():
    assert headline()["tickers"] == ["AAPL", "MSFT"]
    assert set(news.mentions("Johnson & Johnson and Exxon Mobil")) == {"JNJ", "XOM"}
    assert news.mentions("category and apples") == []
    assert headline(url="javascript:alert(1)") is None
    for stamp in ("2026-01-11T10:00:00Z", "2026-01-01T00:00:00Z", "bad"):
        assert headline(date=stamp) is None
    assert (
        headline(date="Fri, 09 Jan 2026 10:00:00 GMT")["published"] == "2026-01-09T10:00:00+00:00"
    )


def test_first_seen_and_deduplication():
    def score(titles):
        assert len(titles) == 1
        return [{"positive": 0.7, "neutral": 0.2, "negative": 0.1}]

    original = headline()
    items = [
        original,
        headline(
            "Apple and Microsoft report earnings!", url="https://www.marketwatch.com/story/apple-2"
        ),
        headline("Apple profits rise"),
    ]
    rows = news.merge([], items, score)
    assert len(rows) == 1 and rows[0]["sentiment"] == "positive"
    assert news.merge(rows, items, None) == rows


def test_api_news(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from marketlens.api import main

    monkeypatch.setattr(main, "HEALTH_REPORT", tmp_path / "scores.json")
    client = TestClient(main.app)
    assert client.get("/api/v1/news").status_code == 503
    (tmp_path / "news.json").write_text('{"articles":[]}')
    assert client.get("/api/v1/news").status_code == 503
    r = headline()
    r["published"] = datetime.now(timezone.utc).isoformat()
    (tmp_path / "news.json").write_text(
        json.dumps(
            {
                "policy": news.POLICY,
                "articles": [
                    r,
                    dict(r, publisher="Unknown"),
                    dict(r, title="Celebrities buying homes for their parents", tickers=[]),
                ],
            }
        )
    )
    assert client.get("/api/v1/news").json()["articles"] == [r]


def test_source_policy():
    assert headline()["source_class"] == "Approved newsroom"
    assert headline("Sponsored report") is None
    assert headline("Unconfirmed rumors") is None
    for url in [
        "https://www.marketwatch.com.invalid/story/a",
        "https://www.marketwatch.com@evil.test/story/a",
        "https://www.marketwatch.com/redirect",
        "https://finance.yahoo.com/markets/article/a.html",
    ]:
        assert headline(url=url) is None
    assert (
        news.source_class(
            "Release",
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261230a.htm",
            "Federal Reserve",
        )
        == "Official release"
    )
    assert (
        news.source_class("Report", "https://finance.yahoo.com/markets/article/a.html", None)
        is None
    )
    assert (
        news.source_class("Report", "https://finance.yahoo.com/markets/article/a.html", "Partner")
        is None
    )


def test_watchlist_requires_distinct_publishers_or_rumour():
    def lead(title, slug, publisher):
        return news.parse(
            (
                title,
                "https://finance.yahoo.com/news/" + slug + "?ref=feed",
                NOW.isoformat(),
                publisher,
            ),
            NOW,
            lead=True,
        )

    a = lead("Apple sales rise", "a", "First")
    b = lead("Apple sales increase", "b", "First")
    c = lead("Apple reports higher sales", "c", "Second")
    rumour = lead("Apple reportedly in talks", "d", "Third")
    assert news.watchlist([a, b], [], NOW) == []
    rows = news.watchlist([a, b, c, rumour], [], NOW)
    assert len(rows) == 4 and rows[0]["coverage"] == {"AAPL": 2}
    assert rows[-1]["rumour"] and "sentiment" not in rows[-1]
    assert news.watchlist([a], [a], NOW) == []
    assert lead("Sponsored Apple deal rumour", "e", "Third") is None
    assert (
        news.parse(
            ("Apple takeover rumor", "https://fake.example/a", NOW.isoformat(), "Unknown"),
            NOW,
            lead=True,
        )
        is None
    )
    assert headline("Apple reportedly in talks") is None


def test_relevance_independent_of_source():
    for title in [
        "7 celebrities who celebrated their success by buying homes for their parents",
        "Celebrity net worth rises as Apple shares rally",
        "Apple TV wedding gossip",
        "Apple shopping deal announced",
        "Best credit cards for retirement",
        "Apple and Microsoft",
    ]:
        assert headline(title) is None
    assert headline("Apple earnings rise")["relevance"]["score"] == 3
    assert headline("Tesla faces layoffs")["relevance"]["score"] == 2
    assert headline("Copper prices surge after tariff action")["relevance"]["score"] == 1
    assert headline("Minutes of the Federal Open Market Committee") is not None


def test_off_topic_rumour_cannot_raise_watchlist_counts():
    lead = dict(headline("Apple deal announced"), title="Apple celebrity deal rumour")
    assert news.watchlist([lead], [], NOW) == []


def test_official_feeds_require_recognized_release_paths():
    sec = "https://www.sec.gov/newsroom/press-releases/2026-136-regulation-nms"
    ecb = "https://www.ecb.europa.eu//press/pr/date/2026/html/ecb.pr261221~54ea4b183b.en.html"
    for publisher, link in [("SEC", sec), ("European Central Bank", ecb)]:
        assert news.source_class("Release", link, publisher) == "Official release"
        assert news.source_class("Release", link.replace("www.", "other."), publisher) is None
        assert news.source_class("Release", link + "/other", publisher) is None
