import pandas as pd, html, shutil
from playwright.sync_api import sync_playwright


def data(n):
    return pd.read_csv("results/" + n + ".csv")


def tab(d):
    return d.to_html(index=False, border=0)


pages = []


def page(section, title, lead, body):
    i = len(pages) + 1
    pages.append(
        f"<article><header>ZIPPTO　 /　 NIGHT OWL　2.1 <span>{section.upper()}</span></header><h1>{title}</h1><aside>{lead}</aside>{body}<footer>Finance & Growth　 /　 28 Sep – 22 Nov 2026　 /　 INR · IST<span>{i:02d}　 /　 PILOT REVIEW</span></footer></article>"
    )


def cards(*pairs):
    return (
        "<div>"
        + "".join(f"<section><strong>{n}</strong>{t}</section>" for n, t in pairs)
        + "</div>"
    )


page(
    "CFO decision memo",
    "Restore the ₹25 fee. Start with Bengaluru.",
    "Approve a 28-night pricing test and freeze expansion. At the same staffing level, scaling control behaviour could recover ₹2.63 lakh over eight weeks. That still leaves a ₹3.68 lakh loss.",
    cards(
        ("−₹6.32L", "Night contribution"),
        ("−₹21.52", "Per night order"),
        ("+₹97.17", "Per day order"),
    )
    + """
<h2>01　The stores need more orders to cover their shifts</h2>
Each of 29,343 night deliveries earned ₹48.71 before store costs. Staffing and operating 16 stores for 56 nights cost ₹20.61 lakh, or ₹70.23 per order. Only one store covered its night cost. Its surplus was ₹637.
<h2>02　The waiver bought volume at a loss</h2>
Free delivery lifted orders per assigned user by 14.855% but reduced night contribution by ₹12.48 per user before fixed costs (95% interval for the loss ₹10.80–₹14.16). The order advantage faded to almost zero in week eight.
<h2>03　Two markets account for 84% of the loss</h2>
Hyderabad lost the most per order. Gurugram lost the most in total. Reweighting paid users to the whole pilot suggests Bengaluru could cover store costs. Mumbai remains uncertain. The other two markets still lose money even under paid delivery.
<h2>Mandate for the next 28 nights</h2>
<b>Pricing</b>　Retain a randomised holdout during fee restoration. Track contribution across all hours and whether prior free users return.<br>
<b>Operations</b>　Test fewer shifts in Hyderabad and Gurugram. Measure avoidable costs, lost orders and delays.<br>
<b>Finance</b>　At day 28, require paid shifts to cover costs. Proposed lower 95% bounds must exceed ₹0 for the all-hours contribution gain per assigned user and −2 points for the on-time change. Hold if inconclusive.
<p class="note">Risks　 Eight weeks cannot establish durable habits. The fee test cannot tell us what would happen without night service. Restoring fees could change customer mix, rider utilisation and daytime demand.</p>""",
)
e = data("economics")
page(
    "Operating model",
    "The ₹70.23 cost of opening overnight",
    "All four cities earn positive contribution on the average order before store costs. Low order density puts the same ₹2,300 shift out of reach in two cities.",
    """
<h2>From basket to contribution per order · ₹</h2>
Use the cost sheet formula. Take 22% of GMV after merchandise discounts, add the delivery fee actually collected, then deduct the hourly rider rate, ₹7 packaging and the store allocation. Daytime has no incremental store charge in this model.
"""
    + tab(
        e[
            [
                "city",
                "band",
                "basket",
                "discount",
                "fee",
                "revenue",
                "rider",
                "overhead",
                "cm",
            ]
        ].round(2)
    )
    + """
<p>For nights, ₹475.08 less ₹10.84 in discounts yields ₹102.13 of goods margin. Add ₹11.58 in fees to get ₹113.71. Subtract ₹58 for the rider and ₹7 for packaging to reach ₹48.71 before stores.</p>
<h2>Orders per store per night</h2>"""
    + tab(
        pd.DataFrame(
            [
                {
                    "Market": r.city,
                    "Actual": round(r.orders / 224, 1),
                    "Break-even": round(2300 / (r.cm + r.overhead), 1),
                    "Total CM (₹)": f"{r.contribution:,.0f}",
                }
                for r in e[e.band == "Night"].itertuples()
            ]
        )
    )
    + """
<p>Each market has four enabled stores. Break-even divides ₹2,300 by local mean contribution before store costs. It assumes stable basket, fee and rider mix. Hourly and store-level results accompany this report.</p>
<p class="note">Refund treatment　 Refunds reduce net GMV. The specified revenue formula uses gross GMV less discount. If refunded goods also reverse 22% of their value, night CM falls to −₹24.36 and day CM to ₹94.88. Neither sign changes.</p>""",
)
t = data("experiment")


