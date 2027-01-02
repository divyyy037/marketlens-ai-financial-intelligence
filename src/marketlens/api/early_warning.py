"""Review priorities for the latest filed quarter. No changes to model scores."""


def assess(row, forecast):
    flags = []
    missing = []

    def check(field, label, limit, unit, explanation, *, above=False, inclusive=False):
        value = row.get(field)
        if value is None:
            missing.append(label)
            return
        if (value > limit if above else value < limit) or (inclusive and value == limit):
            display = f"{value / 1e6:,.1f} million USD" if unit == "$" else f"{value:.2f}{unit}"
            flags.append({"label": label, "value": display, "reason": explanation})

    check(
        "revenue_growth_yoy_pct",
        "Revenue growth",
        -5,
        "%",
        "Revenue fell at least 5% year over year.",
        inclusive=True,
    )
    check("net_income", "Net income", 0, "$", "The company reported a quarterly loss.")
    check(
        "net_margin_pct_change_yoy",
        "Margin change",
        -3,
        " pp",
        "Net margin fell at least 3 percentage points year over year.",
        inclusive=True,
    )
    check("operating_cash_flow", "Operating cash", 0, "$", "Operations consumed cash this quarter.")
    check(
        "free_cash_flow", "Free cash flow", 0, "$", "Operating cash fell short of capital spending."
    )
    check("current_ratio", "Current ratio", 1, "×", "Current liabilities exceeded current assets.")
    check("equity", "Equity", 0, "$", "Equity was zero or negative.", inclusive=True)
    if row.get("equity") is not None and row["equity"] > 0:
        check(
            "long_term_debt_to_equity",
            "Long-term debt / equity",
            1.5,
            "×",
            "Long-term debt exceeded 1.5 times equity.",
            above=True,
        )
    else:
        missing.append("Long-term debt / equity")

    labels = {f["label"] for f in flags}
    # Count overlapping cash and profit warnings once each.
    groups = [
        {"Revenue growth"},
        {"Net income", "Margin change"},
        {"Operating cash", "Free cash flow"},
        {"Current ratio"},
        {"Equity", "Long-term debt / equity"},
    ]
    count = sum(bool(labels & group) for group in groups)
    urgent = count >= 3 or "Equity" in labels or {"Operating cash", "Net income"} <= labels
    priority = "High" if urgent else "Review" if count else "Partial" if missing else "Clear"
    forward = []
    if forecast.get("direction") == "Declining":
        forward.append("Next-quarter health is forecast to decline year over year.")
    if forecast.get("net_income") is not None and forecast["net_income"] < 0:
        forward.append("The next-quarter forecast indicates a net loss.")
    signals = forecast.get("signals", {})
    return {
        "ticker": row["ticker"],
        "period": row["period"],
        "filed": row["filed"],
        "priority": priority,
        "areas": count,
        "flags": flags,
        "missing": missing,
        "forecast": forward,
        "forecast_available": forecast.get("direction") in {"Improving", "Declining", "Stable"}
        and forecast.get("net_income") is not None,
        "attention": signals.get("watch", {}).get("attention", "Unavailable"),
        "news_change": signals.get("change"),
        "feed": signals.get("status", "unavailable"),
    }


def warnings_for(report):
    latest = {}
    for row in report.get("quarterly", []):
        ticker = row.get("ticker")
        if not ticker or not row.get("period") or not row.get("filed"):
            continue
        if ticker not in latest or (row["period"], row["filed"]) > (
            latest[ticker]["period"],
            latest[ticker]["filed"],
        ):
            latest[ticker] = row
    forecasts = {f["ticker"]: f for f in report.get("outlook", [])}
    results = []
    for ticker, row in latest.items():
        forecast = forecasts.get(ticker, {})
        results.append(assess(row, forecast if forecast.get("origin") == row["filed"] else {}))
    return sorted(
        results,
        key=lambda r: (r["priority"] != "High", -r["areas"], -len(r["forecast"]), r["ticker"]),
    )


def unified(report, expanded):
    """Combine reports only when the core quarters still match the expanded run."""
    if not expanded.get("outlook"):
        return report
    rows = expanded["rows"]
    latest = {r["ticker"]: r["history"][-1] for r in rows}
    for q in report.get("quarterly", []):
        saved = latest.get(q["ticker"])
        if (
            not saved
            or q["period"] > saved["period"]
            or (q["period"] == saved["period"] and q["adsh"] != saved["adsh"])
        ):
            report["coverage_notice"] = (
                "Company updates are in progress. Showing the smaller report."
            )
            return report
    quarters = []
    for item in rows:
        periods = {(q["fy"], q["fp"]): q for q in item["history"]}
        for q in item["history"]:
            prior = periods.get((q["fy"] - 1, q["fp"]))
            if prior and prior["revenue"] > 0:
                q["revenue_growth_yoy_pct"] = 100 * (q["revenue"] / prior["revenue"] - 1)
                q["net_margin_pct_change_yoy"] = q["net_margin_pct"] - prior["net_margin_pct"]
            quarters.append(q)
    return {
        **report,
        "outlook": expanded["outlook"],
        "backtest": expanded["backtest"],
        "quarterly": quarters,
    }
