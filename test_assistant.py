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

# Exercise actual TOML scoping with dummy values only.
import tomllib

for doc in (
    'OPENAI_API_KEY="dummy"',
    'openai_api_key=" dummy "',
    '[openai]\napi_key="dummy"',
    '[secrets]\nOPENAI_API_KEY="dummy"',
    '[OpenAI]\nOPENAI_API_KEY="dummy"',
):
    assert analyst.openai_setting(tomllib.loads(doc)) == (
        "dummy",
        "optional model available",
    )
for doc in (
    "",
    '[other]\napi_key="dummy"',
    'OPENAI_API_KEY=""',
    "OPENAI_API_KEY=42",
    'OPENAI_API_KEY="dummy bad"',
):
    value, status = analyst.openai_setting(tomllib.loads(doc))
    assert value is None and "dummy" not in status
for section, name in [("openai", "api_key"), ("secrets", "OPENAI_API_KEY")]:
    nested = AppTest.from_file("app.py", default_timeout=20)
    nested.secrets[section] = {name: "dummy"}
    nested.run()
    nested.sidebar.radio[0].set_value("Ask the data").run()
    assert not nested.exception and len(nested.toggle) == 1
print("Secret layout tests passed")

from tempfile import TemporaryDirectory
from pathlib import Path

with TemporaryDirectory() as directory:
    path = Path(directory) / "secrets.toml"
    config = {"OPENAI_API_KEY": "dummy", "CONFIG_TEST": "zippto_v2"}
    for primary, env in [(config, {}), ({}, config)]:
        key, status = analyst.runtime_setting(primary, env, [path])
        assert key == "dummy" and "confirmed" in status and "dummy" not in status
    assert analyst.runtime_setting({}, {"OPENAI_API_KEY": "dummy"}, [path])[0] is None
    path.write_text('OPENAI_API_KEY="dummy"\nCONFIG_TEST="zippto_v2"')
    assert analyst.runtime_setting({}, {}, [path])[0] == "dummy"
    path.write_text('OPENAI_API_KEY="dummy"')
    assert analyst.runtime_setting({}, {}, [path])[0] is None
print("Marker routing and isolation passed")

# Distinguish blank mounts from valid TOML comments without echoing any data.
with TemporaryDirectory() as directory:
    file = Path(directory) / "secrets.toml"
    for text, expected in [
        ("  \n", "empty configuration"),
        ("# Instructions", "only TOML comments"),
        ('# OPENAI_API_KEY = "dummy"\n# CONFIG_TEST = "zippto_v2"', "commented out"),
        ('OPENAI_API_KEY = "dummy', "syntax error"),
    ]:
        file.write_text(text)
        key, status = analyst.runtime_setting({}, {}, [file])
        assert key is None and expected in status and "dummy" not in status
print("Safe TOML diagnostics passed")
