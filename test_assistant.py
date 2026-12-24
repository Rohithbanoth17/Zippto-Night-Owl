"""Offline UI contract for the optional OpenAI path. No real credential used."""

from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from urllib.error import HTTPError
import io, json
import analyst

q = "During the fourth week in Mumbai, what was the mean rupee value of a nighttime basket?"
plan = analyst.parse("Mumbai AOV week 4")
t = AppTest.from_file("app.py", default_timeout=20)
t.secrets["OPENAI_API_KEY"] = "dummy"
t.run()
t.sidebar.radio[0].set_value("Ask the data").run()
t.toggle[0].set_value(True).run()
with patch("analyst.translate", return_value=plan) as api:
    t.chat_input[0].set_value("Mumbai AOV week 4").run()
    assert not api.called
    t.chat_input[0].set_value(q).run()
    assert api.call_count == 1 and not t.exception
    next(b for b in t.button if b.label == "Run this interpretation").click().run()
    assert "OpenAI interpretation" in t.text[-1].value and "472.74" in t.text[-1].value
    t.chat_input[0].set_value(q).run()
    assert api.call_count == 1 and "10 seconds" in t.warning[-1].value
for code in (401, 403, 404, 429, 500):
    e = HTTPError(
        "hidden",
        code,
        "SENSITIVE",
        {},
        io.BytesIO(json.dumps(dict(error=dict(code="insufficient_quota"))).encode()),
    )
    assert "SENSITIVE" not in analyst.safe_error(e)
with patch.object(analyst, "_calls", analyst.deque()), patch(
    "analyst.time.monotonic"
) as clock:
    for i in range(60):
        clock.return_value = 61 * (i // 8)
        assert analyst.reserve_call()
        if i == 7:
            assert not analyst.reserve_call()
    assert not analyst.reserve_call()
    clock.return_value = 3601
    assert analyst.reserve_call()
print("Model proposal, local bypass, SQL, error redaction and shared limits passed")
