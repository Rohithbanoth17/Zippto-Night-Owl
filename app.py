from pathlib import Path
import re
import streamlit as st
import pandas as pd
import altair as alt

st.set_page_config(page_title="Night Owl · Zippto", page_icon="🌘", layout="wide")
st.html(
    """<style>.block-container{padding-top:3.8rem;max-width:1500px}h1,h2,h3{letter-spacing:-.035em} [data-testid=stMetric]{background:white;border:1px solid #e1e4ef;border-radius:14px;padding:14px} [data-testid=stMetricValue]{font-size:1.55rem;font-weight:650;letter-spacing:-.035em}
.hero{background:radial-gradient(circle at 94% 145%,#7367e2 0 15%,#433b95 15% 25%,transparent 25%),linear-gradient(105deg,#151934,#292557);color:white;padding:25px 30px;border-radius:18px;margin-bottom:8px}.hero b{font-size:clamp(22px,2.2vw,34px);letter-spacing:-.04em;display:block;margin:8px 0}.hero div{max-width:78%;line-height:1.5}.hero small,.brand{color:#bdb6ff;font-weight:700;letter-spacing:2px;font-size:11px}.brand{color:#5844C5;font-size:14px}</style>"""
)


@st.cache_data
def read(s):
    return pd.read_csv("results/" + s + ".csv")


d = read("dashboard")
d["aov"] = d.gmv / d.orders
d["unit"] = d.cm / d.orders
d["net"] = d.gmv - d.refunds
stores = read("stores")
cities = sorted(stores.city.unique())


def select(loc="All", band="Night", arm="All", week=0):
    return d[
        (d["loc"] == loc) & (d.period == band) & (d.variant == arm) & (d.w == week)
    ]


def hero(tag, title, body):
    st.html(
        f'<section class="hero"><small>{tag}</small><div><b>{title}</b>{body}</div></section>'
    )


def metrics(pairs):
    for col, (name, val) in zip(st.columns(len(pairs)), pairs):
        col.metric(name, val)


def table(f):
    st.dataframe(f, hide_index=True, width="stretch")


def money(v):
    return f"₹{v:,.2f}"


def line(df, x, y):
    ch = (
        alt.Chart(df)
        .mark_line(point=True, color="#5947ca", strokeWidth=3)
        .encode(
            x=alt.X(x + ":O", axis=alt.Axis(labelAngle=0)),
            y=alt.Y(y + ":Q", scale=alt.Scale(zero=False)),
            tooltip=[x, alt.Tooltip(y + ":Q", format=",.3f")],
        )
    )
    st.altair_chart(ch.properties(height=235), width="stretch")


def bars(df, x, y):
    ch = (
        alt.Chart(df)
        .mark_bar(cornerRadius=4, size=19)
        .encode(
            y=alt.Y(x + ":N", sort="-x", title=None),
            x=alt.X(y + ":Q"),
            color=alt.condition(
                alt.datum[y] < 0, alt.value("#C45440"), alt.value("#198575")
            ),
            tooltip=[x, alt.Tooltip(y + ":Q", format=",.2f")],
        )
    )
    st.altair_chart(ch.properties(height=max(210, len(df) * 29)), width="stretch")


with st.sidebar:
    st.html('<div class="brand">◐　ZIPPTO　 /　 NIGHT OWL</div>')
    st.caption("FINANCE & GROWTH　 /　 PILOT 01")
    pages = [
        "Overview",
        "Explore orders",
        "Store economics",
        "Fee experiment",
        "Customer habits",
        "Forecast & simulator",
        "Ask the data",
        "Evidence & SQL",
    ]
    page = st.radio("Workspace", pages)
    st.divider()
    st.caption(
        "28 Sep – 22 Nov 2026 · IST\n\nNight runs from midnight to 04:00, excluding 04:00. All amounts in INR."
    )
    for f in ["CFO memo", "Research report"]:
        path = Path(f + ".pdf")
        if path.exists():
            st.download_button(
                f, path.read_bytes(), path.name, "application/pdf", width="stretch"
            )
