import pandas as pd, numpy as np, json

o = pd.read_csv("data/orders.csv")
t = pd.to_datetime(o.created_at.str.rstrip("Z"), format="mixed")
o["local"] = t + pd.to_timedelta(
    o.created_at.str.endswith("Z").astype(int) * 330, unit="m"
)
assert (
    len(o.drop(columns=["created_at", "city", "source_system"]).drop_duplicates())
    == o.order_id.nunique()
)
d = o.drop_duplicates("order_id")
p = d[(~d.is_test) & (d.status == "DELIVERED")].copy()
print(
    "wrong band",
    ((p.local.dt.hour < 4) != (p.created_at.str[11:13].astype(int) < 4)).sum(),
)
p = p[p.local >= "2026-09-28"].copy()
p["refund"] = -p.order_id.map(
    d[d.status == "REFUNDED"].set_index(d[d.status == "REFUNDED"].order_id.str[:-2]).gmv
).fillna(0)
r = pd.read_csv("data/cost_rider_by_hour.csv").set_index("hour").iloc[:, 0]
cost = json.load(open("data/cost_sheet.json"))
f = (
    cost["night_store_cost_per_store_per_night_inr"]
    * 56
    * pd.read_csv("data/stores.csv").night_enabled.sum()
)
a = pd.read_csv("data/experiment_assignment.csv")
p["margin"] = (
    (p.gmv - p.discount) * cost["gross_margin_on_goods"]
    + p.delivery_fee
    - p.local.dt.hour.map(r)
    - cost["packaging_cost_per_order"]
)
for night, g in p.groupby(p.local.dt.hour < 4):
    print(night, len(g), g.margin.sum() - night * f, g.refund.sum())
    assert np.isclose(
        g.margin.sum() - night * f, -631513.4296 if night else 14030313.7592
    )
    if night:
        print(
            a.join(g.groupby("customer_id").size().rename("n"), on="customer_id")
            .fillna(0)
            .groupby("experiment_group")
            .n.mean()
        )
from itertools import product
from scipy import stats

