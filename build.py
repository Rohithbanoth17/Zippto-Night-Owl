import duckdb, numpy as np, pandas as pd
from scipy import stats
from pathlib import Path

out = Path("results")
out.mkdir(exist_ok=True)
c = duckdb.connect()
c.execute(open("clean.sql").read())


def query(q):
    return c.sql(q).df()


def save(df, name):
    df.to_csv(out / (name + ".csv"), index=False, float_format="%.12g")
    return df


qs = open("questions.sql").read().strip()[:-1].split(";")
titles = [
    "Delivered · 16 weeks",
    "Net GMV by rank",
    "Night share %",
    "Gross AOV",
    "On time %",
    "Contribution / order",
    "Lowest night CM / order",
    "Night repeat %",
    "Refund %",
    "Duplicate rows",
    "Raw UTC rows",
    "Night orders / assigned user and lift",
]
questions = [
    line.split(". ", 1)[1].replace("**", "")
    for line in Path("data/questions.md").read_text().splitlines()
    if line.split(". ")[0].isdigit()
]
notes = [
    "All 16 weeks. Count each delivered ID once.",
    "Rank by gross GMV less linked refunds.",
    "Denominator is all post-launch deliveries.",
    "Use gross basket value before discounts.",
    "Delivered minutes at or below promise.",
    "Divide total contribution including idle shifts by deliveries.",
    "Rank city averages, not total losses.",
    "Distinct buyers with at least two night orders divided by all night buyers.",
    "Sum of refund amounts divided by gross GMV.",
    "Includes repeated refund IDs as well as repeated purchase IDs.",
    "Count before deduplication and test exclusions.",
    "Free rate, control rate, relative percentage lift. All assigned customers included.",
]
answers = []
for i, (title, q) in enumerate(zip(titles, qs), 1):
    df = query(q)
    answers.append(
        [
            i,
            title,
            " · ".join(" ".join(map(str, row)) for row in df.values.tolist()),
            q.strip(),
            questions[i - 1],
            notes[i - 1],
        ]
    )
save(
    pd.DataFrame(
        answers, columns=["Q", "Measure", "Answer", "SQL", "Question", "Definition"]
    ),
    "answers",
)
u = query("from users")
assert len(u) == u.customer_id.nunique() == 42000
assert query("select count(*) from orders").iat[0, 0] == 316981
assert abs(query("select sum(cost) from ledger").iat[0, 0] - 2300 * 896) < 0.01
assert query("select countif(refunded>0) from orders").iat[0, 0] == 10005
tests = []


def compare(label, x, y=None):
    means = []
    v = []
    for group in ["control", "free_delivery"]:
        mask = u.arm == group
        a = x[mask]
        b = y[mask] if y is not None else a * 0 + 1
        m = a.mean() / b.mean()
        means.append(m)
        v.append(((a - m * b) / b.mean()).var() / len(a))
    delta = means[1] - means[0]
    se = np.sqrt(sum(v))
    tests.append(
        [
            label,
            *means,
            delta,
            delta - 1.96 * se,
            delta + 1.96 * se,
            2 * stats.norm.sf(abs(delta / se)),
        ]
    )


for col in ["pre", "spend", "converted", "n", "profit", "total_cm", "daytime"]:
    compare(col, u[col])
for label, x, y in [
    ("Orders / buyer", u.n, u.converted),
    ("AOV", u.sales, u.n),
    ("Variable CM / order", u.profit, u.n),
]:
    compare(label, x, y)
w = u[["w" + str(i) for i in range(1, 9)]]
for col in w:
    compare(col, w[col])
