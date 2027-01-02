![MarketLens — Company financial intelligence. Read beyond the numbers.](docs/marketlens.svg)

**MarketLens** helps you see whether a company is profitable, how its finances are changing and where risks may be emerging.

- Explore financial health and forecasts for **64 companies**.
- Compare quarterly results with daily prices for **10 companies**.
- Review screened news, ask questions about filings and download PDF reports.

## Quick start

For a fresh install, follow the [data setup guide](docs/phase3.md#first-installation) and [financial health setup](docs/phase4.md). With Docker running and data prepared, start the dashboard from PowerShell.

```powershell
.venv\Scripts\python.exe scripts/deploy.py
```

Open [MarketLens](http://127.0.0.1:8080/). Add `--research` to enable the [optional local assistant](docs/operations.md#start-the-optional-local-assistant).

[Operations](docs/operations.md) | [Architecture and deployment](docs/deployment.md) | [Financial views](docs/financial_views.md) | [CI](.github/workflows/ci.yml)
