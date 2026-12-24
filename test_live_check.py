"""Simulated network only. The SQL and result comparisons run locally."""

from unittest.mock import patch
import analyst
from streamlit.testing.v1 import AppTest

plans = [
    analyst.parse("Mumbai night AOV week 4"),
    analyst.parse("Hyderabad day refund rate"),
]
with patch("analyst.translate", side_effect=plans) as api:
    t = AppTest.from_file("app.py", default_timeout=20)
    t.secrets["GEMINI_API_KEY"] = "AIzaDummy"
    t.run()
    t.sidebar.radio[0].set_value("Ask the data").run()
    assert not api.called
    next(b for b in t.button if b.label == "Run two live checks").click().run()
    r = t.session_state.live_test
    assert r["passed"] and api.call_count == 2 and "AIzaDummy" not in str(r)
    print("Simulated plans with actual SQL", [c["sql_result"] for c in r["checks"]])
with patch("analyst.translate", side_effect=plans[::-1]), patch(
    "analyst.answer"
) as query:
    assert not analyst.model_check("AIzaDummy")["passed"] and not query.called
with patch("analyst.translate", side_effect=ValueError("AIzaDummy")):
    report = analyst.model_check("AIzaDummy")
    assert not report["passed"] and "AIzaDummy" not in str(report)

from urllib.error import HTTPError
import json

with patch("analyst.time.sleep"), patch(
    "analyst.reserve_call", return_value=True
) as reserve:
    for error, n in [
        (TimeoutError(), 2),
        (analyst.InvalidPlan(), 2),
        (json.JSONDecodeError("bad", "", 0), 2),
        (analyst.Unknown(), 1),
    ] + [
        (HTTPError("", c, "", {}, None), 2 if c == 503 else 1)
        for c in (401, 403, 429, 503)
    ]:
        reserve.reset_mock()
        attempts = []
        with patch("analyst.translate", side_effect=error) as api:
            try:
                analyst.interpret("test", "stub", attempts)
            except type(error):
                pass
            else:
                raise AssertionError
            assert api.call_count == reserve.call_count == len(attempts) == n
    with patch("analyst.translate", side_effect=[TimeoutError(), plans[0]]):
        log = []
        assert analyst.interpret("test", "stub", log) == plans[0] and log == [
            "TimeoutError",
            "validated",
        ]
    with patch("analyst.translate", side_effect=TimeoutError()) as api:
        reserve.side_effect = [True, False]
        try:
            analyst.interpret("test", "stub", [])
        except analyst.BudgetExceeded:
            pass
        else:
            raise AssertionError
        assert api.call_count == 1
with patch("analyst.reserve_call", return_value=True), patch(
    "analyst.translate",
    side_effect=[
        *plans,
        analyst.parse("Bengaluru night control orders week 2"),
        dict(
            metric="ontime",
            location="Gurugram",
            period="Day",
            arm="free_delivery",
            week=0,
            mode="value",
        ),
        analyst.parse("night repeat rate"),
        analyst.parse("night contribution margin per order"),
    ],
):
    r = analyst.model_check("stub", True)
    assert r["passed"] and len(r["checks"]) == 6, r
    print([row["sql_result"] for row in r["checks"]])
