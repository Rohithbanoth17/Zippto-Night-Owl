from streamlit.testing.v1 import AppTest

t = AppTest.from_file("app.py", default_timeout=30).run()
for p in t.radio[0].options:
    t.radio[0].set_value(p).run()
    print(p, len(t.exception))
    assert not t.exception
    if p == "Explore orders":
        for i, v in enumerate(["Mumbai", "Night", 4, "control", "SMUM00"]):
            t.selectbox[i].set_value(v).run()
            assert not t.exception
    if p == "Ask the data":
        t.chat_input[0].set_value("Mumbai AOV week 4").run()
        assert not t.exception and "Mumbai" in t.text[-1].value
t.radio[0].set_value("Ask the data").run()
t.chat_input[0].set_value("Rank cities by night margin per order").run()
assert "Hyderabad" in t.text[-1].value
t.radio[0].set_value("Forecast & simulator").run()
t.slider[0].set_value(10).run()
assert t.metric[-2].value == "₹-272,137.24"
