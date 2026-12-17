"""The results table in the README is written from the data, so it cannot drift from the page."""

from delivery import changes, money, plan, status

START, END = "<!-- results:start -->", "<!-- results:end -->"


def table(p):
    t = p.thresholds
    last = p.last_week
    sold = money.sold_margin(p)
    final = money.margin(p, last)
    lowest_week = min(range(1, last + 1), key=lambda w: money.margin(p, w)["margin_pct"])
    lowest = money.margin(p, lowest_week)
    ms = plan.milestones(p, last)
    live = next(m for m in ms if m["id"] == "M5")
    reg = changes.register(p, last)
    tot = status.snapshot(p, last)["effort_total"]
    by_status = {}
    for c in reg:
        by_status.setdefault(c["status"], []).append(c["id"])
    floor_new = money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"])
    watch_old = money.first_week_below(p, money.PLAN_HOLDS, t["margin_watch_pct"])
    moved = ", ".join(c["id"] for c in reg if c["impact"]["milestone_weeks"] and c["status"] == "approved")
    counts = ", ".join(f"{len(v)} {k}" for k, v in sorted(by_status.items()))
    rows = [
        ("Go-live", f"Week {live['contract_week']}", f"Week {live['accepted_week']}, the date agreed in {moved}"),
        (
            "Effort",
            f"{p.contract['sold_days']} days",
            f"{tot['forecast_days']:.0f} days, {tot['change_days']:.0f} of them paid for as a change",
        ),
        ("Contract value", f"€{p.contract['fee_eur']:,}", f"€{final['fee_eur']:,.0f}"),
        ("Margin", f"{sold['margin_pct']:.1f}%", f"{final['margin_pct']:.1f}%"),
        ("Lowest forecast margin", f"Floor at {t['margin_floor_pct']:.0f}%", f"{lowest['margin_pct']:.1f}% in week {lowest_week}"),
        ("Changes raised", "", f"{len(reg)}, of which {counts}"),
        ("First warning on margin", f"Week {watch_old}, assuming the plan holds", f"Week {floor_new}, from weekly estimates of work left"),
    ]
    out = ["| | As sold | What happened |", "|---|---|---|"]
    out += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    return "\n".join(out)


def refresh(text, p):
    if START not in text or END not in text:
        return text
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{table(p)}\n{END}{tail}"
