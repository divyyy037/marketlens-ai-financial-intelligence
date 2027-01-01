"""Source policy shared by ingestion and the news API. Fail closed."""

import re
from urllib.parse import urlsplit

from .relevance import relevance

POLICY = "source-screen-v2"
OFFICIAL = "Official release"
EDITORIAL = "Approved newsroom"
SOURCES = {
    "SEC": (OFFICIAL, "www.sec.gov", r"/newsroom/press-releases/\d{4}-\d+-[\w-]+"),
    "European Central Bank": (
        OFFICIAL,
        "www.ecb.europa.eu",
        r"/{1,2}press/(?:pr/date|govcdec/(?:otherdec|mopo))/\d{4}/html/ecb\.[\w-]+~[\da-f]+\.en\.html",
    ),
    "Federal Reserve": (
        OFFICIAL,
        "www.federalreserve.gov",
        r"/newsevents/pressreleases/[a-z]+[0-9]{8}[a-z]\.htm",
    ),
    "Bureau of Economic Analysis": (OFFICIAL, "www.bea.gov", r"/news/\d{4}/[\w-]+"),
    "MarketWatch": (EDITORIAL, "www.marketwatch.com", r"/story/[\w-]+"),
    "Yahoo Finance": (EDITORIAL, "finance.yahoo.com", r"/(?:[\w-]+/)*article/[\w-]+\.html"),
    "Reuters": (
        EDITORIAL,
        "www.reuters.com",
        r"/(?:business|markets|technology|world)/(?:[\w-]+/)*[\w-]+-\d{4}-\d{2}-\d{2}/?",
    ),
    "Associated Press": (EDITORIAL, "apnews.com", r"/article/[\w-]+"),
}
EXCLUDE = re.compile(
    r"\b(?:rumou?rs?|sponsored|advertorial|paid content|partner content|promoted|commentary|reportedly|unsubstantiated|don.t|just revealed|losing its way|hot take|opinion|speculation|unconfirmed|unverified|analysts? says?|stocks? to buy|price target|could|poised to|my|our|i|me|you|your)\b|\?",
    re.IGNORECASE,
)


def source_class(title, url, publisher):
    if not all(isinstance(x, str) and x.strip() for x in (title, url, publisher)):
        return None
    if publisher not in SOURCES or re.search(r"[\s\\\x00-\x1f]", url):
        return None
    category, host, pattern = SOURCES[publisher]
    try:
        link = urlsplit(url)
    except ValueError:
        return None
    if (
        link.scheme != "https"
        or link.netloc.lower() != host
        or not re.fullmatch(pattern, link.path)
    ):
        return None
    if category == EDITORIAL and (EXCLUDE.search(title) or RUMOUR.search(title)):
        return None
    return category


# These hosts may supply leads only. They never grant newsroom status.
WATCH_HOSTS = {
    "247wallst.com",
    "www.barchart.com",
    "finance.yahoo.com",
    "www.benzinga.com",
    "www.fool.com",
    "nypost.com",
    "stocktwits.com",
    "www.thestreet.com",
    "www.trefis.com",
    "www.tikr.com",
    "www.marketwatch.com",
}
TOPICS = {
    "Product safety": r"safety probe|door handle|recalls?",
    "Legal action": r"lawsuit|patent|antitrust|settlement",
    "Regulatory risk": r"probe|recalls?|investigation|antitrust|lawsuit|ban|fines?|regulators?",
    "Deals": r"deal|deals|merger|acquisition|takeover|buyout|contract|partnership",
    "Financial results": r"earnings|revenue|profits?|losses|margin|guidance|cash flow",
    "Sales and demand": r"sales|deliveries|demand|orders|production|supply",
    "Financing": r"bankruptcy|debt|default|funding|insolvency",
    "Dividend": r"dividends?|payout",
    "Share repurchases": r"buybacks?",
    "Workforce": r"layoffs?|job cuts",
    "New products": r"launch|release date|product delays?|new model",
    "Competition": r"ai chips?|market share|rival|competition|patent",
    "Leadership": r"resigns?|steps down|resignation|ousted",
    "Market activity": r"short squeeze|selloff|options|downgrade|upgrade|price target",
}
RUMOUR = re.compile(
    r"\b(rumou?rs?|rumou?red|unconfirmed|unverified|reportedly|in talks|sources say|speculation|leaked)\b",
    re.IGNORECASE,
)


def watch_topic(title, url, publisher):
    if not all(isinstance(v, str) and v.strip() for v in (title, url, publisher)):
        return None
    if re.search(r"[\s\\\x00-\x1f]", url) or re.search(
        r"\b(sponsored|advertorial|paid content|promoted|partner content|stocks? to buy)\b",
        title,
        re.IGNORECASE,
    ):
        return None
    try:
        link = urlsplit(url)
    except ValueError:
        return None
    if (
        link.scheme != "https"
        or link.netloc.lower() not in WATCH_HOSTS
        or not link.path.strip("/")
        or link.query
        or link.fragment
    ):
        return None
    if publisher in SOURCES and link.netloc.lower() != SOURCES[publisher][1]:
        return None
    for topic, pattern in TOPICS.items():
        if re.search(rf"\b(?:{pattern})\b", title, re.IGNORECASE):
            return topic
    return "Company speculation" if RUMOUR.search(title) else None


def watchlist(candidates, approved, now):
    """Count distinct publishers per company and topic after removing repeat stories."""
    from datetime import datetime, timedelta

    groups = {}
    leads = []
    titles = set()
    urls = set()
    for trusted, rows in [(True, approved), (False, candidates)]:
        for row in rows:
            title, url, publisher = row["title"], row["url"], row["publisher"]
            topic = watch_topic(title, url, publisher)
            rating = relevance(title, row["tickers"], topic)
            if not topic or not row["tickers"] or not rating:
                continue
            published = datetime.fromisoformat(row["published"])
            if not published.tzinfo or not now - timedelta(days=7) <= published <= now:
                continue
            key = " ".join(re.findall(r"\w+", title.casefold()))
            if key in titles or url in urls:
                continue
            titles.add(key)
            urls.add(url)
            for ticker in row["tickers"]:
                groups.setdefault((ticker, topic), set()).add(publisher.casefold())
            if not trusted:
                clean = {
                    k: row[k]
                    for k in ("title", "url", "published", "publisher", "tickers", "first_seen")
                }
                leads.append(dict(clean, topic=topic, relevance=rating))
    result = []
    for lead in leads:
        counts = {t: len(groups[t, lead["topic"]]) for t in lead["tickers"]}
        rumour = bool(RUMOUR.search(lead["title"]))
        if rumour or max(counts.values()) >= 2:
            result.append(dict(lead, rumour=rumour, coverage=counts))
    return sorted(result, key=lambda r: (max(r["coverage"].values()), r["published"]), reverse=True)
