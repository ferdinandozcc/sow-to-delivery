"""Change control. What a change costs, who may decide it, and whether a decision still stands.

The programme manager raises changes and computes their effect. Deciding them belongs to the
people named in contract/authority.toml. A decision is tied to the figures it was taken on:
if the change is edited afterwards, the decision no longer counts.
"""

import hashlib

APPROVE = "approve"
ORIGINS = {
    "client_dependency": "A contract assumption the client did not meet",
    "client_request": "The client asked for something outside the contract",
    "own_estimate": "Our own estimate was wrong",
}


def impact(p, change):
    """Fee, cost and margin effect of one change, from the contract's own rates."""
    fee = change["days"] * p.contract["change_rate_eur_per_day"] if change["chargeable"] else 0
    cost = change["days"] * p.commercials["cost_rate_eur_per_day"]
    return {
        "days": change["days"],
        "fee_eur": fee,
        "cost_eur": cost,
        "margin_eur": fee - cost,
        "milestone_weeks": change["milestone_weeks"],
        "from_milestone": change.get("from_milestone"),
    }


def fingerprint(p, change):
    """What a decision is tied to. Any edit to the change, or to the rates, alters it."""
    i = impact(p, change)
    text = "|".join(
        str(x)
        for x in (
            change["id"],
            change["origin"],
            change["basis"],
            change["workstream"],
            i["days"],
            i["fee_eur"],
            i["cost_eur"],
            i["milestone_weeks"],
            i["from_milestone"],
        )
    )
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def route(p, change):
    """Who has to say yes. The programme manager alone only when nothing contractual moves."""
    needed = []
    if change["chargeable"]:
        needed.append("account_manager")
    if change["chargeable"] or change["milestone_weeks"] > 0:
        needed.append("steering_committee")
    if not change["chargeable"] and change["days"] > p.authority["programme_manager_max_days"]:
        needed.append("delivery_director")
    return needed or ["programme_manager"]


def decisions_for(p, change, week):
    """Decisions on this change up to a week, each marked valid or void."""
    current = fingerprint(p, change)
    out = []
    for d in p.decisions:
        if d["change"] != change["id"] or d["week"] > week:
            continue
        out.append({**d, "valid": d["fingerprint"] == current})
    return out


def state(p, change, week):
    """raised, approved, declined, or waiting for named roles. Computed, never stored."""
    if change["raised_week"] > week:
        return None
    needed = route(p, change)
    taken = decisions_for(p, change, week)
    valid = {d["role"]: d for d in taken if d["valid"] and d["role"] in needed}
    void = [d for d in taken if not d["valid"]]
    declined = [d for d in valid.values() if d["decision"] != APPROVE]
    waiting = [r for r in needed if r not in valid]
    if declined:
        words = {"defer": "deferred", "reject": "rejected"}
        status = words.get(declined[0]["decision"], "declined")
        decided = max(d["week"] for d in declined)
    elif not waiting:
        status, decided = "approved", max(d["week"] for d in valid.values())
    else:
        status, decided = "waiting", None
    return {
        "id": change["id"],
        "title": change["title"],
        "origin": change["origin"],
        "basis": change["basis"],
        "workstream": change["workstream"],
        "raised_week": change["raised_week"],
        "chargeable": change["chargeable"],
        "impact": impact(p, change),
        "needs": needed,
        "waiting_for": waiting,
        "decisions": taken,
        "void_decisions": len(void),
        "status": status,
        "decided_week": decided,
        "outcome_note": next((d.get("note", "") for d in declined), ""),
    }


def register(p, week):
    return [s for s in (state(p, c, week) for c in p.changes) if s]


def approved(p, week):
    return [c for c in p.changes if (s := state(p, c, week)) and s["status"] == "approved"]


def approved_ids(p, week):
    return {c["id"] for c in approved(p, week)}
