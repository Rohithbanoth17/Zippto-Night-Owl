import pandas as pd
import streamlit as st
import altair as alt
from analyst import money
from math import ceil

PURPLE = "#5844C5"


def plot(ch, height=255):
    st.altair_chart(ch.properties(height=height), width="stretch")


def bridge(read):
    a, b = read("bridge").set_index("band").loc[["Day", "Night"]].values
    values = [("Day", 0, a[-1])]
    level = a[-1]
    for label, delta in zip(
        ["Basket", "Discount", "Fee", "Rider", "Packaging", "Store"], b - a
    ):
        if abs(delta) > 0.00001:
            values.append((label, level, level + delta))
            level += delta
    values.append(("Night", 0, b[-1]))
    t = pd.DataFrame(values, columns=["Step", "Start", "End"])
    t["Change"] = t.End - t.Start
    t["Top"] = t[["End", "Start"]].max(axis=1)
    c = alt.Chart(t).encode(
        x=alt.X("Step:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        tooltip=["Step", alt.Tooltip("Change:Q", format="+.2f")],
    )
    plot(
        c.mark_bar(size=32).encode(
            y=alt.Y("Start:Q", title="Contribution per order (₹)"),
            y2="End:Q",
            color=alt.condition(
                'datum.Step==="Day" || datum.Step==="Night"',
                alt.value(PURPLE),
                alt.value("#D77D52"),
            ),
        )
        + c.mark_text(dy=-10, fontSize=12).encode(
            y="Top:Q", text=alt.Text("Change:Q", format="+.2f")
        )
    )
    with st.expander("One change at a time · eight-week impact"):
        g = read("economics").query("band=='Night'")
        qty = g.orders.sum()
        changes = {
            "10% larger basket": 0.022 * (g.basket * g.orders).sum(),
            "₹5 less rider cost": 5 * qty,
            "₹10 more fees": 10 * qty,
            "20% less store cost": 2060800 * 0.2,
            "25% more volume": 0.25 * (g.contribution.sum() + 2060800),
        }
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Assumption": k,
                        "Improvement (₹)": round(v),
                        "Resulting CM (₹)": round(g.contribution.sum() + v),
                    }
                    for k, v in changes.items()
                ]
            ),
            hide_index=True,
        )
        st.caption(
            "Only the named input changes. The fee case assumes unchanged demand and basket changes hold discounts fixed."
        )
    st.caption(
        "Night minus day · ₹118.70 less contribution per order. Packaging stays at ₹7. Charges are attributed by local placement time."
    )


def operations(read):
    st.subheader("Why night orders earn less")
    bridge(read)
    h = read("hours")
    n = (
        read("nights")
        .groupby(["city", "store_id"], as_index=False)[["orders", "cm"]]
        .sum()
    )
    n["Demand"] = n.orders / 56
    n["Unit"] = n.cm / n.orders
    chart = (
        alt.Chart(n)
        .mark_circle(size=105, opacity=0.85)
        .encode(
            x=alt.X(
                "Demand:Q", title="Orders per open night", scale=alt.Scale(zero=False)
            ),
            y=alt.Y("Unit:Q", title="Contribution / order (₹)"),
            color="city:N",
            tooltip=[
                "store_id",
                "city",
                alt.Tooltip("Demand:Q", format=".1f"),
                alt.Tooltip("Unit:Q", format=".2f"),
            ],
        )
    )
    st.subheader("Which stores cover their shifts?")
    plot(
        chart
        + alt.Chart(pd.DataFrame({"z": [0]}))
        .mark_rule(strokeDash=[5, 4])
        .encode(y="z:Q")
    )
    st.caption(
        "Each dot represents a store. The dashed line marks zero contribution. Hover for store detail."
    )
    st.subheader("Contribution per order by placement hour")
    heat = (
        alt.Chart(h)
        .mark_rect(cornerRadius=2)
        .encode(
            x=alt.X("hr:O", axis=alt.Axis(labelAngle=0), title="IST hour"),
            y=alt.Y("city:N", title=None),
            color=alt.Color(
                "cm:Q",
                scale=alt.Scale(domainMid=0, range=["#b84b34", "#fff5ee", "#197f73"]),
                title="₹ / order",
            ),
            tooltip=["city", "hr", "orders", alt.Tooltip("cm:Q", format=".2f")],
        )
    )
    plot(heat, 150)


