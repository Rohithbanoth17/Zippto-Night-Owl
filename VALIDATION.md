# Release checks

Use Python 3.12 and the commands in [README](README.md). The raw ZIP is pinned by digest. Only derived aggregates are published. The baseline release remains available under tag v1.0.

## Data and product tests

| Evidence | What it checks |
|---|---|
| build.py and clean.sql | Assignment uniqueness, delivered count, refund links, 896 shifts, store expense and source-clock corrections |
| verify.py | Independent first-seen deduplication, all 2,349 populated aggregate combinations, group metrics, city/hour economics, policy estimates, cohort counts, baseline model errors and fees |
| test_v2.py | Answer values, rejected requests, model schema boundary, scenario endpoints, signed bridge, matching balance, segment reconciliation and independent damped Holt state updates |
| smoke.py | All eight Streamlit pages, filter sequence, idle selection, arm selection, price scenario and chat regressions |
| report.py | Rendered page clearance for the memo and report. Check typography again after changing fonts or browser versions |

## Methods and limits

- Resample 2,000 times within arms, selecting complete user records with replacement. The paired ratio is minus the free-minus-control variable night CM difference divided by the order difference in each draw. The denominator stayed positive in this run. Intervals are percentile limits.
- CUPED uses the pooled slope on centered pre-period orders. This is a precision check. The decision metric remains unadjusted night variable contribution per assigned user. For AOV, resample totals together. The denominator is delivered night orders.
- Bonferroni uses six tests. The arm-specific standard errors for means imply approximate 80% power thresholds of (1.96 + 0.84) × SE at two-sided 5%. This is retrospective sensitivity. For home-city treatment heterogeneity, compare four independent city effects using the inverse-variance Q statistic against chi-square with three degrees of freedom.
- Match on pre-launch covariates within city, with replacement, using Euclidean distances on standardised variables. Prior AOV is zero for inactive users. The result is descriptive. Reused peers preclude treating the matched rows as independent. The four-week threshold means four distinct active weeks, regardless of spacing.
- Use four weekly origins at the ends of weeks 4–7 and one 28-day holdout after week 4. Compare one-, two- and four-week weekday means, linear weekday trend, ridge trend (penalty 12 on weekly slope), Holt and damped Holt. Initialise level at the first observation, slope zero, smoothing weights 0.25 and 0.08 and damping 0.9 or 1. Errors are predicted minus actual. The new daily series is forecast.csv. benchmark.csv preserves the original final-week repetition.
- Draw 20,000 four-week paths by independently sampling whole weekly error blocks from the four short tests and subtracting their totals from predicted weekly demand. This may understate long-horizon uncertainty. It cannot account for structural breaks. The range is illustrative.
- The simulator allocates each projected paid city's orders and variable contribution across stores in proportion to their observed shares. Shift savings use the adjustable avoidable fraction. Demand retained is assumed to earn the displaced store's variable margin. The partial waiver blends randomised arm outcomes. The targeted case weights user means by pre-launch activity status. No optimisation of routes or causal estimate of closing stores is claimed.
- Only the current data have no idle shifts. Keep the idle ledger row in overall or city cost totals if new data contain them. There is no observed arm or hour for an idle shift. New inputs require reviewing allocation policy, editorial copy, projections and tests.
