"""Headline relevance is independent of publisher approval and sentiment."""

import re

OFF_TOPIC = re.compile(
    r"\b(?:celebrit(?:y|ies)|gossip|red carpet|weddings?|dating|divorce|luxury homes?|"
    r"mansions?|net worth|dream home|homes? for (?:their|his|her) parents|"
    r"personal finance|retirement (?:tips|savings|plans?)|401\(k\)|credit card rewards|"
    r"social security benefits|best credit cards|tax tips|(?:shopping|best|holiday) deals?|coupon codes?|"
    r"my dividend|my portfolio|dividend dollars|better buy|should (?:you|i) buy|"
    r"stocks? to (?:buy|sell)|take profits|portfolio in|stock picks?|dividend stock i)\b",
    re.IGNORECASE,
)
ECONOMY = re.compile(
    r"\b(?:securities regulation|market structure|securities fraud|regulation nms|"
    r"monetary policy decisions|euro area inflation|financial stability)\b|"
    r"\b(?:inflation|interest rates?|rate (?:cuts?|hikes?)|federal reserve|"
    r"federal open market committee|fomc|monetary policy|central banks?|"
    r"tariffs?|sanctions|trade war|trade deficit|import duties|export restrictions|"
    r"unemployment|jobs report|payrolls|consumer (?:spending|prices|confidence)|"
    r"retail sales|gross domestic product|gdp|recession|housing starts|home sales|"
    r"mortgage rates?|treasury yields?|banking regulations?|community reinvestment act|"
    r"(?:oil|gas|energy|gold|copper|commodity|steel|wheat|crude) prices?|"
    r"stock market|s&p 500|nasdaq composite|dow jones|bond market)\b",
    re.IGNORECASE,
)
RESULTS = re.compile(
    r"\b(?:revenues?|profits?|loss(?:es)?|earnings|margins?|cash[- ]flow|net income|"
    r"sales|costs?|expenses?|guidance|dividends?|buybacks?|liquidity|debt|"
    r"defaults?|financing|bankruptcy|insolvency|quarterly results|write[- ]downs?)\b",
    re.IGNORECASE,
)
OPERATIONS = re.compile(
    r"\b(?:layoffs?|lays? off|cuts? (?:[\d,]+ )?jobs|job cuts|(?:plant|factory|store) closures?|"
    r"expansion|expands?|new (?:plant|factory|stores?)|opens? (?:[\d,]+ )?(?:stores?|factory)|"
    r"mergers?|acquisitions?|acquir(?:e|es|ing|ed)|takeovers?|buyout|in talks|"
    r"deal (?:announced|signed|approved|blocked|collapsed|closed)|(?:signs|wins|strikes) (?:a )?deal|"
    r"contracts?|partnerships?|antitrust|settlements?|investigations?|probes?|fines?|"
    r"recalls?|lawsuits?|regulators?|patents?|data breach|cyberattack|"
    r"supply|production|shipments?|deliveries|orders?|demand|market share|"
    r"strikes?|shortages?|resigns?|steps down|product delays?|funding)\b",
    re.IGNORECASE,
)
MARKET = re.compile(
    r"\b(?:stocks?|shares?|market value|share price|selloff|short squeeze|downgrade)\b",
    re.IGNORECASE,
)


def relevance(title, tickers, topic=None):
    """Return an ordinal category. Zero means exclude, including from coverage counts."""
    if not title or OFF_TOPIC.search(title):
        return None
    if tickers and RESULTS.search(title):
        return {"score": 3, "reason": "Company finances"}
    if tickers and OPERATIONS.search(title):
        return {"score": 2, "reason": "Business changes or risks"}
    if ECONOMY.search(title):
        return {"score": 1, "reason": "Economy and markets"}
    if tickers and MARKET.search(title):
        return {"score": 1, "reason": "Share price or trading"}
    if tickers and topic and topic != "Company speculation":
        return {"score": 2, "reason": topic}
    return None
