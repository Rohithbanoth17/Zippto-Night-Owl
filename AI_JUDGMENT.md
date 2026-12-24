# AI judgment and reproducible checks

AI helped draft SQL, flag anomalous rows, design statistical checks, implement Streamlit, develop the question interpreter and test the release. The numerical source of truth is the published aggregate data and its underlying queries. These are automated cross-checks, not an external audit.

## Two mistakes in the analysis

**The first refund join returned zero matches.** An order looked like O0306630 while its reversal was O0306630-R. A literal join failed.

```sql
-- Failed initial approach
select count(*) from d p join d r on p.order_id=r.order_id
where p.status='DELIVERED' and r.status='REFUNDED';

-- Check after stripping the suffix, using one record per complete ID
select count(*) from d p join d r on p.order_id=regexp_replace(r.order_id,'-R$','')
where p.status='DELIVERED' and not p.is_test and r.status='REFUNDED';
```

The corrected check links 10,005 reversals. Their amounts reduce post-launch night net GMV by ₹3,78,998.28. The revenue formula follows the cost sheet. The report also tests reversing the merchandise margin on refunded value.

**Exact-row deduplication failed.** Some IDs had different source clocks or city labels. SELECT DISTINCT retained 319,394 production delivery rows. Deduplicating by full ID gave 316,981. Normalised duplicates agree after removing the source and city labels. A separate pandas implementation retained the first occurrence and reproduced the totals. Removing the suffix before deduplication would instead risk dropping the refund.

## A mistake surfaced by adversarial review

The original keyword search interpreted “daytime” as night, returned the order lift for AOV, ranked negative margins in the wrong direction and could not calculate refund rates. The new path interprets a supported question, checks fields and filters against enumerations, then runs fixed parameterised SQL in an in-memory DuckDB session with external access disabled. No model-generated SQL is executed.

| Prompt | Verified result |
|---|---|
| How many daytime orders were there? | 144,383 |
| Which city has the most negative contribution margin per night order? | Hyderabad, −₹52.14 |
| What was the night refund rate? | 2.719% |
| What was the AOV lift? | +0.209%, p = 0.708 |

See [111 question checks](results/chat_checks.csv) and [the assertions](test_v2.py). These are designed regression cases, including repeated templates across filters and 28 unsupported questions. They are not a representative accuracy estimate. Ambiguous language can still be misunderstood. Check the scope and SQL shown before relying on a response.

## Optional language model

By default no external service receives questions. A deployment owner can configure GEMINI_API_KEY in Streamlit secrets to enable opt-in interpretation of unsupported wording. Keep keys out of Git and stay on the Gemini free tier. The opt-in path sends the question, schema and classification instructions to Gemini's gemini-3.5-flash-lite. No order rows, conversation history or dashboard results are included. Do not enter personal data. The model can propose only an approved intent. The user must confirm it before querying. Model requests are separated by 10 seconds per session with a 220-character input limit, output cap and timeout. The shared guard limits each running app process to 8 calls per minute, 60 per hour and 90 per rolling day. It resets on restart. Gemini quotas apply across deployments. Test with python test_assistant.py.

The model adapter was tested with simulated responses, including invalid metrics, extra fields and attempted SQL injection. No live API key was used. The public dashboard's tested path is the local interpreter. It handles a limited vocabulary and each question stands alone.

## Judgment in model selection

The earlier seasonal benchmark was the best of three weekday averages. We tested four additional models using the same time-ordered folds. Damped Holt won both horizons. Selection and evaluation share a short history, so the reported error cannot guarantee future accuracy. A language model did not estimate demand.

## Live Gemini reliability

In an earlier two-question run, the model's Hyderabad daytime refund interpretation failed local validation. SQL was skipped. A second run passed. That failure led us to constrain the six fields at generation time and to retain independent validation. A schema can enforce valid field values while still allowing the wrong city or week. Users review the plan before running a chat query.

The [six-question live report](results/gemini-live.json) records the model's proposed filters and the app's SQL outputs. The prompts go directly to Gemini. Expected filters and numerical answers stay in the application. All six proposals matched on the first attempt in this run. Reproduce the independent check with `python audit_live.py results/gemini-live.json` after fetching the raw files. This small fixed suite does not estimate accuracy on all questions.

The app counts every attempt against the same worker budget. It waits one second and retries once for timeouts, malformed JSON, invalid plan structure or HTTP 500, 502, 503 and 504. It stops for quota or authentication errors and explicit unsupported requests. A valid but incorrect plan fails the benchmark without a retry. Retry paths were tested with simulated failures.

A separate chat check asked “During the seventh week in Gurugram, what was the mean rupee value of a daytime basket?” After approval, the dashboard showed ₹588.04 for Day, both arms, week 7. The raw audit found ₹1,875,262.63 across 3,189 deliveries, or ₹588.040963. This manual chat check is separate from the six-question JSON export.

## Competition Edition · expanded evaluation

The broader [30-prompt evaluation](results/live/README.md) exposed errors missed by the original six questions. The model sometimes defaulted to all weeks or all cities for specific requests. We added independent scope checks, time hints and a full-pilot wording rule. The four failed cases passed a targeted retest, including a local rejection for Delhi. The initial 26/30 result remains the broader measurement. In ordinary chat there is no answer key, so plan review remains essential.
