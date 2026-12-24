"""Check saved live results and independently cross-check the planning outputs."""

import json, statistics, math
from pathlib import Path
import pandas as pd
import numpy as np
import analyst


def result(name):
    return pd.read_csv("results/" + name + ".csv")


def batch(i):
    return json.loads(Path(f"results/live/batch{i}.json").read_text())["checks"]


def check(r, case):
    q, expected, v = case
    assert r["prompt"] == q and r["expected"] == expected
    if expected is None:
        assert "sql_result" not in r
        return r.get("rejected", False)
    assert abs(v - r["reference"]) <= 0.00000051
    table = analyst.answer(analyst.validate(expected))[1]
    assert abs(table.iloc[0, 1] - v) < 0.000001
    if "sql_result" not in r:
        return False
    assert r["model_interpretation"] == expected
    return abs(r["sql_result"] - v) <= 0.00000051


cases = json.loads(Path("results/cases.json").read_text())
rows = sum([batch(i) for i in range(1, 5)], [])
for r, c in zip(rows, cases, strict=True):
    assert check(r, c) == r["passed"]
rows += batch(0)
assert len(rows) == 30 and len(set(r["prompt"] for r in rows)) == 30
print(
    "Correct without retry", sum(r["passed"] and len(r["attempts"]) == 1 for r in rows)
)
print(
    "Correct including retry",
    sum(r["passed"] for r in rows),
    "Median seconds",
    statistics.median(r["seconds"] for r in rows),
)
for r in batch(5):
    assert check(r, next(c for c in cases if c[0] == r["prompt"])) == r["passed"]
    print("Retest", r["passed"], r["prompt"])
# Independent scenario reconciliation to the SQL aggregates
s = result("stress")
for name, g in s.groupby("Scenario"):
    t = g.set_index("City")
    assert (
        abs(t.at["Network", "Contribution"] - t.drop("Network").Contribution.sum())
        < 0.01
    )
    assert abs(t.at["Network", "Orders"] - t.drop("Network").Orders.sum()) < 0.001
for r in s.itertuples():
    loc = "All" if r.City == "Network" else r.City
    x = (
        result("dashboard")
        .query("loc==@loc and period=='Night' and w==0")
        .set_index("variant")
    )
    arm = "control" if r.Scenario == "Restore fee" else "All"
    variable = (x.at[arm, "cm"] + x.at[arm, "fixed"]) / x.at[arm, "orders"]
    fixed = x.at["All", "fixed"] / 2
    assert math.ceil(fixed / variable) == r.Breakeven
    assert abs(r.Orders * variable - fixed - r.Contribution) < 0.01
m = result("matched")
assert abs(m.Change[0] - m.Change[1] - result("sensitivity").DayGap[0]) < 0.001
assert result("sensitivity").Adopters.is_monotonic_decreasing
print("20 scenario and cohort checks passed")

failures = {r["prompt"] for r in rows if not r["passed"]}
assert len(failures) == 4
assert {r["prompt"] for r in batch(6)} == failures
for row in batch(6):
    assert check(row, next(c for c in cases if c[0] == row["prompt"])) and row["passed"]
print("Final targeted retest passed")
