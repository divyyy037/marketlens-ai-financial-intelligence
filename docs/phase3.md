# Phase 3 architecture and validation

## Data flow

```mermaid
flowchart TD
    SEC[SEC submissions and Company Facts] --> H[Quarterly history and ratios]
    Y[Yahoo Finance daily bars] --> P[Adjusted prices and rolling indicators]
    H --> M[(Local MySQL)]
    P --> M
    M --> V[Analytical SQL views]
    V --> A[FastAPI]
    A --> N[Nginx and React dashboard]
    V --> Q[Coverage audit and offline reports]
    H --> B[Generated ten-year notebook]
    B -->|Manual import| D[(Databricks Delta history)]
    F[Quarterly SEC archives and price CSVs] --> S[Databricks Bronze and Silver]
    S --> G[Financial and Price Gold]
    G -->|Optional initial exports| M
```

The Windows task refreshes the local path. The cloud history table is a separate
FY2016–2025 snapshot. The daily job does not upload to Databricks.

## First installation

Use Python 3.12, PowerShell and Docker Desktop with Linux containers. Start at
the repository root. Run this on a new checkout with an empty MySQL volume.
If you already have data, use the [refresh instructions](operations.md#phase-3-history-and-daily-refresh).

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e ".[dev,api]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set SEC_USER_AGENT in .env to your name and contact email before continuing.
The setup script generates missing MySQL passwords. Keep them with the local volume.

```powershell
& $py scripts/setup_mysql.py
docker compose up -d --wait mysql
& $py -m marketlens.ingestion.universe
& $py scripts/refresh_marketlens.py --full
```

Check the validation output before loading. The first run needs network access.
Only bootstrap an empty database with these commands. Counts come from the generated files.

```powershell
$financial = "data/history/financial_history_gold.csv"
$prices = "data/history/daily_price_gold.csv"
$quarters = (Import-Csv $financial).Count
$sessions = (Import-Csv $prices | Where-Object ticker -eq AAPL).Count
& $py -m marketlens.pipeline.load_financial_gold $financial --expected-rows $quarters --apply
& $py -m marketlens.pipeline.load_price_gold $prices --sessions $sessions --apply
```

In MySQL Workbench connect to 127.0.0.1 port 3307 as marketlens_app, select the
marketlens schema and execute these scripts in order.

1. [Financial views](../sql/financial_views.sql)
2. [Price views](../sql/price_views.sql)
3. [Integrated views](../sql/integrated_views.sql)

```powershell
& $py scripts/refresh_marketlens.py --cached --apply
docker compose up -d --build --wait
docker compose ps
Invoke-RestMethod http://127.0.0.1:8080/api/v1/companies
```

The local bootstrap imports standalone quarters. The original Databricks
export also included 21 cumulative rows. Filter on qtrs = 1 to compare the two.
Never add cumulative amounts to individual quarters.

## Validation snapshot

These are observations from the December 2026 run. Future refreshes will change them.

| Check | Recorded result |
| --- | ---: |
| Databricks FY2016–2025 standalone quarters | 400 |
| Local standalone quarters including newer periods | 441 |
| Price sessions across ten companies through 2026-12-29 | 27,630 |
| Daily observations with an earlier filing | 27,104 |
| Daily observations with core metrics and warmed-up indicators | 26,925 |
| Above with revenue growth and free cash flow | 24,621 |
| Filings with a subsequent baseline close | 434 |
| Filings with complete 1, 5 and 20 session outcomes | 432 |

Fiscal year labels follow the issuer. A quarter in FY2016 can end in calendar 2015.
The daily join excludes same-day filings. A filing without a close in the following
seven calendar days has no return baseline. Forward returns belong only in evaluation.

The snapshot has 26 missing free cash flows and 14 missing revenue growth values.
Thirteen company-years have differences between reported annual revenue or net income
and summed standalone quarters. Inspect data/history/review_queue.csv and
filing_differences.csv before using affected series. Preserve original disclosures
and keep missing values distinct from zeros. Financial amendments need separate review.

## Reproduce the checks

```powershell
& $py -m pytest -q -rs
.venv\Scripts\ruff.exe check src tests scripts
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
docker compose config --quiet
docker compose exec -T frontend nginx -t
```

For local Spark tests install the spark extra and a compatible JDK. CI runs
Spark separately from the frontend and Docker jobs. CI uses no production data.
Check [the operations guide](operations.md#operating-the-daily-refresh) for logs and retries.
