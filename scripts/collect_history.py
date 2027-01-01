"""Collect and validate ten complete fiscal years of SEC Company Facts."""

import argparse
import csv
import json
from datetime import date
from xml.etree import ElementTree

import pandas as pd

from marketlens.common.config import load_settings
from marketlens.ingestion.sec_client import SecClient

TAGS = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "operating_income": ["OperatingIncomeLoss"],
    "gross_profit": ["GrossProfit"],
    "assets": ["Assets"],
    "current_assets": ["AssetsCurrent"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "total_liabilities": ["Liabilities"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
}


def accessions(source):
    return {
        v["accn"]
        for v in source["facts"]["us-gaap"]["Assets"]["units"]["USD"]
        if v["form"] in ("10-Q", "10-K")
    }


def company_snapshot(client, path, cik, refresh, full=False, related=()):
    old = json.loads(path.read_bytes()) if path.exists() else None
    if old is not None and int(old["cik"]) != int(cik):
        raise ValueError("Invalid cached CIK")
    if old is not None and not refresh and not full:
        return old
    if old is None and not refresh and not full:
        raise FileNotFoundError(path)
    expected = set()
    if old is not None and not full:
        index = client.get_json("https://data.sec.gov/submissions/" + path.name)
        if int(index["cik"]) != int(cik):
            raise ValueError("Unexpected SEC submissions CIK")
        recent = index["filings"]["recent"]
        for form, accn in zip(recent["form"], recent["accessionNumber"], strict=True):
            if form in ("10-Q", "10-K"):
                expected.add(accn)
        expected.difference_update(related)
        if not expected or expected.issubset(accessions(old)):
            print(path.name, "unchanged")
            return old
    raw = client.get_bytes("https://data.sec.gov/api/xbrl/companyfacts/" + path.name)
    source = json.loads(raw)
    keys = accessions(source)
    if int(source["cik"]) != int(cik) or not keys or (old and not accessions(old).issubset(keys)):
        raise ValueError("Invalid or incomplete SEC response: " + path.name)
    if not expected.issubset(keys):
        raise ValueError("SEC facts missing recent filings, retry later: " + path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.part")
    temp.write_bytes(raw)
    temp.replace(path)
    print(path.name, "refreshed")
    return source


def filings(folder, refresh=False, full=False, *, since=None):
    settings = load_settings()
    client = SecClient(settings.user_agent)
    rows = []
    with (folder.parent / "universe.csv").open(encoding="utf-8-sig") as stream:
        universe = list(csv.DictReader(stream))
    for company in universe:
        cik = company["cik"]
        path = folder / f"CIK{cik}.json"
        # An accession filed under a predecessor can appear in its successor's facts.
        related = set()
        for other in universe:
            if other["ticker"] == company["ticker"] and other["cik"] != cik:
                sibling = folder / ("CIK" + other["cik"] + ".json")
                if sibling.exists():
                    related.update(accessions(json.loads(sibling.read_bytes())))
        source = company_snapshot(client, path, cik, refresh, full, related)
        facts = source["facts"]["us-gaap"]
        periods = {}
        for fact in facts["Assets"]["units"]["USD"]:
            if fact["form"] in ("10-Q", "10-K"):
                key = fact["accn"]
                if key not in periods or fact["end"] > periods[key]["end"]:
                    periods[key] = fact
        for key, report in periods.items():
            if since and (
                report["end"] < since
                or report["fp"] not in ("Q1", "Q2", "Q3", "FY")
                or (report["form"] == "10-K") != (report["fp"] == "FY")
            ):
                continue
            record = dict(
                company,
                adsh=key,
                period=report["end"],
                filed=report["filed"],
                form=report["form"],
                sec_fy=report["fy"],
                sec_fp=report["fp"],
            )
            for metric, tags in TAGS.items():
                # Exxon reports sales and broader revenues together in some filings.
                if company["ticker"] == "XOM" and metric == "revenue" and report["end"] >= "2018":
                    tags = sorted(tags, key=lambda name: name != "Revenues")
                if company["ticker"] == "WMT" and metric == "revenue":
                    # Match the net sales basis of the newer contract revenue disclosures.
                    tags = [tags[0], "SalesRevenueNet", "Revenues"]
                if metric == "operating_cash_flow":
                    tags = [*tags, tags[0] + "ContinuingOperations"]
                for tag in tags:
                    for fact in facts.get(tag, {}).get("units", {}).get("USD", []):
                        if fact["accn"] != key or fact["end"] != report["end"]:
                            continue
                        if metric not in (
                            "assets",
                            "equity",
                            "current_assets",
                            "current_liabilities",
                            "total_liabilities",
                            "long_term_debt",
                        ):
                            if not fact.get("start"):
                                continue
                            days = (
                                date.fromisoformat(fact["end"]) - date.fromisoformat(fact["start"])
                            ).days + 1
                            if 75 <= days <= 107 and report["fp"] != "Q1":
                                record.setdefault(metric + "_direct", fact["val"])
                                record.setdefault(metric + "_direct_tag", tag)
                            if (
                                abs(days - 91 * {"Q1": 1, "Q2": 2, "Q3": 3, "FY": 4}[report["fp"]])
                                > 16
                            ):
                                continue
                            record[metric + "_start"] = fact["start"]
                        if metric in record:
                            continue
                        record[metric] = fact["val"]
                        record[metric + "_tag"] = tag
                    if metric in record:
                        break
            cash = "operating_cash_flow"
            if record.get(cash + "_tag", "").endswith("ContinuingOperations"):
                discontinued = "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations"
                offsets = {
                    v["val"]
                    for v in facts.get(discontinued, {}).get("units", {}).get("USD", [])
                    if v["accn"] == key
                    and v["end"] == report["end"]
                    and v.get("start") == record[cash + "_start"]
                }
                if len(offsets) == 1:
                    record[cash] += offsets.pop()
                    record[cash + "_tag"] = TAGS[cash][0]
                    record["cash_basis"] = "combined"
                elif discontinued in facts:
                    record["continuing_cash_only"] = record[cash]
                    record.pop(cash)
                    record.pop(cash + "_tag")
                else:
                    record["cash_basis"] = "continuing"
                record.pop(cash + "_direct", None)
                record.pop(cash + "_direct_tag", None)
            # Only use an unambiguous comparative from this very filing.
            revenue_tag = record.get("revenue_direct_tag", record.get("revenue_tag"))
            comparatives = {
                (v["end"], v["val"])
                for v in facts.get(revenue_tag, {}).get("units", {}).get("USD", [])
                if v["accn"] == key
                and v.get("start")
                and 350
                <= (date.fromisoformat(report["end"]) - date.fromisoformat(v["end"])).days
                <= 380
                and 75
                <= (date.fromisoformat(v["end"]) - date.fromisoformat(v["start"])).days + 1
                <= 107
            }
            if len(comparatives) == 1:
                record["comparison_period"], record["comparison_revenue"] = comparatives.pop()
                record["comparison_tag"] = revenue_tag
            rows.append(record)
    return pd.DataFrame(rows).sort_values(["ticker", "period", "filed"])


def exxon_sales(row, folder, client):
    name = "xom-" + row.period.replace("-", "") + ".xml"
    path = folder / name
    if not path.exists():
        client.download_to_file(
            "https://www.sec.gov/Archives/edgar/data/34088/"
            + row.adsh.replace("-", "")
            + "/"
            + name,
            path,
        )
    context = (
        "FROM_Jan01_"
        + str(row.fy)
        + "_TO_"
        + date.fromisoformat(row.period).strftime("%b%d_%Y")
        + "_Entity_0000034088"
    )
    values = {
        e.tag.split("}")[-1]: int(e.text)
        for e in ElementTree.parse(path).getroot()
        if e.get("contextRef") == context
        and e.get("unitRef") == "USD"
        and e.text
        and e.text.isdigit()
    }
    tag = "SalesAndOtherOperatingRevenueIncludingSalesBasedTaxes"
    if row.fy == 2017:
        return values[tag] - values["ExciseAndSalesTaxes"], tag + " minus ExciseAndSalesTaxes"
    return values[tag], tag


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    settings = load_settings()
    data = filings(settings.bronze_dir / "sec" / "companyfacts", args.refresh, args.full)
    output = settings.data_dir / "history"
    output.mkdir(exist_ok=True, parents=True)
    selected = []
    prior = []
    for ticker in settings.tickers:
        group = data[data.ticker == ticker]
        annual = group[group.form == "10-K"]
        prior.append(
            group[group.period <= annual.loc[annual.sec_fy == 2015, "period"].item()]
            .tail(4)
            .assign(fy=2015)
        )
        for fy in range(2016, 2026):
            end = annual.loc[annual.sec_fy == fy, "period"].item()
            start = annual.loc[annual.period < end, "period"].max()
            year = group[(group.period > start) & (group.period <= end)].copy()
            if year.sec_fp.tolist() != ["Q1", "Q2", "Q3", "FY"]:
                raise ValueError(f"Check {ticker} {fy}: {year.period.tolist()}")
            year["fy"] = fy
            selected.append(year)
    reports = pd.concat(selected)
    client = SecClient(settings.user_agent)
    for i, row in reports[reports.revenue.isna()].iterrows():
        if row.ticker == "XOM" and row.fy in (2016, 2017):
            value, tag = exxon_sales(row, settings.bronze_dir / "sec" / "companyfacts", client)
            reports.loc[i, ["revenue", "revenue_tag", "revenue_start"]] = [
                value,
                tag,
                f"{row.fy}-01-01",
            ]
    print(reports.groupby("ticker")[list(TAGS)].count().to_string())
    if (
        reports[["revenue", "net_income", "assets"]].isna().any().any()
        or reports.adsh.duplicated().any()
    ):
        raise ValueError("Incomplete or repeated filings")
    from marketlens.pipeline.historical_ratios import build_history, reconcile, trace_differences

    recent = data[data.period > data.ticker.map(reports.groupby("ticker").period.max())].copy()
    recent["fy"] = recent.sec_fy
    full = build_history(pd.concat([*prior, reports, recent]), include_recent=True)
    ratios = full[full.fy <= 2025]
    if len(ratios) != 400 or ratios.ticker.nunique() != 10:
        raise ValueError("Expected 400 company quarters")
    audit = reconcile(full, pd.concat([reports, recent]))
    trace_differences(full, pd.concat([reports, recent])).to_csv(
        output / "filing_differences.csv", index=False
    )
    audit.to_csv(output / "annual_reconciliation.csv")
    full.to_csv(output / "quarterly_history.csv", index=False)
    ratios.to_csv(output / "historical_financial_ratios.csv", index=False)
    ratios.groupby("ticker").count().to_csv(output / "ratio_coverage.csv")
    quarterly = reports[
        ["ticker", "cik", "adsh", "period", "filed", "fy", "form", "assets", "equity"]
    ].copy()
    quarterly["quarter"] = reports.sec_fp.replace({"FY": "Q4"})
    groups = reports.groupby(["ticker", "fy"])
    for metric in ("revenue", "net_income"):
        if (groups[metric + "_start"].nunique() != 1).any():
            raise ValueError("Inconsistent YTD start dates")
        indexed = ratios.set_index("adsh")
        quarterly[metric] = quarterly.adsh.map(indexed[metric])
        quarterly[metric + "_source"] = quarterly.adsh.map(indexed[metric + "_source"])
    if (quarterly.revenue <= 0).any() or (quarterly.filed < quarterly.period).any():
        raise ValueError("Invalid quarter")
    quarterly["method"] = quarterly.revenue_source.where(
        quarterly.revenue_source.eq(quarterly.net_income_source), "mixed"
    )
    quarterly.to_csv(output / "financial_quarters.csv", index=False)
    reports.to_csv(output / "financial_filings.csv", index=False)
    annual_reports = pd.concat([reports, recent])
    annual_reports.loc[annual_reports.form.eq("10-K")].to_csv(
        output / "annual_reports.csv", index=False
    )


if __name__ == "__main__":
    main()
