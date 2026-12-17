"""The two status packs. One goes to the client's steering committee, one stays inside.

The client pack is built from a list of allowed fields. Cost, margin, capacity, risk exposure
and the changes we absorb for our own estimates are not on that list, so they cannot reach it
by accident. Both texts pass a check before they count as written. Every figure in the text
must be a figure of the same kind that the programme computed for that week.
"""

import re

RAG_WORD = {"green": "on track", "amber": "at risk", "red": "off track"}

# A number is read together with what it is a number of.
PATTERNS = [
    ("week", re.compile(r"\bweeks ((?:\d+, )*\d+ and \d+)", re.I)),
    ("week", re.compile(r"\bweek (\d+)", re.I)),
    ("pct", re.compile(r"(-?\d[\d,]*(?:\.\d+)?)%")),
    ("eur", re.compile(r"(-?\d[\d,]*(?:\.\d+)?) euros")),
    ("days", re.compile(r"(-?\d[\d,]*(?:\.\d+)?) days?\b")),
    ("weeks", re.compile(r"(-?\d+) weeks?\b")),
]
BARE = re.compile(r"(?<![A-Za-z\d.,-])-?\d[\d,]*(?:\.\d+)?(?![\d.,]*\d)")


def _num(x):
    x = round(float(x), 1)
    return str(int(x)) if x == int(x) else str(x)


def _eur(x):
    return f"{round(x):,} euros"


def weeks_phrase(ws):
    ws = [str(w) for w in ws]
    if len(ws) == 1:
        return f"week {ws[0]}"
    return "weeks " + ", ".join(ws[:-1]) + " and " + ws[-1]


def _quoted(change):
    """A fee reaches the client only once the account manager has issued the offer."""
    d = change["decided_by"].get("account_manager")
    return bool(d) and d["decision"] == "approve"


def _change_line(c, internal):
    return {
        "id": c["id"],
        "title": c["title"],
        "status": c["status"],
        "raised_week": c["raised_week"],
        "fee_eur": c["impact"]["fee_eur"] if internal or _quoted(c) else None,
        "milestone_weeks": c["impact"]["milestone_weeks"],
        "waiting_for": c["waiting_for"],
    }


def client_facts(snap):
    """Only what the contract entitles the client to see."""
    return {
        "week": snap["week"],
        "status": snap["rag"]["client_view"],
        "milestones": [
            {k: m[k] for k in ("id", "name", "contract_week", "agreed_week", "forecast_week", "weeks_late", "accepted_week")}
            for m in snap["milestones"]
        ],
        "owed": [{k: a[k] for k in ("id", "text", "owner", "due_week", "status", "available_week", "weeks_late")} for a in snap["owed"]],
        "changes": [_change_line(c, internal=False) for c in snap["changes"] if c["concerns_client"]],
        "decisions_needed": [
            {"change": d["change"], "what": d["what"], "since_week": d["since_week"]} for d in snap["decisions_needed"] if d["for_client"]
        ],
        "gates": [{"id": g["id"], "name": g["name"], "passed": g["passed"]} for g in snap["gates"]],
    }


def internal_facts(snap):
    """Everything in the client pack, every change with its fee, and what stays inside."""
    out = client_facts(snap)
    out.update(
        {
            "status": snap["rag"]["internal_view"],
            "changes": [_change_line(c, internal=True) for c in snap["changes"]],
            "decisions_needed": [{k: d[k] for k in ("change", "what", "who", "since_week")} for d in snap["decisions_needed"]],
            "effort": snap["effort_total"],
            "effort_variance_pct": snap["effort_variance_pct"],
            "margin": snap["margin"],
            "sold_margin": snap["sold_margin"],
            "conflicts": snap["conflicts"],
            "risks": {k: snap["risks"][k] for k in ("open_count", "exposure_days", "worst_case_days")},
            "invoicing": {k: snap["invoicing"][k] for k in ("invoiceable_eur", "contract_value_eur")},
        }
    )
    return out


def _milestone_line(facts):
    nxt = next((m for m in facts["milestones"] if m["accepted_week"] is None), None)
    done = [m for m in facts["milestones"] if m["accepted_week"] is not None]
    parts = []
    if done:
        last = done[-1]
        parts.append(f"{last['id']} ({last['name']}) was accepted in week {last['accepted_week']}.")
    if nxt:
        if nxt["weeks_late"] > 0:
            unit = "week" if nxt["weeks_late"] == 1 else "weeks"
            parts.append(
                f"{nxt['id']} ({nxt['name']}) is forecast for week {nxt['forecast_week']}, "
                f"{nxt['weeks_late']} {unit} after the agreed week {nxt['agreed_week']}."
            )
        else:
            parts.append(f"{nxt['id']} ({nxt['name']}) is forecast for week {nxt['forecast_week']}, as agreed.")
    else:
        parts.append("Every milestone has been accepted.")
    return " ".join(parts)


