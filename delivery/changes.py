"""Change control. What a change costs, who may decide it, and whether a decision still stands.

The programme manager raises changes and computes their effect. Deciding them belongs to the
people named in contract/authority.toml. A decision is tied to what was put in front of the
person who took it. If the change is edited afterwards, the decision no longer counts.
"""

import hashlib

APPROVE = "approve"
ORIGINS = {
    "client_dependency": "A contract assumption the client did not meet",
    "client_request": "The client asked for something outside the contract",
    "own_estimate": "Our own estimate was wrong",
}
ORDER = ["delivery_director", "account_manager", "steering_committee"]


def concerns_client(change):
    """A change we absorb for our own estimate is ours to manage. It is not the client's business."""
    return change["origin"] != "own_estimate"


def impact(p, change):
    """Fee, cost and margin effect of one change, from the contract's own rates.

    What a partner charges us for the change is passed through to the client at cost.
    """
    partner = change.get("partner_cost_eur", 0)
    fee = change["days"] * p.contract["change_rate_eur_per_day"] + partner if change["chargeable"] else 0
    cost = change["days"] * p.commercials["cost_rate_eur_per_day"] + partner
    return {
        "days": change["days"],
        "fee_eur": fee,
        "cost_eur": cost,
        "partner_cost_eur": partner,
        "margin_eur": fee - cost,
        "milestone_weeks": change["milestone_weeks"],
        "from_milestone": change.get("from_milestone"),
    }


def fingerprint(p, change):
    """What a decision is tied to: the scope as described, who pays, the figures and the dates."""
    i = impact(p, change)
    parts = (
        change["id"],
        change["title"],
        change["origin"],
        change["basis"],
        change["workstream"],
        change["chargeable"],
        i["days"],
        i["fee_eur"],
        i["cost_eur"],
        i["milestone_weeks"],
        i["from_milestone"],
    )
    return hashlib.sha256("|".join(str(x) for x in parts).encode()).hexdigest()[:12]


def route(p, change):
    """Who has to say yes. The programme manager alone only when nothing contractual moves.

    The delivery director says whether we can do it, or absorb it. The account manager owns
    anything that touches the fee or the dates payments fall due. The steering committee
    accepts what changes for the client.
    """
    needed = set()
    if change["days"] > p.authority["programme_manager_max_days"]:
        needed.add("delivery_director")
    if change["chargeable"] or change["milestone_weeks"] > 0:
        needed.update(("account_manager", "steering_committee"))
    return [r for r in ORDER if r in needed] or ["programme_manager"]


def decisions_for(p, change, week):
    """Decisions on this change up to a week, oldest first, each marked valid or void.

    A decision dated before the change was raised cannot be a decision on it and is ignored.
    """
    current = fingerprint(p, change)
    rows = [d for d in p.decisions if d["change"] == change["id"] and change["raised_week"] <= d["week"] <= week]
    return [{**d, "valid": d["fingerprint"] == current} for d in sorted(rows, key=lambda d: d["week"])]


def state(p, change, week):
    """waiting, approved, deferred or rejected. Computed, never stored.

    If a role decides twice, its latest decision is the one that counts.
    """
    if change["raised_week"] > week:
        return None
    needed = route(p, change)
    taken = decisions_for(p, change, week)
    valid = {}
    for d in taken:
        if d["valid"] and d["role"] in needed:
            valid[d["role"]] = d
    void = [d for d in taken if not d["valid"]]
    declined = [d for d in valid.values() if d["decision"] != APPROVE]
    waiting = [r for r in needed if r not in valid]
    if declined:
        words = {"defer": "deferred", "reject": "rejected"}
        status = words.get(declined[0]["decision"], "rejected")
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
        "concerns_client": concerns_client(change),
        "impact": impact(p, change),
        "needs": needed,
        "waiting_for": waiting,
        "decided_by": valid,
        "decisions": taken,
        "void_decisions": len(void),
        "status": status,
        "decided_week": decided,
    }


def register(p, week):
    return [s for s in (state(p, c, week) for c in p.changes) if s]


def approved(p, week):
    return [c for c in p.changes if (s := state(p, c, week)) and s["status"] == "approved"]


def approved_ids(p, week):
    return {c["id"] for c in approved(p, week)}


def approved_week(p, change, week):
    st = state(p, change, week)
    return st["decided_week"] if st and st["status"] == "approved" else None
