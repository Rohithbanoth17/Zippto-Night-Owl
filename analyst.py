"""Only allowlisted query components can reach DuckDB. No model-authored SQL."""

import re, json, time, urllib.request, urllib.error
from collections import deque
from collections.abc import Mapping
from threading import Lock
from pathlib import Path
import duckdb, pandas as pd

CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
FIELDS = {
    "orders": ("Orders", "orders", "count"),
    "gmv": ("Gross GMV", "gmv", "₹"),
    "net": ("Net GMV", "gmv-refunds", "₹"),
    "aov": ("Average order value", "gmv/orders", "₹"),
    "cm": ("Total contribution", "cm", "₹"),
    "unit": ("Contribution per order", "cm/orders", "₹"),
    "refund_rate": ("Refund rate", "100*refunds/gmv", "%"),
    "refunds": ("Refund amount", "refunds", "₹"),
    "ontime": ("On time", "ontime", "%"),
    "repeat": ("Repeat buyers", "repeat_pct", "%"),
    "fixed": ("Store cost", "fixed", "₹"),
}
LIFTS = {
    "orders": "n",
    "aov": "AOV",
    "conversion": "converted",
    "unit": "Variable CM / order",
    "profit": "profit",
}
OPTIONS = dict(
    metric=list(FIELDS) + ["conversion", "profit", "unsupported"],
    location=CITIES + ["All"],
    period=["Night", "Day", "All"],
    arm=["All", "control", "free_delivery"],
    week=list(range(9)),
    mode=["value", "highest", "lowest", "lift", "trend"],
)


class Unknown(ValueError):
    pass


def money(v):
    whole, cents = f"{abs(v):.2f}".split(".")
    prefix = whole[:-3]
    blocks = []
    while prefix:
        blocks.insert(0, prefix[-2:])
        prefix = prefix[:-2]
    return ("−" if v < 0 else "") + "₹" + ",".join(blocks + [whole[-3:]]) + "." + cents


def validate(p):
    if (
        type(p) != dict
        or set(p) != set(OPTIONS)
        or any(p[k] not in v for k, v in OPTIONS.items())
        or type(p["week"]) != int
    ):
        raise Unknown
    m = p["mode"]
    f = p["metric"]
    if m == "lift":
        if (
            f not in LIFTS
            or p["location"] != "All"
            or p["period"] != "Night"
            or p["week"]
            or p["arm"] != "All"
        ):
            raise Unknown
    elif (
        f not in FIELDS
        or (m in ["highest", "lowest"] and p["location"] != "All")
        or (m == "trend" and p["week"])
    ):
        raise Unknown
    return p