base = select().iloc[0]
if page == pages[0]:
    hero(
        "01　 /　 EXECUTIVE BRIEF",
        "Keep the strongest stores. End the blanket waiver.",
        "Nights earned ₹48.71 per order before store costs. Each order had to cover ₹70.23. Test paid delivery in Bengaluru first.",
    )
    metrics(
        [
            ("Night contribution", "−₹6.32 lakh"),
            ("Night orders", "29,343"),
            ("Night CM / order", "−₹21.52"),
            ("Day CM / order", "+₹97.17"),
        ]
    )
    a, b = st.columns(2)
    with a:
        st.subheader("Where losses concentrate")
        bars(
            read("economics")
            .query("band=='Night'")
            .rename(columns={"contribution": "Contribution (₹)"}),
            "city",
            "Contribution (₹)",
        )
        st.caption(
            "Gurugram and Hyderabad account for 84% of losses. Test fewer open stores before committing to closures."
        )
    with b:
        st.subheader("The waiver loses its pull")
        w = read("experiment").iloc[10:18].copy()
        line(
            pd.DataFrame(
                {"Week": range(1, 9), "Order lift (%)": 100 * w.Change / w.Control}
            ),
            "Week",
            "Order lift (%)",
        )
        st.caption(
            "Week 1 lift was 36.6%. By week 8 the groups ordered at nearly identical rates. See Fee experiment for uncertainty."
        )
    st.info(
        "Decision gate  ·  Expand only after paid nights cover store costs and a holdout confirms that total customer contribution holds up."
    )
    st.subheader("What if every customer paid ₹25?")
    st.caption(
        "Eight-week contribution in rupees. Control users scaled to 42,000 assignments with the same stores open. Bounds reflect sampling error only."
    )
    policy = read("policy")
    policy["Action"] = [
        "Pilot paid nights",
        "Test consolidation",
        "Test consolidation",
        "Retest pricing",
    ]
    table(policy.round(0))
elif page == pages[1]:
    st.title("Explore orders")
    cols = st.columns(5)
    loc = cols[0].selectbox("City", ["All"] + cities)
    band = cols[1].selectbox("Hour band", ["Night", "Day", "All"])
    week = cols[2].selectbox(
        "Week",
        list(range(9)),
        format_func=lambda x: (
            "All weeks"
            if not x
            else f"W{x} · "
            + (pd.Timestamp("2026-09-28") + pd.Timedelta(weeks=x - 1)).strftime("%d %b")
        ),
    )
    arm = cols[3].selectbox("Assignment", ["All", "control", "free_delivery"])
    ids = stores if loc == "All" else stores[stores.city == loc]
    store = cols[4].selectbox("Store", ["All"] + list(ids.store_id))
    key = loc if store == "All" else store
    z = select(key, band, arm, week)
    if z.empty:
        st.warning(
            "No delivered orders in this selection. Try another store or hour band."
        )
        st.stop()
    t = z.iloc[0]
    metrics(
        [("Orders", f"{t.orders:,.0f}"), ("GMV", money(t.gmv)), ("AOV", money(t.aov))]
    )
    metrics(
        [
            ("CM / order", money(t.unit)),
            ("Repeat buyers", f"{t.repeat_pct:.2f}%"),
            ("On time", f"{t.ontime:.2f}%"),
        ]
    )
    st.caption(
        f"Net GMV {money(t.net)}　 ·　 Contribution {money(t.cm)}　 ·　 Store cost {money(t.fixed)}. Repeat counts buyers with ≥2 orders inside these filters. Group costs follow observed order shares."
    )
    metric = st.selectbox(
        "Compare", ["orders", "unit", "gmv", "aov", "repeat_pct", "ontime", "cm"]
    )
    comp = d[(d.period == band) & (d.variant == arm)]
    a, b = st.columns(2)
    with a:
        st.subheader("Eight-week context")
        line(
            comp[(comp["loc"] == key) & (comp.w > 0)]
            .sort_values("w")
            .rename(columns={"w": "Week"}),
            "Week",
            metric,
        )
    with b:
        st.subheader("Selected period")
        targets = (
            cities
            if loc == store == "All"
            else ids.store_id if store == "All" else [store]
        )
        bars(comp[(comp.w == week) & comp["loc"].isin(targets)], "loc", metric)
    st.caption(
        "Unit = contribution per order · cm = total contribution · ontime and repeat_pct are percentages."
    )
    st.download_button("Export selection", z.to_csv(index=False), "selection.csv")