def experiment(read):
    t = read("experiment")
    st.subheader("Effect of waiving the fee")
    st.caption(
        "Free minus control · horizontal lines show 95% confidence intervals. A line spanning zero leaves the direction uncertain."
    )
    for col, names, unit in zip(
        st.columns(2),
        [["profit", "total_cm", "AOV"], ["n", "daytime"]],
        ["Rupees", "Orders / user"],
    ):
        z = t[t.Metric.isin(names)].copy()
        z.Metric = z.Metric.replace(
            {
                "profit": "Night CM / user",
                "total_cm": "All CM / user",
                "n": "Night",
                "daytime": "Day",
            }
        )
        ch = alt.Chart(z).encode(
            y=alt.Y("Metric:N", title=None), tooltip=["Metric", "Low", "Change", "High"]
        )
        with col:
            plot(
                alt.Chart(pd.DataFrame({"v": [0]}))
                .mark_rule(color="#9e9aac")
                .encode(x="v:Q")
                + ch.mark_rule(strokeWidth=3, color=PURPLE).encode(
                    x=alt.X("Low:Q", title=unit), x2="High:Q"
                )
                + ch.mark_point(filled=True, size=75, color=PURPLE).encode(
                    x="Change:Q"
                ),
                140,
            )
    st.info(
        "₹129 in night contribution sacrificed per extra order. The bootstrap interval is ₹87–₹203. This includes waived fees on orders that would have happened anyway."
    )
    st.write(
        "Buyer conversion rose 0.35 percentage points (p = 0.377). Orders per buyer rose from 3.07 to 3.47. Buyer groups can change with treatment. AOV moved only 0.21% (p = 0.708)."
    )
    with st.expander("Robustness · customer bootstrap, power and city differences"):
        st.write(
            "2,000 resamples within assignment arms. CUPED adjusts for pre-launch order count. MDE is the approximate detectable difference at 80% power and two-sided 5% significance, using observed variance. Conversion is a fraction. AOV uses ratio inference only."
        )
        st.dataframe(read("robust").round(5), hide_index=True)
        st.caption(
            "Bonferroni adjustment across six outcomes leaves the night margin and order effects clear. The all-hours margin effect no longer clears 5%. Values rounding to zero are below 0.00001."
        )
        st.write(
            "Night contribution change per assigned user by customer city · inverse-variance heterogeneity test p = 0.604. The data do not establish a city difference in fee response."
        )
        st.dataframe(read("heterogeneity").round(3), hide_index=True)
        st.write(
            "Baseline standardised mean differences · randomised groups and self-selected night adoption groups before and after matching."
        )
        st.dataframe(read("balance").round(4), hide_index=True)


def retention(read):
    st.subheader("How far does repeat purchasing go?")
    depth = read("depth")
    a = depth.iloc[0]
    for col, name in zip(
        st.columns(3), ["Distinct_nights", "Distinct_weeks", "Four_weeks"]
    ):
        col.metric(
            {
                "Distinct_nights": "2+ nights",
                "Distinct_weeks": "2+ weeks",
                "Four_weeks": "4+ weeks",
            }[name],
            f"{a[name]:.2f}%",
        )
    st.caption(
        "Among night buyers. Later entrants have fewer weeks to qualify. These descriptive groups are selected after assignment."
    )
    st.dataframe(depth.round(2), hide_index=True)
    with st.expander("Customer economics and matched daytime behaviour"):
        st.write(
            "1,686 of 2,278 buyers active in at least four weeks had negative night contribution after allocating store costs. Removing buyers would leave the fixed cost in place."
        )
        st.dataframe(read("segments").round(2), hide_index=True)
        st.write(
            "Daytime orders fell by 0.015 among adopters and rose by 0.048 among matched peers. The difference in changes was −0.063 orders per user. Matching cannot remove unmeasured differences."
        )
        st.dataframe(read("matched").round(4), hide_index=True)
        st.caption(
            "Nearest neighbour with replacement within city on standardised prior orders, GMV, signup tenure and AOV. Customers with no prior orders have baseline AOV set to zero. Unique counts identify reused controls."
        )


def scenarios(read, closed, retain, avoid, free, focus):
    n = (
        read("nights")
        .groupby(["city", "store_id"], as_index=False)[["orders", "cm"]]
        .sum()
    )
    n["variable"] = n.cm + 128800
    p = read("pricing")
    observed = n.cm.sum()
    rows = []

    def add(label, qty, v, cost):
        rows.append(
            {
                "Strategy": label,
                "Orders": round(qty),
                "CM (₹)": round(v - cost),
                "Change (₹)": round(v - cost - observed),
                "Cost saved (₹)": round(2060800 - cost),
                "Break-even orders": ceil(cost * qty / v),
                "Volume cushion (%)": round(100 * (v - cost) / v, 1),
                "CM if orders fall 10% (₹)": round(0.9 * v - cost),
            }
        )

    add("Observed", n.orders.sum(), n.variable.sum(), 2060800)
    paid = p[p.arm == "control"].set_index("city")[["volume", "variable"]]
    waived = p[p.arm == "free_delivery"].set_index("city")[["volume", "variable"]]

    def policy(label, t, shifts=16):
        add(label, t.volume.sum(), t.variable.sum(), 128800 * shifts)

    policy("₹25 everywhere", paid)
    policy("Partial waiver", paid * (1 - free) + waived * free)
    if focus:
        policy("Paid · selected cities", paid.loc[focus], 4 * len(focus))
    for label, source in [("Consolidate", None), ("Paid + consolidate", paid)]:
        g = n.copy()
        if source is not None:
            for field in ["orders", "variable"]:
                g[field] = (
                    g[field]
                    / g.groupby("city")[field].transform("sum")
                    * g.city.map(source["volume" if field == "orders" else field])
                )
        mask = g.store_id.isin(closed)
        add(
            label,
            g.orders.sum() - (1 - retain) * g.orders[mask].sum(),
            g.variable.sum() - (1 - retain) * g.variable[mask].sum(),
            2060800 - 128800 * mask.sum() * avoid,
        )
    targeted = read("targeted")
    targeted = targeted[targeted.inactive == (targeted.arm == "free_delivery")]
    add(
        "Waive for inactive only",
        (targeted.population * targeted.frequency).sum(),
        (targeted.population * targeted.margin).sum(),
        2060800,
    )
    return pd.DataFrame(rows)


