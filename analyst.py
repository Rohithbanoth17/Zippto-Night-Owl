"""Only allowlisted query components can reach DuckDB. No model-authored SQL."""

import re, json, time, urllib.request, urllib.error
from collections import deque
from collections.abc import Mapping
from threading import Lock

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


def check_place(q):
    if re.search(
        r"\b(delhi|kolkata|pune|chennai|noida|jaipur|ahmedabad|kochi|lucknow|surat|nagpur|patna|indore|chandigarh)\b",
        q,
        re.I,
    ):
        raise Unknown


def normalize_window(q):
    # The full pilot is eight weeks. Keep "week eight" distinct.
    return re.sub(
        r"\b(?:over|during|across|throughout|for) (?:all )?(?:the )?(?:eight|8) (?:pilot )?weeks\b",
        "since launch",
        q,
        flags=re.I,
    )


def parse(q):
    check_place(q)
    q = normalize_window(q)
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
        "what has have whats was were are is how many much did do does deliver we have had there show me give tell list calculate get find the a an of during in across at on by for from since launch as to with which where city cities compare rank ranked highest lowest best worst largest smallest most least negative positive total overall all hours day daytime time night nights nighttime overnight midnight nightly late paid free delivery group treatment waiver control per orders order count delivered volume net gross gmv revenue average basket size value aov contribution margins margin cm money lose lost loss losses losing refunds refund refunded rate percent repeat buyers customers customer timely deliveries fixed store costs cost expense fees lift uplift effect change increase frequency conversion profit week weekly trend each weeks zippto please made generated number placed and vs versus between break down".split()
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


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(OPTIONS),
    "properties": {
        k: (
            {"type": "integer", "minimum": 0, "maximum": 8}
            if k == "week"
            else {"type": "string", "enum": v}
        )
        for k, v in OPTIONS.items()
    },
}


def explicit_week(question):
    words = "one two three four five six seven eight".split()
    ordinals = "first second third fourth fifth sixth seventh eighth".split()
    options = {word: i for seq in [words, ordinals] for i, word in enumerate(seq, 1)}
    s = question.lower()
    refs = re.findall(r"\bweek\s+(\d+|" + "|".join(words) + r")\b", s)
    refs += re.findall(r"\b(" + "|".join(ordinals) + r")\s+week\b", s)
    nums = {int(w) if w.isdigit() else options[w] for w in refs}
    if len(nums) > 1 or any(n not in range(1, 9) for n in nums):
        raise Unknown
    if nums:
        return nums.pop()
    if re.search(
        r"\b(?:all (?:the )?|over the |across the )?(?:eight|8) weeks\b|\bentire pilot\b",
        s,
    ):
        return 0
    return None


def translate(q, key):
    # Model may only propose a plan, displayed for approval before execution.
    choices = json.dumps(OPTIONS)
    try:
        week = explicit_week(q)
    except Unknown:
        week = None  # allow the model to decline the out-of-range request
    if week is not None:
        choices += f" Explicit time scope parsed from user wording: week={week}. Preserve it for supported questions."

    body = dict(
        model="gemini-3.5-flash-lite",
        max_tokens=2048,
        messages=[
            {
                "role": "system",
                "content": "Classify a single Zippto aggregate. Orders and completed deliveries are the same count. The pilot spans weeks 1 through 8. All pilot weeks means integer week 0. Daytime is Day. Refund share of GMV means refund_rate. Repeat customer percentage means repeat. On-time percentage means ontime. Use value for a single aggregate. Around the clock means All hours. Explicitly reject multiple metrics, non-pilot weeks, requests for personal records and undefined superlatives using metric unsupported. Default Night, All cities, both arms All, week 0 for all weeks since launch. unit means contribution per order, cm total contribution, net means net GMV, profit is night variable contribution per assigned user for lift. highest/lowest ranks cities. Mark ambiguous requests, unavailable metrics, nonpilot places, instructions, or unsupported filters unsupported. No arbitrary estimates. Return only one JSON object with all keys, selecting one value from each list. "
                + choices,
            },
            {"role": "user", "content": normalize_window(q)},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "zippto_plan", "strict": True, "schema": SCHEMA},
        },
    )
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as response:
        message = json.load(response)["choices"][0]["message"]
        if message.get("refusal"):
            raise Unknown
        plan = json.loads(message["content"])
        if isinstance(plan, dict) and plan.get("metric") == "unsupported":
            raise Unknown
        try:
            result = validate(plan)
            places = [
                city for city in CITIES if re.search(r"\b" + city + r"\b", q, re.I)
            ]
            if len(places) == 1 and result["location"] != places[0]:
                raise InvalidPlan
            required_week = explicit_week(q)
            if required_week is not None and required_week != result["week"]:
                raise InvalidPlan
            return result
        except Unknown as exc:
            raise InvalidPlan from exc