elif page == pages[2]:
    hero(
        "02　 /　 OPERATIONS",
        "One store cleared break-even.",
        "SBEN01 earned ₹637 in 56 nights. Review the cost and service impact of consolidating nearby stores.",
    )
    n = read("nights")
    city = st.selectbox("Market", cities)
    n = n[n.city == city]
    g = n.groupby("store_id")[["orders", "cm"]].sum().reset_index()
    g["Orders / night"] = g.orders / 56
    g["Break-even / night"] = 2300 * g.orders / (g.cm + 128800)
    g["Gap to break-even"] = g["Break-even / night"] - g["Orders / night"]
    bars(g.rename(columns={"cm": "Contribution (₹)"}), "store_id", "Contribution (₹)")
    table(g.round(2))
    st.caption(
        "Break-even assumes stable order mix and ₹2,300 per open night. It is undefined for nonpositive variable contribution."
    )
    sid = st.selectbox("Store detail", g.store_id)
    table(n[n.store_id == sid].round(2))
    st.subheader("Revenue and costs per order")
    st.caption(
        "22% × (basket − discount) + fee − rider − ₹7 packaging − allocated overhead. Refund sensitivity is in the report."
    )
    for f in ["economics", "hours"]:
        t = read(f)
        table(t[t.city == city].round(2))
elif page == pages[3]:
    hero(
        "03　 /　 RANDOMISED TEST",
        "More orders, less contribution.",
        "42,000 assigned users, including non-buyers. Free minus control over eight weeks. Shared fixed costs cancel when the same stores stay open.",
    )
    metrics(
        [
            ("Order lift", "+14.855%"),
            ("Conversion change", "+0.35 pp"),
            ("Night CM / user change", "−₹12.48"),
        ]
    )
    e = read("experiment")
    line(
        pd.DataFrame(
            {
                "Week": list(range(1, 9)) * 2,
                "Orders": list(e.Control[10:18]) + list(e.Free[10:18]),
                "Group": ["Control"] * 8 + ["Free"] * 8,
            }
        )
        .pivot(index="Week", columns="Group", values="Orders")
        .reset_index()
        .assign(Gap=lambda x: x.Free - x.Control),
        "Week",
        "Gap",
    )
    st.write(
        "The weekly gap in orders per assigned user fell by 0.0119 from the first four weeks to the last four (95% CI −0.0159 to −0.0079). This is consistent with novelty. Persistence after withdrawal remains unknown."
    )
    st.caption(
        "Low and High give 95% limits for Change. Conversion is a fraction. CM excludes fixed costs. Two-sided normal tests use independent users. Secondary outcomes are exploratory."
    )
    e.Metric = e.Metric.replace(
        {
            "pre": "Pre orders",
            "spend": "Pre GMV",
            "converted": "Conversion",
            "n": "Night orders",
            "profit": "Night CM",
            "total_cm": "All CM",
            "daytime": "Day orders",
        }
    )
    e.p = e.p.map(lambda v: "<0.0001" if v < 0.0001 else f"{v:.4f}")
    table(e.round(5))
    st.caption(
        "Control 20,902 · Free 21,098 · Split p = 0.339 · City balance p = 0.492 · Zero night fee mismatches. Buyers are selected after assignment."
    )
