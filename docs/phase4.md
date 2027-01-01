# MarketLens today

## How to explain the project in an interview

I built a dashboard that helps people understand whether a company is making
money and whether its financial health is changing. I used pandas to prepare
quarterly SEC filings for 64 companies. A fixed formula scores current health.
Random Forest estimates next quarter's sales, profit margin and health score.
I calculate expected profit from sales and margin. Logistic Regression flags
companies at risk of losing money in both upcoming quarters. FastAPI serves
the results to a React dashboard.

FinBERT reads the tone of screened news headlines separately. Rumours stay
in a separate risk indicator. The project does not predict stock prices.

## Why keep two forecasting methods?

One method estimates amounts and the other gives a probability. Across 675
historical cases, simplifying the pipeline reduced average health score error
from 4.98 to 4.83 points but increased margin error from 13.97 to 18.27
percentage points. Treat profit estimates with caution. These are historical
comparisons, not guarantees for new quarters.

## Development history

The notes below describe earlier experiments too. Model selection, voting
and comparison tables described in older phases are retired from the live app.

# Phase 4.1 — Company financial health

MarketLens assesses operating businesses using reported financial statements.
Reported financial health comes from statements. Market and news signals can inform
the outlook for business performance. Predicting stock prices is outside scope.

After collection, run `python scripts/financial_health.py` or use the scheduled
refresh. The following outputs are local to data/health.

- annual.csv contains reported 10-K fiscal years. Use these figures for yearly
  revenue and net profit even when original quarterly disclosures differ.
- quarterly.csv shows standalone quarters, year-over-year growth and quarterly
  returns on assets and equity. A fourth quarter may be derived from annual totals.
- latest.csv places each company's latest quarter beside its latest full fiscal year.
  Read the dates before comparing companies. The two periods can overlap.

Amounts are USD. Profitability uses the sign of net income. A positive result
alone does not establish financial health. Review gross and operating margins,
liquidity, working capital, long-term debt relative to equity and cash flow.
The report flags positive earnings alongside negative operating cash flow.
Free cash flow equals operating cash flow less capital expenditure. Check cash_basis
for continuing operations and leave unavailable values blank. A nonpositive equity
denominator is excluded from the leverage ratio. The separate health score below summarizes four metrics.

## Planned current news and financial outlook

Keep three distinct sections in the dashboard.

1. Reported results show the fiscal period, filing date, revenue, profit, margins,
   cash generation, liquidity and debt. News never rewrites reported figures.
2. Current events show company news, SEC disclosures, industry developments and
   a daily finance digest covering rates, inflation, commodities and regulation.
   Link to the original source. Identify the affected companies, likely financial
   metric, direction of impact and uncertainty. Separate confirmed facts from commentary.
3. The outlook estimates next-quarter revenue growth, operating margin change and
   risk of negative operating cash flow. Display the forecast date, horizon,
   uncertainty and supporting events. Withhold forecasts until evaluated.

### Collection and monitoring

- Reuse the SEC filing monitor for new disclosures, including 8-K events.
  Keep the 10:30 AM local batch for reconciliation. Plan a separate event collector
  for intraday news and market updates, with streaming where supported and polling
  otherwise. Show provider latency, last successful update and stale or offline state.
- Keep provider ID, canonical link, publisher, headline, topic, company mapping,
  publication and first-seen timestamps in UTC. Preserve corrections as separate
  versions. Deduplicate syndicated stories and distinguish missing feeds from zero news.
- Separate business-specific signals from market-wide conditions. Map events to
  exposed companies before aggregation. Price or volume shocks may supply context
  but do not establish that business performance changed.

### Evaluation rules

Use only records both published and observed by the forecast cutoff. Keep backfills
separate from live observations. Use original release vintages for economic data.
Compare a financial-only baseline against adding news and then market signals on
identical chronological periods. Keep all companies in the same date split and
exclude outcomes unavailable by the training cutoff. Measure forecast errors and
risk calibration. Do not count repeated daily updates as independent fiscal results.
Historical news coverage must be verified before claiming a backtest. Until enough
data exists, show sourced events separately without assigning predictive weights.

## Health score v1