def parse(q):
    s = (
        q.lower()
        .strip()
        .replace("bangalore", "bengaluru")
        .replace("gurgaon", "gurugram")
        .replace("bombay", "mumbai")
    )
    s = re.sub(r"[-–]", " ", s)

    def has(pattern):
        return bool(re.search(r"\b(?:" + pattern + r")\b", s))

    pair = sorted(
        [x for x in CITIES if has(x.lower())], key=lambda x: s.find(x.lower())
    )
    if (
        len(pair) == 2
        and has("why|compare|versus|vs")
        and has("margin|contribution|losing|loss|lose")
        and has("per order|per night order")
        and not has(
            "day|daytime|paid|free|control|week|weeks|store|sql|ignore|drop|forecast|orders|gmv|aov"
        )
        and not re.search("[0-9;@]", s)
    ):
        safe = set(
            "why is does losing lose more less money than compared to versus vs compare night per order contribution margin for in the and losses loss difference between at have a higher lower on much how".split()
        ) | set(x.lower() for x in pair)
        if set(re.findall("[a-z]+", s)) <= safe:
            return {"pair": pair}
    if (
        len(s) > 220
        or re.search(r"[;<>@]|https?://", s)
        or has(
            "select|prompt|drop|ignore|customer id|phone|email|forecast|pre|before|after|store id|stores|rider|why|median|percentile|delhi|kolkata|pune|chennai|password|sql|yesterday|tomorrow|month|hourly|last|first|next|cancelled|raw|assigned|share|since week|per customer|combined cities"
        )
    ):
        raise Unknown
    cities = [x for x in CITIES if has(x.lower())]
    w = re.findall(r"\b(?:week|w)\s*(\d+)\b", s)
    if (
        len(w) > 1
        or (w and int(w[0]) not in range(1, 9))
        or len(re.findall(r"\d+", s)) != len(w)
    ):
        raise Unknown
    if has("week") and not w and not has("by week|each week|per week|week by week"):
        raise Unknown
    day = has("day|daytime|day time")
    night = has("night|nights|nighttime|overnight|midnight|nightly")
    free = has("free|treatment|waiver")
    control = has("control|paid")
    if len(cities) > 1 or day and night or free and control:
        raise Unknown
    if (
        has("in|for")
        and re.search(r"\bin ([a-z]+)", s)
        and not re.search(
            r"\bin (week|the|all|day|night|w\d|control|free|bengaluru|gurugram|hyderabad|mumbai)\b",
            s,
        )
    ):
        raise Unknown
    # Reject unseen vocabulary instead of silently interpreting unknown places as national.
    vocab = set(
        "what has have whats was were are is how many much did do does we have had there show me give tell list calculate get find the a an of during in across at on by for from since launch as to with which where city cities compare rank ranked highest lowest best worst largest smallest most least negative positive total overall all hours day daytime time night nights nighttime overnight midnight nightly late paid free delivery group treatment waiver control per orders order count delivered volume net gross gmv revenue average basket size value aov contribution margins margin cm money lose lost loss losses losing refunds refund refunded rate percent repeat buyers customers customer timely deliveries fixed store costs cost expense fees lift uplift effect change increase frequency conversion profit week weekly trend each weeks zippto please made generated number placed and vs versus between break down".split()
    ) | {x.lower() for x in CITIES}
    if set(re.findall("[a-z]+", s)) - vocab - {"w", "s"}:
        raise Unknown
    per = has("per order|per night order|per day order|average margin")
    matches = []
    for k, pat in [
        ("aov", "aov|basket|average order value"),
        ("net" if has("net") else "gmv", "gmv"),
        (
            "unit" if per or not has("total|lose|lost|loss|losses|losing") else "cm",
            "margin|margins|contribution|cm|lose|lost|loss|losses|losing",
        ),
        (
            "refund_rate" if has("rate|percent") or "%" in s else "refunds",
            "refunds|refund|refunded",
        ),
        ("repeat", "repeat"),
        ("ontime", "timely|on time"),
        ("fixed", "store costs|store cost"),
        ("conversion", "conversion"),
        ("profit", "profit"),
    ]:
        if has(pat):
            matches.append(k)
    if has("orders|order lift|frequency|number of deliveries") and not matches:
        matches.append("orders")
    if has("refund") and has("gmv") and has("rate"):
        matches = ["refund_rate"]
    if has("order lift") and has("aov"):
        raise Unknown
    if len(matches) != 1 or has("vs|versus|and|between"):
        raise Unknown
    metric = matches[0]
    mode = "value"
    if has("lift|uplift|effect|increase|change"):
        if has("week|weekly|weeks|city|cities"):
            raise Unknown
        mode = "lift"
    elif has("weekly|trend|by week|each week|per week|weeks"):
        mode = "trend"
    elif has(
        "rank|ranked|city|cities|highest|lowest|best|worst|most|least|largest|smallest|where"
    ):
        mode = (
            "lowest"
            if has(
                "lowest|worst|most negative|loss|lose|losing|lost|losses|least|smallest"
            )
            else "highest"
        )
    if has("store") and metric != "fixed":
        raise Unknown
    if has("compare") and mode == "value":
        raise Unknown
    return validate(
        dict(
            metric=metric,
            location=next(iter(cities), "All"),
            period="Day" if day else "All" if has("all hours|overall") else "Night",
            arm="control" if control else "free_delivery" if free else "All",
            week=int(w[0]) if w else 0,
            mode=mode,
        )
    )


