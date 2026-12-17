"""Effort against what was sold, and the margin that follows from it.

Two ways of forecasting effort at completion are kept side by side. The first assumes the plan
holds until the timesheets prove otherwise. The second uses what each workstream lead says is
left to do, every week. The last tab of the page shows which one warned in time on this programme.
"""

from delivery import changes

RE_ESTIMATE = "re-estimate"
PLAN_HOLDS = "plan-holds"


def shown(pct):
    """Margins are judged at the precision they are shown at, one decimal, so the page and the rules agree."""
    return round(pct, 1)


def _actual(p, ws, week):
    return sum(r["days"] for r in p.timesheets if r["workstream"] == ws and r["week"] <= week)


def _remaining(p, ws, week, committed, method):
    actual = _actual(p, ws, week)
    if method == RE_ESTIMATE:
        est = [e for e in p.estimates if e["workstream"] == ws and e["week"] <= week]
        if est:
            last = max(est, key=lambda e: e["week"])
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
        if not committed and forecast > absorbed:
            rag = "red"  # work nobody sold and nobody authorised
        elif pct > t["effort_breach_pct"]:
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
    change_partner = sum(changes.impact(p, c)["partner_cost_eur"] for c in changes.approved(p, week))
    partner += change_partner
    eur = fee - cost - partner
    pct = shown(100 * eur / fee) if fee else 0.0
    t = p.thresholds
    rag = "red" if pct < t["margin_floor_pct"] else "amber" if pct < t["margin_watch_pct"] else "green"
    floor_eur = fee * t["margin_floor_pct"] / 100
    return {
        "fee_eur": fee,
        "change_fee_eur": change_fee,
        "delivery_cost_eur": cost,
        "partner_costs_eur": partner,
        "margin_eur": eur,
        "margin_pct": pct,
        "forecast_days": tot["forecast_days"],
        "headroom_days": (eur - floor_eur) / p.commercials["cost_rate_eur_per_day"],
        "rag": rag,
    }


def sold_margin(p):
    """The margin the contract was sold at, before anything happened."""
    fee = p.contract["fee_eur"]
    cost = p.contract["sold_days"] * p.commercials["cost_rate_eur_per_day"]
    eur = fee - cost - p.commercials["partner_costs_eur"]
    return {"margin_eur": eur, "margin_pct": shown(100 * eur / fee)}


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
    """What acceptance has made invoiceable. It models when an invoice may be raised, not when it is paid.

    A change fee is billed with the next milestone accepted after its approval, or on its own
    if no milestone is left.
    """
    fee = p.contract["fee_eur"]
    ok = [(c, changes.approved_week(p, c, week)) for c in changes.approved(p, week) if c["chargeable"]]
    lines, billed = [], set()
    accepted = sorted((m for m in milestone_rows if m["accepted_week"] is not None), key=lambda m: m["accepted_week"])
    for m in accepted:
        amount = fee * m["payment_pct"] / 100
        for c, decided in ok:
            if c["id"] not in billed and decided <= m["accepted_week"]:
                amount += changes.impact(p, c)["fee_eur"]
                billed.add(c["id"])
        lines.append({"milestone": m["id"], "week": m["accepted_week"], "amount_eur": amount})
    if accepted and len(accepted) == len(milestone_rows):
        for c, decided in ok:
            if c["id"] not in billed:
                lines.append({"milestone": c["id"], "week": decided, "amount_eur": changes.impact(p, c)["fee_eur"]})
    total = sum(x["amount_eur"] for x in lines)
    contract_now = fee + sum(changes.impact(p, c)["fee_eur"] for c, _ in ok)
    return {"lines": lines, "invoiceable_eur": total, "contract_value_eur": contract_now}


def risk_register(p, week):
    """Open risks and what they would cost, against the days the margin can still lose before the floor."""
    rows = []
    for r in p.risks:
        if r["raised_week"] > week:
            continue
        happened = r.get("happened_week") is not None and r["happened_week"] <= week
        closed = r.get("closed_week") is not None and r["closed_week"] <= week
        status = "happened" if happened else "closed" if closed else "open"
        rows.append(
            {
                **r,
                "status": status,
                "exposure_days": r["probability_pct"] * r["impact_days"] / 100,
                "outcome": r.get("became", "") if happened else r.get("closed_note", "") if closed else "",
            }
        )
    open_rows = [r for r in rows if r["status"] == "open"]
    return {
        "risks": rows,
        "open_count": len(open_rows),
        "exposure_days": sum(r["exposure_days"] for r in open_rows),
        "worst_case_days": sum(r["impact_days"] for r in open_rows),
        "surprises": [s for s in p.surprises if s["week"] <= week],
    }
