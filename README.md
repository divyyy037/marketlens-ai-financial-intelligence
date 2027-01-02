![MarketLens — Company financial intelligence. Read beyond the numbers.](docs/marketlens.svg)

[**Run the dashboard**](#run-the-dashboard) · [Deployment](docs/deployment.md) · [Data pipeline](docs/phase3.md) · [Health scoring](docs/phase4.md) · [CI runs](https://github.com/divyyy037/marketlens-ai-financial-intelligence/actions/workflows/ci.yml)

**Is the company making money, and how much of that money stays in the business?** MarketLens turns quarterly filings into plain-language answers. Compare companies, trace a figure back to its filing, and see what changed over time.

| 64 companies | 10 core companies | Daily refresh |
| :--- | :--- | :--- |
| Financial health and forecasts | Price history alongside financial results | Scheduled checks for new data |

## A quarter in one glance

Apple · Quarter ended September 26, 2026 · Rounded figures from the dashboard

| Sales | Profit after tax | Profit per $100 of sales |
| ---: | ---: | ---: |
| **$114.48 billion** | **$30.71 billion** | **$26.83** |

Ask **“What were average monthly sales?”** The answer is about **$38.16 billion**. MarketLens divides the quarterly total by three. The actual sales for each individual month can differ.

## Explore the application

| Question | Where to look |
| --- | --- |
| Did profits grow faster than sales? | **Trends** compares results across reporting periods. |
| Can the company cover upcoming bills? | **Financial health** shows the cash and assets available against short-term debts. |
| How does it compare with a competitor? | **Compare** puts margins and financial ratios side by side. |
| What could change the outlook? | **News** separates screened business reporting from unverified market chatter. |
| Where did this figure come from? | **Company research** links answers to filing references and exports PDF briefs. |

## How it works

```mermaid
flowchart LR
  A[SEC filings] --> B[Python and Spark]
  C[Daily prices] --> B
  B --> D[(MySQL)]
  B --> E[Health scores and forecasts]
  D --> F[FastAPI]
  E --> F
  G[Screened news] --> F
  F --> H[React dashboard]
```

A formula scores current financial health. Random Forest estimates future financial results, and Logistic Regression flags possible losses. Forecasts are estimates. Missing inputs can leave a score blank.

## Run the dashboard

```bash
git clone https://github.com/divyyy037/marketlens-ai-financial-intelligence.git
cd marketlens-ai-financial-intelligence
```

Start with the [setup instructions](#quick-start) or see the [deployment guide](docs/deployment.md) for a prepared installation. Generated data, credentials and model files stay outside Git.

[Financial views](docs/financial_views.md) · [Continuous integration](.github/workflows/ci.yml)

## Company financial health

Open [Financial health](http://127.0.0.1:8080/#health) after the local refresh.
Choose annual or quarterly statements and select a period to review profit, cash,
liquidity, equity and the [scoring method](docs/phase4.md#health-score-v1).
The dashboard reads a generated snapshot through a read-only Docker mount.
Run the refresh again after changing the underlying data.

## Quick start

For an initialized database, start Docker Desktop, run `docker compose up -d --build --wait`
and open [the dashboard](http://127.0.0.1:8080/). For a new installation follow the
[bootstrap guide](docs/phase3.md#first-installation) before starting the API.

Use the data for research and education. Keep quotes, credentials and generated files local.

## Run the financial API with Docker Compose

Start Docker Desktop. From the repository root, run `docker compose up -d --build`
and check `docker compose ps`. Workbench connects to 127.0.0.1 port 3307.
The API reaches MySQL at mysql port 3306 inside Compose. Open
[Swagger](http://127.0.0.1:8001/docs) or [database health](http://127.0.0.1:8001/health/db).
Set API_PORT in the local .env to change the published port.

The API health check needs the financial views. For a fresh database, first run
`docker compose up -d mysql`, load the Gold CSV and follow
[the view setup](docs/financial_views.md). Rebuild after Python edits with
`docker compose up -d --build api`. Inspect logs with `docker compose logs --tail 50 api`.
Use `docker compose stop` to stop all services while retaining the database.

## Run the React dashboard with Nginx

Start Docker Desktop and open a PowerShell terminal at the repository root.
The database must contain the financial views described above.

1. Run `docker compose up -d --build` to build and start the three services.
2. Run `docker compose ps` and wait for all three services to become healthy.
3. Open [MarketLens](http://127.0.0.1:8080/) and select Trends.
4. Check [company JSON](http://127.0.0.1:8080/api/v1/companies) to verify the proxy.

The build stage uses Node to install the locked npm dependencies and run Vite.
Only the generated dist files and server configuration go into the Nginx image.
Windows port 8080 maps to container port 80. Set FRONTEND_PORT in the root
.env if the default port is occupied. Nginx sends /api/ requests to api:8000
on the Compose network. Browser code uses relative URLs and needs no database password.

| Task | Command from repository root |
| --- | --- |
| Start after a restart | `docker compose up -d` |
| Publish React or Nginx edits locally | `docker compose up -d --build frontend` |
| Check Nginx configuration | `docker compose exec frontend nginx -t` |
| Diagnose a failed request | `docker compose logs --tail 40 frontend api` |
| Stop services and retain the database | `docker compose stop` |
| Edit React with hot reload | `npm.cmd --prefix frontend run dev` |

For a new database, start MySQL alone, load the Gold data and create the views
before bringing up the full stack. The frontend health check verifies static
HTML. Use the company JSON link to check database connectivity through Nginx.

## Continuous integration

[MarketLens CI](.github/workflows/ci.yml) runs on branch pushes and pull requests
where the workflow is present. Open GitHub Actions, choose the run for the
commit you pushed and expand any failed step to read the first error.

- Python installs the dev, api and spark extras with Python 3.12 and Java 17,
  runs Ruff and executes pytest. Local pytest can skip Spark coverage without PySpark.
- React installs from frontend/package-lock.json, runs Vitest and builds the dashboard.
- Docker validates Compose, builds both application images, imports FastAPI and
  checks Nginx syntax. It uses placeholder values and never starts MySQL.

No local .env file, financial CSV, Databricks account or deployment credentials
are required. These checks do not deploy or publish images.

## Price analytics

With the financial stack configured and MySQL running, export all rows from
`sql/export_price_gold.sql` in Databricks to `data/gold/gold_prices.csv`.
Run `python -m marketlens.pipeline.load_price_gold data/gold/gold_prices.csv --apply`
from the project environment. Execute `sql/price_views.sql` in Workbench with
the marketlens schema selected. Run `docker compose up -d --build` and open
[Prices](http://127.0.0.1:8080/#prices). Views reflect later imports automatically.

- `/api/v1/prices` returns the latest session for each ticker.
- `/api/v1/prices/AAPL?sessions=252` returns daily history in chronological order.
- `/api/v1/prices/AAPL/monthly?months=12` returns monthly closing observations.

Dashboard drawdown uses the all-time peak through each session. The offline
report generated by `python scripts/price_eda.py` resets the peak at the start
of each comparison window. The latest calendar month may be incomplete.

## Integrated dashboard (Phase 3.19)

After loading both Gold tables and installing the financial and price views,
run `sql/integrated_views.sql` in the marketlens schema. Rebuild with
`docker compose up -d --build --wait` and open http://127.0.0.1:8080/#dashboard.

Choose a company and standalone quarterly filing. Return calculations start at
the first observed adjusted close within seven calendar days strictly after the filing date, because filing
times are unavailable. Horizons count subsequent trading sessions. Missing
horizons stay blank or display a dash. The latest quote and company table
remain current when selecting older filings. These historical comparisons
do not establish causality.

The filings API under `/api/v1/filings` serves the list, company history at
`/{ticker}`, and adjusted closes at `/{ticker}/{adsh}/prices`.
`vw_daily_fundamentals` joins daily prices to previously filed quarterly data
and excludes forward returns.

## Phase 3 history and daily refresh

Run from the repository root with the project virtual environment, SEC_USER_AGENT in .env,
data/bronze/sec/universe.csv and the existing local MySQL setup. Apply sql/integrated_views.sql
once after upgrading. Keep Docker Desktop running.

```powershell
docker compose up -d --wait
.venv\Scripts\python.exe scripts/refresh_marketlens.py
.venv\Scripts\python.exe scripts/refresh_marketlens.py --cached --apply
```

The first Python command downloads and validates local snapshots without writing MySQL.
The second publishes from cache. For subsequent daily batch updates run
`.venv\Scripts\python.exe scripts/refresh_marketlens.py --apply` without --cached.
This does not schedule itself. If using Windows Task Scheduler, use the absolute virtual
environment python.exe, arguments `scripts/refresh_marketlens.py --apply`, and the repository
root as Start in. Avoid overlapping runs.

Check data/history/last_refresh.json after each run. Financial inserts and price updates
commit separately. If a later check fails, inspect the error before retrying from cache.
Existing filing keys are preserved. A new accession for an existing quarter requires review.

- review_queue.csv lists missing metrics, nonzero annual revenue and net income differences
  and unavailable return windows. Multiple issues can refer to the same quarter.
- annual_reconciliation.csv compares fiscal totals with quarterly sums. Blank means unavailable.
- filing_returns_audit.csv uses the first close strictly after filing within seven calendar
  days. Forward returns are evaluation outcomes and must stay out of predictive inputs.
- daily_fundamentals.csv uses only filings dated before each trading day.
- notebooks/databricks/05_history.py provides a separate optional cloud preview.
  Local publication does not synchronize Databricks.

### Historical quality checks

The local financial snapshot preserves standalone disclosures. See data/history/filing_differences.csv
for the difference between each disclosed quarter and the change in cumulative amounts.
Use annual filings for fiscal totals when these differ. Never force the difference into Q4.

quarterly_history.csv records cash_basis (continuing operations only when a consolidated
figure is unavailable and no discontinued cash flow tag exists). A combined basis adds
disclosed discontinued cash flow for the exact same period. Review this column before
comparing cash flows. Walmart uses net sales in the historical series.
When the revenue tag changes, same_filing denotes a matching prior-year quarter
reported under the new tag in the current filing. Unsupported comparisons stay blank.

For databases populated before these fixes, run scripts/repair_history.py with the project
Python interpreter after generating the snapshot. Review the count before adding --apply.
The repair backs up MySQL rows under data/history and checks formulas before committing.
Run scripts/audit_history.py to regenerate the review queue afterward.

### Ten-year Databricks snapshot and freshness

Run `python scripts/package_history.py` to build data/history/MarketLens_FY2016_2025.py.
The generated notebook embeds the 400 FY2016–2025 quarters and publishes on Run all.
It compares all columns with workspace.default.gold_financial_history and stops on conflicts.
The source notebook 05_history.py defaults to preview. Keep embedded data out of Git.

Run `python scripts/check_freshness.py --strict` to check local CSV dates and return a
nonzero status on warnings. Regular refreshes write data/history/freshness.csv in warning
mode. Calendar-day limits are 5 for prices and 135 for filings. These are heuristics,
not exchange calendars or statutory deadlines. This check does not query Databricks.

### Incremental refresh and optional Windows scheduling

Run `.venv\Scripts\python.exe scripts/refresh_marketlens.py --apply` from the project root.
By default the SEC submissions index is checked per CIK. Unchanged 10-Q and 10-K
accessions reuse local Company Facts. A new filing triggers a company snapshot download.
Exxon has two CIKs. Accessions already held under the same ticker are recognized.
Amendments and corrections under existing IDs need separate review. The financial
loader inserts missing quarters only. It does not rewrite previously published filings.

Prices recheck ten cached sessions plus subsequent completed UTC dates. A changed
adjustment, dividend or split can trigger a full download for the affected company.
Indicators are recalculated locally. All ten calendars must agree before replacing
quote files. MySQL compares the full price snapshot and writes changed or new rows.
Use --full to recheck older source corrections, or --cached to reuse existing snapshots.
These modes are mutually exclusive. Neither updates cloud tables automatically.

For Windows scheduling, preview with `.\scripts\schedule_refresh.ps1 -WhatIf`.
Omit -WhatIf to register the daily task for 10:30 AM local time or pass -At "HH:mm".
The task requires a signed-in user, the configured project environment, network
access and an initialized Docker MySQL volume. The launcher starts Docker Desktop and MySQL if needed. Check data/history/last_refresh.json and
freshness.csv after each run. Do not overlap manual and scheduled runs.
Keep unavailable values null, including initial rolling windows and unavailable
return horizons. Missing cash flows and growth rates must not be interpreted as zero.

### Operating the daily refresh

Windows Task Scheduler runs MarketLens daily refresh while the current user is signed in.
Missed runs can start when available. Failures retry twice at 30-minute intervals.
The task ignores overlapping triggers, runs on battery and stops after one hour.
It updates local MySQL and the offline reports only. Inspect data/history/daily.log
for startup failures before relying on last_refresh.json. A freshness warning alone
does not fail the task. Check freshness.csv for stale or missing data.

```powershell
Get-ScheduledTaskInfo -TaskName "MarketLens daily refresh"
Disable-ScheduledTask -TaskName "MarketLens daily refresh"
Enable-ScheduledTask -TaskName "MarketLens daily refresh"
```

The last two commands pause and resume future runs respectively.
After the audit, scripts/check_coverage.py generates data/history/integrated_coverage.csv.
core_available requires a strictly earlier filing, core financials and complete rolling
indicators. all_available also requires cash flow and revenue growth. At the Dec 29,
2026 price cutoff, 26,925 and 24,621 sessions respectively met these checks.
Missing counts overlap. Keep unmatched sessions and incomplete event windows visible
for audit and exclude them from analyses requiring those fields. Never fill from
future disclosures. Zero cash flow and zero growth are valid observations.

See [historical trends and anomaly checks](docs/phase4.md) on the [Financial health dashboard](http://127.0.0.1:8080/#health).

[Financial news](http://127.0.0.1:8080/#news) shows daily company and market
headlines with local FinBERT sentiment. See [Phase 4.8 setup](docs/phase4.md#48--daily-financial-news).

## Phase 5 — Company research

Open [Company research](http://127.0.0.1:8080/#research), choose a company and
expand a question. Download brief saves every answer and its references as
plain text, including answers that are collapsed on screen.

**Interview summary**

I built a research page that turns quarterly filings into short answers.
It compares sales with the same fiscal quarter last year, explains profit
and cash left after investment, and shows our health score. I match the
forecast to the latest filing ID so an older estimate cannot be shown as
current. I keep screened news separate and link back to the publisher.

**How it works**

React calculates quick answers directly. For open questions FastAPI retrieves
company records and sends them with the question to a local language model.
This is retrieval-augmented generation (RAG). Check the sources under each
answer. Generated explanations can be wrong even with correct inputs.

### Start the optional local assistant

Save [Qwen2.5 3B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/main/qwen2.5-3b-instruct-q4_k_m.gguf)
as `data/models/qwen2.5-3b-instruct-q4_k_m.gguf` (about 2.1 GB). Review the
model licence before redistribution. Run from the repository root.

```powershell
docker compose --profile research up -d --build
```

The llama.cpp server is internal to Docker. Questions stay on the local stack.
Without the profile quick questions and direct calculations still work. Open
questions use up to four matched quarters per company, or recent results and
the prior-year comparison by default. Forecasts and screened headlines are
separate from statements. Some companies lack prices. The assistant does
not browse the web, read entire filings or remember previous questions.

Run the frontend checks from the repository root with
`npm --prefix frontend test`.

### Compare companies, ask questions and export a PDF

Select a second company with **Compare with** to see sales, profit, margin,
free cash flow and health scores side by side. Each column uses that company’s
latest reported quarter. The dates can differ. A margin of 12% versus 9%
is a difference of 3 percentage points. Sales growth uses the same fiscal
quarter one year earlier for each company.

**Ask MarketLens** accepts short questions such as “Was it profitable?”,
“How much free cash flow was left?” or “What is the next quarter forecast?”.
Select the companies first. Include the period in your question. Check the displayed company and period.

**Download PDF** creates a summary, score bars, screened news links and a
page of answers with filing references per company. **Download brief** saves
plain text instead. The browser loads jsPDF only when a PDF is requested.

**Interview explanation**

I used React to manage the company selections and FastAPI to supply the
figures. I combined exact calculations with local AI explanations. I used Vitest to check the calculations, React
Testing Library to simulate user actions, and Docker with Nginx to serve
the dashboard.