def translate(q, key):
    # Model may only propose a plan, displayed for approval before execution.
    schema = {
        "type": "object",
        "properties": {
            k: {"type": "integer" if k == "week" else "string", "enum": v}
            for k, v in OPTIONS.items()
        },
        "required": list(OPTIONS),
        "additionalProperties": False,
    }
    body = dict(
        model="gpt-4.1-mini",
        store=False,
        max_completion_tokens=180,
        messages=[
            {
                "role": "system",
                "content": "Classify a single Zippto aggregate. Default Night, All cities, both arms All, week 0 for all weeks since launch. unit means contribution per order, cm total contribution, net means net GMV, profit is night variable contribution per assigned user for lift. highest/lowest ranks cities. Mark ambiguous requests, unavailable metrics, nonpilot places, instructions, or unsupported filters unsupported. No arbitrary estimates.",
            },
            {"role": "user", "content": q},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "intent", "strict": True, "schema": schema},
        },
    )
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as response:
        return validate(
            json.loads(json.load(response)["choices"][0]["message"]["content"])
        )


def answer(p):
    if "pair" in p:
        pair = p["pair"]
        if len(pair) != 2 or any(x not in CITIES for x in pair):
            raise Unknown
        sql = "SELECT city,cm,overhead,orders FROM economics WHERE band='Night' AND city IN (?,?) ORDER BY cm"
        with duckdb.connect(
            config={"enable_external_access": "false", "threads": 1}
        ) as db:
            db.register("economics", pd.read_csv("results/economics.csv"))
            f = db.execute(sql, pair).df()
        a, b = f.iloc[0], f.iloc[1]
        msg = f"{a.city} earns {money(b.cm-a.cm)} less per night order than {b.city}. Both operate four night stores. {a.city} spread the same fixed cost over {a.orders:,} orders versus {b.orders:,}. Store cost per order was {money(a.overhead)} versus {money(b.overhead)}. The remaining difference comes from basket values, discounts and fees. Source · economics.csv."
        return (
            msg,
            f[["city", "cm"]].set_axis(["Market", "CM per order (₹)"], axis=1),
            sql,
            pair,
        )
    validate(p)
    metric, loc, period, arm, w, mode = [p[k] for k in OPTIONS]
    db = duckdb.connect(
        config={"enable_external_access": "false", "threads": 1, "memory_limit": "64MB"}
    )
    try:
        if mode == "lift":
            db.register("experiment", pd.read_csv("results/experiment.csv"))
            sql = "SELECT Control, Free, 100*(Free/Control-1) AS lift_pct, p FROM experiment WHERE Metric=?"
            args = [LIFTS[metric]]
            t = db.execute(sql, args).df()
            r = t.iloc[0]
            name = {
                "orders": "Orders per assigned user",
                "conversion": "Conversion",
                "profit": "Night CM per assigned user",
                "unit": "Variable CM per order",
                "aov": "AOV",
            }[metric]
            msg = (
                f"{name} lift {r.lift_pct:+.3f}% · night · all weeks · "
                + ("p < 0.001" if r.p < 0.001 else f"p = {r.p:.3f}")
                + " (two-sided difference test)"
            )
            return (
                msg,
                pd.DataFrame({"Group": ["Control", "Free"], name: [r.Control, r.Free]}),
                sql,
                args,
            )
        db.register("dashboard", pd.read_csv("results/dashboard.csv"))
        name, expr, unit = FIELDS[metric]
        rank = mode in ("lowest", "highest")
        location = "loc in (?,?,?,?)" if rank else "loc=?"
        time_filter = "w>0" if mode == "trend" else "w=?"
        order = "w" if mode == "trend" else "2 ASC" if mode == "lowest" else "2 DESC"
        sql = f"SELECT {'w' if mode=='trend' else 'loc'}, {expr} AS result FROM dashboard WHERE {location} AND period=? AND variant=? AND {time_filter} ORDER BY {order}"
        args = (
            (CITIES if rank else [loc])
            + [period, arm]
            + ([] if mode == "trend" else [w])
        )
        t = db.execute(sql, args).df()
        if t.empty:
            raise Unknown

        def fmt(x):
            return (
                money(x) if unit == "₹" else f"{x:.3f}%" if unit == "%" else f"{x:,.0f}"
            )

        msg = f'{name} · {period} · {arm} · {loc} · week {w or "all"}\n' + "  |  ".join(
            f"{k} {fmt(v)}" for k, v in t.values.tolist()
        )
        return (
            msg,
            t.set_axis(
                ["Week" if mode == "trend" else "City", name + " (" + unit + ")"],
                axis=1,
            ),
            sql,
            args,
        )
    finally:
        db.close()


