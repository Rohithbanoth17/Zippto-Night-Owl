"""Decision views for the competition release."""

import altair as alt
import pandas as pd
import streamlit as st


def waterfall(read):
    b = read("bridge").query("band=='Night'").iloc[0]
    labels = ["Goods", "Discounts", "Fees", "Riders", "Packaging", "Shifts", "Net CM"]
    run = 0
    rows = []
    for label, val in zip(
        labels, [b.goods, b.discounts, b.fees, b.riders, b.packaging, b.stores, b.cm]
    ):
        if label == "Net CM":
            run = 0
        rows.append(
            dict(
                Step=label,
                Start=run,
                End=run + val,
                Amount=val,
                Label=f"{val:+.2f}",
                Colour=(
                    "#5044b8"
                    if label == "Net CM"
                    else "#147f72" if val > 0 else "#c34e39"
                ),
            )
        )
        run += val
    frame = pd.DataFrame(rows)
    chart = alt.Chart(frame).encode(
        x=alt.X(
            "Step:N",
            sort=labels,
            title=None,
            axis=alt.Axis(labelAngle=-25, labelLimit=85),
        ),
        y=alt.Y("End:Q", title="₹ per night order", scale=alt.Scale(domain=[-40, 140])),
    )
    bar = chart.mark_bar(size=27).encode(
        y2="Start:Q",
        color=alt.Color("Colour:N", scale=None),
        tooltip=[
            "Step",
            alt.Tooltip("Amount", format="+.2f"),
            alt.Tooltip("End", format=".2f"),
        ],
    )
    text = (
        chart.mark_text(fontWeight="bold", dy=-10)
        .encode(y=alt.Y("top:Q", title="₹ per night order"), text="Label:N")
        .transform_calculate(top="max(datum.Start,datum.End)")
    )
    zero = (
        alt.Chart(pd.DataFrame({"zero": [0]}))
        .mark_rule(color="#76728c")
        .encode(y="zero:Q")
    )
    st.altair_chart((zero + bar + text).properties(height=240), width="stretch")
    st.caption(
        "Goods start at 22% of basket value. Discounts reduce that margin. Shifts include every scheduled store-night."
    )


def recovery(read):
    p = read("policy").set_index("City")
    x = read("economics").query("band=='Night'").set_index("city")
    df = (
        pd.DataFrame({"Actual": x.contribution, "Paid projection": p["Paid CM"]})
        .reset_index(names="City")
        .melt("City", var_name="Policy", value_name="CM")
    )
    chart = alt.Chart(df).encode(
        y=alt.Y("City:N", title=None),
        x=alt.X(
            "CM:Q",
            title="Contribution over eight weeks (₹)",
            axis=alt.Axis(format="~s"),
        ),
        tooltip=["City", "Policy", alt.Tooltip("CM:Q", format=",.0f")],
    )
    links = chart.mark_line(strokeWidth=3, color="#c7c3e8").encode(
        detail="City:N", order="CM:Q"
    )
    dots = chart.mark_circle(size=125, opacity=1).encode(
        color=alt.Color(
            "Policy:N", scale=alt.Scale(range=["#c34e39", "#5044b8"]), legend=None
        )
    )
    zero = (
        alt.Chart(pd.DataFrame({"zero": [0]}))
        .mark_rule(color="#76728c", strokeDash=[4, 3])
        .encode(x="zero:Q")
    )
    st.altair_chart((zero + links + dots).properties(height=240), width="stretch")
    st.caption(
        "Orange shows actual results. Purple projects paid delivery if control demand scales. Only Bengaluru crosses zero."
    )


def thresholds():
    st.subheader("What would justify expansion?")
    st.write(
        "Proposed 28-night Bengaluru trial · Randomise fee restoration within prior assignment. Keep customers in their assigned groups. Randomise consolidation separately across comparable store-nights."
    )
    st.info(
        "Expand only if paid shifts cover avoidable costs, the lower 95% bound for incremental all-hours contribution per assigned user exceeds ₹0, and the lower bound for the on-time change stays above −2 percentage points."
    )
    st.caption(
        "These are proposed business thresholds. Agree the service tolerance and power the trial before launch. Use store-night clusters for operations. If results are inconclusive, hold expansion and plan further sampling."
    )


def sensitivity(read):
    st.subheader("Does the daytime result survive different matches?")
    st.write(
        "Across four comparisons, night buyers gained 0.03–0.05 fewer daytime orders per user than comparable non-buyers. The data give little support for extra daytime demand."
    )
    x = read("sensitivity").rename(
        columns={
            "DayGap": "Day change gap",
            "PreGap": "Pre-period gap",
            "Coverage": "Matched %",
        }
    )
    st.dataframe(x.round(4), hide_index=True, width="stretch")
    st.caption(
        "Each row compares changes within groups weighted by adopter count. Prior = prior orders. Tenure uses 60-day bands. The pre-period check compares the two four-week halves before launch. Unobserved preferences may still explain the gaps."
    )


def stress(read):
    st.subheader("Which markets could cover their shifts?")
    x = read("stress")
    city = st.selectbox("28-night planning area", list(x.City.unique())[::-1])
    t = x[x.City == city].drop(columns="City").copy()
    t["Gap"] = t.Breakeven - t.Orders.round()
    st.dataframe(
        t.round(0).rename(
            columns={
                "Gap": "Shortfall",
                "Contribution": "CM (₹)",
                "Breakeven": "Break-even",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "Negative shortfall means spare orders above break-even. ±10% changes volume only. Fee restoration uses control order rates and unit margins. City forecasts hold historical shares constant. All cases retain current shifts."
    )
    with st.expander("How much trust should we put in the ranges?"):
        st.write(
            "Both final weeks fell inside illustrative 80% one-week bands. Two observations cannot validate long-run coverage. There is only one four-week holdout."
        )
        st.dataframe(read("calibration").round(1), hide_index=True, width="stretch")
        st.caption(
            "Each band uses the finite-sample 80th percentile of absolute weekly errors available at that point, starting after 14 days of training. The simulator uses separate resampled scenarios. Neither method captures structural demand changes."
        )
