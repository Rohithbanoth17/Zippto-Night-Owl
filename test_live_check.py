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