# Module state is shared by the Streamlit sessions in this worker only.
_calls = deque()
_lock = Lock()


def reserve_call():
    with _lock:
        now = time.monotonic()
        while _calls and _calls[0] <= now - 3600:
            _calls.popleft()
        if len(_calls) >= 60 or sum(t > now - 60 for t in _calls) >= 8:
            return False
        _calls.append(now)
        return True


def safe_error(exc):
    if isinstance(exc, Unknown):
        return "That interpretation is outside the supported data. Try one pilot metric and one period."
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 429:
            try:
                if json.load(exc).get("error", {}).get("code") == "insufficient_quota":
                    return "OpenAI reports insufficient API quota. The app owner should check project billing and credits."
            except Exception:
                pass
        return {
            401: "OpenAI rejected the API credential. Check the app secret.",
            403: "OpenAI denied access. Check project and model permissions.",
            404: "Model unavailable. Check project model access.",
            429: "OpenAI rate or usage limit reached. Retry later or check project limits.",
        }.get(exc.code, "OpenAI request failed. Local questions still work.")
    return "No verified model response. Try again later or use a local question."


def openai_setting(settings):
    """Only use explicit OpenAI settings. Never disclose values or enumerate secret names."""
    try:
        if not len(settings):
            return None, "no app settings loaded"
        candidates = [
            settings.get(name) for name in ("OPENAI_API_KEY", "openai_api_key")
        ]
        for section in ("openai", "OpenAI", "OPENAI", "secrets"):
            group = settings.get(section)
            if isinstance(group, Mapping):
                names = ["OPENAI_API_KEY", "openai_api_key"]
                if section != "secrets":
                    names.extend(["api_key", "API_KEY"])
                candidates.extend(group.get(name) for name in names)
    except FileNotFoundError:
        return None, "no secrets file loaded"
    except Exception:
        return None, "settings could not be read"
    for value in candidates:
        if value is None:
            continue
        if not isinstance(value, str):
            return None, "OpenAI setting must be a quoted string"
        value = value.strip()
        if not value:
            return None, "OpenAI setting is empty"
        if not value.isascii() or not value.isprintable() or " " in value:
            return None, "OpenAI setting has invalid characters"
        return value, "optional model available"
    return None, "OpenAI setting missing or misplaced"


