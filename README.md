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
