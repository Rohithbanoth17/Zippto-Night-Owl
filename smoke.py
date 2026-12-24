from streamlit.testing.v1 import AppTest

t = AppTest.from_file("app.py", default_timeout=30).run()
for p in t.sidebar.radio[0].options:
    t.sidebar.radio[0].set_value(p).run()
    print(p, len(t.exception))
    assert not t.exception
    if p == "Explore orders":
        for i, v in enumerate(["Mumbai", "Night", 4, "control", "SMUM00"]):
            t.selectbox[i].set_value(v).run()
            assert not t.exception
    if p == "Ask the data":
        t.chat_input[0].set_value("Mumbai AOV week 4").run()
        assert not t.exception and "Mumbai" in t.text[-1].value
t.sidebar.radio[0].set_value("Ask the data").run()
t.chat_input[0].set_value("Rank cities by night margin per order").run()
assert "Hyderabad" in t.text[-1].value
t.sidebar.radio[0].set_value("Forecast & simulator").run()
t.slider[0].set_value(10).run()
assert t.metric[-2].value == "−₹2,78,177.24"
t.sidebar.radio[0].set_value("Customer habits").run()
t.main.radio[0].set_value("control").run()
assert not t.exception
t.sidebar.radio[0].set_value("Explore orders").run()
t.selectbox[0].set_value("Bengaluru").run()
t.selectbox[4].set_value("SBEN04").run()
assert t.warning and not t.exception
t.sidebar.radio[0].set_value("Ask the data").run()
for q, expected in [
    ("How many daytime orders were there?", "144,383"),
    ("What was the AOV lift?", "0.209%"),
    ("What was the night refund rate?", "2.719%"),
    (
        "Which city has the most negative contribution margin per night order?",
        "Hyderabad −₹52.14",
    ),
    ("Why is Hyderabad losing more money per night order than Bengaluru?", "₹101.80"),
]:
    t.chat_input[0].set_value(q).run()
    assert not t.exception and expected in t.text[-1].value
print("Empty selection, cohort filters and conversation regression passed")