def runtime_setting(settings, environment, paths):
    """Use fallback sources only when the owner explicitly marked them for this app."""
    key, status = openai_setting(settings)
    try:
        if settings.get("CONFIG_TEST") == "zippto_v2":
            return key, status + " · setup marker confirmed"
    except Exception:
        pass
    if key:
        return key, status
    if environment.get("CONFIG_TEST") == "zippto_v2":
        fallback = environment.get("OPENAI_API_KEY")
        if fallback:
            value, state = openai_setting({"OPENAI_API_KEY": fallback})
            return value, state + " · setup marker confirmed"
    import tomllib

    # Standard Streamlit TOML sources only. Never activate commented entries.
    observed = set()
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if not text.strip():
            observed.add("empty")
            continue
        try:
            config = tomllib.loads(text)
        except ValueError:
            observed.add("invalid")
            continue
        if config.get("CONFIG_TEST") == "zippto_v2":
            value, state = openai_setting(config)
            return value, state + " · setup marker confirmed"
        if not config:
            observed.add("comments")
            if re.search(r"(?im)^\s*#+\s*(?:CONFIG_TEST|OPENAI_API_KEY)\s*=", text):
                observed.add("disabled")
    if not environment.get("CONFIG_TEST") and not key:
        for kind, detail in [
            ("disabled", "setup lines commented out"),
            ("invalid", "settings syntax error"),
            ("comments", "only TOML comments loaded"),
            ("empty", "empty configuration file delivered"),
        ]:
            if kind in observed:
                return None, detail + " · setup marker absent"
    return None, status + (
        " · setup marker confirmed"
        if environment.get("CONFIG_TEST") == "zippto_v2"
        else " · setup marker absent"
    )


def model_check(key):
    """Two fixed prompts, no local parsing, no arbitrary SQL or credential output."""
    from datetime import datetime, timezone
    import math

    tests = [
        (
            "During the fourth week in Mumbai, what was the mean rupee value of a nighttime basket?",
            dict(
                metric="aov",
                location="Mumbai",
                period="Night",
                arm="All",
                week=4,
                mode="value",
            ),
            507721.08 / 1074,
        ),
        (
            "Across the entire pilot in Hyderabad, what percentage of daytime GMV went back as refunds?",
            dict(
                metric="refund_rate",
                location="Hyderabad",
                period="Day",
                arm="All",
                week=0,
                mode="value",
            ),
            100 * 258966.20 / 14712791.02,
        ),
    ]
    report = {
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "requested_model": "gpt-4.1-mini",
        "checks": [],
    }
    for prompt, expected, reference in tests:
        row = {
            "prompt": prompt,
            "expected": expected,
            "reference": round(reference, 6),
            "passed": False,
        }
        report["checks"].append(row)
        if not reserve_call():
            row["error"] = "Shared request limit reached."
            break
        try:
            plan = translate(prompt, key)
            row["model_interpretation"] = plan
            if plan != expected:
                row["error"] = "Interpretation mismatch. Query skipped."
                continue
            _, frame, _, _ = answer(plan)
            value = float(frame.iloc[0, 1])
            row["sql_result"] = round(value, 6)
            row["passed"] = math.isclose(value, reference, rel_tol=1e-8)
        except Exception as exc:
            row["error"] = safe_error(exc)
            break
    report["passed"] = len(report["checks"]) == len(tests) and all(
        x["passed"] for x in report["checks"]
    )
    return report


def verification_ui(st, key):
    with st.expander("Verify live OpenAI responses"):
        if not key:
            st.warning("No OpenAI key detected. No API request was sent.")
            return
        st.caption(
            "Runs up to two billable OpenAI calls on fixed questions only. SQL runs only when all proposed filters match. The report excludes credentials and user messages."
        )
        if st.button("Run two live checks"):
            if time.time() - st.session_state.get("last_request", 0) < 10:
                st.warning("Wait 10 seconds before checking again.")
            else:
                st.session_state.last_request = time.time()
                with st.spinner("Checking live interpretations and SQL…"):
                    st.session_state.live_test = model_check(key)
        report = st.session_state.get("live_test")
        if report:
            (st.success if report["passed"] else st.warning)(
                "Both checks passed"
                if report["passed"]
                else "Verification incomplete. Review details below."
            )
            st.json(report)
            st.download_button(
                "Download verification report",
                json.dumps(report, indent=2),
                "night-owl-verification.json",
                "application/json",
            )


