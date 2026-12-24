# Presenting Night Owl

## A 60-second opening

“Night delivery lost ₹6.32 lakh over eight weeks. We should restore the ₹25 fee and test a smaller footprint before expanding. The average night order earned ₹48.71 before store costs but had to cover ₹70.23. Gurugram and Hyderabad generated 84% of the loss. Bengaluru was just ₹1.77 short per order. Free delivery raised volume, but the average user generated ₹12.48 less night contribution, and by the final week the lift had disappeared within sampling error. I would give Bengaluru a paid pilot, keep a pricing holdout and test fewer simultaneous shifts in the two most expensive markets.”

## Walkthrough

**What changed the data most?** Start with clocks. Only UTC timestamps get 330 minutes. Using the original clock would change the classification of 17,710 raw rows. The retained count depends on which equivalent duplicate is kept. App-first yields 15,484 changes and file-first yields 15,602. Both yield the same local orders. Deduplicate on full IDs before removing the refund suffix. Otherwise a purchase and its reversal can collapse into one row.

**Why trust the store city?** It identifies the facility incurring the operating cost. A customer may shop outside their home city. Use customer location only to check randomisation balance. The 95,260 corrections on retained deliveries are part of those deliveries. They do not reduce row counts.

**What exactly is margin?** Merchandise margin equals 22% of discounted goods. Add actual fees once. Subtract rider cost by local placement hour, ₹7 packaging and allocated night shifts. Refunds reduce net GMV. The explicit cost formula does not mention refunds, so we show the effect of reversing goods margin separately. No supplied daytime rent or central overhead is invented. Contribution is distinct from net company profit.

**What if a store gets no orders?** Create all expected store dates first. An idle row keeps the entire shift expense and a null order ID. Divide by delivered IDs. All 896 shifts had activity here. At observed utilisation the business would need roughly 47.2 orders per store-night to cover the shift against 32.7 observed, at constant mix.

**Could the experiment be wrong?** The split, pre-period checks and fee compliance look sound. Unmeasured differences, spillovers through common riders, and a short follow-up still matter. We compare all assigned customers. A buyer-only comparison can change when the waiver attracts different buyers. Repeated orders from one person are correlated. User-level aggregation and ratio linearisation preserve that dependence. Customer-level effects assume independence between users. Secondary outcomes have unadjusted intervals, so the isolated all-hours p-value warrants caution.

**Why is 85.72% repeat insufficient?** Two purchases can happen on the same night. Cohort returns measure activity in later weeks. Neither statistic shows that people keep ordering when a subsidy ends. Night adopters also select themselves. Use a withdrawal experiment to test durability.

**How would you run the next pilot?** Within city and prior fee group, randomly assign eligible users to fee restoration or continued waiver. Keep assignment stable and observe a full follow-up after the offer ends. For operations, randomise matched service areas or switch coverage on comparable weekday blocks to limit spillovers. Record unmet demand, order rerouting, on-time delivery, refunds, actual avoided shift cost and all-hour contribution. Do not change fees and coverage together without a planned factorial design. Predefine sample size, non-inferiority limits and stopping rules using business tolerances before launch. Four weeks is an operational review date. Extend the experiment if uncertainty remains material.

**How much is recoverable?** The control user earned ₹40.29844 before shifts. Projecting that to 42,000 assignments and subtracting ₹20,60,800 implies a loss of ₹3,68,266. The difference from the observed loss is ₹2,63,248. Reweighting preserves the lower order frequency observed under a fee. A new rollout would still need to test customer response and shared capacity.

**How did you choose the forecast?** Damped Holt beat six alternatives on both the four-week holdout and the pooled weekly tests. It projects 14,039 orders. The original weekly baseline projected 14,152. The business recommendation survives either forecast. There are too few weekly cycles for well-calibrated long-range uncertainty.

**Where did AI help and fail?** AI drafted the SQL, statistical tests, application and report. Its literal order-ID join initially found zero refunds. Inspecting IDs revealed the -R suffix and recovered 10,005 links. Its first exact-row deduplication missed differing city and clock encodings. Independent first-seen deduplication and pandas calculations reproduced the corrected totals. These checks are programmatic, not an external human audit.

**How can a judge audit the assistant?** Expand the values and SQL under a response. The public version uses validated local interpretation. Check the displayed city, period, week, arm and denominator. Try a negative-margin ranking, a daytime count and an unsupported request. The optional model can propose a query plan when configured. See [AI judgment](AI_JUDGMENT.md) for the failure cases and controls.

## Competition walkthrough · three minutes

1. **0–35 seconds · Overview.** Follow the waterfall from ₹104.52 goods margin to −₹21.52. In the city comparison, explain why Bengaluru alone warrants a paid trial and why the purple dots are scenarios.
2. **35–65 seconds · Evidence & SQL.** Open the cleaning audit. Explain why 102,224 raw UTC rows do not imply that many changed bands. Show the order-ID suffix check and the store-night calendar.
3. **65–100 seconds · Fee experiment.** Start with all 42,000 assignments. Explain the difference between increased frequency and uncertain conversion. Show the weekly lift and all-hours multiplicity result. Explain why the launch itself has no randomised counterfactual.
4. **100–130 seconds · Customer habits and forecast.** Compare repeat buyers with buyers active in four different weeks. Show the exact-match sensitivity and the short history behind the forecast. Switch the planning area to Bengaluru, then the network.
5. **130–165 seconds · Ask the data.** Demonstrate one local question and one unfamiliar phrasing. Check city, arm and week before approval. Inspect the SQL. Use the saved benchmark if the provider is unavailable. Explain why a well-formed plan can still pick the wrong week.
6. **165–180 seconds · Close.** Request approval for a costed 28-night test, subject to power analysis. Avoid expanding on an inconclusive result.

### Questions a judge may ask

**Why is the 28-night fee scenario different from halving the eight-week figure?** The eight-week projection scales historical paid behaviour. The next-period scenario first forecasts total demand, then applies the ratio of control orders per user to pooled orders per user and the control unit margin.

**Why choose two points for delivery performance?** It is a proposed maximum deterioration, subject to operations approval. Set it before launch. A lower bound equal to or below −2 points fails the proposed gate.

**Can we promise a 28-night result?** No. Power depends on order volatility, store-level correlation and the smallest worthwhile effect. Confirm power ahead of launch and set a fixed analysis date. An interval spanning the decision boundary is inconclusive.
