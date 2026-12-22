# MarketLens – AI-Powered Financial Intelligence

Learning project: SEC EDGAR data pipeline (live + historical), ML models and a research assistant.
This is a research and education project, not investment advice.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                    # then edit SEC_USER_AGENT
pytest                                                  # all tests should pass
python -m marketlens.ingestion.live_poller --once       # first run = backfill
python -m marketlens.ingestion.live_poller              # keep polling (Ctrl+C to stop)
python -m marketlens.ingestion.fsds --from 2025q4 --to 2026q3 --summarize
```
Data lands in `data/` (gitignored). SEC data is public; follow the SEC fair-access rules.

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
Use `docker compose stop` to stop both services while retaining the database.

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
