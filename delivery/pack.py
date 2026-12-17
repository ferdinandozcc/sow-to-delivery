"""The two status packs. One goes to the client's steering committee, one stays inside.

The client pack is built from a list of allowed fields. Cost, margin and capacity are not on that
list, so they cannot reach it by accident. Both texts pass a check before they count as written:
every number in the text must be one the programme computed for that week.
"""

import re

RAG_WORD = {"green": "on track", "amber": "at risk", "red": "off track"}
NUMBER = re.compile(r"(?<![A-Za-z])-?\d[\d,]*(?:\.\d+)?")


def _num(x):
    x = round(float(x), 1)
    return str(int(x)) if x == int(x) else str(x)


def _eur(x):
    return f"{round(x):,} euros"


def _concerns_client(change):
    """A change we absorb for our own estimate is ours to manage. It is not the client's business."""
    return change["origin"] != "own_estimate"


def _quoted(change):
    """A fee reaches the client only once the account manager has issued the offer."""
    return any(d["valid"] and d["role"] == "account_manager" and d["decision"] == "approve" for d in change["decisions"])


def _weeks(ws):
    ws = [str(w) for w in ws]
    if len(ws) == 1:
        return f"week {ws[0]}"
    return "weeks " + ", ".join(ws[:-1]) + " and " + ws[-1]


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
        "changes": [
            {
                "id": c["id"],
                "title": c["title"],
                "status": c["status"],
                "raised_week": c["raised_week"],
                "fee_eur": c["impact"]["fee_eur"] if _quoted(c) else None,
                "milestone_weeks": c["impact"]["milestone_weeks"],
                "waiting_for": c["waiting_for"],
            }
            for c in snap["changes"]
            if _concerns_client(c)
        ],
        "decisions_needed": [d for d in snap["decisions_needed"] if not d.get("internal")],
        "gates": [{"id": g["id"], "name": g["name"], "passed": g["passed"]} for g in snap["gates"]],
    }


def internal_facts(snap):
    out = client_facts(snap)
    out.update(
        {
            "status": snap["rag"]["internal_view"],
            "effort": snap["effort_total"],
            "effort_variance_pct": snap["effort_variance_pct"],
            "margin": snap["margin"],
            "sold_margin": snap["sold_margin"],
            "conflicts": snap["conflicts"],
            "invoicing": {k: snap["invoicing"][k] for k in ("invoiceable_eur", "contract_value_eur")},
            "decisions_needed": snap["decisions_needed"],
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
    for c in facts["changes"]:
        if c["status"] == "waiting":
            lines.append(f"{c['id']} is waiting for a decision, raised in week {c['raised_week']}.")
    if not facts["decisions_needed"]:
        lines.append("No decision is needed from the committee this week.")
    return " ".join(lines)


def write_internal(facts):
    m, e = facts["margin"], facts["effort"]
    lines = [
        f"Week {facts['week']}. Internally the programme is {RAG_WORD[facts['status']]}.",
        _milestone_line(facts),
        f"Effort at completion is forecast at {_num(e['forecast_days'])} days against {_num(e['committed_days'])} "
        f"committed, a variance of {_num(e['variance_days'])} days.",
        f"Margin at completion is forecast at {_num(m['margin_pct'])}%, against {_num(facts['sold_margin']['margin_pct'])}% as sold.",
    ]
    for c in facts["conflicts"]:
        lines.append(f"{c['role']} are over capacity in {_weeks(c['weeks'])}, short by {_num(c['short_days'])} days in total.")
    lines.append(f"Accepted milestones make {_eur(facts['invoicing']['invoiceable_eur'])} invoiceable.")
    return " ".join(lines)


def _numbers_in(value, out):
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        out.add(_num(value))
        out.add(_num(abs(value)))
    elif isinstance(value, str):
        for n in NUMBER.findall(value):
            out.add(_num(n.replace(",", "")))
    elif isinstance(value, dict):
        for v in value.values():
            _numbers_in(v, out)
    elif isinstance(value, list | tuple):
        for v in value:
            _numbers_in(v, out)


def ungrounded(text, facts):
    """Numbers in the text that the programme did not compute for this week."""
    allowed = set()
    _numbers_in(facts, allowed)
    found = [_num(n.replace(",", "")) for n in NUMBER.findall(text)]
    return sorted({n for n in found if n not in allowed and _num(abs(float(n))) not in allowed})


def packs(snap):
    cf, inf = client_facts(snap), internal_facts(snap)
    client_text, internal_text = write_client(cf), write_internal(inf)
    for text, facts in ((client_text, cf), (internal_text, inf)):
        bad = ungrounded(text, facts)
        if bad:
            raise ValueError(f"The pack quotes figures the programme did not compute: {bad}")
    return {"client": {"facts": cf, "text": client_text}, "internal": {"facts": inf, "text": internal_text}}
