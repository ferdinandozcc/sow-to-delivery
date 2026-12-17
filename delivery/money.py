"""Effort against what was sold, and the margin that follows from it.

Two ways of forecasting effort at completion are kept side by side. The first assumes the plan
holds until the timesheets prove otherwise. The second uses what each workstream lead says is
left to do, every week. docs/LEARNINGS.md shows which one warned in time on this programme.
"""

from delivery import changes

RE_ESTIMATE = "re-estimate"
PLAN_HOLDS = "plan-holds"


def _actual(p, ws, week):
    return sum(r["days"] for r in p.timesheets if r["workstream"] == ws and r["week"] <= week)


def _remaining(p, ws, week, committed, method):
    actual = _actual(p, ws, week)
    if method == RE_ESTIMATE:
        est = [e for e in p.estimates if e["workstream"] == ws and e["week"] <= week]
        if est:
            last = est[-1]
            since = actual - _actual(p, ws, last["week"])
            return max(last["remaining_days"] - since, 0.0), last
    return max(committed - actual, 0.0), None


def effort(p, week, method=RE_ESTIMATE):
    """One row per workstream: sold, changed, actual, left to do, forecast and variance."""
    ok = changes.approved(p, week)
    rows = []
    ids = [w["id"] for w in p.workstreams]
    extra = sorted({c["workstream"] for c in ok if c["workstream"] not in ids})
    t = p.thresholds
    for ws in ids + extra:
        sold = next((w["sold_days"] for w in p.workstreams if w["id"] == ws), 0)
        charged = sum(c["days"] for c in ok if c["workstream"] == ws and c["chargeable"])
        absorbed = sum(c["days"] for c in ok if c["workstream"] == ws and not c["chargeable"])
        committed = sold + charged
        actual = _actual(p, ws, week)
        remaining, basis = _remaining(p, ws, week, committed, method)
        forecast = actual + remaining
        variance = forecast - committed
        pct = 100 * variance / committed if committed else 0.0
        if pct > t["effort_breach_pct"]:
            rag = "red"
        elif pct > t["effort_watch_pct"]:
            rag = "amber"
        else:
            rag = "green"
        rows.append(
            {
                "id": ws,
                "name": p.workstream_name(ws),
                "sold_days": sold,
                "change_days": charged,
                "committed_days": committed,
                "actual_days": actual,
                "remaining_days": remaining,
                "forecast_days": forecast,
                "variance_days": variance,
                "variance_pct": pct,
                "absorbed_days": absorbed,
                "note": basis["note"] if basis else "",
                "rag": rag,
            }
        )
    return rows


def totals(rows):
    keys = ("sold_days", "change_days", "committed_days", "actual_days", "remaining_days", "forecast_days")
    out = {k: sum(r[k] for r in rows) for k in keys}
    out["variance_days"] = out["forecast_days"] - out["committed_days"]
    return out


def margin(p, week, method=RE_ESTIMATE):
    """Fee, cost and margin at completion as forecast in this week."""
    rows = effort(p, week, method)
    tot = totals(rows)
    change_fee = sum(changes.impact(p, c)["fee_eur"] for c in changes.approved(p, week))
    fee = p.contract["fee_eur"] + change_fee
    cost = tot["forecast_days"] * p.commercials["cost_rate_eur_per_day"]
    partner = p.commercials["partner_costs_eur"]
    eur = fee - cost - partner
    pct = 100 * eur / fee
    t = p.thresholds
    rag = "red" if pct < t["margin_floor_pct"] else "amber" if pct < t["margin_watch_pct"] else "green"
    return {
        "fee_eur": fee,
        "change_fee_eur": change_fee,
        "delivery_cost_eur": cost,
        "partner_costs_eur": partner,
        "margin_eur": eur,
        "margin_pct": pct,
        "forecast_days": tot["forecast_days"],
        "rag": rag,
    }


def sold_margin(p):
    """The margin the contract was sold at, before anything happened."""
    fee = p.contract["fee_eur"]
    cost = p.contract["sold_days"] * p.commercials["cost_rate_eur_per_day"]
    eur = fee - cost - p.commercials["partner_costs_eur"]
    return {"margin_eur": eur, "margin_pct": 100 * eur / fee}


def margin_history(p, week):
    """Both forecasts for every week so far, to see which one moved first."""
    return [
        {
            "week": w,
            RE_ESTIMATE: margin(p, w, RE_ESTIMATE)["margin_pct"],
            PLAN_HOLDS: margin(p, w, PLAN_HOLDS)["margin_pct"],
        }
        for w in range(1, week + 1)
    ]


def first_week_below(p, method, threshold_pct):
    for w in range(1, p.last_week + 1):
        if margin(p, w, method)["margin_pct"] < threshold_pct:
            return w
    return None


def invoicing(p, week, milestone_rows):
    """What acceptance has made invoiceable. A change fee is billed with the next milestone accepted."""
    fee = p.contract["fee_eur"]
    lines, billed_changes = [], set()
    for m in milestone_rows:
        if m["accepted_week"] is None:
            continue
        amount = fee * m["payment_pct"] / 100
        for c in changes.approved(p, week):
            decided = changes.state(p, c, week)["decided_week"]
            if c["chargeable"] and c["id"] not in billed_changes and decided <= m["accepted_week"]:
                amount += changes.impact(p, c)["fee_eur"]
                billed_changes.add(c["id"])
        lines.append({"milestone": m["id"], "week": m["accepted_week"], "amount_eur": amount})
    total = sum(x["amount_eur"] for x in lines)
    contract_now = fee + sum(changes.impact(p, c)["fee_eur"] for c in changes.approved(p, week))
    return {"lines": lines, "invoiceable_eur": total, "contract_value_eur": contract_now}
