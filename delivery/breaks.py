"""Break the programme on purpose and record what the code says.

No figure, edit value or verdict here is typed. Each is worked out from the loaded programme when the page is built.
The words that describe a break are written by hand. Each break changes a copy of the programme in memory, never a
file. A break the code does not catch is kept and marked as not caught, because where a check stops is part of what it
is. A break that can no longer be made, because the data or a pack's wording changed, stops the build and says so.
"""
from __future__ import annotations

import copy
import re

from . import changes, pack, plan, status

WEEK = 9            # the week the steering committee approves CR-2
UNDER = 8           # the week the margin is under the floor, so a fact is negative
CHANGE = "CR-2"
OUTSIDER = "programme_manager"


def _need(found, what):
    if not found:
        raise ValueError(f"The break '{what}' can no longer be made. The data or the wording it relies on has changed.")
    return found


def _change(p, cid):
    return _need(next((c for c in p.changes if c["id"] == cid), None), f"a change called {cid}")


def _check(p):
    from .__main__ import check  # the same check the command line runs
    return check(p)


def edited_after_approval(p):
    q = copy.deepcopy(p)
    change = _change(q, CHANGE)
    before, was = change["days"], changes.state(q, change, WEEK)["status"]
    change["days"] = before + 5
    state = changes.state(q, change, WEEK)
    return {"what": "A change is edited after it was approved", "where": "programme/changes.toml",
            "before": f"{CHANGE}  days = {before}", "after": f"{CHANGE}  days = {change['days']}",
            "said": f"{CHANGE} was {was} and is now {state['status']}. {state['void_decisions']} decisions no longer count, because they were taken on other terms.",
            "caught": state["void_decisions"] > 0}


def decision_removed(p):
    q = copy.deepcopy(p)
    change = _change(q, CHANGE)
    gone = _need(next((d for d in q.decisions if d["change"] == CHANGE and d["role"] == "account_manager"), None), "an account manager's decision")
    q.decisions.remove(gone)
    state = changes.state(q, change, WEEK)
    return {"what": "One of the approvals a change needs is taken out", "where": "programme/decisions.toml",
            "before": f"{CHANGE}, approve, by the account manager, week {gone['week']}", "after": "no line",
            "said": f"{CHANGE} is {state['status']}. It needs {', '.join(q.roles[r].lower() for r in state['needs'])}.",
            "caught": state["status"] != "approved"}


def decided_without_authority(p):
    q = copy.deepcopy(p)
    change = _change(q, CHANGE)
    _need(OUTSIDER not in changes.route(q, change), "a role that may not decide this change")
    q.decisions.append({"change": CHANGE, "week": WEEK, "role": OUTSIDER, "by": q.roles[OUTSIDER], "decision": "approve",
                        "fingerprint": changes.fingerprint(q, change), "note": ""})
    said = [x for x in _check(q) if "without the authority" in x]
    return {"what": "A role that may not decide this change has an approval written in for it", "where": "programme/decisions.toml",
            "before": "no line", "after": f"{CHANGE}, approve, by the {q.roles[OUTSIDER].lower()}",
            "said": said[0] + "." if said else "Nothing.", "caught": bool(said)}


def booked_before_approval(p):
    q = copy.deepcopy(p)
    q.timesheets.append({"week": WEEK - 2, "workstream": _change(q, CHANGE)["workstream"], "days": 3.0, "change": CHANGE})
    flagged = [x for x in plan.traceability(q, p.last_week)["unauthorised"] if x["task"] == CHANGE]
    return {"what": "Time is booked to a change before anyone approved it", "where": "programme/timesheets.csv",
            "before": "no line", "after": f"week {WEEK - 2}, 3 days, {CHANGE}",
            "said": f"{flagged[0]['name']}." if flagged else "Nothing.", "caught": bool(flagged)}


def booked_without_its_id(p):
    q = copy.deepcopy(p)
    line = _need(next((t for t in q.timesheets if t["change"] and _change(q, t["change"])["workstream"] == t["workstream"]
                       and any(w["id"] == t["workstream"] for w in q.workstreams)), None), "time booked to a change inside a contract workstream")
    was, before = line["change"], set(_check(q))
    line["change"] = ""
    new = sorted(set(_check(q)) - before)
    unauthorised = [x["name"] for x in plan.traceability(q, p.last_week)["unauthorised"]]
    said = new + unauthorised
    return {"what": "Time for a change is booked without the change's id", "where": "programme/timesheets.csv",
            "before": f"week {line['week']}, {line['days']:g} days, {line['workstream']}, {was}", "after": f"week {line['week']}, {line['days']:g} days, {line['workstream']}, no id",
            "said": " ".join(x + "." for x in said) if said else "Nothing. Without its id the time reads as work the contract already covers.",
            "caught": bool(said)}


