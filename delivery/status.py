"""The programme as it stands in one week. Every figure on the page and in the packs comes from here."""

from delivery import capacity, changes, money, plan

ORDER = {"green": 0, "amber": 1, "red": 2}


def worst(*rags):
    return max(rags, key=lambda r: ORDER[r]) if rags else "green"


def _record(p, record_id, week):
    return next((r for r in p.log.get("record", []) if r["id"] == record_id and r["week"] <= week), None)


def gates(p, week, ms, trace, register):
    """Delivery gates. A gate is passed only when every one of its criteria holds."""
    acc = {m["id"]: m["accepted_week"] is not None for m in ms}
    waiting = [c for c in register if c["status"] == "waiting"]
    a2 = next(a for a in plan.assumption_status(p, week) if a["id"] == "A2")
    go_live = next(m for m in ms if m["id"] == "M5")
    hypercare_done = go_live["accepted_week"] is not None and week >= go_live["accepted_week"] + 2

    def crit(text, ok, detail=""):
        return {"text": text, "ok": bool(ok), "detail": detail}

    spec = [
        (
            "G1",
            "Plan baselined",
            [
                crit("Every deliverable in the contract has work planned against it", not trace["uncovered"]),
                crit("No work without a contract clause or an approved change", not trace["unauthorised"]),
                crit("Solution design signed by the client", acc["M1"]),
            ],
        ),
        (
            "G2",
            "Ready for UAT",
            [
                crit("Integrations accepted as ready", acc["M3"]),
                crit("The bank's compliance team has signed", _record(p, "bank_compliance_signoff", week)),
                crit("The client has named its UAT testers", a2["status"] == "met"),
                crit(
                    "No change waiting for a decision",
                    not waiting,
                    ", ".join(c["id"] for c in waiting),
                ),
            ],
        ),
        (
            "G3",
            "Go-live",
            [
                crit("UAT exit accepted by the client", acc["M4"]),
                crit("The client has named who owns the service after go-live", _record(p, "operations_owner_named", week)),
                crit("No change waiting for a decision", not waiting, ", ".join(c["id"] for c in waiting)),
            ],
        ),
        (
            "G4",
            "Handover to operations",
            [
                crit("Live", acc["M5"]),
                crit("Two weeks of hypercare completed", hypercare_done),
                crit("Runbook accepted by the client's operations lead", _record(p, "runbook_accepted", week)),
            ],
        ),
    ]
    out = []
    for gid, name, criteria in spec:
        out.append({"id": gid, "name": name, "criteria": criteria, "passed": all(c["ok"] for c in criteria)})
    return out


def snapshot(p, week):
    ms = plan.milestones(p, week)
    trace = plan.traceability(p, week)
    register = changes.register(p, week)
    effort_rows = money.effort(p, week)
    mg = money.margin(p, week)
    sold = money.sold_margin(p)
    conflicts = capacity.conflicts(p, week)
    owed = plan.assumption_status(p, week)
    open_ms = [m for m in ms if m["accepted_week"] is None]
    schedule_rag = worst(*[m["rag"] for m in open_ms]) if open_ms else "green"
    effort_tot = money.totals(effort_rows)
    effort_pct = 100 * effort_tot["variance_days"] / effort_tot["committed_days"]
    t = p.thresholds
    if effort_pct > t["effort_breach_pct"]:
        effort_rag = "red"
    elif effort_pct > t["effort_watch_pct"]:
        effort_rag = "amber"
    else:
        effort_rag = "green"
    capacity_rag = "amber" if conflicts else "green"
    waiting = [c for c in register if c["status"] == "waiting"]
    scope_rag = "red" if trace["unauthorised"] else "amber" if waiting else "green"
    client_scope_rag = "amber" if any(c["concerns_client"] for c in waiting) else "green"
    next_ms = open_ms[0] if open_ms else None
    actions = [a for a in p.log.get("action", []) if a["week"] <= week]
    decisions_needed = []
    for c in waiting:
        decisions_needed.append(
            {
                "change": c["id"],
                "what": f"{c['id']}, {c['title']}",
                "who": ", ".join(p.roles[r] for r in c["waiting_for"]),
                "since_week": c["raised_week"],
                # the client's committee is asked only once our own side has done its part
                "for_client": c["concerns_client"] and c["waiting_for"] == ["steering_committee"],
            }
        )
    if mg["rag"] == "red":
        decisions_needed.append(
            {
                "change": None,
                "what": "Forecast margin is under the floor",
                "who": p.roles["delivery_director"],
                "since_week": money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"]),
                "for_client": False,
            }
        )
    risks = money.risk_register(p, week)
    return {
        "week": week,
        "last_week": p.last_week,
        "milestones": ms,
        "next_milestone": next_ms,
        "tasks": plan.schedule(p, week),
        "trace": trace,
        "owed": owed,
        "changes": register,
        "effort": effort_rows,
        "effort_total": effort_tot,
        "effort_variance_pct": effort_pct,
        "margin": mg,
        "sold_margin": sold,
        "margin_history": money.margin_history(p, week),
        "invoicing": money.invoicing(p, week, ms),
        "capacity": capacity.by_role(p, week),
        "conflicts": conflicts,
        "gates": gates(p, week, ms, trace, register),
        "actions": actions,
        "risks": risks,
        "decisions_needed": decisions_needed,
        "rag": {
            "schedule": schedule_rag,
            "scope": scope_rag,
            "effort": effort_rag,
            "capacity": capacity_rag,
            "margin": mg["rag"],
            "client_view": worst(schedule_rag, client_scope_rag),
            "internal_view": worst(schedule_rag, scope_rag, effort_rag, capacity_rag, mg["rag"]),
        },
    }


def all_weeks(p):
    return [snapshot(p, w) for w in range(1, p.last_week + 1)]