elif page == pages[4]:
    hero(
        "04　 /　 RETENTION",
        "Repeat is high. Daytime growth is unclear.",
        "7,687 of 8,968 night buyers ordered at least twice. In the first cohort, 1,015 of 3,191 returned in week eight.",
    )
    st.caption("First night week × calendar week · % of each cohort active")
    ch = read("cohorts")
    ch["Retention"] = 100 * ch.buyers / ch.groupby("cohort").buyers.transform("max")
    cells = alt.Chart(ch).encode(
        x=alt.X("wk:O", title="Week since launch", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("cohort:O", title="First night week"),
        tooltip=["cohort", "wk", "buyers", alt.Tooltip("Retention:Q", format=".1f")],
    )
    st.altair_chart(
        (
            cells.mark_rect(cornerRadius=3).encode(
                color=alt.Color(
                    "Retention:Q",
                    scale=alt.Scale(range=["#eeecff", "#42329e"]),
                    legend=None,
                )
            )
            + cells.mark_text().encode(
                text=alt.Text("Retention:Q", format=".1f"),
                color=alt.condition(
                    alt.datum.Retention > 55, alt.value("white"), alt.value("#231c48")
                ),
            )
        ).properties(height=265),
        width="stretch",
    )
    st.subheader("Share returning in each calendar week")
    t = read("cohorts").pivot(index="cohort", columns="wk", values="buyers")
    st.download_button(
        "Download return rates (%)",
        (100 * t.div(t.max(axis=1), axis=0)).to_csv(),
        "cohort-rates.csv",
    )
    st.caption(
        "Rows group buyers by first night week. Columns are weeks since launch. A blank cell marks a week before entry. Later cohorts have less follow-up."
    )
    st.write(
        "Night adopters averaged 3.454 day orders before launch and 3.439 after. Others moved from 3.399 to 3.437. These self-selected groups differ before launch. The randomised waiver changed day orders by +0.033 per user (95% CI −0.026 to +0.091)."
    )
elif page == pages[5]:
    hero(
        "05　 /　 PLANNING",
        "Expected demand falls short of break-even.",
        "23 Nov – 20 Dec 2026 · Repeat the most recent week four times. Current pricing mix and cost structure held constant.",
    )
    metrics(
        [
            ("Projected orders", "14,152"),
            ("Break-even orders", "21,154"),
            ("Projected CM", "−₹3.41 lakh"),
        ]
    )
    history = (
        read("nights").groupby("dt").orders.sum().to_numpy().reshape(8, 7).sum(axis=1)
    )
    series = pd.DataFrame(
        {
            "Week": range(1, 13),
            "Orders": list(history) + [3538] * 4,
            "Period": ["Observed"] * 8 + ["Forecast"] * 4,
        }
    )
    st.altair_chart(
        alt.Chart(series)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("Week:O", axis=alt.Axis(labelAngle=0)),
            y="Orders:Q",
            color=alt.Color(
                "Period:N",
                scale=alt.Scale(
                    domain=["Observed", "Forecast"], range=["#5145b8", "#168275"]
                ),
            ),
            tooltip=["Week", "Period", "Orders"],
        )
        .properties(height=210),
        width="stretch",
    )
    st.subheader("Stress-test the next 28 nights")
    a, b = st.columns(2)
    vol = a.slider("Change in orders (%)", -50, 100, 0)
    fee = b.slider("Additional fee collected per order (₹)", 0, 25, 0)
    saving = a.slider("Store cost reduction (%)", 0, 60, 0)
    basket = b.slider("Change in basket value (₹)", -100, 200, 0)
    qty = round(14152 * (1 + vol / 100))
    v = (base.cm + base.fixed) / base.orders + fee + 0.22 * basket
    cost = base.fixed / 2 * (1 - saving / 100)
    metrics(
        [
            ("Scenario orders", f"{qty:,}"),
            ("Scenario CM", money(qty * v - cost)),
            ("CM / order", money(v - cost / qty)),
        ]
    )
    st.caption(
        "Independent assumptions. Adjust volume yourself for price response. Cost savings require operational confirmation."
    )
    with st.expander("Forecast and validation"):
        st.write(
            "One 28-day holdout gave daily weighted absolute errors of 4.09%, 4.48% and 5.49% using 1, 2 and 4 prior weeks. Four rolling seven-day tests are also shown. Limited history prevents precise uncertainty estimates."
        )
        table(read("validation"))
        table(read("forecast"))
