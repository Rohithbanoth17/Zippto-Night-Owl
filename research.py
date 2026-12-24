"""Additional analyses on the cleaned case study. Run after build.py."""

from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm, chi2
from scipy.spatial import cKDTree

rng = np.random.default_rng(2026)
c = duckdb.connect()
c.execute(Path("clean.sql").read_text())


def sql(s):
    return c.sql(s).df()


def save(name, rows):
    f = pd.DataFrame(rows)
    f.to_csv("results/" + name + ".csv", index=False, float_format="%.10g")
    print(name, f.round(4).head(10).to_string(index=False))
    return f


u = sql("""select u.*,date '2026-09-28'-signup_date tenure,
 coalesce(spend/nullif(pre,0),0) basket,coalesce(days,0) as days,coalesce(weeks,0) as weeks,coalesce(cm,0) cm
 from users u join 'data/customers.csv' using(customer_id) left join
 (select customer_id,count(distinct dt) as days,count(distinct wk) as weeks,sum(variable_cm-cost) cm
 from ledger join (select order_id,wk from post) using(order_id)
 where band='Night' group by 1) using(customer_id) order by customer_id""")
f = u.arm.eq("free_delivery")


def effect(y):
    mask = f.loc[y.index]
    x = y[mask]
    b = y[~mask]
    return x.mean() - b.mean(), np.sqrt(x.var() / len(x) + b.var() / len(b))


def smd(x, y):
    return (x.mean() - y.mean()) / np.sqrt((x.var() + y.var()) / 2)


cols = ["pre", "spend", "tenure", "basket"]
balance = []
for col in cols:
    balance.append(
        dict(
            Covariate=col,
            Randomised=smd(u[col][f], u[col][~f]),
            Unmatched=smd(u[col][u.n > 0], u[col][u.n == 0]),
        )
    )
# One nearest non-buyer with replacement within city on standardised baseline features
x = u[cols] / u[cols].std()
idx = []
other = []
for city, g in u.groupby("city"):
    a = g.index[g.n > 0]
    b = g.index[g.n == 0]
    _, j = cKDTree(x.loc[b]).query(x.loc[a])
    idx.extend(a)
    other.extend(b[j])
for row in balance:
    row["Matched"] = smd(u.loc[idx, row["Covariate"]], u.loc[other, row["Covariate"]])
save("balance", balance)
u["change"] = u.daytime - u.pre
save(
    "matched",
    [
        dict(
            Group=label,
            Users=len(ids),
            Unique=len(set(ids)),
            Before=u.loc[ids, "pre"].mean(),
            After=u.loc[ids, "daytime"].mean(),
            Change=u.loc[ids, "change"].mean(),
        )
        for label, ids in [
            ("Adopters", idx),
            ("All others", u.index[u.n == 0]),
            ("Matched others", other),
        ]
    ],
)


def habits(g):
    return dict(
        Buyers=len(g),
        Repeat=(g.n > 1).mean() * 100,
        Distinct_nights=(g.days > 1).mean() * 100,
        Distinct_weeks=(g.weeks > 1).mean() * 100,
        Four_weeks=(g.weeks >= 4).mean() * 100,
    )


save(
    "depth",
    [
        dict(Group=k, **habits(g))
        for k, g in [("All", u[u.n > 0]), *list(u[u.n > 0].groupby("arm"))]
    ],
)
save(
    "segments",
    u[u.n > 0]
    .assign(
        Frequency=lambda a: np.where(a.weeks >= 4, "4+ weeks", "1–3 weeks"),
        Contribution=lambda a: np.where(a.cm >= 0, "Nonnegative", "Negative"),
    )
    .groupby(["Frequency", "Contribution"])
    .agg(Buyers=("n", "size"), Orders=("n", "sum"), CM=("cm", "sum"))
    .reset_index(),
)
save(
    "cohort_arm",
    sql(
        """with t as (select arm,customer_id,wk,min(wk) over(partition by customer_id) first_week from post where hr<4)
select arm,first_week,wk,count(distinct customer_id) buyers from t group by all order by all"""
    ),
)


# User bootstrap, resampling whole assignment units in each arm
def boot(group):
    a = group[["n", "converted", "sales", "profit", "total_cm", "daytime"]].to_numpy()
    out = []
    for i in range(100):
        m = a[rng.integers(len(a), size=(20, len(a)))].mean(1)
        m[:, 2] /= m[:, 0]
        out.extend(m)
    return np.array(out)


d = boot(u[f]) - boot(u[~f])
labels = ["Night orders", "Conversion", "AOV", "Night CM", "All CM", "Day orders"]
target = (
    pd.read_csv("results/experiment.csv")
    .set_index("Metric")
    .loc[["n", "converted", "AOV", "profit", "total_cm", "daytime"]]
)
rows = []
for i, (name, r) in enumerate(target.iterrows()):
    adj = se = mde = np.nan
    if name != "AOV":
        y = u[name]
        theta = y.cov(u.pre) / u.pre.var()
        adj, se = effect(y - theta * (u.pre - u.pre.mean()))
        mde = (norm.ppf(0.975) + norm.ppf(0.8)) * effect(y)[1]
    lo, hi = np.quantile(d[:, i], [0.025, 0.975])
    rows.append(
        dict(
            Metric=labels[i],
            Estimate=r.Change,
            Boot_low=lo,
            Boot_high=hi,
            CUPED=adj,
            Adjusted_SE=se,
            MDE=mde,
            Bonferroni_p=min(1, r.p * 6),
        )
    )