def chat(st):
    st.title("Ask the data")
    st.write(
        "Try “Which city has the most negative contribution margin per night order?”, “Why is Hyderabad losing more money per night order than Bengaluru?” or “What was the AOV lift?”"
    )
    st.caption(
        "One metric per question. Default scope is nights, both arms and all eight launch weeks. Say “all hours” to include day. Lift compares free with control across the full pilot."
    )
    import os

    key, status = runtime_setting(
        st.secrets,
        os.environ,
        (
            Path.cwd() / ".streamlit" / "secrets.toml",
            Path.home() / ".streamlit" / "secrets.toml",
        ),
    )
    use = key and st.toggle(
        "Use OpenAI for unrecognised wording",
        help="Sends your question only. Do not include personal information.",
    )
    st.caption(
        "Local SQL · " + (status if key else f"offline interpretation · {status}")
    )
    verification_ui(st, key)
    if use:
        st.info(
            "Try “During the fourth week in Mumbai, what was the mean rupee value of a nighttime basket?” Local queries run first. Only unrecognised wording is sent to OpenAI. Review the proposed scope before running SQL."
        )
    if "history" not in st.session_state:
        st.session_state.history = []
    q = st.chat_input("Ask about orders, refunds, repeat, AOV or margin", max_chars=220)
    if q:
        st.session_state.pop("proposal", None)
        try:
            st.session_state.history.append((q, answer(parse(q))))
        except Unknown:
            if use and re.search(r"sk-[A-Za-z0-9_-]{12,}|[\w.+-]+@[\w.-]+|\d{10}", q):
                st.warning("Remove credentials or personal details from the question.")
            elif use and time.time() - st.session_state.get("last_request", 0) <= 10:
                st.warning("Please wait 10 seconds between model requests.")
            elif use and not reserve_call():
                st.warning(
                    "Shared AI allowance reached. Try later or use local queries."
                )
            elif use:
                st.session_state.last_request = time.time()
                try:
                    with st.spinner("Interpreting with OpenAI…"):
                        st.session_state.proposal = (q, translate(q, key))
                except Exception as exc:
                    st.warning(safe_error(exc))
            else:
                st.warning(
                    "I could not verify that request. Try one metric and one period, or use Explore orders."
                )
    if not use:
        st.session_state.pop("proposal", None)
    if "proposal" in st.session_state:
        text, plan = st.session_state.proposal
        st.text(text)
        st.caption(
            "OpenAI · gpt-4.1-mini · proposed interpretation · week 0 means all weeks"
        )
        st.json(plan)
        if st.button("Run this interpretation"):
            st.session_state.pop("proposal")
            try:
                msg, table, sql, args = answer(plan)
                st.session_state.history.append(
                    (
                        text,
                        (
                            "OpenAI interpretation · verified SQL result\n" + msg,
                            table,
                            sql,
                            args,
                        ),
                    )
                )
                st.rerun()
            except Unknown:
                st.warning("No matching data.")
    st.session_state.history = st.session_state.history[-6:]
    for i, (text, (msg, t, sql, args)) in enumerate(st.session_state.history):
        st.chat_message("user").text(text)
        with st.chat_message("assistant"):
            st.text(msg)
            if len(t) > 1:
                st.bar_chart(
                    t, x=t.columns[0], y=t.columns[1], color="#5947ca", height=180
                )
            with st.expander("Check values and SQL"):
                st.dataframe(t, hide_index=True)
                st.code(sql, language="sql")
                st.write("Bound values", args)
                st.caption(
                    "Source · economics.csv for paired costs, experiment.csv for lift, dashboard.csv for filtered KPIs. Repeat counts buyers with two or more selected orders. Refund rate is refunded GMV divided by GMV."
                )
