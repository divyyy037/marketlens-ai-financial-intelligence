"""Experimental filing outlook scenarios. Watch coverage never enters the score."""

import json
import math
import re
from datetime import datetime, timedelta

from .news_policy import POLICY, source_class, watchlist
from .relevance import relevance

BUSINESS = re.compile(
    r"\b(revenue|sales|earnings|profit[s]?|margins?|costs?|expenses?|income|cash flow|"
    r"debt|liquidity|bankruptcy|guidance|orders|demand|supply|production|layoffs?|"
    r"recalls?|fines?|lawsuits?|acquisition|merger|contract|deliveries|tariffs?)\b",
    re.IGNORECASE,
)
VERSION = "scenario-v1"


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    if not stamp.tzinfo:
        raise ValueError("Expected dated news with timezone")
    return stamp


def read_news(path, now):
    try:
        data = json.loads(path.read_text(encoding="utf8"))
        if data.get("policy") != POLICY:
            return None
        stamp = timestamp(data["generated"])
        if not now - timedelta(hours=36) <= stamp <= now:
            return None

        def recent(row):
            return (
                stamp - timedelta(days=7)
                <= timestamp(row["published"])
                <= timestamp(row["first_seen"])
                <= stamp
            )

        articles = []
        seen = set()
        for r in data["articles"]:
            if (
                not recent(r)
                or not relevance(r["title"], r.get("tickers"))
                or not r.get("source_class")
                or source_class(r["title"], r["url"], r["publisher"]) != r["source_class"]
            ):
                continue
            key = " ".join(re.findall(r"\w+", r["title"].casefold()))
            if key in seen or r["url"] in seen:
                continue
            seen.update((key, r["url"]))
            articles.append(r)
        return {
            "as_of": data["generated"],
            "articles": articles,
            "watch": watchlist(
                [r for r in data.get("watchlist", []) if recent(r)], articles, stamp
            ),
            "partial": bool(data.get("unavailable")),
        }
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return None


def scenario(row, news):
    if news is None:
        return {"status": "unavailable"}
    ticker = row["ticker"]
    stamp = timestamp(news["as_of"])
    if stamp.date().isoformat() < row["origin"]:
        return {"status": "unavailable"}
    evidence = []
    weighted = mass = 0.0
    for article in news["articles"]:
        if article.get("tickers") != [ticker] or not BUSINESS.search(article["title"]):
            continue
        scores = article.get("scores")
        if not isinstance(scores, dict):
            continue
        values = [scores.get(k) for k in ("positive", "negative", "neutral")]
        if not all(isinstance(x, (float, int)) and 0 <= x <= 1 for x in values) or not math.isclose(
            sum(values), 1, abs_tol=0.001
        ):
            continue
        age = (stamp - timestamp(article["published"])).total_seconds() / 86400
        weight = 2 ** (-age / 3)
        tone = values[0] - values[1]
        mass += weight
        weighted += weight * tone
        evidence.append(
            {k: article[k] for k in ("title", "publisher", "url", "published", "first_seen")}
            | {"tone": round(tone, 3)}
        )
    base = row["health_score"]
    adjusted = None
    direction = None
    if mass and base is not None:
        adjusted = round(min(100, max(0, base + 3 * weighted / (2 + mass))), 1)
        if row["baseline_health_score"] is not None:
            delta = round(adjusted - row["baseline_health_score"], 1)
            direction = "Improving" if delta >= 5 else "Declining" if delta <= -5 else "Stable"
    topics = {}
    leads = []
    for item in news["watch"]:
        count = item["coverage"].get(ticker, 0)
        if count and (count >= 2 or item["rumour"]):
            topics[item["topic"]] = max(count, topics.get(item["topic"], 0))
            leads.append(item)
    peak = max(topics.values(), default=0)
    return {
        "version": VERSION,
        "status": "partial" if news["partial"] else "current",
        "as_of": news["as_of"],
        "evidence": evidence,
        "adjusted": adjusted,
        "change": round(adjusted - base, 1) if adjusted is not None else None,
        "direction": direction,
        "watch": {
            "attention": "Elevated" if peak >= 3 else "Monitor" if peak else "No signal",
            "rumours": sum(r["rumour"] for r in leads),
            "topics": topics,
            "items": leads,
        },
    }
