# Zippto Night Owl · v2.1 Competition Edition

[Open the live Streamlit dashboard](https://rohithbanoth17-zippto-night-owl-app-uqubwz.streamlit.app/)

**Charge the ₹25 fee. Test paid nights in Bengaluru first. Hold expansion.**

Across four Indian cities, 29,343 night deliveries generated ₹14.29 lakh before store costs. Keeping 16 stores open for 56 nights cost ₹20.61 lakh. The resulting loss was **₹6.32 lakh**, or ₹21.52 per night order. The day benchmark earned ₹97.17 per order under the supplied cost model.

[CFO memo](CFO%20memo.pdf) · [Research report and SQL appendix](Research%20report.pdf) · [12 answers with SQL](results/answers.csv) · [Interview notes](DECISIONS.md)

![Streamlit overview showing city losses and the declining weekly order lift](overview.png)

[AI judgment](AI_JUDGMENT.md) · [Validation details](VALIDATION.md) · [Original v1.0 snapshot](https://github.com/Rohithbanoth17/Zippto-Night-Owl/tree/v1.0)

**The decision in rupees.** Restoring the ₹25 fee could recover ₹2.63 lakh (41.7% of the observed eight-week loss). The remaining projected shortfall is ₹3.68 lakh. This assumes the control arm scales to everyone, with no change to staffing or service quality.

**Two reasons to keep a holdout.** Each incremental order cost an estimated ₹129 of night contribution (bootstrap interval ₹87–₹203). Of night buyers, 85.72% ordered at least twice but only 25.40% ordered in at least four separate weeks. Follow customers through fee withdrawal before claiming lasting habit.

**Next 28 nights.** At the current mix, damped Holt projects 14,039 orders against 21,154 needed for break-even. Projected contribution is −₹3.47 lakh. This forward forecast is separate from the 56-night policy comparison.

## Why the recommendation differs by city

| City | Night orders | Actual CM/order | Projected CM if everyone paid, 8 weeks | Next decision |
|---|---:|---:|---:|---|
| Bengaluru | 10,070 | −₹1.77 | +₹72,585 | Test paid service and check repeat |
| Mumbai | 8,973 | −₹9.41 | −₹9,080 | Sampling interval crosses zero. Retest pricing |
| Gurugram | 5,239 | −₹50.65 | −₹2,22,490 | Run a smaller-footprint pilot |
| Hyderabad | 5,061 | −₹52.14 | −₹2,09,280 | Test consolidation and service quality |

The projection scales each city's contribution among all controls to 42,000 assignments, then deducts local shifts. See [sampling limits](results/policy.csv). Capacity changes and reactions to returning fees could change these estimates.

**Growth has evidence of more orders.** Free delivery increased orders per assigned user by 14.855%. Yet night contribution per assigned user fell ₹12.48 before common costs. By week eight, the order gap was essentially zero. A fee experiment cannot establish the effect of launching the service itself.

## Competition Edition · decision checks

[Three-minute walkthrough](DECISIONS.md) · [Live benchmark evidence](results/live) · [Prior deployment snapshot](https://github.com/Rohithbanoth17/Zippto-Night-Owl/tree/v2.0-final)

| Question | What changed in v2.1 |
|---|---|
| Could demand solve the loss? | Even 10% higher volume leaves a projected ₹2.78 lakh shortfall over 28 nights. [City scenarios](results/stress.csv) |
| What if everyone pays next month? | Projected demand falls to 13,064 orders. The network needs 16,624 at paid margins. Bengaluru alone projects a surplus, about ₹23,625. |
| How stable is the forecast? | Both available weekly checks fell inside the illustrative 80% range. Two checks cannot establish future coverage. [Calibration](results/calibration.csv) |
| Do adopters buy more during the day? | All four comparisons show a small negative difference in changes. The most detailed comparison retains 99.5% of adopters. [Sensitivity](results/sensitivity.csv) |
| When should we expand? | Require paid shifts to cover their costs and pre-agree profit and service thresholds. See the one-page memo for proposed rules. |

[competition.py](competition.py) reconstructs raw orders, runs the scenario and matching checks, and generates the additional Gemini benchmarks. The full verification sequence below compares saved model responses with raw-data references without using API quota.

## Explore in Streamlit

Use Python 3.12 in the repository root. The dashboard reads checked-in aggregate CSVs. It needs no credentials, external model, raw customer file or running database.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

1. **Overview** shows observed contribution and a clearly separated paid-policy scenario.
2. **Explore orders** filters by city, local hour band, launch week, assignment and store. The week selector scopes KPIs and the comparison chart. The trend keeps all eight weeks for context.
3. **Store economics** includes a day-to-night waterfall, shift viability chart, city-hour heatmap, sensitivity table and store-night detail. CM means contribution margin, in INR.
4. **Fee experiment** shows confidence intervals, weekly decay, bootstrap, CUPED, detectable effects, multiple comparisons and city heterogeneity.
5. **Customer habits** tracks matched daytime demand, contribution segments and weekly cohorts by assignment. Unobserved weeks stay blank.
6. **Forecast & simulator** compares seven demand models, a 28-night scenario and seven alternative 56-night policies including a targeted waiver. These controls are independent assumptions.
7. **Ask the data** validates structured queries, shows supporting SQL and handles city rankings, comparisons, trends, and experiment lift. Optional model configuration is described in AI_JUDGMENT.md. Try “Rank cities by night margin per order”. Check the displayed scope. It cannot interpret arbitrary questions or follow-ups.
8. **Evidence & SQL** includes the 12 queries, answers, cleaning logic and downloadable answer table.

## Reproduce from source

[Zippto v1.1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) · 3 August – 22 November 2026 · launch 28 September 2026. The download script checks the archive digest. To use a local copy, pass the ZIP path to fetch.py. Raw inputs are excluded from Git.

```sh
python -m pip install -r analysis.txt
python fetch.py
python build.py
python research.py
python competition.py
python verify.py
python test_v2.py
python test_assistant.py
python test_live_check.py
python audit_live.py results/live/batch0.json
python test_release.py
python smoke.py
# Only needed to rebuild PDFs when Chromium is absent
python -m playwright install chromium
python report.py
```

- [clean.sql](clean.sql) builds raw, deduplicated, delivered, post-launch, user, store-night and cost-ledger tables in DuckDB. [questions.sql](questions.sql) runs in that session.
- [build.py](build.py) writes [results](results/), including 96 city-hour rows, customer cohorts, model comparisons, scenario estimates and filter combinations. Ratios are recalculated from the selected population.
- [research.py](research.py) calculates v2 customer matching, cohorts, resampling, policy projections and validation results. [test_v2.py](test_v2.py) independently checks core additions.
- [verify.py](verify.py) independently reads raw CSVs with pandas, keeps first-seen duplicates and reconciles economics, arm metrics, intervals, cohorts, projections and 2,349 populated dashboard selections.
- [smoke.py](smoke.py) tests all pages, the filter sequence, keyword answers, ranking and a changed simulator scenario. [report.py](report.py) renders print-ready PDFs using Chromium.
- This is a dated case study. Editorial narrative, thresholds and QA expectations are specific to v1.1. Revisit them before substituting another dataset.

## Recreate the deployment

On Streamlit Community Cloud, create a public app from this GitHub repository, branch **main**, file **app.py**. Choose Python 3.12 in advanced settings. All requirements for the app are in requirements.txt. Verify the resulting URL and both PDF downloads in a signed-out browser. Community Cloud may hibernate idle apps. Open the app before presenting.

## Methods and references

- [Microsoft experimentation checks](https://www.microsoft.com/en-us/research/group/experimentation-platform-exp/articles/patterns-of-trustworthy-experimentation-post-experiment-stage/) informed assignment and implementation checks.
- [Delta method for ratio metrics](https://www.microsoft.com/en-us/research/publication/applying-the-delta-method-in-metric-analytics-a-practical-guide-with-novel-ideas/) informed customer-level uncertainty for AOV and orders per buyer.
- [Forecasting principles](https://otexts.com/fpp3/tscv.html) and [seasonal benchmarks](https://otexts.com/fpp3/simple-methods.html) informed time-ordered validation.
- [Streamlit caching](https://docs.streamlit.io/develop/concepts/architecture/caching) and [Community Cloud operations](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) informed the decision to serve small audited aggregates.

## Optional Gemini assistant

[30 live questions and targeted retests](results/live/README.md) · [Independent raw-data audit](audit_live.py)

Local SQL works without credentials. For unfamiliar wording, create a key on the [Gemini free tier](https://aistudio.google.com/apikey). In Streamlit Community Cloud, open the deployed app’s Settings → Secrets and add this above any section headers, replacing the placeholder.

```toml
GEMINI_API_KEY = "YOUR_GEMINI_KEY"
```

Save and open **Ask the data → Verify live Gemini responses → Run two live checks**. Or select **Run six live checks** to include group filters, repeat and margin. Each question permits one retry within the shared budget of eight calls per minute per worker. Compare the downloaded report with the raw files using `python audit_live.py night-owl-verification.json` after running the six checks. For your own questions, turn on **Use Gemini for unrecognised wording**. Review the proposed filters before running SQL. Only the current question and classification instructions with allowed options go to Gemini. Keep personal information out of questions and credentials out of Git.

[Gemini 3.5 Flash Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) is a stable model. Availability and [shared free quotas](https://ai.google.dev/gemini-api/docs/rate-limits) may change. Stay on the free tier to avoid charges. Local queries remain available when the quota runs out.