Open [Financial health](http://127.0.0.1:8080/#health) or query
[the API](http://127.0.0.1:8080/api/v1/financial-health).
Run the collector before generating scores on a new checkout. The local
refresh writes data/health/scores.json and the three CSV reports. The API
serves this file from a read-only volume. It returns 503 if the report is absent.

| Component | 0 points | 50 points | 100 points |
| --- | ---: | ---: | ---: |
| Net income / revenue | −10% | 0% | 20% |
| Operating cash flow / revenue | −10% | 0% | 25% |
| Current assets / current liabilities | 0.5 | 1 | 2 |
| Equity / total assets | 0% | 25% | 60% |

Interpolate linearly between anchors, cap at the endpoints and average the four
component scores with equal weights. Report one decimal place. Missing inputs
or nonpositive denominators withhold the total. Annual and standalone quarterly
scores use their own statements. Compare the same fiscal period across years.
Annual reconciliation warnings identify annual and quarterly sums that disagree.

These anchors are design choices for an exploratory index. They have no calibrated
relationship to default probability, credit ratings or future performance.
High margins can offset weak liquidity. Capital-intensive companies can have negative
free cash flow despite strong operating cash. Read the individual measures and
warnings alongside the total. Sector differences limit comparisons. Never interpret
a score of 100 as perfect health. Prices and news do not change reported scores.

For background see the [SEC guide to financial statements](https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements).
The SEC does not define these weights or thresholds.

## 4.3 and 4.4 — Trends and unusual results

Open [Financial health](http://127.0.0.1:8080/#health), choose a company and filing,
then change the trend metric. Quarterly charts compare the same fiscal quarter
across years. A score movement of at least five points year over year sets the
direction. Three and five year compound growth requires consecutive history,
positive endpoints and matching endpoint reporting tags.

Each screening uses four or five earlier observations in the previous five fiscal
years for that company and period. Cash margins also require matching cash basis.
A flag requires an absolute distance from the median at least as large as both
3.5 times 1.4826 times the median absolute deviation and a project minimum.
The minimum is 15 percentage points for revenue growth, 5 for net and operating
margins, 8 for operating cash margin, free cash flow margin and equity/assets,
0.3 for the current ratio and 10 points for the score. These exploratory defaults
have no predictive calibration. Investigate reporting changes and one-time items
before interpreting unusual results. Missing history reduces screening coverage.

Run `python scripts/financial_health.py` to regenerate the version 2 report and
`data/health/anomalies.csv`. Each alert row represents one metric. A single
statement can have several alerts. The API includes evidence in the anomalies list.

## 4.5 and 4.6 — Next fiscal quarter

Run the same financial_health.py refresh. The Health page shows the latest
quarterly outlook when the newest statement is selected. Its own filing date
defines the forecast origin even in annual view. The version 3 financial-health
response includes outlook and backtest. Local data/health/outlook.csv contains
the latest projections and forecast_history.csv includes historical predictions,
comparison values and eventual outcomes. Missing quarters can suppress estimates.

Three pooled ridge regressions (penalty 20, unpenalized intercept) estimate changes
from the target quarter one year earlier in log revenue, net margin and health.
Inputs include log revenue ratios to the previous year and seasonal reference,
current and reference margins and year-over-year margin change. Health also uses
corresponding scores. Net income equals projected revenue times projected margin.
Its sign determines profitability. Scores are clipped to 0–100 and rounded to a
tenth. Changes of at least five points versus last year's quarter determine direction.

Each origin requires five consecutive quarters. Standardization and fitting use
at least 40 complete training pairs with target filings strictly before the origin.
No stock prices or news enter these models. Historical snapshots may include
revisions. This simulation cannot certify the original availability of every
source value. The backtest pools companies and overlapping training windows.
Large companies weigh heavily in dollar errors. Compare mean absolute errors
and accuracy with repeating the prior year's quarter. Accuracy alone hides rare
losses and declines. Treat labels as experimental and review the detection counts.

## 4.7 — Model comparison and explanations

Install project dependencies with `python -m pip install -e .` before the first
refresh on a new machine. Version 4 adds forecast ranges, model names, signed
sensitivities and backtest.comparison. The refresh uses scikit-learn locally.

For each of revenue, net margin and score, the candidate with lowest mean absolute
error on outcomes filed before 2024 wins. Fewer than 40 eligible outcomes defaults
to Ridge. Ridge refits at each origin. Random forest and gradient boosting refit
at the first eligible origin per calendar quarter and target. Seasonal repeats
last year's quarter. Candidate profit combines that candidate's revenue and margin.
The selected profit combines the two selected estimates. Historical forecasts
before 2024 use Ridge during selection. Dashboard evaluation starts with origins
on January 1, 2024 or later and excludes unresolved outcomes. These periods were
visible in earlier project analyses, so future filings remain the prospective test.

Ranges use the 80th percentile of absolute errors on at least 40 previously
resolved projections, pooled across companies. Dollar errors are divided by
prior-year seasonal revenue and rescaled for the new company quarter. Ranges
are marginal, with no guarantee for an individual company. A downside warning
means the range reaches a loss or a five-point decline. Check false alarms
alongside confirmed events. No observed losses means loss detection is untested.

Each sensitivity is the selected prediction minus a prediction with one feature
reset to its median over eligible training rows at the origin. Only the largest
absolute change is displayed. Correlated inputs may give unrealistic combinations.
A rounded or capped output can show zero sensitivity. These effects are neither
additive nor causal. Source revisions and small samples limit interpretation.

## 4.8 — Daily financial news

Open [Financial news](http://127.0.0.1:8080/#news) and select a company or
the broader market. Select a sentiment card to filter the results. Refresh
reloads the latest saved snapshot. To collect new headlines from the repo root
in an activated environment, run the following commands.

```powershell
python -m pip install -e ".[news]"
python scripts/refresh_news.py
```

The existing Windows daily task runs this before the financial refresh at
10:30 AM local time while signed in. See data/history/daily.log for failures.
The news step has a ten-minute timeout. The first run needs internet access
for the [FinBERT ONNX weights](https://huggingface.co/Xenova/finbert)
and tokenizer, cached under data/models. Inference runs locally on the CPU.

The collector requests up to 20 recent stories per company from Yahoo Finance
via yfinance and reads [MarketWatch top stories](https://feeds.content.dowjones.io/public/rss/mw_topstories).
Feed availability varies. Review source terms before redistribution. The
seven-day snapshot is a sample. Company links use name and ticker mentions
in titles, which may miss indirect references or match ambiguous words.
Broader market includes approved headlines without a company match.
Matching normalized titles or identical URLs without fragments are collapsed.
Different headlines about the same event can still appear.

GET /api/v1/news serves data/health/news.json. Partial refreshes list feeds
with no usable results. Total feed failure retains the previous snapshot.
The dashboard warns after 36 hours. FinBERT assigns the highest scoring
headline class across positive, negative and neutral. This measures overall
wording and can differ from the impact on any one company.

The local data/news/source-screen-v2.jsonl archive starts with the first collection.
For future evaluations, respect both publication and first observation times.
A story acquired later cannot be used to reconstruct an earlier live forecast.
The trained models use financial statements only. Section 4.9 describes
the separate news scenario displayed alongside the next-quarter forecast.

## Supplemental loss classifier

After generating quarterly.csv, run `python scripts/train_loss.py --refresh`
to fetch the 54 supplemental SEC issuers in configs/loss_training.csv. Omit the flag to
use cached facts. The scheduled task runs this after the main financial refresh.
The dashboard still covers the original ten. The experiment writes quarters,
predictions, evaluation and latest CSV files in data/loss_training. The expanded
column in latest.csv is a binary warning for the next fiscal quarter, where
1 indicates predicted negative net income. It is not a calibrated probability.

Use standalone quarterly amounts or subtract compatible consecutive year-to-date
totals. Require positive revenue, known income and five consecutive quarters.
The class-balanced scikit-learn logistic regression uses transformed margins,
recent loss frequency and annual revenue growth. At each filing date from
2024 onward the scaler and model fit only on earlier resolved targets.
Compare original-only training, expanded training and repeating the current
loss status on the same cases. The new_loss segment restricts evaluation to
currently non-loss quarters. Report both missed losses and false alarms.

The original seven extra firms were deliberately selected for historical losses. The expanded panel also includes a cross-industry sample. Their results
cannot establish general accuracy across listed companies or loss detection
on the original ten when that test segment contains no losses. The same issuers
can appear in earlier training and later evaluation. See the separate issuer test below.


## Source screening

Only approved publisher and HTTPS host pairs on recognized article paths enter
FinBERT, the active archive and the dashboard. The API checks them again and
rejects previous unscreened editions. The official sources are the Federal
Reserve and Bureau of Economic Analysis. Editorial sources are MarketWatch,
Yahoo Finance, Reuters and Associated Press, with matching publisher links.
Yahoo syndication alone does not qualify. The headline filter excludes common
promotional, opinion and rumor markers. See src/marketlens/api/news_policy.py.
Missing matches are possible for any company. Source screening does not verify
individual claims. The dashboard can restrict results to official releases.
Old history files stay separate and must not be used as model inputs.

## Expanded panel and local Pandas evaluation

Run python scripts/train_loss.py for the rolling evaluation and local issuer
audit. Run python scripts/track_loss.py to repeat the audit from quarters.csv
and build data/loss_training/MarketLens_loss_screen.ipynb. The notebook includes
the snapshot, needs Pandas, NumPy and scikit-learn, and runs without a server.
No cloud upload is required.

The rolling dataset contains 10 dashboard companies and 54 extra issuers.
The separate audit excludes 12 issuers during fitting and tests them from 2024.
Reports in data/loss_training include unseen_predictions.csv and
unseen_evaluation.csv. The refit on all resolved examples writes coefficients.csv
with training means, scales and weights, and model.json with the intercept,
cutoff and input fingerprint. The classifier remains experimental.

## Market watchlist

The news API separates screened articles from the watchlist. Company rumours
marked by headline wording may appear with one source. Other leads need two
distinct publishers covering the same company and topic within seven days.
This is a proxy for attention, not readership, independent corroboration or
a predicted market move. Syndication and headline wording can distort counts.
Repeated titles and URLs do not count twice. Unknown hosts and obvious paid
content stay excluded. Unverified leads are kept in data/news/watch_candidates.json
for seven days. Qualifying additions are archived in unverified_watchlist.jsonl.
Neither file feeds sentiment scoring, financial health or model training.

## 4.9 — News and the next-quarter health outlook

Open Financial Health and select the latest period. The financial-health API
includes signals on each current outlook. The financial forecast remains visible
when the feed is unavailable, older than 36 hours or has no eligible articles.

The experimental scenario uses screened business headlines linked to exactly
one tracked company in a seven-day window. Both publication and first observation
must precede or equal the feed timestamp. Publisher screening cannot establish
the truth of every claim. FinBERT tone is positive probability minus negative
probability. Weight halves every three days. Add
`3 * sum(weight * tone) / (2 + sum(weight))` to the forecast and bound the
result to 0–100. The two neutral units limit the effect of sparse coverage.
The three-point cap and decay rate are provisional choices pending evaluation.

Watchlist attention is independent. A rumour or two publishers on one topic
trigger Monitor. Three or more on one topic trigger Elevated. No signal means
no qualifying coverage. These labels measure attention only.

The daily applied refresh runs `scripts/news_outlook.py` after scoring.
It archives dated snapshots in `data/news/scenarios/` and writes
`data/health/news_outlook.csv`. Once results arrive, `data/health/news_evaluation.csv`
compares absolute errors for the financial forecast and scenario using the first
eligible snapshot per company and target quarter issued before the filing day.
An empty comparison means there are no resolved pairs yet.

## 4.10 — Early warnings

Open Financial Health on the latest period and expand Compare all companies.
The panel always shows the latest reported quarter, even beside annual results.
The financial-health endpoint returns warnings ranked by priority and affected areas.

The five areas are revenue (down at least 5% year over year), profitability
(loss or margin down at least 3 percentage points year over year), cash
(negative operating or free cash flow), liquidity (current ratio below 1)
and leverage (nonpositive equity or long-term debt above 1.5 times positive equity).
Multiple triggers in one area count once. High means three or more areas,
nonpositive equity, or a loss with negative operating cash. Other triggers
mean Review. With no triggers, missing checks give Partial and complete
coverage gives Clear. These are provisional screening thresholds across industries.
They do not estimate the probability of insolvency.

Forecast loss and declining health, screened news effects and watchlist attention
appear separately. Daily news_outlook.py runs save the latest snapshot per UTC
day in data/health/warnings/YYYY-MM-DD.json even when the news feed is stale.
Warnings appear in the dashboard only. No external notifications are sent.

## 4.11 — Profitability and loss risk

Open Financial Health on the latest period. The independent explorer uses
the expanded panel from scripts/train_loss.py. The daily job publishes
data/health/intelligence.json after successful training. Check the filing and
generation dates if a refresh fails. The ten-company score remains separate.

The screen targets negative net income in both subsequent fiscal quarters.
Five consecutive quarters are needed for current, prior and seasonal margin,
recent loss frequency and annual revenue growth. Class-balanced logistic
regression uses standardized features. Drivers rank absolute contributions
(coefficient times standardized feature) to log odds relative to training means.
These associations do not establish causes or calibrated default probabilities.

Live fits require both outcomes filed before the forecast origin. Historical
evaluation from 2024 refits at calendar quarter boundaries using earlier resolved
cases only. The comparison predicts two losses whenever the latest quarter
showed a loss. Overlapping horizons and deliberate inclusion of loss-making
companies limit generalization. Peer medians use the latest available margins,
exclude the selected company and require two other quarter ends within 45 days.
The broad groups in configs/peers.csv are manual and never used as model inputs.

## 4.12 — Expanded financial coverage and loss model selection

Run the local Python environment with `python scripts/train_loss.py` to rebuild
from cached filings. The existing scheduled job uses the refresh option.
Open Financial Health on a latest period and use Explore company. The explorer
has a separate selector from the original ten-company annual and forecast views.
The latest and historical quarterly results are also in
`data/health/expanded_quarterly.csv`.

The ten original histories keep their existing scores. Additional companies use
same-accession balances and direct quarterly flows where available. Otherwise
subtract successive year-to-date values only when the start date, accounting
tag, period gap and filing order agree. Scores need all four components from
health_score.py. Missing capex or debt can prevent optional ratios even when
the score is complete. The peer score uses the same comparison rules as margin.
Small groups only support descriptive comparisons, so score anchors remain shared.

The broad screening rule stays at a 0.50 balanced logistic cutoff. Priority
selection compares logistic regression, random forest and gradient boosting.
Each validation quarter uses outcomes resolved strictly before its start.
Validation includes origins from 2021 with both outcomes filed before 2024.
Each model searches cutoffs 0.10 through 0.90 in steps of 0.05 by F1.
The winning pair is selected before evaluating forecasts from 2024 onward.
This is retrospective evaluation on an existing panel, with overlapping outcomes.
Priority helps order reviews. The score cutoff is not a probability of default.
The classification features remain those from 4.11. Statement scores and peer
medians are displayed separately to avoid using later peer filings as inputs.

## 4.13 — Financial health in everyday language

Choose a company at the top of Financial Health. The latest quarterly results,
warnings and next-quarter estimates follow that selection. News remembers
the selected company. Selecting a company in News also updates Financial Health.
The original ten have additional annual reports, historical trends and price views.
A forecast describes the quarter after the latest filing available for that company.
Check the displayed dates because companies report at different times.

Hover over a dotted term, focus it with Tab, or tap it for a short definition.
For example, a 12% net margin means the business kept $12 for every $100
of sales after expenses and taxes. A reported loss describes the past.
A warning asks you to check a possible problem. A forecast estimates what
could happen next. None of these alone tells you whether a company will fail.

The refresh runs the expanded model through scripts/train_loss.py using the
existing model selection and dated evaluation in sections 4.5 to 4.7.
The file data/health/expanded_forecasts.csv holds the historical forecasts.
The dashboard uses the latest projections and results from historical tests
across the expanded set. When the original data has a newer quarter or changed
filing identifier, the smaller view remains available until refresh completes.
The news collector uses frontend/companies.json. A company can have no matching
articles even after a successful refresh. The daily snapshots preserve separate
measures for financial results, headline tone and unverified coverage.

## 4.14 — Which headlines belong in Financial News?

Publisher checks and topic checks are separate. A story from an approved
publisher must also have a financial topic. The default includes all three
levels. Use Show stories about to narrow the list and its sentiment counts.

- 3/3 covers company finances, such as sales, earnings or debt.
- 2/3 covers business events, such as layoffs, acquisitions and legal action.
- 1/3 covers the economy, markets and share-price moves.

These are headline categories. They do not measure factual accuracy or predict
the size of any impact. The filter uses wording and company matches so unusual
phrasing can be missed. It screens new stories before tone analysis and rechecks
saved stories. Unverified reports must also pass the watchlist rules and cannot
change a health score. A high relevance rating never overrides the separate
source, timeliness and single-company requirements for a news scenario.

### Beginner and Advanced views

Financial Health opens in Beginner mode. The selector remembers the last view
in this browser. The bars show up to eight available quarters. A longer bar to
the left means a larger loss. A longer bar to the right means a larger profit.
Advanced includes detailed history and historical forecast comparisons.

The three-model count uses each model's earlier validation cutoff. Two or more
votes give a second way to review the alerts. The count is not a probability.
On the existing 609-case historical test, agreement caught 45 of 57 sustained
losses with 22 false alarms. The broader check caught 53 with 51 false alarms.
This is a comparison on previously inspected data. Future filings are needed
to evaluate the choice independently.

### Data limits and repeatable checks

The expanded quarterly pipeline keeps cash from continuing operations separately
when the filing does not give a usable discontinued amount. It only subtracts
matching cumulative amounts on the same basis. These rows carry a note and
omit free cash flow when investment spending may cover a different scope.
The resulting health scores are less directly comparable to whole-company scores.
Never substitute a zero for missing figures. SEC and European Central Bank
releases go through the existing seven-day topic and publisher checks.

After refreshing, run `python scripts/validate_phase4.py` in the project environment.
It checks company coverage, dates, fiscal quarter uniqueness, score completeness,
latest forecasts and model votes. It lists historical gaps for follow-up.

## 4.15 — Model results

Install the optional packages in the local Python environment with
`python -m pip install -e ".[benchmark]"`. After the expanded financial
refresh, run `python -m marketlens.pipeline.benchmark` from the project root.
This is a separate on-demand report. It does not replace daily predictions.
The optional offline comparison saves scores in `data/health/benchmark.json`
and individual cases in two CSV files alongside it. These stay outside the dashboard and API.

The loss task requires a loss in both following quarters. The health task
requires a drop of at least five points next quarter versus the same quarter
one year earlier. It combines improving and stable outcomes into one class.
Its accuracy cannot be compared directly with three-way direction accuracy.
Both tasks use the financial history available at filing. Decline adds the
current score, score three quarters earlier and annual change to the five
loss features. Missing required features or unresolved outcomes exclude a case.

For each quarter, train only on outcomes resolved before that quarter began.
Validation starts in 2021 and uses outcomes known before 2024. The six
classifiers use identical test rows within a task from 2024 onward. For the
three new models compare depths 2 and 4 at 80 trees and learning rate 0.06.
Maximize validation F1 over observed score thresholds for every model.
Phase 4.12 instead used a fixed grid of cutoffs. A higher score here does not
automatically change live model selection. This historical panel has been
reviewed during earlier phases, and adjacent quarters overlap.

The matrix distinguishes correct warnings, false alarms, missed events and
correct all-clears. The advanced table includes trapezoidal PR area and
average precision separately. Sigmoid calibration fits earlier validation
log odds and is evaluated on later filings with Brier error. The raw cutoff
drives all counted warnings. Smaller Brier values mean lower probability error.
For each new model the top three drivers use native Tree SHAP contributions,
averaged by absolute magnitude across test rows and normalized over all inputs.
The script checks that contributions plus the base value reconstruct the raw
model log odds. These rankings cannot explain why an actual company lost money.
