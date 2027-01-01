"""Daily deduplicated headlines with observed time and local FinBERT scores."""

import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlsplit

import requests
from defusedxml import ElementTree

from marketlens.api.news_policy import POLICY, source_class, watch_topic, watchlist
from marketlens.api.relevance import relevance
from marketlens.nlp.finbert import MODEL, REVISION, ROOT, classify

NAMES = json.loads((ROOT / "frontend/companies.json").read_text())
MARKET = "MarketWatch"
FEEDS = {
    "SEC": "https://www.sec.gov/news/pressreleases.rss",
    "European Central Bank": "https://www.ecb.europa.eu/rss/press.html",
    MARKET: "https://feeds.content.dowjones.io/public/rss/mw_topstories",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "Bureau of Economic Analysis": "https://apps.bea.gov/rss/rss.xml",
}


def fetch(source):
    if source in FEEDS:
        response = requests.get(FEEDS[source], timeout=15, allow_redirects=False)
        response.raise_for_status()
        tree = ElementTree.fromstring(response.content)
        for item in tree.findall("./channel/item"):
            yield item.findtext("title"), item.findtext("link"), item.findtext("pubDate"), source
    else:
        import yfinance as yf

        for item in yf.Ticker(source).get_news(count=20):
            c = item.get("content") or {}
            yield (
                c.get("title"),
                (c.get("canonicalUrl") or {}).get("url"),
                c.get("pubDate"),
                (c.get("provider") or {}).get("displayName"),
            )


def mentions(title):
    result = []
    for ticker, name in NAMES.items():
        alias = {
            "XOM": r"Exxon(?:\s*Mobil)?",
            "KO": r"Coca[- ]Cola",
            "JNJ": r"Johnson\s*(?:&|and)\s*Johnson",
            "GOOGL": r"Alphabet|Google",
            "META": r"Meta Platforms|Facebook|Instagram",
            "AMD": r"Advanced Micro Devices",
            "F": r"Ford(?: Motor)?",
            "LOW": r"Lowe['’]s",
            "SNAP": r"Snapchat|Snap Inc",
            "ZM": r"Zoom Video|Zoom Communications",
            "LCID": r"Lucid Motors|Lucid Group",
            "HPQ": r"HP Inc",
            "CL": r"Colgate[- ]Palmolive",
        }.get(ticker, re.escape(name))
        symbol = rf"\b{ticker}\b"
        if len(ticker) <= 2 or ticker in {"LOW", "CAT", "COIN", "NKE", "SNAP", "NOW", "LUV", "ALL"}:
            symbol = rf"(?:\$|NYSE:\s*|NASDAQ:\s*){ticker}\b"
        if re.search(rf"\b(?:{alias})\b", title, re.IGNORECASE) or re.search(symbol, title):
            result.append(ticker)
    return result


def parse(item, now, *, lead=False):
    title, url, stamp, publisher = item
    title = " ".join(unescape(title or "").split())
    category = source_class(title, url, publisher)
    topic = None
    if lead:
        if not isinstance(url, str):
            return None
        url = url.split("?")[0].split("#")[0]
        topic = watch_topic(title, url, publisher)
        if not topic:
            return None
        category = "Unverified"
    tickers = mentions(title)
    rating = relevance(title, tickers, topic)
    if not category or not stamp or not rating:
        return None
    try:
        link = urlsplit(url)
        if link.scheme != "https" or not link.hostname or link.username:
            return None
        try:
            date = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except ValueError:
            date = parsedate_to_datetime(stamp)
        if not date.tzinfo or not now - timedelta(days=7) <= date <= now:
            return None
    except (ValueError, TypeError, OverflowError):
        return None
    return {
        "title": title,
        "url": link._replace(query="", fragment="").geturl(),
        "published": date.astimezone(timezone.utc).isoformat(),
        "first_seen": now.isoformat(),
        "publisher": publisher,
        "source_class": category,
        "tickers": tickers,
        "relevance": rating,
    }


