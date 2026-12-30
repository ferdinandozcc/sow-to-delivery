"""Break the programme on purpose and record what the code says. Nothing here is typed: every answer is computed.

Each break changes a copy of the loaded programme in memory, never a file. The page and the tests read `run(p)`.
A break the code does not catch is kept and marked as missed, because where a check stops is part of what it is.
"""
from __future__ import annotations

import copy
import re

from . import changes, pack, plan, status

WEEK = 9          # the week the steering committee approves CR-2
CHANGE = "CR-2"


def _change(p, cid):
    return next(c for c in p.changes if c["id"] == cid)


def edited_after_approval(p):
    q = copy.deepcopy(p)
    change = _change(q, CHANGE)
    before, was = change["days"], changes.state(q, change, WEEK)["status"]
    change["days"] = before + 5
    state = changes.state(q, change, WEEK)
    return {"what": "A change is edited after it was approved", "where": "programme/changes.toml",
            "before": f"{CHANGE}  days = {before:g}", "after": f"{CHANGE}  days = {before + 5:g}",
            "said": f"{CHANGE} was {was} and is now {state['status']}. {state['void_decisions']} decisions no longer count, because they were taken on other terms.",
            "caught": state["status"] != was}


def booked_before_approval(p):
    q = copy.deepcopy(p)
    q.timesheets.append({"week": WEEK - 2, "workstream": _change(q, CHANGE)["workstream"], "days": 3.0, "change": CHANGE})
    flagged = [x for x in plan.traceability(q, p.last_week)["unauthorised"] if x["task"] == CHANGE]
    return {"what": "Time is booked to a change before anyone approved it", "where": "programme/timesheets.csv",
            "before": "no line", "after": f"week {WEEK - 2}, 3 days, {CHANGE}",
            "said": f"{CHANGE}. {flagged[0]['name']}" if flagged else "Nothing.", "caught": bool(flagged)}


def decided_without_authority(p):
    from .__main__ import check
    q = copy.deepcopy(p)
    change = _change(q, CHANGE)
    role = next(r for r in q.roles if r not in changes.route(q, change))
    q.decisions.append({"change": CHANGE, "week": WEEK, "role": role, "by": q.roles[role], "decision": "approve",
                        "fingerprint": changes.fingerprint(q, change), "note": ""})
    said = [x for x in check(q) if "without the authority" in x]
    return {"what": "A role that may not decide this change records an approval", "where": "programme/decisions.toml",
            "before": "no line", "after": f"{CHANGE}, approve, by the {q.roles[role].lower()}",
            "said": said[0] + "." if said else "Nothing.", "caught": bool(said)}


def _packs(p):
    snap = status.snapshot(p, WEEK)
    client, internal = pack.client_facts(snap), pack.internal_facts(snap)
    return client, pack.write_client(client), internal, pack.write_internal(internal)


def cost_in_client_pack(p):
    client, text, internal, _ = _packs(p)
    cost = max(v for k, v in _flat(internal) if "cost" in k and isinstance(v, int | float) and not isinstance(v, bool))
    sentence = f"Our cost so far is {cost:,.0f} euros."
    bad = pack.ungrounded(text + " " + sentence, client)
    return {"what": "A cost figure is added to the pack the client reads", "where": "the client pack, week " + str(WEEK),
            "before": "no such sentence", "after": sentence,
            "said": f"The pack is refused. The client pack holds no such figure: {', '.join(bad)}." if bad else "Nothing.", "caught": bool(bad)}


def swapped(p):
    _, _, internal, text = _packs(p)
    seen = list(dict.fromkeys(re.findall(r"\d+(?:\.\d+)?%", text)))
    a, b = seen[:2]
    wrong = text.replace(a, "\0").replace(b, a).replace("\0", b)
    bad = pack.ungrounded(wrong, internal)
    return {"what": "Two real percentages change places in the internal pack", "where": "the internal pack, week " + str(WEEK),
            "before": _around(text, a), "after": _around(wrong, b),
            "said": f"The pack is refused: {', '.join(bad)}." if bad else "Nothing. Both are percentages the programme computed that week, and the check reads the kind of a figure, not what it is said of.",
            "caught": bool(bad)}


def other_week(p):
    _, _, internal, text = _packs(p)
    found = re.search(r"forecast for week (\d+)", text)
    wrong = text.replace(found.group(), f"forecast for week {int(found.group(1)) - 1}", 1)
    bad = pack.ungrounded(wrong, internal)
    return {"what": "A milestone is said to be forecast a week earlier than it is", "where": "the internal pack, week " + str(WEEK),
            "before": found.group(), "after": f"forecast for week {int(found.group(1)) - 1}",
            "said": f"The pack is refused: {', '.join(bad)}." if bad else "Nothing. That week number is in the facts for something else.",
            "caught": bool(bad)}


def _flat(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _flat(v, k)
    elif isinstance(value, list | tuple):
        for v in value:
            yield from _flat(v, key)
    else:
        yield key, value


def _around(text, figure):
    sentence = next(s for s in re.split(r"(?<=[.])\s+", text) if figure in s)
    return sentence.strip()


BREAKS = (edited_after_approval, booked_before_approval, decided_without_authority, cost_in_client_pack, swapped, other_week)


def run(p):
    return [make(p) for make in BREAKS]