compare(
    "Late minus early / week", w.iloc[:, 4:].mean(axis=1) - w.iloc[:, :4].mean(axis=1)
)
print(
    save(
        pd.DataFrame(
            tests, columns=["Metric", "Control", "Free", "Change", "Low", "High", "p"]
        ),
        "experiment",
    )
    .round(5)
    .to_string(index=False)
)
print(
    "srm,city",
    stats.chisquare(u.arm.value_counts()).pvalue,
    stats.chi2_contingency(pd.crosstab(u.city, u.arm)).pvalue,
)
print(u.groupby(u.n > 0)[["pre", "daytime"]].agg(["mean", "size"]))
print(
    query(
        "select arm,countif(delivery_fee!=if(arm='control',25,0)) errors from post where hr<4 group by arm"
    )
)
print(
    query(
        "select countif(city!=canonical),countif((hour(created_at::timestamp)<4)!=(hour(ist)<4)),countif(ist<date '2026-09-28' and hour(ist)<4) from (select d.*,s.city canonical,created_at::timestamp+if(ends_with(created_at,'Z'),interval '330 minutes',interval '0 minutes') ist from d join s using(store_id) where status='DELIVERED' and not is_test)"
    )
)
print(
    query(
        "select count(*) from (select distinct * exclude(city,created_at,source_system), created_at::timestamp+if(ends_with(created_at,'Z'),interval '330 minutes',interval '0 minutes') ist from raw)"
    )
)
econ = save(
    query(
        """select city,band,count(order_id) orders,avg(gmv) basket,avg(discount) discount,avg(delivery_fee) fee,avg(revenue) revenue,avg(rider) rider,7 pack,sum(cost)/count(order_id) overhead,sum(coalesce(variable_cm,0)-cost)/count(order_id) cm,sum(coalesce(variable_cm,0)-cost) contribution,avg(refunded) refund from ledger group by all order by 2,1"""
    ),
    "economics",
)
print(econ.round(2).to_string(index=False))
daily = query(
    "select dt,count(*) n from post where hr<4 group by dt order by dt"
).n.values
print("weekly", daily.reshape(-1, 7).sum(1))
# Precompute unique buyers for every supported filter combination
c.execute(
    """create table base as select city,store_id,band,arm,1+(dt-date '2026-09-28')//7 as week, customer_id,gmv,variable_cm,cost,timely,refunded from ledger"""
)
frames = []
for location in ["'All'", "city", "store_id"]:
    for band in ["'All'", "band"]:
        for arm in ["'All'", "arm"]:
            for week in ["0", "week"]:
                frames.append(
                    query(
                        f"""with clients as (select {location} loc,{band} period,{arm} variant,{week} w,customer_id,count(customer_id) n,sum(gmv) gross,sum(variable_cm) v,sum(cost) fixed,sum(timely::int) ok,sum(refunded) refunds from base group by all)
    select loc,period,variant,w,sum(n) orders,sum(gross) gmv,sum(v)-sum(fixed) cm,sum(fixed) fixed,100*countif(n>=2)/count(customer_id) repeat_pct,100*sum(ok)/sum(n) ontime,sum(refunds) refunds from clients group by all"""
                    )
                )