def merge(old, items, score=classify):
    rows = []
    titles = set()
    links = set()
    for row in [*old, *items]:
        key = " ".join(re.findall(r"\w+", row["title"].casefold()))
        url = row["url"].split("#")[0]
        if key in titles or url in links:
            continue
        titles.add(key)
        links.add(url)
        rows.append(row)
    new = rows[len(old) :]
    if new:
        for row, probs in zip(new, score([r["title"] for r in new]), strict=True):
            row["scores"] = probs
            row["sentiment"] = max(probs, key=probs.get)
    return sorted(rows, key=lambda r: r["published"], reverse=True)


def main():
    folder = ROOT / "data/health"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "news.json"
    now = datetime.now(timezone.utc)
    previous = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    prior = [
        r
        for r in previous.get("articles", [])
        if previous.get("policy") == POLICY
        and source_class(r["title"], r["url"], r["publisher"]) == r.get("source_class")
        and r.get("source_class")
    ]
    old = []
    for r in prior:
        tickers = mentions(r["title"])
        rating = relevance(r["title"], tickers)
        if rating and datetime.fromisoformat(r["published"]) >= now - timedelta(days=7):
            old.append(dict(r, tickers=tickers, relevance=rating))
    items = []
    archive = ROOT / "data/news"
    archive.mkdir(parents=True, exist_ok=True)
    pending = archive / "watch_candidates.json"
    candidates = (
        json.loads(pending.read_text(encoding="utf8"))
        if pending.exists()
        else list(previous.get("watchlist", []))
    )
    failed = []
    empty = []
    rejected = set()
    for source in [*FEEDS, *NAMES]:
        try:
            found = []
            for item in fetch(source):
                permitted = source in FEEDS or item[3] in (
                    "Reuters",
                    "Associated Press",
                    "Yahoo Finance",
                )
                r = parse(item, now) if permitted else None
                if not r:
                    rejected.add(item[1])
                    lead = parse(item, now, lead=True)
                    if lead and lead["tickers"]:
                        candidates.append(lead)
                    continue
                if source in FEEDS or r["tickers"]:
                    found.append(r)
            items.extend(found)
            if not found:
                empty.append(source)
            continue
        except Exception as exc:  # noqa: BLE001 - isolate third-party feed failures
            print(source, type(exc).__name__)
        failed.append(source)
    if len(failed) == len(FEEDS) + len(NAMES):
        raise RuntimeError("No recent headlines returned. Keeping prior snapshot.")
    seen = datetime.now(timezone.utc).isoformat()
    for item in items:
        item["first_seen"] = seen
    rows = merge(old, items)
    current = {}
    for candidate in candidates:
        if now - timedelta(days=7) <= datetime.fromisoformat(candidate["published"]) <= now:
            current.setdefault(candidate["url"], candidate)
    pending_tmp = pending.with_suffix(".tmp")
    pending_tmp.write_text(json.dumps(list(current.values())), encoding="utf8")
    pending_tmp.replace(pending)
    leads = watchlist(current.values(), rows, now)
    report = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "revision": REVISION,
        "unavailable": failed,
        "no_matches": empty,
        "policy": POLICY,
        "excluded": len(rejected),
        "articles": rows,
        "watchlist": leads,
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, allow_nan=False), encoding="utf8")
    known = {r["url"] for r in previous.get("watchlist", [])}
    with (archive / "unverified_watchlist.jsonl").open("a", encoding="utf8") as out:
        for lead in leads:
            if lead["url"] not in known:
                print(json.dumps(lead), file=out)
    with (archive / f"{POLICY}.jsonl").open("a", encoding="utf8") as out:
        for r in rows:
            if r["first_seen"] == seen:
                print(json.dumps(dict(r, revision=REVISION, policy=POLICY)), file=out)
    tmp.replace(path)
    print(len(rows), "articles", len(rows) - len(old), "new", "unavailable", failed)


if __name__ == "__main__":
    main()