save("robust", rows)
ratio = -d[:, 3] / d[:, 0]
assert (d[:, 0] > 0).all()
save(
    "incremental",
    [
        dict(
            Per_order=-effect(u.profit)[0] / effect(u.n)[0],
            Low=np.quantile(ratio, 0.025),
            High=np.quantile(ratio, 0.975),
        )
    ],
)
city = []
for k, g in u.groupby("city"):
    val, se = effect(g.profit)
    city.append(
        dict(City=k, Change=val, Low=val - 1.96 * se, High=val + 1.96 * se, SE=se)
    )
a = save("heterogeneity", city)
weights = 1 / a.SE**2
print(
    "heterogeneity p",
    chi2.sf(sum(weights * (a.Change - np.average(a.Change, weights=weights)) ** 2), 3),
)
# Same validation origins for all model families. Fixed smoothing parameters.
y = sql(
    "select dt,count(*) n from post where hr<4 group by dt order by dt"
).n.to_numpy()


def models(x, h):
    t = np.arange(len(x) + h)
    weekday = np.eye(7)[t % 7]
    X = np.column_stack((weekday, (t - len(x)) / 7))
    for k in [1, 2, 4]:
        yield f"{k} week weekday mean", np.tile(
            x[-7 * k :].reshape(k, 7).mean(0), h // 7
        )
    for penalty in [0, 12]:
        b = np.linalg.solve(
            X[:-h].T @ X[:-h] + np.diag([0] * 7 + [penalty]), X[:-h].T @ x
        )
        yield "Weekday + trend" if not penalty else "Ridge trend", X[-h:] @ b
    for phi in [1, 0.9]:
        level = x[0]
        trend = 0.0
        for obs in x[1:]:
            prev = level
            level = 0.25 * obs + 0.75 * (level + phi * trend)
            trend = 0.08 * (level - prev) + 0.92 * phi * trend
        yield "Holt" if phi == 1 else "Damped Holt", level + trend * np.cumsum(
            phi ** np.arange(1, h + 1)
        )


rows = []
for h in [7, 28]:
    for t in range(28, 57 - h, 7):
        for name, pred in models(y[:t], h):
            for j, (v, obs) in enumerate(zip(pred, y[t : t + h])):
                rows.append([name, h, t, j, obs, v - obs])
errors = pd.DataFrame(
    rows, columns=["Model", "Horizon", "Origin", "Step", "Observed", "Error"]
)
scores = []
for (name, h), g in errors.groupby(["Model", "Horizon"]):
    e = g.Error
    scores.append(
        dict(
            Model=name,
            Horizon=h,
            MAE=e.abs().mean(),
            RMSE=np.sqrt((e**2).mean()),
            Bias=e.mean(),
            WAPE=100 * e.abs().sum() / g.Observed.sum(),
        )
    )
save("models", scores)
# Sampling weekly residual blocks is illustrative, with only four origins.
res = errors.query("Model=='Damped Holt' and Horizon==7").Error.to_numpy().reshape(4, 7)
pred = dict(models(y, 28))["Damped Holt"]
save("forecast", dict(date=pd.date_range("2026-11-23", periods=28), orders=pred))
base = pred.reshape(4, 7).sum(1)
sims = base - res.sum(1)[rng.integers(4, size=(20000, 4))]
save(
    "ranges",
    [
        dict(
            Week=i + 9,
            Base=base[: i + 1].sum(),
            Low=np.quantile(sims[:, : i + 1].sum(1), 0.05),
            High=np.quantile(sims[:, : i + 1].sum(1), 0.95),
        )
        for i in range(4)
    ],
)
save(
    "bridge",
    sql(
        """select band,avg(.22*gmv) goods,avg(-.22*discount) discounts,avg(delivery_fee) fees,avg(-rider) riders,-7 packaging,avg(-cost) stores,avg(variable_cm-cost) cm from ledger group by band order by band"""
    ),
)
save(
    "pricing",
    sql(
        """select city,arm,count(*)*42000.0/if(arm='control',20902,21098) volume,sum(variable_cm)*42000.0/if(arm='control',20902,21098) as variable from post where hr<4 group by city,arm order by all"""
    ),
)
save(
    "errors",
    sql(
        """with o as (select *,created_at::timestamp+if(ends_with(created_at,'Z'), interval '330 minutes', interval '0 minutes') as local_time from raw where not is_test and status='DELIVERED')
select 'Keep duplicate purchases' mistake,count(*) as orders,sum(gmv) gross from o where local_time>=date '2026-09-28' and hour(local_time)<4
union all select 'Treat UTC as local',count(*),sum(gmv) from d where not is_test and status='DELIVERED' and created_at::timestamp>=date '2026-09-28' and hour(created_at::timestamp)<4
union all select 'Include tests',count(*),sum(gmv) from (select *,created_at::timestamp+if(ends_with(created_at,'Z'), interval '330 minutes', interval '0 minutes') dt from d where status='DELIVERED') where dt>=date '2026-09-28' and hour(dt)<4
union all select 'Clean night orders',count(*),sum(gmv) from post where hr<4"""
    ),
)
# Pre-activity is available at assignment and avoids targeting on later purchases.
targeted = sql(
    """with z as (select pre=0 inactive,arm,count(*) as users,sum(n) as orders,sum(profit) contribution from users group by 1,2)
select inactive,arm,users,sum(users) over(partition by inactive) population,orders/users frequency,contribution/users margin from z order by 1,2"""
)
save("targeted", targeted)
