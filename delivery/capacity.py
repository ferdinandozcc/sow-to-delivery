"""Who is needed when, against how much of them there is.

Past weeks use the timesheets. Future weeks spread what each workstream lead says is left over
the weeks its tasks still have to run. Days promised to other programmes are added on top.
"""

from delivery import money, plan


def _window(tasks, ws, week):
    own = [t for t in tasks if t["workstream"] == ws]
    if not own:
        return []
    end = max(t["finish"] for t in own)
    start = max(week + 1, min(t["start"] for t in own))
    return list(range(start, end + 1))


def by_role(p, week, horizon=None):
    tasks = plan.schedule(p, week)
    rows = money.effort(p, week)
    last = horizon or max([t["finish"] for t in tasks] + [p.last_week])
    weeks = list(range(1, last + 1))
    out = []
    for role in p.team["role"]:
        need = dict.fromkeys(weeks, 0.0)
        for ws in role["workstreams"]:
            for r in p.timesheets:
                if r["workstream"] == ws and r["week"] <= week:
                    need[r["week"]] += r["days"]
            row = next((x for x in rows if x["id"] == ws), None)
            window = _window(tasks, ws, week) or [week + 1]
            if row and row["remaining_days"] > 0:
                for w in window:
                    if w in need:
                        need[w] += row["remaining_days"] / len(window)
        other = dict.fromkeys(weeks, 0.0)
        for c in p.team.get("commitment", []):
            if c["role"] != role["id"]:
                continue
            released = c.get("released_in_week") is not None and c["released_in_week"] <= week
            for w in range(c["from_week"], c["to_week"] + 1):
                if w in other and not released:
                    other[w] += c["days_per_week"]
        cap = role["capacity_days_per_week"]
        cells = []
        for w in weeks:
            load = need[w] + other[w]
            cells.append(
                {
                    "week": w,
                    "this_programme": need[w],
                    "elsewhere": other[w],
                    "capacity": cap,
                    "load_pct": 100 * load / cap,
                    "over": load > cap + 1e-9,
                    "past": w <= week,
                }
            )
        out.append({"id": role["id"], "name": role["name"], "capacity": cap, "weeks": cells})
    return out


def conflicts(p, week):
    """Weeks still ahead where a role is asked for more than it has."""
    out = []
    for role in by_role(p, week):
        over = [c for c in role["weeks"] if c["over"] and not c["past"]]
        if over:
            out.append(
                {
                    "role": role["name"],
                    "weeks": [c["week"] for c in over],
                    "worst_pct": max(c["load_pct"] for c in over),
                    "short_days": sum(c["this_programme"] + c["elsewhere"] - c["capacity"] for c in over),
                }
            )
    return out
