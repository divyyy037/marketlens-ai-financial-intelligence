![MarketLens — Company financial intelligence. Read beyond the numbers.](docs/marketlens.svg)

[**Explore the full application ↗**](https://github.com/divyyy037/marketlens-ai-financial-intelligence/tree/codex/price-gold-integration#readme) · [Data pipeline](https://github.com/divyyy037/marketlens-ai-financial-intelligence/blob/codex/price-gold-integration/docs/phase3.md) · [Health scoring](https://github.com/divyyy037/marketlens-ai-financial-intelligence/blob/codex/price-gold-integration/docs/phase4.md) · [CI runs](https://github.com/divyyy037/marketlens-ai-financial-intelligence/actions/workflows/ci.yml?query=branch%3Acodex%2Fprice-gold-integration)

**Is the company making money, and how much of that money stays in the business?** MarketLens turns quarterly filings into plain-language answers. Compare companies, trace a figure back to its filing, and see what changed over time.

| 64 companies | 10 core companies | Daily refresh |
| :--- | :--- | :--- |
| Financial health and forecasts | Price history alongside financial results | Scheduled checks for new data |

> **Looking for the dashboard?** The [application branch](https://github.com/divyyy037/marketlens-ai-financial-intelligence/tree/codex/price-gold-integration) contains the React dashboard, API and models. The default branch contains the original SEC and market data pipeline.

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
git clone --branch codex/price-gold-integration https://github.com/divyyy037/marketlens-ai-financial-intelligence.git
cd marketlens-ai-financial-intelligence
```

Follow the [installation guide](https://github.com/divyyy037/marketlens-ai-financial-intelligence/tree/codex/price-gold-integration#quick-start) to prepare the database and reports before starting Docker. Generated data, credentials and optional local model files stay outside Git.

<details>
<summary><strong>Run just the original data pipeline on main</strong></summary>


```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                    # then edit SEC_USER_AGENT
pytest                                                  # all tests should pass
python -m marketlens.ingestion.live_poller --once       # first run = backfill
python -m marketlens.ingestion.live_poller              # keep polling (Ctrl+C to stop)
python -m marketlens.ingestion.fsds --from 2025q4 --to 2026q3 --summarize
```
Data lands in `data/` (gitignored). SEC data is public. Follow the SEC fair-access rules.

</details>

For research and education only.
