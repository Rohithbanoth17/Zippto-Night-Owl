"""Offline UI contract for the optional Groq path. No real credential used."""

from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from urllib.error import HTTPError
import io, json
import analyst

q = "During the fourth week in Mumbai, what was the mean rupee value of a nighttime basket?"
plan = analyst.parse("Mumbai AOV week 4")
t = AppTest.from_file("app.py", default_timeout=20)
t.secrets["GROQ_API_KEY"] = "gsk_dummy"
t.run()
t.sidebar.radio[0].set_value("Ask the data").run()
t.toggle[0].set_value(True).run()
with patch("analyst.translate", return_value=plan) as api:
    t.chat_input[0].set_value("Mumbai AOV week 4").run()
    assert not api.called
    t.chat_input[0].set_value(q).run()
    assert api.call_count == 1 and not t.exception
    next(b for b in t.button if b.label == "Run this interpretation").click().run()
    assert "Qwen interpretation" in t.text[-1].value and "472.74" in t.text[-1].value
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

# Exercise actual TOML scoping with gsk_dummy values only.
import tomllib

for doc in (
    'GROQ_API_KEY="gsk_dummy"',
    'groq_api_key=" gsk_dummy "',
    '[groq]\napi_key="gsk_dummy"',
    '[secrets]\nGROQ_API_KEY="gsk_dummy"',
    '[Groq]\nGROQ_API_KEY="gsk_dummy"',
):
    assert analyst.groq_setting(tomllib.loads(doc)) == (
        "gsk_dummy",
        "optional model available",
    )
for doc in (
    "",
    '[other]\napi_key="gsk_dummy"',
    'GROQ_API_KEY=""',
    "GROQ_API_KEY=42",
    'GROQ_API_KEY="sk-other"',
    'OPENAI_API_KEY="gsk_dummy"',
    'GROQ_API_KEY="gsk_dummy bad"',
):
    value, status = analyst.groq_setting(tomllib.loads(doc))
    assert value is None and "gsk_dummy" not in status
for section, name in [("groq", "api_key"), ("secrets", "GROQ_API_KEY")]:
    nested = AppTest.from_file("app.py", default_timeout=20)
    nested.secrets[section] = {name: "gsk_dummy"}
    nested.run()
    nested.sidebar.radio[0].set_value("Ask the data").run()
    assert not nested.exception and len(nested.toggle) == 1
print("Secret layout tests passed")