load = lambda name: pd.read_csv("results/" + name + ".csv")
p["loc"] = p.store_id.map(pd.read_csv("data/stores.csv").set_index("store_id").city)
p["period"] = np.where(p.local.dt.hour < 4, "Night", "Day")
p["variant"] = p.customer_id.map(a.set_index("customer_id").experiment_group)
p["w"] = (p.local - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
p["ok"] = p.delivered_minutes <= p.promised_minutes
p["fixed"] = np.where(
    p.period == "Night",
    2300
    / p.groupby(["store_id", p.local.dt.date, "period"]).order_id.transform("size"),
    0,
)
p["cm"] = p.margin - p.fixed
assert round(p.fixed.sum()) == f
cube = load("dashboard")
keys = ["loc", "period", "variant", "w"]
parts = []
for loc, band, arm, week in product(
    ["loc", "store_id", None], [True, False], [True, False], [True, False]
):
    names = [
        loc or "every",
        "period" if band else "every",
        "variant" if arm else "every",
        "w" if week else "every",
    ]
    groups = [
        (
            p[n].rename(k)
            if n != "every"
            else pd.Series(0 if k == "w" else "All", index=p.index, name=k)
        )
        for k, n in zip(keys, names)
    ]
    g = p.groupby(groups)
    z = g.agg(
        orders=("order_id", "size"),
        gmv=("gmv", "sum"),
        cm=("cm", "sum"),
        fixed=("fixed", "sum"),
        ontime=("ok", "mean"),
        refunds=("refund", "sum"),
    )
    z["ontime"] *= 100
    z["repeat_pct"] = (
        100
        * p.groupby(groups + ["customer_id"])
        .size()
        .ge(2)
        .groupby(level=[0, 1, 2, 3])
        .mean()
    )
    parts.append(z.reset_index())


def check(df):
    return df.set_index(keys).sort_index().sort_index(axis=1)


pd.testing.assert_frame_equal(
    check(cube), check(pd.concat(parts)), check_dtype=False, rtol=1e-9, atol=1e-6
)
print(len(cube), "dashboard combinations passed")
ng = p[p.period == "Night"]
assert (
    len(d) == 336547
    and len(o) - len(d) == 3702
    and o.created_at.str.endswith("Z").sum() == 102224
)
assert len(p) == 173726 and len(ng) == 29343
assert np.allclose(
    (p.gmv - p.refund).groupby(p["loc"]).sum().sort_values(ascending=False),
    [32123771.74, 29164027.49, 17017372.66, 16815852.52],
)
assert ng.groupby("customer_id").size().ge(2).sum() == 7687
assert ng.groupby("loc").cm.mean().idxmin() == "Hyderabad"
assert np.allclose(
    ng.groupby(["loc", "store_id", ng.local.dt.date]).cm.sum(), load("nights").cm
)
for name, dims in [
    ("economics", ["period", "loc"]),
    ("hours", [p.local.dt.hour, "loc"]),
]:
    g = p.groupby(dims)
    b = load(name)
    for k, v in dict(
        cm=p.cm,
        revenue=p.margin + 7 + p.local.dt.hour.map(r),
        rider=p.local.dt.hour.map(r),
        overhead=p.fixed,
        basket=p.gmv,
        fee=p.delivery_fee,
        discount=p.discount,
    ).items():
        np.testing.assert_allclose(
            v.groupby([p[j] if isinstance(j, str) else j for j in dims]).mean(),
            b[k],
            atol=1e-6,
        )
    assert np.array_equal(g.size(), b.orders)
assert ng.delivery_fee.eq(ng.variant.eq("control") * 25).all()
u = a.set_index("customer_id")
u["n"] = ng.groupby("customer_id").size()
u["profit"] = ng.groupby("customer_id").margin.sum()
u["total_cm"] = p.groupby("customer_id").margin.sum()
u["daytime"] = p[p.period == "Day"].groupby("customer_id").size()
pre = d[(~d.is_test) & (d.status == "DELIVERED") & (d.local < "2026-09-28")]
u["pre"] = pre.groupby("customer_id").size()
u["spend"] = pre.groupby("customer_id").gmv.sum()
u["sales"] = ng.groupby("customer_id").gmv.sum()
for i in range(1, 9):
    u[f"w{i}"] = ng[ng.w == i].groupby("customer_id").size()
u = u.fillna(0)
u["converted"] = u.n.gt(0).astype(int)
u["Late minus early / week"] = (
    u.w5 + u.w6 + u.w7 + u.w8 - u.w1 - u.w2 - u.w3 - u.w4
) / 4
for row in load("experiment").itertuples():
    x, y = {
        "AOV": ("sales", "n"),
        "Orders / buyer": ("n", "converted"),
        "Variable CM / order": ("profit", "n"),
    }.get(row.Metric, (row.Metric, None))
    means = []
    variance = 0
    for _, b in u.groupby("experiment_group"):
        num = b[x]
        den = b[y] if y else pd.Series(1.0, index=b.index)
        m = num.sum() / den.sum()
        means.append(m)
        variance += (
            (num.var() + m * m * den.var() - 2 * m * num.cov(den))
            / len(b)
            / den.mean() ** 2
        )
    diff = means[1] - means[0]
    se = variance**0.5
    np.testing.assert_allclose(
        [
            *means,
            diff,
            diff - 1.96 * se,
            diff + 1.96 * se,
            2 * stats.norm.sf(abs(diff / se)),
        ],
        row[2:],
        atol=1e-6,
    )
print("experiment verified")
for i, b in ng.groupby("loc"):
    x = (
        b[b.variant == "control"]
        .groupby("customer_id")
        .margin.sum()
        .reindex(u[u.experiment_group == "control"].index, fill_value=0)
    )
    print(i, x.mean() * 42000 - 515200, 1.96 * x.sem() * 42000)
print(
    "benchmark cm",
    14152 * ng.margin.mean() - f / 2,
    "break even",
    f / 2 / ng.margin.mean(),
)
print(
    "raw cities",
    o.city.ne(
        o.store_id.map(pd.read_csv("data/stores.csv").set_index("store_id").city)
    ).sum(),
)
print(
    "test",
    len(d[d.is_test]),
    "utc band raw",
    ((o.local.dt.hour < 4) != (o.created_at.str[11:13].astype(int) < 4)).sum(),
)
for row in load("validation").itertuples():
    daily = ng.groupby(ng.local.dt.normalize()).size().to_numpy()
    pred = [
        np.mean(daily[row.origin - row.history + j % 7 : row.origin : 7])
        for j in range(row.horizon)
    ]
    assert np.isclose(sum(pred), row.predicted)
    assert np.isclose(
        sum(abs(daily[row.origin : row.origin + row.horizon] - pred)),
        row.absolute_error,
    )
assert np.array_equal(load("benchmark").orders, np.tile(daily[-7:], 4))
assert load("benchmark").orders.sum() == 14152
pairs = ng.groupby(["customer_id", "w"]).size().reset_index()
pairs["first"] = pairs.groupby("customer_id").w.transform("min")
assert np.array_equal(pairs.groupby(["first", "w"]).size(), load("cohorts").buyers)
for i, b in ng.groupby("loc"):
    x = (
        b[b.variant == "control"]
        .groupby("customer_id")
        .margin.sum()
        .reindex(u[u.experiment_group == "control"].index, fill_value=0)
    )
    m = x.mean() * 42000 - 515200
    half = 1.96 * x.sem() * 42000
    np.testing.assert_allclose(
        load("policy").set_index("City").loc[i].to_numpy(), [m, m - half, m + half]
    )
assert len(ng) == 29343 and len(pre) + len(p) == 316981
assert len(d[d.status == "REFUNDED"]) == 10005
assert len(ng.customer_id.unique()) == 8968
assert np.isclose(
    (
        u.groupby("experiment_group").n.mean().iloc[1]
        / u.groupby("experiment_group").n.mean().iloc[0]
        - 1
    )
    * 100,
    14.85499782,
)
print("Forecast, cohorts and policy projections passed")
assert len(o[o.is_test]) == 917 and d.is_test.sum() == 900
assert len(d[(~d.is_test) & (d.status == "CANCELLED")]) == 8661
assert np.array_equal(u.groupby(u.n > 0).size(), load("habits").users)
np.testing.assert_allclose(
    u.groupby(u.n > 0)[["pre", "daytime"]].mean().values,
    load("habits")[["pre", "post"]].values,
)
assert np.isclose(
    stats.chisquare(u.experiment_group.value_counts()).pvalue, 0.33887923920748797
)
ct = pd.read_csv("data/customers.csv").set_index("customer_id")
assert np.isclose(
    stats.chi2_contingency(pd.crosstab(u.experiment_group, ct.city)).pvalue,
    0.4924894781,
)
assert np.isclose(ng.groupby("store_id").cm.sum().max(), 636.6164)
assert (ng.groupby("store_id").cm.sum() > 0).sum() == 1
assert np.isclose(f / 2 / ng.margin.mean(), 21153.9293981741)
print("Audit and market checks passed")
