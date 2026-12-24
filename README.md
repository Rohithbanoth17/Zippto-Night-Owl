# Zippto Night Owl

[Open the live Streamlit dashboard](https://rohithbanoth17-zippto-night-owl-app-uqubwz.streamlit.app/) · [Read the CFO decision](CFO%20memo.pdf)

**Charge the ₹25 fee. Test paid nights in Bengaluru first. Hold expansion.**

Across four Indian cities, 29,343 night deliveries generated ₹14.29 lakh before store costs. Keeping 16 stores open for 56 nights cost ₹20.61 lakh. The resulting loss was **₹6.32 lakh**, or ₹21.52 per night order. The day benchmark earned ₹97.17 per order under the supplied cost model.

[One-page CFO memo](CFO%20memo.pdf) · [Research report and SQL appendix](Research%20report.pdf) · [12 answers with SQL](results/answers.csv) · [Interview notes](DECISIONS.md)

![Streamlit overview showing city losses and the declining weekly order lift](overview.png)

## Why the recommendation differs by city

| City | Night orders | Actual CM/order | Projected CM if everyone paid, 8 weeks | Next decision |
|---|---:|---:|---:|---|
| Bengaluru | 10,070 | −₹1.77 | +₹72,585 | Test paid service and check repeat |
| Mumbai | 8,973 | −₹9.41 | −₹9,080 | Sampling interval crosses zero. Retest pricing |
| Gurugram | 5,239 | −₹50.65 | −₹2,22,490 | Run a smaller-footprint pilot |
| Hyderabad | 5,061 | −₹52.14 | −₹2,09,280 | Test consolidation and service quality |

The projection scales each city's contribution among all controls to 42,000 assignments, then deducts local shifts. See [sampling limits](results/policy.csv). Capacity changes and reactions to returning fees could change these estimates.

**Growth has evidence of more orders.** Free delivery increased orders per assigned user by 14.855%. Yet night contribution per assigned user fell ₹12.48 before common costs. By week eight, the order gap was essentially zero. A fee experiment cannot establish the effect of launching the service itself.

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
3. **Store economics** drills into each store-night and the hourly cost build-up. CM means contribution margin, in INR.
4. **Fee experiment** shows the user-level analysis, confidence intervals and weekly decay.
5. **Customer habits** tracks buyers by first night week. Unobserved weeks stay blank.
6. **Forecast & simulator** varies volume, additional fee, store savings and basket value. These controls are independent assumptions.
7. **Ask the data** uses local keyword matching for supported aggregate lookups, rankings and overall lift. Try “Rank cities by night margin per order”. Check the displayed scope. It cannot interpret arbitrary questions or follow-ups.
8. **Evidence & SQL** includes the 12 queries, answers, cleaning logic and downloadable answer table.

## Reproduce from source

[Zippto v1.1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) · 3 August – 22 November 2026 · launch 28 September 2026. The download script checks the archive digest. To use a local copy, pass the ZIP path to fetch.py. Raw inputs are excluded from Git.

```sh
python -m pip install -r analysis.txt
python fetch.py
python build.py
python verify.py
python smoke.py
# Only needed to rebuild PDFs when Chromium is absent
python -m playwright install chromium
python report.py
```

- [clean.sql](clean.sql) builds raw, deduplicated, delivered, post-launch, user, store-night and cost-ledger tables in DuckDB. [questions.sql](questions.sql) runs in that session.
- [build.py](build.py) writes [results](results/), including 96 city-hour rows, customer cohorts, model comparisons, scenario estimates and filter combinations. Ratios are recalculated from the selected population.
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