save(pd.concat(frames).sort_values(["loc", "period", "variant", "w"]), "dashboard")
save(query("select distinct city,store_id from post order by all"), "stores")
save(
    query(
        "select city,store_id,dt,count(order_id) orders,sum(coalesce(variable_cm,0)-cost) cm from ledger where band='Night' group by all order by all"
    ),
    "nights",
)
# Compare same-weekday means over equal rolling origins
rows = []
for k in [7, 14, 28]:
    for h in [7, 28]:
        for t in range(28, 57 - h, 7):
            y = daily[t : t + h]
            pred = np.tile(daily[t - k : t].reshape(-1, 7).mean(0), h // 7)
            rows.append([k, h, t, abs(y - pred).sum(), y.sum(), pred.sum()])
bt = save(
    pd.DataFrame(
        rows,
        columns=[
            "history",
            "horizon",
            "origin",
            "absolute_error",
            "actual",
            "predicted",
        ],
    ),
    "validation",
)
print(bt)
k = int(bt[bt.horizon == 28].sort_values("absolute_error").iloc[0].history)
save(
    pd.DataFrame(
        dict(
            date=pd.date_range("2026-11-23", periods=28),
            orders=np.tile(daily[-k:].reshape(-1, 7).mean(0), 4),
        )
    ),
    "benchmark",
)
save(
    query(
        """with active as (select distinct customer_id,wk,min(wk) over(partition by customer_id) cohort from post where hr<4)
select cohort,wk,count(*) buyers from active group by all order by all"""
    ),
    "cohorts",
)
save(
    query(
        """select hr,city,count(*) orders,avg(gmv) basket,avg(discount) discount,avg(delivery_fee) fee,avg(revenue) revenue,avg(rider) rider,7 pack,avg(cost) overhead,avg(variable_cm-cost) cm from ledger join post using(order_id,city,gmv,discount,delivery_fee,revenue,rider,variable_cm) group by all order by all"""
    ),
    "hours",
)
print(
    query(
        """select countif(o.gmv<=0 or o.discount>o.gmv or o.discount<0),countif(o.refunded>o.gmv),countif(r.rider_id is null),countif(o.hr<4 and not o.night_enabled) from orders o left join 'data/riders.csv' r using(rider_id)"""
    ).values
)
print(
    query(
        """select countif(city<>canonical),countif((hour(created_at::timestamp)<4)!=(hour(ist)<4)) from (select d.*,s.city canonical,created_at::timestamp+if(ends_with(created_at,'Z'),interval '330 minutes',interval '0 minutes') ist from d join s using(store_id) where status='DELIVERED' and not is_test)"""
    ).values
)
print(
    query(
        "select countif(is_test),countif((source_system='legacy_pos')!=ends_with(created_at,'Z')) from raw"
    ).values
)
print(query("select countif(n>=2),countif(n>0) from users").values)
print(
    query(
        "select city,store_id,sum(cm) from 'results/nights.csv' group by all order by 3 desc limit 6"
    )
)
print(
    query(
        "select city, count(*) nn,avg(variable_cm) v,sum(variable_cm)*42000/20902-515200 projected from post where hr<4 and arm='control' group by all"
    )
)
print(
    query(
        "select avg(discount),avg(revenue),avg(delivery_fee),avg(rider),avg(variable_cm) from post where hr<4"
    )
)
# Reweight control outcomes to the full experiment population, zeros included
policy = []
for city in sorted(u.city.unique()):
    x = query(
        f"""select a.customer_id,coalesce(sum(variable_cm),0) cm from a left join post p on a.customer_id=p.customer_id and p.hr<4 and p.city='{city}' where a.experiment_group='control' group by 1"""
    ).cm
    mean = x.mean() * len(u) - 515200
    half = 1.96 * x.sem() * len(u)
    policy.append([city, mean, mean - half, mean + half])
save(pd.DataFrame(policy, columns=["City", "Paid CM", "Low", "High"]), "policy")
save(
    u.groupby(u.n > 0)
    .agg(users=("n", "size"), pre=("pre", "mean"), post=("daytime", "mean"))
    .reset_index(),
    "habits",
)
# Counts refer to the canonical SQL row selection
audit = query(
    """select countif(raw.city<>s.city) raw_city,countif(ends_with(created_at,'Z')) utc_rows,countif((hour(created_at::timestamp)<4)<>(hour(created_at::timestamp+if(ends_with(created_at,'Z'),interval '330 minutes',interval '0 minutes'))<4)) raw_switch from raw join s using(store_id)"""
)
assert audit.values.tolist() == [[102359, 102224, 17710]]
assert (
    query("select count(*) from d join s using(store_id) where d.city<>s.city").iat[
        0, 0
    ]
    == 101255
)
assert query(
    "select countif(d.city<>orders.city),countif((hour(d.created_at::timestamp)<4)<>(hr<4)) from d join orders using(order_id)"
).values.tolist() == [[95260, 15484]]
assert query("select count(*) from nights").iat[0, 0] == 896
assert query("select count(*) from ledger where arm='Idle'").iat[0, 0] == 0
save(audit, "audit")