def write_client(facts):
    lines = [f"Week {facts['week']}. The programme is {RAG_WORD[facts['status']]}.", _milestone_line(facts)]
    for a in facts["owed"]:
        if a["status"] == "late":
            unit = "week" if a["weeks_late"] == 1 else "weeks"
            lines.append(
                f"{a['owner']} owes {a['id']}, due in week {a['due_week']} and now expected in week "
                f"{a['available_week']}, {a['weeks_late']} {unit} late."
            )
    asked = {d["change"] for d in facts["decisions_needed"]}
    for c in facts["changes"]:
        if c["status"] != "waiting":
            continue
        if c["id"] in asked:
            lines.append(f"The committee is asked to decide {c['id']}, raised in week {c['raised_week']}.")
        else:
            lines.append(f"{c['id']}, raised in week {c['raised_week']}, is being assessed on our side before it comes to the committee.")
    if not asked:
        lines.append("No decision is needed from the committee this week.")
    return " ".join(lines)


def write_internal(facts):
    m, e, r = facts["margin"], facts["effort"], facts["risks"]
    lines = [
        f"Week {facts['week']}. Internally the programme is {RAG_WORD[facts['status']]}.",
        _milestone_line(facts),
        f"Effort at completion is forecast at {_num(e['forecast_days'])} days against {_num(e['committed_days'])} days "
        f"committed, a variance of {_num(e['variance_days'])} days.",
        f"Margin at completion is forecast at {_num(m['margin_pct'])}%, against {_num(facts['sold_margin']['margin_pct'])}% as sold.",
    ]
    if r["open_count"]:
        if m["headroom_days"] >= 0:
            room = f"the margin can lose {_num(m['headroom_days'])} days before it reaches the floor"
        else:
            room = f"the margin is already {_num(-m['headroom_days'])} days of work under the floor"
        lines.append(f"Open risks carry an expected {_num(r['exposure_days'])} days, and {room}.")
    for c in facts["conflicts"]:
        lines.append(f"{c['role']} are over capacity in {weeks_phrase(c['weeks'])}, short by {_num(c['short_days'])} days in total.")
    lines.append(f"Accepted milestones make {_eur(facts['invoicing']['invoiceable_eur'])} invoiceable.")
    return " ".join(lines)


def _kind_of(key):
    if key in ("weeks_late", "milestone_weeks"):
        return "weeks"
    if key == "week" or key == "weeks" or key.endswith("_week"):
        return "week"
    if key.endswith("_pct"):
        return "pct"
    if key.endswith("_eur"):
        return "eur"
    if key.endswith("_days"):
        return "days"
    return "count"


def _collect(value, key, out):
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return
    if isinstance(value, int | float):
        out.setdefault(_kind_of(key), set()).update((_num(value), _num(abs(value))))
    elif isinstance(value, dict):
        for k, v in value.items():
            _collect(v, k, out)
    elif isinstance(value, list | tuple):
        for v in value:
            _collect(v, key, out)


def figures_in(text):
    """Each figure in a text with its kind: a week, a percentage, euros, days, a span of weeks, or a bare count."""
    found, rest = [], text
    for kind, pattern in PATTERNS:
        for m in pattern.finditer(rest):
            for n in re.findall(r"-?\d[\d,]*(?:\.\d+)?", m.group(1)):
                found.append((kind, _num(n.replace(",", ""))))
        rest = pattern.sub(lambda m: " " * len(m.group(0)), rest)
    found += [("count", _num(n.replace(",", ""))) for n in BARE.findall(rest)]
    return found


def ungrounded(text, facts):
    """Figures in the text that the programme did not compute for this week, as that kind of figure.

    "15%" passes only if a percentage of 15 was computed, and "6 weeks" only if a span of
    6 weeks was. It does not check that the figure is attached to the right thing: a text that
    swaps two real percentages would still pass.
    """
    allowed = {}
    _collect(facts, "", allowed)
    bad = [f"{n} ({kind})" for kind, n in figures_in(text) if n not in allowed.get(kind, set())]
    return sorted(set(bad))


def packs(snap):
    cf, inf = client_facts(snap), internal_facts(snap)
    client_text, internal_text = write_client(cf), write_internal(inf)
    for text, facts in ((client_text, cf), (internal_text, inf)):
        bad = ungrounded(text, facts)
        if bad:
            raise ValueError(f"The pack quotes figures the programme did not compute: {bad}")
    return {"client": {"facts": cf, "text": client_text}, "internal": {"facts": inf, "text": internal_text}}