def _packs(p, week):
    snap = status.snapshot(p, week)
    client, internal = pack.client_facts(snap), pack.internal_facts(snap)
    return client, pack.write_client(client), internal, pack.write_internal(internal)


def _refused(bad):
    return f"The pack is refused. It quotes a figure the programme did not compute: {', '.join(bad)}."


def cost_in_client_pack(p):
    client, text, internal, _ = _packs(p, WEEK)
    cost = _need(dict(_flat(internal)).get("delivery_cost_eur"), "a delivery cost in the internal facts")
    sentence = f"Our delivery cost is {cost:,.0f} euros."
    bad = pack.ungrounded(text + " " + sentence, client)
    return {"what": "A cost figure is added to the pack the client reads", "where": f"the client pack, week {WEEK}",
            "before": "no such sentence", "after": sentence,
            "said": f"The pack is refused. The client's pack may not carry this figure: {', '.join(bad)}." if bad else "Nothing.", "caught": bool(bad)}


def swapped(p):
    _, _, internal, text = _packs(p, WEEK)
    seen = _need([x for x in dict.fromkeys(re.findall(r"(?<![\d.])\d+(?:\.\d+)?%", text))][:2], "two percentages in one pack")
    a, b = _need(seen if len(seen) == 2 else None, "two percentages in one pack")
    wrong = re.sub(rf"(?<![\d.])({re.escape(a)}|{re.escape(b)})", lambda m: b if m.group() == a else a, text)
    _need(wrong != text, "swapped, which left the text as it was")
    bad = pack.ungrounded(wrong, internal)
    return {"what": "Two real percentages change places in the internal pack", "where": f"the internal pack, week {WEEK}",
            "before": _sentence(text, a), "after": _sentence(wrong, b),
            "said": _refused(bad) if bad else "Nothing. Both are percentages the programme computed that week.", "caught": bool(bad)}


def other_week(p):
    _, _, internal, text = _packs(p, WEEK)
    found = _need(re.search(r"forecast for week (\d+)", text), "a milestone forecast in the internal pack")
    wrong = text.replace(found.group(), f"forecast for week {int(found.group(1)) - 1}", 1)
    _need(wrong != text, "other week, which left the text as it was")
    bad = pack.ungrounded(wrong, internal)
    return {"what": "A milestone is said to be forecast a week earlier than it is", "where": f"the internal pack, week {WEEK}",
            "before": found.group(), "after": f"forecast for week {int(found.group(1)) - 1}",
            "said": _refused(bad) if bad else "Nothing. Another fact of that week holds the same week number.", "caught": bool(bad)}


def shortfall_said_as_room(p):
    _, _, internal, text = _packs(p, UNDER)
    short = _need(next((v for k, v in _flat(internal) if k == "headroom_days" and v < 0), None), "a week with the margin under the floor")
    found = _need(re.search(r"is already ([\d.]+) days of work under the floor", text), "the sentence on days under the floor")
    wrong = text.replace(found.group(), f"still has {found.group(1)} days of work above the floor", 1)
    _need(wrong != text, "shortfall said as room, which left the text as it was")
    bad = pack.ungrounded(wrong, internal)
    return {"what": "A shortfall is written as room to spare", "where": f"the internal pack, week {UNDER}",
            "before": found.group(), "after": f"still has {found.group(1)} days of work above the floor",
            "said": _refused(bad) if bad else f"Nothing. The fact is {short:.1f} days and the check does not read the sign.", "caught": bool(bad)}


def _flat(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _flat(v, k)
    elif isinstance(value, list | tuple):
        for v in value:
            yield from _flat(v, key)
    elif isinstance(value, int | float) and not isinstance(value, bool):
        yield key, value


def _sentence(text, figure):
    return _need(next((s.strip() for s in re.split(r"(?<=[a-z)]\.)\s+", text) if figure in s), None), f"a sentence holding {figure}")


BREAKS = (edited_after_approval, decision_removed, decided_without_authority, booked_before_approval, cost_in_client_pack,
          booked_without_its_id, swapped, other_week, shortfall_said_as_room)


def run(p):
    return [make(p) for make in BREAKS]