def strategy(read):
    st.subheader("Compare operating decisions · same 56 nights")
    st.write(
        "Replay the pilot under alternative policies. The paid case scales observed controls including zero-order users. The partial waiver changes the random share offered free delivery."
    )
    n = read("nights")
    a, b = st.columns(2)
    closed = a.multiselect(
        "Shifts to close for all 56 nights",
        sorted(n.store_id.unique()),
        default=n.groupby("store_id").cm.sum().nsmallest(2).index.tolist(),
    )
    focus = b.multiselect(
        "Cities for a smaller paid pilot",
        sorted(n.city.unique()),
        default=["Bengaluru", "Mumbai"],
    )
    retain = a.slider("Displaced demand retained (%)", 0, 100, 65)
    avoid = b.slider("Closed shift cost actually avoided (%)", 0, 100, 80)
    free = st.slider("Share offered a waiver (%)", 0, 100, 20)
    if n[~n.store_id.isin(closed)].city.nunique() != 4:
        st.warning("Keep at least one receiving store per city for consolidation.")
        return
    t = scenarios(read, closed, retain / 100, avoid / 100, free / 100, focus)
    plot(
        alt.Chart(t)
        .mark_bar(cornerRadius=3)
        .encode(
            x=alt.X("CM (₹):Q"),
            y=alt.Y("Strategy:N", sort="-x", title=None),
            color=alt.condition(
                alt.datum["CM (₹)"] < 0, alt.value("#bb5138"), alt.value("#18786a")
            ),
            tooltip=list(t.columns),
        ),
        220,
    )
    st.dataframe(t, hide_index=True)
    st.caption(
        "Volume cushion is the percentage of orders that could be lost before break-even at stable unit economics. Negative means more demand is required. The selected-cities case assumes all excluded shift expenses disappear. Consolidation uses current within-city volume and contribution shares. Rerouting, staffing, capacity and delivery-time costs need a field test."
    )
    st.caption(
        "The targeted case offers free delivery only to the 5,756 people with no delivered orders in the eight weeks before launch. Each segment uses its observed arm averages. This retrospective policy needs a new test."
    )
    st.download_button("Export decisions", t.to_csv(index=False), "strategies.csv")


def uncertainty(read):
    r = read("ranges")
    c = alt.Chart(r).encode(
        x=alt.X("Week:O", axis=alt.Axis(labelAngle=0)),
        tooltip=["Week", "Base", "Low", "High"],
    )
    g = c.mark_area(opacity=0.28, color=PURPLE).encode(
        y=alt.Y("Low:Q", title="Cumulative orders"), y2="High:Q"
    ) + c.mark_line(point=True, color=PURPLE).encode(y="Base:Q")
    plot(
        g
        + alt.Chart(
            pd.DataFrame(
                {
                    "Week": [9, 10, 11, 12],
                    "Required": [21154 * i / 4 for i in range(1, 5)],
                }
            )
        )
        .mark_line(color="#c05236", strokeDash=[5, 3])
        .encode(x="Week:O", y="Required:Q"),
        200,
    )
    st.caption(
        "Cumulative forecast versus break-even pace (dashed). Shading shows the middle 90% of 20,000 illustrative paths resampling four weekly error blocks. Short history makes this an uncalibrated sensitivity range."
    )
    with st.expander("Seven forecast models · validation results"):
        st.dataframe(
            read("models").sort_values(["Horizon", "WAPE"]).round(3), hide_index=True
        )
        st.caption(
            "Horizon in days. WAPE is total absolute error divided by actual orders, in percent. Bias is predicted minus actual orders per day. Four short tests and one full holdout support selection only."
        )


def quality(read):
    st.subheader("What goes wrong when cleaning steps are skipped?")
    t = read("errors")
    t["GMV difference (₹)"] = t.gross - t.gross.iloc[-1]
    st.dataframe(t.round(2), hide_index=True)
    st.caption(
        "One change at a time on post-launch nights. Ignoring refunds would also overstate night net GMV by ₹3,78,998.28. A local 00:45 record may appear as 19:15Z the previous day."
    )
    steps = pd.DataFrame(
        {
            "Stage": ["Raw", "Unique IDs", "Production", "Purchases", "Delivered"],
            "Rows": [340249, 336547, 335647, 325642, 316981],
        }
    )
    steps["Removed"] = -steps.Rows.diff().fillna(0)
    plot(
        alt.Chart(steps)
        .mark_bar(size=23, color=PURPLE)
        .encode(
            x="Rows:Q",
            y=alt.Y("Stage:N", sort=None, title=None),
            tooltip=list(steps.columns),
        ),
        160,
    )