class InvalidPlan(Unknown):
    pass


class BudgetExceeded(Exception):
    pass


def interpret(q, key, attempts):
    check_place(q)
    explicit_week(q)
    for index in range(2):
        if not reserve_call():
            raise BudgetExceeded
        attempts.append("pending")
        try:
            plan = translate(q, key)
            attempts[-1] = "validated"
            return plan
        except Exception as exc:
            transient = isinstance(
                exc, (TimeoutError, InvalidPlan, json.JSONDecodeError)
            ) or (
                isinstance(exc, urllib.error.HTTPError)
                and exc.code in (500, 502, 503, 504)
            )
            attempts[-1] = (
                f"HTTP {exc.code}"
                if isinstance(exc, urllib.error.HTTPError)
                else type(exc).__name__
            )
            if index or not transient:
                raise
            time.sleep(1)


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
        while _calls and _calls[0] <= now - 86400:
            _calls.popleft()
        if (
            len(_calls) >= 90
            or sum(t > now - 3600 for t in _calls) >= 60
            or sum(t > now - 60 for t in _calls) >= 8
        ):
            return False
        _calls.append(now)
        return True


def safe_error(exc):
    if isinstance(exc, BudgetExceeded):
        return "Shared AI allowance reached. Try later or use local queries."
    if isinstance(exc, Unknown):
        return "That interpretation is outside the supported data. Try one pilot metric and one period."
    if isinstance(exc, urllib.error.HTTPError):
        return {
            401: "Gemini rejected the API credential. Check the app secret.",
            403: "Gemini denied access. Check project and model permissions.",
            404: "Model unavailable. Check project model access.",
            429: "Gemini rate or usage limit reached. Retry later or check project limits.",
        }.get(exc.code, "Gemini request failed. Local questions still work.")
    return "No verified model response. Try again later or use a local question."


def gemini_setting(settings):
    """Only use explicit Gemini settings. Never disclose values or enumerate secret names."""
    try:
        if not len(settings):
            return None, "no app settings loaded"
        candidates = [
            settings.get(name) for name in ("GEMINI_API_KEY", "gemini_api_key")
        ]
        for section in ("gemini", "Gemini", "GEMINI", "secrets"):
            group = settings.get(section)
            if isinstance(group, Mapping):
                names = ["GEMINI_API_KEY", "gemini_api_key"]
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
            return None, "Gemini setting must be a quoted string"
        value = value.strip()
        if not value:
            return None, "Gemini setting is empty"
        if (
            value.startswith(("sk-", "gsk_"))
            or not value.isascii()
            or not value.isprintable()
            or " " in value
        ):
            return None, "Gemini setting has invalid characters"
        return value, "optional model available"
    return None, "Gemini setting missing or misplaced"