def tests(x):
    x = x.copy()
    x["Metric"] = x.Metric.replace(
        {
            "converted": "Night conversion",
            "n": "Orders / assigned",
            "profit": "Night CM / user",
            "total_cm": "All CM / user",
            "daytime": "Day orders / user",
            "pre": "Pre orders",
            "spend": "Pre GMV",
            "Late minus early / week": "Late − early",
        }
    )
    x.p = x.p.map(lambda p: "<0.0001" if p < 0.0001 else f"{p:.4f}")
    return tab(x.round(5))


page(
    "Experiment",
    "The waiver changed frequency more than conversion",
    "15,754 deliveries among 21,098 free users versus 13,589 among 20,902 controls. The decision metric is night contribution per assigned user, including zero-order users.",
    """
<h2>What randomisation supports</h2>
The split is consistent with 50:50 (χ² p = 0.339). City mix is balanced on this check (p = 0.492). Pre-launch orders and spending show no clear differences. Every delivered night fee matched assignment, ₹0 or ₹25. These checks reduce concern about implementation errors.
<h2>Free minus control · 95% confidence limits</h2>"""
    + tests(t.iloc[:10])
    + """
<p>Conversion rose 0.35 percentage points, with an interval spanning −0.43 to +1.14 points. Among buyers, frequency increased by 0.40 orders. Buyer composition can change with treatment, so use assigned-user results for the decision. The AOV change is compatible with a small decline or rise.</p>
<h2>Why exclude shared store costs here?</h2>
Opening the same stores costs the same for either fee policy. Allocating that cost to groups by order count would charge the higher-volume group more for the same shifts. The finance view includes the full cost.
<p class="note">Method　 Two-sided normal tests on independent users. For ratio metrics, estimate variance from each user's (numerator − ratio × denominator) / mean denominator. Combine arm variances divided by arm size. Intervals are nominal. Secondary comparisons are exploratory and the metric choice was retrospective.</p>""",
)
page(
    "Customer behaviour",
    "The early lift faded. Habit remains unproven.",
    "The free group ordered 0.029 more times per assigned user in week one. By week eight the difference was −0.000024, statistically indistinguishable from zero.",
    """
<h2>Weekly night orders per assigned user</h2>"""
    + tests(t.iloc[10:])
    + """
<p>For each user, subtract average weekly orders in weeks 1–4 from weeks 5–8. Comparing that change across groups preserves within-user dependence. The gap shrank by 0.01192 orders per week (p &lt; 0.0001). A novelty effect is plausible. The data cannot isolate its mechanism.</p>
<h2>Repeat depends on the observation window</h2>
Of 8,968 night buyers, 7,687 placed at least two night orders. This 85.72% figure includes same-week repeats. Of 3,191 first-week buyers, 1,015 returned in week eight (31.8%). Later cohorts have fewer opportunities to return.
<h2>Do night users order more during the day?</h2>
Night buyers moved from 3.454 to 3.439 daytime orders per person across equal eight-week windows. The other 33,032 customers moved from 3.399 to 3.437. Their post-launch averages differ by just 0.002. Adoption is self-selected.
<p class="note">The waiver's estimated daytime effect was +0.033 orders per user (95% CI −0.026 to +0.091). All cities launched together. To test whether night service displaces day demand, randomise access or coverage in a future rollout.</p>""",
)
page(
    "Planning",
    "Paid delivery could rescue Bengaluru",
    "The control group gives a more useful pricing scenario than adding ₹25 to every free order. It reflects how often people actually ordered when they paid.",
    """
<h2>Estimated eight-week contribution at ₹25 · ₹</h2>"""
    + tab(data("policy").round(0).astype({"Paid CM": int, "Low": int, "High": int}))
    + """
<p>For each city, include zeroes for all control users with no orders there. Multiply mean variable contribution by 42,000 and deduct ₹515,200. Limits use ±1.96 standard errors of the user mean, scaled to the full population. They capture sampling uncertainty only. This scenario assumes no spillovers, capacity changes or lasting effects of earlier free delivery.</p>
<h2>Four weeks at the current mix · 23 Nov – 20 Dec</h2>"""
    + cards(
        ("14,039", "Orders expected"),
        ("21,154", "Orders to break even"),
        ("−₹3.47L", "Projected CM"),
    )
    + """
Damped Holt projects 14,039 orders at the current mix. At ₹48.71 per order before fixed costs and ₹10.304 lakh in shifts, even 10% higher demand would leave a loss of about ₹3.12 lakh. Demand would need to rise about 51% to cover shifts.
<h2>Validation against unseen dates</h2>
At the end of week four, forecast 28 days using seven candidates. Damped Holt had 3.32% weighted absolute error versus 4.09% for repeating the last week. It also had the lowest error across four rolling seven-day tests (3.40%). The validation appendix gives the full comparison.
<p class="note">One long holdout was used to choose the method. Its score may be optimistic. There is too little history for reliable prediction intervals, holiday effects or extrapolation after a policy change. Refresh weekly.</p>""",
)
page(
    "Quality & AI judgement",
    "Every order has one local clock",
    "A second calculation in pandas reproduced the SQL economics, customer-level statistics and all 2,349 populated dashboard selections.",
    """
<h2>Row reconciliation · 3 Aug – 22 Nov 2026</h2>
<table><tr><th>Step</th><th>Before</th><th>Removed</th><th>After</th></tr>
<tr><td>Keep one row per full ID</td><td>340,249</td><td>3,702</td><td>336,547</td></tr>
<tr><td>Exclude tests (870 delivered, 30 cancelled)</td><td>336,547</td><td>900</td><td>335,647</td></tr>
<tr><td>Move refunds to order attributes</td><td>335,647</td><td>10,005</td><td>325,642</td></tr>
<tr><td>Exclude remaining cancellations</td><td>325,642</td><td>8,661</td><td>316,981</td></tr>
<tr><td>Launch window only</td><td>316,981</td><td>143,255</td><td>173,726</td></tr></table>
<p><b>Identity.</b> 3,579 duplicate purchase rows and 123 repeated refund rows. After standardising clocks and ignoring city/source labels, duplicates agree. Prefer app then city alphabetically. There were 917 raw test flags before deduplication.</p>
<p><b>Time.</b> Add 330 minutes to 102,224 raw Z timestamps. Leave local app time unchanged. 17,710 raw rows switch bands, including 15,484 in the retained delivered set. Night is [00:00, 04:00) IST. Use placement time, including for refunds.</p>
<p><b>City.</b> 102,359 raw spellings differ from store master, 101,255 after deduplication and 95,260 among clean deliveries. Replace via store ID. No row loss or remaining noncanonical labels.</p>
<p><b>Costs.</b> Cross 16 enabled stores with 56 dates, then attach orders. All 896 store-nights had orders. Retain empty shifts with the entire ₹2,300 cost if encountered. No missing rider matches, missing timeliness, excessive refunds or invalid delivered discounts found.</p>
<h2>Where AI was wrong</h2>
AI assisted with SQL, test design and the dashboard. Its first direct refund join returned zero matches. Inspecting the IDs exposed the −R suffix. After deduplication, stripping that suffix linked all 10,005 refunds. Exact-row deduplication also missed repeated IDs with differing clock formats. A second implementation retained first-seen rows and reproduced both margin totals.
<p class="note">Sources　 Zippto v1.1 orders, customers, assignments, stores, riders, hourly rates and cost sheet. SQL and generated tables accompany the report. Research references are in README.md.</p>""",
)
page(
    "Unit economics",
    "Store costs explain most of the gap",
    "The night order earns ₹118.70 less contribution than its daytime counterpart. Allocating night shifts explains ₹70.23 of that difference.",
    """
<h2>Price and cost bridge · night minus day per order</h2>
<table><tr><th>Driver</th><th>Impact</th></tr>
<tr><td>Smaller baskets at 22% margin</td><td>−₹22.05</td></tr>
<tr><td>Lower discounts</td><td>+₹0.20</td></tr>
<tr><td>Lower average delivery fee</td><td>−₹3.42</td></tr>
<tr><td>Higher rider costs</td><td>−₹23.19</td></tr>
<tr><td>Unchanged packaging</td><td>₹0.00</td></tr>
<tr><td>Additional shifts</td><td>−₹70.23</td></tr></table>
<p>Rounded rows can differ by a paisa. The ₹2.63 lakh recovery estimate uses the unrounded paid scenario across all four cities. Current losses of ₹6,31,513 would shrink to ₹3,68,266. The remaining gap makes an operating test necessary.</p>
<h2>Choices for the next pilot</h2>
<b>Pricing</b>　Hold service areas constant and randomly retain a fee waiver within prior treatment groups. Compare total contribution per assigned user, repeat and daytime purchases. A targeted alternative offers the waiver only to people with no pre-launch purchases. This policy is exploratory.<p>
<b>Coverage</b>　Test fewer open stores on comparable nights using matched delivery areas. Measure orders turned away, delivery delays and expenses actually avoided. Rerouted orders may cost more. The simulator lets a manager change both retention and avoidable cost.</p>
<b>Decision</b>　Require positive shift contribution before expanding. If variable contribution is positive and achievable demand covers the gap, optimise. Consolidate only after measured savings exceed lost contribution. End the trial in persistently unviable areas.
<p class="note">The policy comparison replays 56 nights to keep cost exposure constant. The demand forecast covers the next 28 nights. The two horizons are deliberately separate.</p>""",
)
page(
    "Inference checks",
    "An extra order cost ₹129 in contribution",
    "Divide lost variable contribution per assigned user by extra orders per assigned user. Resampling those differences together gives a 95% interval of ₹87–₹203 per incremental order.",
    """
<h2>Robustness to customer resampling</h2>"""
    + tab(
        data("robust")
        .iloc[:, :6]
        .rename(
            columns={"Boot_low": "Low", "Boot_high": "High", "Adjusted_SE": "Adj. SE"}
        )
        .round(4)
        .astype(object)
        .fillna("—")
    )
    + """
<p>Resample entire customers separately within arms 2,000 times. Low and High are percentile limits. CUPED subtracts the centred pre-period order count multiplied by its pooled regression coefficient. This barely changes the night contribution result. AOV uses arm totals in each draw.</p>
<h2>How much can the experiment detect?</h2>
At 80% power and two-sided 5% significance, the observed standard errors imply approximate detectable changes of 0.042 orders, 1.12 conversion points and ₹2.40 in night CM per assigned user. Small conversion effects remain possible.
<p>Across six comparisons, Bonferroni adjustment leaves the order and night contribution findings clear. The all-hour contribution result moves from p = 0.020 to 0.122. Do not claim a conclusive all-hour loss.</p>
<h2>Where did the incentive work?</h2>"""
    + tab(data("heterogeneity").round(2))
    + """
<p>These are changes in variable night contribution per assigned user by home city. The inverse-variance test for differences across the four estimates gives p = 0.604. Market-specific operating decisions reflect cost and demand differences.</p>""",
)
page(
    "Habits and validation",
    "A repeat order is a low threshold",
    "85.72% bought twice, but just 25.40% of buyers were active in four or more weeks. Later entrants have fewer chances to qualify.",
    """
<h2>Night buyer activity · percentage of buyers</h2>"""
    + tab(data("depth").round(2))
    + """
<p>Of 2,278 buyers active in at least four weeks, 1,686 had negative allocated night contribution. This describes current costs. Losing buyers would leave the same shifts open.</p>
<h2>Comparable daytime customers</h2>"""
    + tab(data("matched").round(4))
    + """
<p>Within city, match on standardised prior orders, GMV, tenure and AOV (zero if inactive). Matching with replacement used 7,436 peers. Balance gaps fell below 0.002 SD. The −0.063 difference in changes remains descriptive.</p>
<h2>Forecast error · 28-day horizon</h2>"""
    + tab(data("models").query("Horizon==28").sort_values("WAPE").round(3))
    + """
<p>Daily errors use forecast minus actual. WAPE is total absolute error as a percentage of actual volume. Resampling four weekly error blocks over 20,000 scenarios gives a middle 90% range of 13,865–14,337 orders. This small sample cannot calibrate a predictive interval.</p>""",
)
page("Decision tests","Can higher demand rescue the network?",
"Even 10% more orders would leave a ₹2.78 lakh loss over 28 nights at current margins. Restoring fees projects a smaller loss despite lower volume.",
"<h2>Network · next 28 nights, all 16 stores open</h2>"+tab(data("stress").query("City=='Network'").drop(columns="City").round(0))+
"""<p>Current mix preserves observed variable contribution per order. Paid demand scales forecast orders by control orders per user divided by pooled orders per user. Paid margins use the control arm. Shortfall (Gap) is break-even less projected volume.</p>
<h2>Paid scenario · contribution in rupees</h2>"""+tab(data("stress").query("City!='Network' and Scenario=='Restore fee'").drop(columns="Scenario").round(0))+
"""<p>City shares begin at observed volumes. Each share is then adjusted for city-specific control demand using all assigned users. Negative gaps indicate spare volume above break-even. The fee scenario assumes no lasting effect of the previous waiver.</p>
<h2>How reliable is the forecast?</h2>"""+tab(data("calibration").round(1))+
"""<p>Rolling weekly forecasts start after 14 days. The illustrative 80% band uses the ceiling of 0.8 × (n + 1) as the rank among n previous absolute weekly errors. Two checks give little evidence about future coverage. Only one independent 28-day block was available for model comparison.</p>""")
page("Customer sensitivity","Daytime demand shows little spillover",
"Night adopters placed slightly fewer additional daytime orders than comparable non-adopters across all four matching definitions.",
"<h2>Post-launch change relative to the eight weeks before launch</h2>"+tab(data("sensitivity").round(4))+
"""<p>Compare buyers and non-buyers in the same city, adding exact prior order counts, experiment arm and 60-day tenure bands. Weight each retained stratum by its number of night adopters. Coverage is the percentage of adopters with a comparison group.</p>
<p>DayGap measures the difference in changes in daytime orders per user. PreGap repeats that comparison between the two halves of the pre-period. Small placebo gaps are reassuring but cannot rule out changes in preferences or other unobserved differences.</p>
<h2>Design the next trial before restoring fees</h2>
<p>Within Bengaluru, randomise fee restoration within prior assignment and keep a concurrent holdout. Track total contribution across every assigned user, including inactive accounts. Agree the smallest useful effect and power the test before launch.</p>
<p>Run the consolidation test separately. Randomise comparable store-night blocks, measure nearby store demand and attribute only avoidable expenses to closure. Use uncertainty estimates at the randomisation level.</p>
<p class="note">Proposed approval rule　Require paid shifts to break even. Require lower 95% bounds above zero for all-hours contribution improvement and above −2 percentage points for on-time change. The tolerance is a management proposal. Hold expansion if any condition is inconclusive.</p>""")
for lo, hi in [(0, 6), (6, 12)]:
    rows = ""
    for r in data("answers").iloc[lo:hi].itertuples():
        rows += f"<h3>{r.Q:02d}　{r.Measure}</h3><b>{r.Answer}</b><pre>{html.escape(r.SQL)}</pre>"
    page(
        "SQL appendix",
        "Answer table　" + str(lo + 1) + "–" + str(hi),
        "Run clean.sql first in DuckDB. Amounts are rupees. Q12 reports free rate, control rate and percentage lift in that order.",
        rows,
    )