elif page == pages[6]:
    st.title("Ask the data")
    st.info(
        "Try “Rank cities by night margin per order”, “What was Mumbai night AOV in week 4?” or “What was the order lift?”"
    )
    st.caption(
        "Local keyword search over verified aggregates. Ask for one metric, city, day or night, week and assignment. Defaults to all cities, nights and both groups across eight weeks."
    )
    if "history" not in st.session_state:
        st.session_state.history = []
    q = st.chat_input("Try “What was Mumbai night AOV in week 4?”")
    if q:
        s = q.lower()
        keys = {
            "repeat": "repeat_pct",
            "on time|on-time": "ontime",
            "refund": "refunds",
            "net gmv": "net",
            "gmv": "gmv",
            "aov|basket": "aov",
            "total contribution|total margin": "cm",
            "margin|contribution": "unit",
            "orders": "orders",
        }
        field = next((v for k, v in keys.items() if re.search(k, s)), None)
        if "loss" in s or "losing" in s:
            field = "unit" if "per order" in s else "cm"
        w = re.search(r"week\s*(\d+)", s)
        city = next((i for i in cities if i.lower() in s), "All")
        period = "Day" if re.search(r"\bday\b", s) else "Night"
        arm = "control" if "control" in s else "free_delivery" if "free" in s else "All"
        wk = int(w[1]) if w else 0
        row = select(city, period, arm, wk)
        answer = "Try orders, GMV, AOV, repeat, on-time, refund amount or margin per order. For comparisons use Explore orders."
        ambiguous = (
            sum(i.lower() in s for i in cities) > 1
            or ("day" in s and "night" in s)
            or ("control" in s and "free" in s)
        )
        ranking = any(
            word in s
            for word in [
                "rank",
                "compare cities",
                "most",
                "lowest",
                "highest",
                "worst",
                "best",
            ]
        )
        if ranking and field and not ambiguous and city == "All" and "store" not in s:
            group = d[
                (d.period == period)
                & (d.variant == arm)
                & (d.w == wk)
                & d["loc"].isin(cities)
            ].copy()
            if not group.empty:
                if "loss" in s or "losing" in s:
                    field = "unit" if "per order" in s else "cm"
                ascending = any(k in s for k in ["lowest", "worst", "loss", "losing"])
                group = group.sort_values(field, ascending=ascending)
                answer = (
                    f'City ranking · {field} · {period} · {arm} · week {wk or "all"} · dashboard.csv\n'
                    + "\n".join(
                        f'{i+1}. {r["loc"]}  {r[field]:,.2f}'
                        for i, (_, r) in enumerate(group.iterrows())
                    )
                )
        elif "lift" in s and not wk and city == "All" and period == "Night":
            answer = "Free delivery lifted night orders per assigned user by 14.855% (0.746706 vs 0.650129). Source: answers.csv Q12."
        elif (
            field
            and not row.empty
            and not ambiguous
            and not re.search(
                r"compare|versus|highest|lowest|why|lift|rate of refund|refund rate|most|least|forecast|before|after|vs |week 0|delhi|chennai|pune|all hours",
                s,
            )
        ):
            val = row.iloc[0][field]
            value = (
                f"{val:,.0f}"
                if field == "orders"
                else f"{val:.2f}%" if field in ["repeat_pct", "ontime"] else money(val)
            )
            label = {
                "unit": "Contribution per order",
                "cm": "Total contribution",
                "net": "Net GMV",
                "repeat_pct": "Repeat buyers",
                "refunds": "Refund value",
            }.get(field, field.upper())
            answer = f'{label} = {value} · {city} · {period} · {arm} · week {wk or "all"} · dashboard.csv'
        st.session_state.history.append((q, answer))
    for q, a in st.session_state.history[-6:]:
        st.chat_message("user").text(q)
        st.chat_message("assistant").text(a)
else:
    st.title("Evidence & SQL")
    with st.expander("Cleaning audit · 340,249 → 316,981"):
        st.write(
            "We kept one record per full order ID, removing 3,702 repeated rows. We excluded 900 test records, moved 10,005 refunds onto the original orders and excluded 8,661 remaining cancellations."
        )
        st.write(
            "102,224 raw UTC rows were converted to IST. We used store IDs to standardise 95,260 city labels on retained deliveries. All 896 expected shifts are included."
        )
        st.write(
            "The report documents refund assumptions, statistics, validation and the initial AI join error."
        )

    st.write(
        "Full pilot results · DuckDB queries run after clean.sql. Q12 values follow free, control, lift %."
    )
    for i, r in read("answers").iterrows():
        with st.expander(str(r.Q) + "   /   " + r.Measure):
            st.write(r.Answer)
            st.code(r.SQL, language="sql")
    st.download_button(
        "Answer table", Path("results/answers.csv").read_bytes(), "answers.csv"
    )
    st.code(Path("clean.sql").read_text(), language="sql")