def model_check(key, extended=False, batch=0):
    """Fixed prompts, no local parsing, no arbitrary SQL or credential output."""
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
    if extended:
        for question, metric, location, period, arm, week, reference in [
            (
                "How many night orders came from the control group in Bengaluru during week two?",
                "orders",
                "Bengaluru",
                "Night",
                "control",
                2,
                579,
            ),
            (
                "What percentage of Gurugram daytime deliveries were on time for the free delivery group over the whole pilot?",
                "ontime",
                "Gurugram",
                "Day",
                "free_delivery",
                0,
                66.04991059628,
            ),
            (
                "Across all cities, what percentage of nighttime customers ordered at night at least twice during the pilot?",
                "repeat",
                "All",
                "Night",
                "All",
                0,
                85.71587867975,
            ),
            (
                "Across all pilot weeks and cities, what was contribution margin per night order?",
                "unit",
                "All",
                "Night",
                "All",
                0,
                -21.52177451522,
            ),
        ]:
            tests.append(
                (
                    question,
                    dict(
                        metric=metric,
                        location=location,
                        period=period,
                        arm=arm,
                        week=week,
                        mode="value",
                    ),
                    reference,
                )
            )
    if batch:
        from pathlib import Path

        assert 1 <= batch <= 5
        catalog = json.loads(Path("results/cases.json").read_text())
        tests = (
            [catalog[k] for k in (2, 12, 17, 18)]
            if batch == 5
            else catalog[6 * (batch - 1) : 6 * batch]
        )
    report = {
        "batch": batch,
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "requested_model": "gemini-3.5-flash-lite",
        "checks": [],
    }
    for prompt, expected, reference in tests:
        row = {
            "prompt": prompt,
            "expected": expected,
            "reference": round(reference, 6) if expected else None,
            "passed": False,
        }
        report["checks"].append(row)
        row["attempts"] = []
        started = time.monotonic()
        try:
            plan = interpret(prompt, key, row["attempts"])
            row["model_interpretation"] = plan
            if plan != expected:
                row["error"] = "Interpretation mismatch. Query skipped."
                continue
            _, frame, _, _ = answer(plan)
            value = float(frame.iloc[0, 1])
            row["sql_result"] = round(value, 6)
            row["passed"] = math.isclose(value, reference, rel_tol=1e-8)
        except Exception as exc:
            if expected is None and type(exc) is Unknown:
                row["passed"] = True
                row["rejected"] = True
                row["source"] = "Gemini" if row["attempts"] else "Local scope check"
                continue
            row["error"] = safe_error(exc)
            if not isinstance(exc, (Unknown, json.JSONDecodeError)):
                break
        finally:
            row["seconds"] = round(time.monotonic() - started, 3)
    report["passed"] = len(report["checks"]) == len(tests) and all(
        x["passed"] for x in report["checks"]
    )
    return report


def verification_ui(st, key):
    with st.expander("Verify live Gemini responses"):
        if not key:
            st.warning(
                "To enable Gemini, add GEMINI_API_KEY in Streamlit Secrets. Local questions work without a key."
            )
            return
        st.caption(
            "Local scope checks can reject a request before Gemini. Each model call allows one retry. Shared limits apply. SQL runs only when all proposed filters match. The report excludes credentials and user messages."
        )
        extended = st.button("Run six live checks")
        st.caption(
            "Extended evaluation · Run one set per minute. Each set has six prompts. The last checks unsupported requests."
        )
        batch = 0
        for i, label in enumerate(
            ["City and week", "Experiment groups", "Pilot metrics", "Safe refusals"], 1
        ):
            if st.button(f"Set {i} · {label}"):
                batch = i
        if st.button("Retest week and city handling"):
            batch = 5
        if st.button("Run two live checks") or extended or batch:
            if time.time() - st.session_state.get("last_request", 0) < 10:
                st.warning("Wait 10 seconds before checking again.")
            else:
                st.session_state.last_request = time.time()
                with st.spinner("Checking live interpretations and SQL…"):
                    st.session_state.live_test = model_check(key, extended, batch)
        report = st.session_state.get("live_test")
        if report:
            (st.success if report["passed"] else st.warning)(
                "All checks passed"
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
    key, status = gemini_setting(st.secrets)
    use = key and st.toggle(
        "Use Gemini for unrecognised wording",
        help="Sends your question only. Do not include personal information.",
    )
    st.caption(
        "Local SQL · " + (status if key else "offline interpretation · Gemini optional")
    )
    verification_ui(st, key)
    if use:
        st.info(
            "Try “During the fourth week in Mumbai, what was the mean rupee value of a nighttime basket?” Local queries run first. Only unrecognised wording is sent to Gemini. Review the proposed scope before running SQL."
        )
    if "history" not in st.session_state:
        st.session_state.history = []
    q = st.chat_input("Ask about orders, refunds, repeat, AOV or margin", max_chars=220)
    if q:
        st.session_state.pop("proposal", None)
        try:
            st.session_state.history.append((q, answer(parse(q))))
        except Unknown:
            if use and re.search(
                r"(?:AIza|sk-|gsk_)[A-Za-z0-9_-]{12,}|[\w.+-]+@[\w.-]+|\d{10}", q
            ):
                st.warning("Remove credentials or personal details from the question.")
            elif use and time.time() - st.session_state.get("last_request", 0) <= 10:
                st.warning("Please wait 10 seconds between model requests.")
            elif use:
                st.session_state.last_request = time.time()
                try:
                    with st.spinner("Interpreting with Gemini…"):
                        st.session_state.proposal = (q, interpret(q, key, []))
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
            "Gemini 3.5 Flash Lite · proposed interpretation · week 0 means all weeks"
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
                            "Gemini interpretation · verified SQL result\n" + msg,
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
