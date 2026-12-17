"""From the contract to a plan, and from the plan to dates.

Two checks and one calculation. Every deliverable in the contract has work planned against it.
Every piece of planned work points back at a clause or at an approved change. And the dates
follow from the tasks, their order and what the client and partners owe, as known in a given week.
"""

from delivery import changes


def traceability(p, week):
    """Clause to tasks and tasks to clause. Work with no basis is listed, not hidden.

    Time booked to a change is recognised by the change id on the timesheet row. Time for a
    change that somebody books without that id cannot be told apart from contract work.
    """
    ok_changes = changes.approved_ids(p, week)
    clause_ids = {d["id"] for d in p.deliverables}
    rows = []
    for d in p.deliverables:
        tasks = [t for t in p.tasks if d["id"] in t["traces"]]
        rows.append({**d, "tasks": [t["id"] for t in tasks], "covered": bool(tasks)})
    raised = {c["id"] for c in p.changes if c["raised_week"] <= week}
    unauthorised, held = [], []
    for t in p.tasks:
        if t.get("change"):
            if t["change"] in raised and t["change"] not in ok_changes:
                held.append({"task": t["id"], "name": t["name"], "change": t["change"]})
            continue
        if not [x for x in t["traces"] if x in clause_ids]:
            unauthorised.append({"task": t["id"], "name": t["name"], "claims": t["traces"]})
    for change in p.changes:
        booked = [r for r in p.timesheets if r["change"] == change["id"] and r["week"] <= week]
        ok_from = changes.approved_week(p, change, week)
        early = [r for r in booked if ok_from is None or r["week"] < ok_from]
        if early:
            days = sum(r["days"] for r in early)
            name = f"{days:g} days booked to {change['id']} before it was approved"
            unauthorised.append({"task": change["id"], "name": name, "claims": []})
    return {
        "deliverables": rows,
        "uncovered": [r["id"] for r in rows if not r["covered"]],
        "unauthorised": unauthorised,
        "held": held,
    }


def assumption_status(p, week):
    """What each party owes and whether it has arrived, as reported up to a week."""
    out = []
    for a in p.assumptions:
        reports = [r for r in p.log.get("assumption_report", []) if r["id"] == a["id"] and r["week"] <= week]
        reports.sort(key=lambda r: r["week"])
        met = next((r for r in reports if r["status"] == "met"), None)
        if met:
            available, status = met["week"], "met"
        elif reports:
            available, status = reports[-1]["expected_week"], "late"
        elif week > a["due_week"]:
            available, status = week + 1, "late"
        else:
            available, status = a["due_week"], "due"
        out.append(
            {
                **a,
                "status": status,
                "available_week": available,
                "weeks_late": max(available - a["due_week"], 0),
                "note": reports[-1]["note"] if reports else "",
            }
        )
    return out


def schedule(p, week):
    """Forward pass over the tasks, with what is known in this week.

    A task tied to a change is planned only once the change is approved. A task added later
    is planned from the week it was added.
    """
    available = {a["id"]: a["available_week"] for a in assumption_status(p, week)}
    ok_changes = changes.approved_ids(p, week)
    duration = {t["id"]: t["weeks"] for t in p.tasks}
    for change in p.log.get("plan_change", []):
        if change["week"] <= week:
            duration[change["task"]] = change["weeks"]
    extra_governance = sum(c["milestone_weeks"] for c in changes.approved(p, week))
    finish, rows = {}, []
    pending = [t for t in p.tasks if (not t.get("change") or t["change"] in ok_changes) and t.get("added_week", 1) <= week]
    planned = {t["id"] for t in pending}
    for t in pending:
        missing = [d for d in t.get("after", []) if d not in planned]
        if missing:
            raise ValueError(f"{t['id']} follows {', '.join(missing)}, which is not in the plan in week {week}")
    while pending:
        ready = [t for t in pending if all(d in finish for d in t.get("after", []))]
        if not ready:
            raise ValueError("The plan has a circular dependency")
        for t in ready:
            start = max([1] + [finish[d] + 1 for d in t.get("after", [])])
            if t.get("needs"):
                start = max(start, available[t["needs"]])
            weeks = duration[t["id"]] + (extra_governance if t["workstream"] == "governance" else 0)
            finish[t["id"]] = start + weeks - 1
            rows.append({**t, "start": start, "finish": finish[t["id"]], "weeks": weeks})
            pending.remove(t)
    return sorted(rows, key=lambda r: r["id"])


def milestones(p, week):
    """Contract date, date after approved changes, forecast and acceptance for each milestone."""
    tasks = schedule(p, week)
    order = [m["id"] for m in p.milestones]
    shift = dict.fromkeys(order, 0)
    for change in changes.approved(p, week):
        if change["milestone_weeks"]:
            for m in order[order.index(change["from_milestone"]) :]:
                shift[m] += change["milestone_weeks"]
    accepted = {a["milestone"]: a for a in p.log.get("acceptance", []) if a["week"] <= week}
    t = p.thresholds
    out = []
    for m in p.milestones:
        agreed = m["week"] + shift[m["id"]]
        acc = accepted.get(m["id"])
        planned = max((x["finish"] for x in tasks if x.get("milestone") == m["id"]), default=agreed)
        forecast = acc["week"] if acc else planned
        late = forecast - agreed
        if late >= t["milestone_breach_weeks"]:
            rag = "red"
        elif late >= t["milestone_watch_weeks"]:
            rag = "amber"
        else:
            rag = "green"
        out.append(
            {
                **m,
                "contract_week": m["week"],
                "agreed_week": agreed,
                "forecast_week": forecast,
                "weeks_late": late,
                "accepted_week": acc["week"] if acc else None,
                "accepted_by": acc["by"] if acc else None,
                "rag": rag,
            }
        )
    return out
