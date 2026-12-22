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