css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;font:14px/1.48 Arial,sans-serif;color:#232945}article{width:210mm;height:296mm;padding:15mm 16mm;position:relative;break-after:page}header,footer{font:bold 11px Arial;letter-spacing:1.3px;color:#5844bd;border-bottom:1px solid #dddcef;padding-bottom:13px}span{float:right}footer{position:absolute;bottom:10mm;left:16mm;right:16mm;border:0;border-top:1px solid #dddcef;padding:12px 0 0;color:#555b73;letter-spacing:.4px}h1{font:bold 35px/1.07 Arial;letter-spacing:-1.2px;margin:22px 0 15px}aside{background:#202044;color:white;font-size:16px;padding:17px 20px;border-radius:9px;margin-bottom:18px}div{display:flex;gap:10px;margin:16px 0}section{flex:1;padding:14px;background:#f1f0fc;border-radius:8px;font-size:12px}strong{display:block;color:#503ec0;font-size:24px}h2{font-size:18px;letter-spacing:-.4px;margin:21px 0 6px}p{margin:11px 0}table{border-collapse:collapse;width:100%;font:12px Arial;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:6px 3px;border-bottom:1px solid #dddfea}th{background:#eeedfa}td:first-child,th:first-child{text-align:left} .note{border-left:3px solid #6556c9;padding:8px 14px;background:#f6f6fb;font-size:13px}pre{white-space:pre-wrap;font:12px/1.3 monospace;background:#f1f3fa;padding:9px;margin:5px 0}h3{color:#5443bc;margin:15px 0 2px;font-size:15px}"""
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=shutil.which("chromium") or None, args=["--no-sandbox"]
    )
    for name, content in [("CFO memo", pages[:1]), ("Research report", pages)]:
        doc = b.new_page()
        doc.set_content("<style>" + css + "</style>" + "".join(content))
        doc.emulate_media(media="print")
        gap = doc.locator("article").evaluate_all(
            'articles=>articles.map(a=>a.querySelector("footer").getBoundingClientRect().top-a.querySelector("footer").previousElementSibling.getBoundingClientRect().bottom)'
        )
        print(name, gap)
        assert min(gap) > 5
        doc.pdf(path=name + ".pdf", prefer_css_page_size=True, print_background=True)
