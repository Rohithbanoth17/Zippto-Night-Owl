"""Recompute six live benchmarks from raw CSVs without dashboard code."""

import csv, datetime as dt, json, sys
from collections import Counter
from decimal import Decimal as D


def rows(name):
    with open("data/" + name + ".csv") as f:
        yield from csv.DictReader(f)


stores = {r["store_id"]: r for r in rows("stores")}
arms = {r["customer_id"]: r["experiment_group"] for r in rows("experiment_assignment")}
rider = {
    int(r["hour"]): D(r["rider_cost_per_order"]) for r in rows("cost_rider_by_hour")
}
with open("data/cost_sheet.json") as f:
    cost = json.load(f, parse_float=D)
seen = set()
m = []
extra = []
h = {}
refund = {}
control = 0
ontime = []
buyers = Counter()
contribution = []
for r in rows("orders"):
    k = r["order_id"]
    if k in seen or r["is_test"] == "True":
        continue
    seen.add(k)
    g = D(r["gmv"])
    if r["status"] == "REFUNDED":
        refund[k.removesuffix("-R")] = -g
        continue
    if r["status"] != "DELIVERED":
        continue
    t = dt.datetime.fromisoformat(r["created_at"])
    if t.tzinfo:
        t = t.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    day = (t.date() - dt.date(2026, 9, 28)).days
    if day < 0:
        continue
    city = stores[r["store_id"]]["city"]
    if city == "Gurugram" and 42 <= day < 49 and t.hour >= 4:
        extra.append(g)
    if t.hour < 4:
        if 21 <= day < 28 and city == "Mumbai":
            m.append(g)
        if (
            7 <= day < 14
            and city == "Bengaluru"
            and arms[r["customer_id"]] == "control"
        ):
            control += 1
        buyers[r["customer_id"]] += 1
        contribution.append(
            cost["gross_margin_on_goods"] * (g - D(r["discount"]))
            + D(r["delivery_fee"])
            - rider[t.hour]
            - cost["packaging_cost_per_order"]
        )
    else:
        if city == "Hyderabad":
            h[k] = g
        if city == "Gurugram" and arms[r["customer_id"]] == "free_delivery":
            ontime.append(D(r["delivered_minutes"]) <= D(r["promised_minutes"]))
fixed = (
    56
    * sum(s["night_enabled"] == "True" for s in stores.values())
    * cost["night_store_cost_per_store_per_night_inr"]
)
values = [
    sum(m) / len(m),
    100 * sum(refund.get(i, 0) for i in h) / sum(h.values()),
    D(control),
    D(100) * sum(ontime) / len(ontime),
    D(100) * sum(n >= 2 for n in buyers.values()) / len(buyers),
    (sum(contribution) - fixed) / len(contribution),
]
print(values)
print("Gurugram week 7 daytime AOV", len(extra), sum(extra), sum(extra) / len(extra))
if len(sys.argv) > 1:
    with open(sys.argv[1]) as f:
        report = json.load(f)
    for row, value in zip(report["checks"], values, strict=True):
        assert row["expected"] == row.get("model_interpretation") and round(
            value, 6
        ) == D(str(row.get("sql_result"))), row
        print("PASS", row["prompt"], row["sql_result"])
