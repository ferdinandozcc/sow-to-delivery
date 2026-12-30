"""The page. It prints what delivery/status.py computed for each week and what delivery/breaks.py found, and computes nothing itself."""

import ast
import base64
import json
import re
from html import escape as h
from pathlib import Path

from delivery import breaks, changes, money, pack, status

HERE = Path(__file__).resolve().parent
RAG_LABEL = {"green": "On track", "amber": "At risk", "red": "Off track"}
START_WEEK = 8

# tab, title of the step, what to point at, week to show
STEPS = [
    ("contract", "Read the contract as a plan", ".trace", 3),
    ("week", "Week 3, the risks on the register", ".risks", 3),
    ("week", "Week 5, the client is late", ".milestones", 5),
    ("changes", "Who may decide a change", ".register", 6),
    ("capacity", "Week 7, a shortage one week ahead", ".heat-wrap", 7),
    ("week", "Week 8, margin under the floor", ".margin", 8),
    ("packs", "Two packs from one set of facts", ".packs", 8),
    ("week", "How it ended", ".cards", 16),
    ("learned", "Which forecast warned in time", ".compare", None),
    ("proof", "Break it and see what the code says", ".breaks", None),
]
TABS = [
    ("contract", "Contract to plan"),
    ("week", "This week"),
    ("changes", "Change control"),
    ("capacity", "Capacity"),
    ("packs", "Steering packs"),
    ("learned", "What I learned"),
    ("proof", "Break it"),
]


def days(x):
    x = round(float(x), 1)
    return f"{int(x):,}" if x == int(x) else f"{x:,.1f}"


def eur(x):
    return f"€{round(x):,}"


def pct(x):
    return f"{x:.1f}%"


def signed(x):
    return ("+" if x > 0 else "") + days(x)


def rag(color, label=None):
    return f'<span class="rag {color}">{h(label or RAG_LABEL[color])}</span>'


def _font():
    data = base64.b64encode((HERE / "fonts" / "schibsted-grotesk.woff2").read_bytes()).decode()
    return (
        '@font-face{font-family:"Schibsted Grotesk";src:url(data:font/woff2;base64,'
        + data
        + ') format("woff2");font-weight:400 900;font-style:normal;font-display:swap}\n'
    )


def _per_week(snaps, fn):
    return "".join(f'<div class="w" data-w="{s["week"]}">{fn(s)}</div>' for s in snaps)


# ---------------------------------------------------------------- contract to plan


def contract_static(p):
    c = p.contract
    sold = money.sold_margin(p)
    ms = "".join(
        f'<tr><td><b>{m["id"]}</b> {h(m["name"])}</td><td class="n">Week {m["week"]}</td>'
        f'<td class="n">{m["payment_pct"]}%</td><td class="n">{eur(c["fee_eur"] * m["payment_pct"] / 100)}</td></tr>'
        for m in p.milestones
    )
    ws = "".join(f'<tr><td>{h(w["name"])}</td><td class="n">{days(w["sold_days"])}</td></tr>' for w in p.workstreams)
    parties = "".join(f"<li><b>{h(x['name'])}.</b> {h(x['role'])}</li>" for x in p.parties)
    excl = "".join(f'<li><span class="tag">{x["id"]}</span>{h(x["text"])}</li>' for x in p.exclusions)
    return f"""
<h2>What was signed</h2>
<p class="lead">A fixed-fee contract is a promise about scope, dates and money. Before any work starts I turn it into
three lists the team can work from. What we owe, what we are owed and what is out.</p>
<div class="cards">
  <div class="card"><b>{eur(c["fee_eur"])}</b><span>fixed fee</span></div>
  <div class="card"><b>{days(c["sold_days"])}</b><span>days sold</span></div>
  <div class="card"><b>{c["weeks"]} weeks</b><span>to handover</span></div>
  <div class="card"><b>{eur(c["change_rate_eur_per_day"])}</b><span>per day for changes</span></div>
  <div class="card"><b>{pct(sold["margin_pct"])}</b><span>margin as sold, internal</span></div>
</div>
<div class="two">
  <div class="box"><h3>Milestones and what each one releases</h3>
    <table><tr><th>Milestone</th><th class="n">Contract date</th><th class="n">Share</th><th class="n">Invoice</th></tr>{ms}</table></div>
  <div class="box"><h3>Effort sold, by workstream</h3>
    <table><tr><th>Workstream</th><th class="n">Days</th></tr>{ws}
    <tr class="total"><td>Total</td><td class="n">{days(c["sold_days"])}</td></tr></table></div>
</div>
<div class="two">
  <div class="box"><h3>Who is at the table</h3><ul>{parties}</ul></div>
  <div class="box"><h3>Out of scope, in the contract's words</h3><ul>{excl}</ul>
  <p class="note">A request that lands on one of these becomes a change request with a fee. It does not become work.</p></div>
</div>"""


def contract_week(s):
    t = s["trace"]
    rows = "".join(
        f'<tr><td><span class="tag">{d["id"]}</span>{h(d["text"])}<small>Acceptance. {h(d["acceptance"])}</small></td>'
        f"<td>{' '.join(f'<span class=tag>{x}</span>' for x in d['tasks']) or rag('red', 'No work planned')}</td>"
        f"<td>{d.get('milestone', '')}</td></tr>"
        for d in t["deliverables"]
    )
    owed = "".join(
        f'<tr><td><span class="tag">{a["id"]}</span>{h(a["text"])}<small>{h(a["note"])}</small></td><td>{h(a["owner"])}</td>'
        f'<td class="n">Week {a["due_week"]}</td><td>{_owed_chip(a)}</td></tr>'
        for a in s["owed"]
    )
    held = "".join(
        f'<li><span class="tag held">On hold</span><b>{x["task"]}</b> {h(x["name"])}. It waits for {x["change"]} to be approved.</li>'
        for x in t["held"]
    )
    bad = "".join(f"<li>{rag('red', 'No basis')} <b>{x['task']}</b> {h(x['name'])}</li>" for x in t["unauthorised"])
    scope = held + bad or "<li>Nothing is planned or booked without a contract clause or an approved change.</li>"
    return f"""
<h3>Every deliverable has work planned against it, and every task points back at a clause</h3>
<div class="scroll trace"><table><tr><th>What the contract says we deliver</th><th>Tasks in the plan</th><th>Milestone</th></tr>{rows}</table></div>
<div class="two">
  <div class="box"><h3>What the other parties owe us, as known in week {s["week"]}</h3>
    <table><tr><th>Assumption in the contract</th><th>Owner</th><th class="n">Due</th><th>Status</th></tr>{owed}</table></div>
  <div class="box"><h3>Work with no contractual basis</h3><ul>{scope}</ul></div>
</div>"""


def _owed_chip(a):
    if a["status"] == "met":
        late = f", {a['weeks_late']} late" if a["weeks_late"] else ""
        return rag("green" if not a["weeks_late"] else "plain", f"Arrived week {a['available_week']}{late}")
    if a["status"] == "late":
        return rag("red", f"Expected week {a['available_week']}")
    return rag("plain", "Not due yet")


# ---------------------------------------------------------------- this week


def _milestones(s):
    rows = ""
    for m in s["milestones"]:
        if m["accepted_week"]:
            st = rag("green" if m["weeks_late"] <= 0 else "plain", f"Accepted week {m['accepted_week']}")
            who = f"<small>{h(m['accepted_by'])}</small>"
        else:
            label = "As agreed" if m["weeks_late"] <= 0 else f"{m['weeks_late']} week{'s' if m['weeks_late'] > 1 else ''} late"
            st, who = rag(m["rag"], label), ""
        moved = (
            "" if m["agreed_week"] == m["contract_week"] else f" <small>moved from week {m['contract_week']} by an approved change</small>"
        )
        rows += (
            f'<tr><td><b>{m["id"]}</b> {h(m["name"])}{who}</td><td class="n">Week {m["agreed_week"]}{moved}</td>'
            f'<td class="n">Week {m["forecast_week"]}</td><td>{st}</td></tr>'
        )
    return f'<table class="milestones"><tr><th>Milestone</th><th class="n">Agreed</th><th class="n">Forecast</th><th>Status</th></tr>{rows}</table>'


def _gantt(s, columns):
    weeks = list(range(1, columns + 1))
    grid = f'style="grid-template-columns:260px repeat({columns},1fr)"'
    head = (
        f'<div class="row" {grid}><div class="lab"></div>'
        + "".join(f'<div class="hd{" now" if w == s["week"] else ""}">{w}</div>' for w in weeks)
        + "</div>"
    )
    rows = ""
    for t in s["tasks"]:
        cells = ""
        for w in weeks:
            inside = t["start"] <= w <= t["finish"]
            cls = "bar done" if t["finish"] < s["week"] else "bar"
            bar = f'<div class="{cls}" style="width:100%"></div>' if inside else ""
            cells += f'<div class="cell{" now" if w == s["week"] else ""}">{bar}</div>'
        rows += f'<div class="row" {grid}><div class="lab" title="{h(t["name"])}"><b>{t["id"]}</b> {h(t["name"])}</div>{cells}</div>'
    for x in s["trace"]["held"]:
        cells = "".join(f'<div class="cell{" now" if w == s["week"] else ""}"></div>' for w in weeks)
        rows += (
            f'<div class="row" {grid}><div class="lab"><span class="tag held">on hold</span><b>{x["task"]}</b> {h(x["name"])}</div>'
            f"{cells}</div>"
        )
    return f'<div class="scroll"><div class="gantt">{head}{rows}</div></div>'


def _risks(s):
    r, m = s["risks"], s["margin"]
    chip = {"open": rag("amber", "Open"), "happened": rag("red", "Happened"), "closed": rag("green", "Closed")}
    rows = ""
    for x in r["risks"]:
        cost = ", ".join(
            part
            for part in (
                f"{days(x['impact_days'])} days" if x["impact_days"] else "",
                f"{x['impact_weeks']} week{'s' if x['impact_weeks'] > 1 else ''}" if x["impact_weeks"] else "",
            )
            if part
        )
        outcome = f"<small>{h(x['outcome'])}</small>" if x["outcome"] else ""
        rows += (
            f"<tr><td><b>{x['id']}</b> {h(x['text'])}<small>Raised week {x['raised_week']}. Owner, {h(x['owner'])}</small></td>"
            f'<td class="n">{x["probability_pct"]}%</td><td class="n">{cost}</td><td>{h(x["mitigation"])}</td><td>{chip[x["status"]]}{outcome}</td></tr>'
        )
    if not rows:
        rows = '<tr><td colspan="5">Nothing on the register yet.</td></tr>'
    if m["headroom_days"] >= 0:
        room = f"The margin can lose {days(m['headroom_days'])} more days before it reaches the floor."
    else:
        room = f"The margin is already {days(-m['headroom_days'])} days of work under the floor."
    surprises = "".join(f"<li>Week {x['week']}. {h(x['text'])}, {days(x['days'])} days. {h(x['lesson'])}.</li>" for x in r["surprises"])
    surprise_box = (
        f'<div class="rule red"><b>Not on the register when it happened.</b><ul style="margin:4px 0 0">{surprises}</ul></div>'
        if surprises
        else ""
    )
    return f"""
<div class="risks"><div class="rule"><b>{r["open_count"]} open.</b> If they all happened they would cost {days(r["worst_case_days"])} days.
Weighted by how likely each one is, {days(r["exposure_days"])} days. {room} This contract was sold with no separate contingency, so that room is the only buffer.</div>
<div class="scroll"><table><tr><th>Risk</th><th class="n">How likely</th><th class="n">What it would cost</th><th>What was done before</th><th>Status</th></tr>{rows}</table></div>
{surprise_box}</div>"""


def _effort(s):
    rows = ""
    for r in s["effort"]:
        note = f"<small>{h(r['note'])}</small>" if r["note"] else ""
        absorbed = f"<small>{days(r['absorbed_days'])} of it authorised as a change we absorb</small>" if r["absorbed_days"] else ""
        rows += (
            f'<tr><td>{h(r["name"])}{note}</td><td class="n">{days(r["sold_days"])}</td><td class="n">{days(r["change_days"]) if r["change_days"] else ""}</td>'
            f'<td class="n">{days(r["actual_days"])}</td><td class="n">{days(r["remaining_days"])}</td>'
            f'<td class="n"><b>{days(r["forecast_days"])}</b></td><td class="n">{signed(r["variance_days"])}{absorbed}</td><td>{rag(r["rag"], RAG_LABEL[r["rag"]])}</td></tr>'
        )
    t = s["effort_total"]
    rows += (
        f'<tr class="total"><td>Total</td><td class="n">{days(t["sold_days"])}</td><td class="n">{days(t["change_days"]) if t["change_days"] else ""}</td>'
        f'<td class="n">{days(t["actual_days"])}</td><td class="n">{days(t["remaining_days"])}</td><td class="n">{days(t["forecast_days"])}</td>'
        f'<td class="n">{signed(t["variance_days"])}</td><td></td></tr>'
    )
    return (
        '<div class="scroll"><table class="effort"><tr><th>Workstream</th><th class="n">Sold</th><th class="n">Paid changes</th><th class="n">Booked</th>'
        f'<th class="n">Left to do</th><th class="n">At completion</th><th class="n">Against committed</th><th></th></tr>{rows}</table></div>'
    )


def _margin_chart(p, s, bounds):
    width, height, left, right, top, bottom = 640, 230, 44, 120, 14, 28
    lo, hi = bounds
    last = max(s["last_week"], 2)

    def x(w):
        return left + (w - 1) * (width - left - right) / (last - 1)

    def y(v):
        return top + (hi - v) * (height - top - bottom) / (hi - lo)

    t = p.thresholds
    sold = s["sold_margin"]["margin_pct"]
    grid = "".join(
        f'<line x1="{left}" x2="{width - right}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#D6DFDC"/>'
        f'<text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="#55676A">{v:.0f}%</text>'
        for v in range(lo, hi + 1, 2)
    )
    ticks = "".join(
        f'<text x="{x(w):.1f}" y="{height - 8}" text-anchor="middle" font-size="11" fill="#55676A">{w}</text>'
        for w in range(1, s["last_week"] + 1)
    )
    hist = s["margin_history"]

    def line(key, stroke, dash=""):
        pts = " ".join(f"{x(r['week']):.1f},{y(r[key]):.1f}" for r in hist)
        dots = "".join(
            f'<circle cx="{x(r["week"]):.1f}" cy="{y(r[key]):.1f}" r="4" fill="{stroke}" stroke="#fff" stroke-width="2">'
            f"<title>Week {r['week']}, {pct(r[key])}</title></circle>"
            for r in hist
        )
        return f'<polyline points="{pts}" fill="none" stroke="{stroke}" stroke-width="2" stroke-linejoin="round" {dash}/>{dots}'

    end = width - right + 8
    return f"""
<svg viewBox="0 0 {width} {height}" role="img" aria-label="Forecast margin at completion by week, two methods, against the floor" style="max-width:{width}px;width:100%">
{grid}{ticks}
<line x1="{left}" x2="{width - right}" y1="{y(t["margin_floor_pct"]):.1f}" y2="{y(t["margin_floor_pct"]):.1f}" stroke="#B42318" stroke-width="1.5" stroke-dasharray="6 4"/>
<text x="{end}" y="{y(t["margin_floor_pct"]) + 4:.1f}" font-size="11.5" fill="#B42318" font-weight="700">Floor {t["margin_floor_pct"]:.0f}%</text>
<line x1="{left}" x2="{width - right}" y1="{y(sold):.1f}" y2="{y(sold):.1f}" stroke="#55676A" stroke-width="1.5" stroke-dasharray="2 4"/>
<text x="{end}" y="{y(sold) + 4:.1f}" font-size="11.5" fill="#55676A">As sold {pct(sold)}</text>
{line(money.PLAN_HOLDS, "#4F5F62", 'stroke-dasharray="5 4"')}
{line(money.RE_ESTIMATE, "#173F44")}
</svg>
<div class="legend"><span><i></i>From what each lead says is left to do</span><span><i class="dash"></i>Assuming the plan holds</span>
<span><i class="floor"></i>Floor, below it the delivery director decides</span><span><i class="sold"></i>Margin as sold</span></div>"""


def chart_bounds(p, snaps):
    """An axis in whole even percentages that holds every forecast, the floor and the margin as sold."""
    values = [r[k] for s in snaps for r in s["margin_history"] for k in (money.RE_ESTIMATE, money.PLAN_HOLDS)]
    values += [p.thresholds["margin_floor_pct"], money.sold_margin(p)["margin_pct"]]
    lo = int(min(values) - 1) // 2 * 2
    hi = (int(max(values) + 1) + 2) // 2 * 2
    return lo, hi


def week_panel(p, snaps):
    columns = max([s["last_week"] for s in snaps] + [t["finish"] for s in snaps for t in s["tasks"]]) + 1
    bounds = chart_bounds(p, snaps)

    def panel(s):
        m, inv = s["margin"], s["invoicing"]
        nxt = s["next_milestone"]
        next_card = (
            f'<div class="card {nxt["rag"]}"><b>{nxt["id"]}, week {nxt["forecast_week"]}</b><span>next milestone, agreed for week {nxt["agreed_week"]}</span></div>'
            if nxt
            else '<div class="card green"><b>All accepted</b><span>six milestones of six</span></div>'
        )
        tot = s["effort_total"]
        needs = (
            "".join(
                f"<li><b>{h(d['what'])}.</b> Decision by {h(d['who'])}, open since week {d['since_week']}.</li>"
                for d in s["decisions_needed"]
            )
            or "<li>No decision is waiting on anyone this week.</li>"
        )
        acts = "".join(f"<li>Week {a['week']}. {h(a['text'])}.</li>" for a in s["actions"][-3:]) or "<li>Nothing yet.</li>"
        floor = ""
        if m["rag"] == "red":
            floor = (
                f'<div class="rule red"><b>Forecast margin is {pct(m["margin_pct"])}, under the {p.thresholds["margin_floor_pct"]:.0f}% floor.</b> '
                "That is beyond what a programme manager may accept alone. It goes to the delivery director this week, with options.</div>"
            )
        return f"""
<div class="cards">
  {next_card}
  <div class="card {s["rag"]["effort"]}"><b>{days(tot["forecast_days"])} days</b><span>at completion, {days(tot["committed_days"])} committed</span></div>
  <div class="card {m["rag"]}"><b>{pct(m["margin_pct"])}</b><span>margin at completion, {pct(s["sold_margin"]["margin_pct"])} as sold</span></div>
  <div class="card"><b>{eur(inv["invoiceable_eur"])}</b><span>invoiceable of {eur(inv["contract_value_eur"])}</span></div>
</div>
{floor}
<div class="two">
  <div class="box"><h3>Decisions waiting</h3><ul>{needs}</ul></div>
  <div class="box"><h3>Actions taken by the programme manager</h3><ul>{acts}</ul></div>
</div>
<h3>Milestones</h3>{_milestones(s)}
<h3>Risks</h3>{_risks(s)}
<h3>The plan, as it stands this week</h3>{_gantt(s, columns)}
<h3>Effort against what was sold</h3>{_effort(s)}
<h3>Margin at completion, as forecast each week</h3><div class="margin">{_margin_chart(p, s, bounds)}</div>
<h3>Delivery gates</h3>{_gates(s)}"""

    return panel


def _gates(s):
    out = ""
    for g in s["gates"]:
        crit = ""
        for c in g["criteria"]:
            why = f' <small style="display:inline">({h(c["detail"])})</small>' if c["detail"] and not c["ok"] else ""
            crit += f"<li>{'✓' if c['ok'] else '○'} {h(c['text'])}{why}</li>"
        out += (
            f'<div class="box"><h3>{g["id"]} {h(g["name"])} {rag("green", "Passed") if g["passed"] else rag("plain", "Not yet")}</h3>'
            f'<ul style="list-style:none;padding-left:0;margin:0">{crit}</ul></div>'
        )
    return f'<div class="two gates">{out}</div>'


# ---------------------------------------------------------------- change control


def changes_panel(p):
    def panel(s):
        if not s["changes"]:
            return '<p class="note">No change has been raised yet.</p><div class="register"></div>'
        rows = ""
        for c in s["changes"]:
            i = c["impact"]
            said = c["decided_by"]
            flow = ""
            for role in c["needs"]:
                d = said.get(role)
                if d:
                    cls = "yes" if d["decision"] == changes.APPROVE else "no"
                    word = {"approve": "approved", "defer": "deferred", "reject": "rejected"}[d["decision"]]
                    flow += f'<span class="who {cls}" title="{h(d["by"])}. {h(d.get("note", ""))}">{h(p.roles[role])}, {word} week {d["week"]}</span>'
                else:
                    flow += f'<span class="who">{h(p.roles[role])}, waiting</span>'
            status_chip = {
                "approved": rag("green", "Approved"),
                "waiting": rag("amber", "Waiting"),
                "deferred": rag("plain", "Deferred"),
                "rejected": rag("plain", "Rejected"),
            }[c["status"]]
            fee = eur(i["fee_eur"]) if i["fee_eur"] else "No fee"
            date = (
                f"+{i['milestone_weeks']} week{'s' if i['milestone_weeks'] > 1 else ''} from {i['from_milestone']}"
                if i["milestone_weeks"]
                else "No date moved"
            )
            notes = "".join(f"<small>{h(p.roles[d['role']])}. {h(d.get('note', ''))}</small>" for d in c["decisions"] if d["valid"])
            rows += (
                f"<tr><td><b>{c['id']}</b> {h(c['title'])}<small>Raised week {c['raised_week']}. {h(changes.ORIGINS[c['origin']])}, {c['basis']}</small>{notes}</td>"
                f'<td class="n">{days(i["days"])}</td><td class="n">{fee}</td><td class="n">{"+" if i["margin_eur"] > 0 else "−"}{eur(abs(i["margin_eur"]))}</td>'
                f'<td>{date}</td><td><div class="flow">{flow}</div></td><td>{status_chip}</td></tr>'
            )
        return (
            '<div class="scroll register"><table><tr><th>Change</th><th class="n">Days</th><th class="n">Fee to the client</th>'
            '<th class="n">Effect on margin</th><th>Dates</th><th>Who has to decide</th><th></th></tr>'
            f"{rows}</table></div>"
        )

    return panel


def changes_static(p):
    a = p.authority["programme_manager_max_days"]
    return f"""
<h2>Change control</h2>
<p class="lead">The programme manager raises the change and works out what it costs, and decides it only when nothing contractual moves.
Who decides follows from three questions, and the code answers them the same way every time.</p>
<div class="rule"><b>Is it bigger than {a} days?</b> Then the delivery director says whether we can do it, or absorb it.<br>
<b>Does it carry a fee or move a contract milestone?</b> Then the account manager owns the offer and the payment dates, and the steering committee accepts it.
The programme manager makes no commercial promise.<br>
<b>Neither?</b> Then it is the programme manager's.</div>
<p class="note">Each decision is stored with a fingerprint of what it was taken on, which is the scope as described, who pays, the days, the fee and the dates.
If someone edits any of those afterwards, the decision stops counting and the change goes back to waiting. Hover a decision to see who took it and what they said.</p>"""


# ---------------------------------------------------------------- capacity


def capacity_panel(s):
    weeks = [c["week"] for c in s["capacity"][0]["weeks"]]
    head = (
        "<tr><th>Role</th><th class='n'>Days a week</th>"
        + "".join(
            f'<th class="n" style="text-align:center">{"<b>" if w == s["week"] else ""}{w}{"</b>" if w == s["week"] else ""}</th>'
            for w in weeks
        )
        + "</tr>"
    )
    rows = ""
    for role in s["capacity"]:
        cells = ""
        for c in role["weeks"]:
            load = c["load_pct"]
            if load == 0:
                cells += "<td></td>"
                continue
            shade = min(load, 100) / 100
            bg = f"rgba(44,106,111,{0.12 + 0.6 * shade:.2f})"
            color = "#fff" if shade > 0.62 else "#142326"
            cls = ("over " if c["over"] else "") + ("" if c["past"] else "future")
            else_note = f", {days(c['elsewhere'])} days promised elsewhere" if c["elsewhere"] else ""
            title = f"Week {c['week']}, {days(c['this_programme'])} days here{else_note}, capacity {days(c['capacity'])}"
            cells += f'<td class="{cls}" style="background:{bg};color:{color}" title="{title}">{load:.0f}</td>'
        rows += f'<tr><td class="lab">{h(role["name"])}</td><td class="n">{days(role["capacity"])}</td>{cells}</tr>'
    if s["conflicts"]:
        items = "".join(
            f"<li><b>{h(c['role'])}</b> are asked for more than they have in {pack.weeks_phrase(c['weeks'])}. "
            f"Short by {days(c['short_days'])} days in total, {c['worst_pct']:.0f}% at the worst.</li>"
            for c in s["conflicts"]
        )
        msg = f'<div class="rule red"><b>Shortage ahead.</b><ul style="margin:4px 0 0">{items}</ul></div>'
    else:
        msg = '<div class="rule">No role is asked for more than it has in the weeks ahead.</div>'
    return f"""{msg}
<div class="scroll heat-wrap"><table class="heat">{head}{rows}</table></div>
<p class="note">Load as a percentage of the role's weekly capacity. Weeks up to {s["week"]} are booked time. Weeks after it, in italics, spread
what each lead says is left over the weeks their tasks still run, plus days promised to other programmes. A red outline is more than 100%.</p>"""


# ---------------------------------------------------------------- packs


def packs_panel(s):
    pk = pack.packs(s)
    cf = pk["client"]["facts"]
    ms = "".join(
        f"<li>{m['id']} {h(m['name'])}, {'accepted week ' + str(m['accepted_week']) if m['accepted_week'] else 'forecast week ' + str(m['forecast_week']) + ', agreed week ' + str(m['agreed_week'])}</li>"
        for m in cf["milestones"]
    )
    ch = (
        "".join(
            f"<li>{c['id']} {h(c['title'])}, {c['status']}{', fee ' + eur(c['fee_eur']) if c['fee_eur'] else ''}</li>"
            for c in cf["changes"]
        )
        or "<li>None raised.</li>"
    )
    inf = pk["internal"]["facts"]
    m = inf["margin"]
    return f"""
<div class="two packs">
  <div class="box outside"><h3>Goes to the client's steering committee {rag(cf["status"])}</h3>
    <div class="sheet"><p>{h(pk["client"]["text"])}</p></div>
    <h3>Milestones</h3><ul>{ms}</ul><h3>Changes</h3><ul>{ch}</ul></div>
  <div class="box inside"><h3>Stays inside {rag(inf["status"])}</h3>
    <div class="sheet"><p>{h(pk["internal"]["text"])}</p></div>
    <h3>Only in this one</h3>
    <ul><li>Forecast cost of delivery {eur(m["delivery_cost_eur"])}, plus {eur(m["partner_costs_eur"])} of partner costs</li>
    <li>Forecast margin {eur(m["margin_eur"])}, {pct(m["margin_pct"])}</li>
    <li>Effort at completion {days(inf["effort"]["forecast_days"])} days against {days(inf["effort"]["committed_days"])} committed</li>
    <li>Capacity shortages ahead, {len(inf["conflicts"])}</li></ul></div>
</div>"""


# ---------------------------------------------------------------- learned


def learned(p):
    t = p.thresholds
    final = money.margin(p, p.last_week)
    sold = money.sold_margin(p)
    rows = ""
    for key, label in (
        (money.RE_ESTIMATE, "From what each lead says is left to do, every week"),
        (money.PLAN_HOLDS, "Assuming the plan holds until the timesheets say otherwise"),
    ):
        watch = money.first_week_below(p, key, t["margin_watch_pct"])
        floor = money.first_week_below(p, key, t["margin_floor_pct"])
        lowest = min(money.margin(p, w, key)["margin_pct"] for w in range(1, p.last_week + 1))
        rows += (
            f'<tr><td>{label}</td><td class="n">{"Week " + str(watch) if watch else "Never"}</td>'
            f'<td class="n">{"Week " + str(floor) if floor else "Never"}</td><td class="n">{pct(lowest)}</td></tr>'
        )
    a = money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"])
    b = money.first_week_below(p, money.PLAN_HOLDS, t["margin_watch_pct"])
    lowest = min(money.margin(p, w)["margin_pct"] for w in range(1, p.last_week + 1))
    back = final["margin_pct"] - lowest
    return f"""
<h2>What I learned building this</h2>
<p class="lead">The programme ended a week later than the contract said, on the date the steering committee had agreed, and at
{pct(final["margin_pct"])} margin against {pct(sold["margin_pct"])} sold. Not a clean win. The useful part is when the problem became
visible and who decided what to do about it.</p>
<h3>The first way I forecast margin would have warned too late</h3>
<div class="scroll compare"><table><tr><th>How effort at completion is forecast</th><th class="n">First under {t["margin_watch_pct"]:.0f}%</th>
<th class="n">First under the {t["margin_floor_pct"]:.0f}% floor</th><th class="n">Lowest it showed</th></tr>{rows}</table></div>
<div class="two">
  <div class="box"><h3>What failed</h3><p>My first version took effort at completion as the days sold, or the days booked once they went past.
  On this data that never crossed the floor. Its first sign of trouble came in week {b}, when the money was already spent.</p>
  <h3>What I learned</h3><p>Timesheets record what has happened. The person doing the work is the one who knows what is left, so the forecast has to ask them every week.</p></div>
  <div class="box"><h3>What replaced it</h3><p>Each workstream lead gives days left to do every week, with a one-line reason. The forecast
  is booked plus left. Both methods are still computed, so the gap between them stays visible.</p>
  <h3>Measured effect</h3><p>The floor was crossed in week {a} on the new method, {b - a} weeks before the old one showed anything. That was
  early enough to take options to the delivery director. The forecast went from {pct(lowest)} at its lowest to {pct(final["margin_pct"])} at the end, {back:.1f} points back.</p></div>
</div>
<h3>What this repository does not do</h3>
<ul><li>It starts from a signed contract. Writing one, or judging whether it was a good deal, is outside it.</li>
<li>It forecasts effort from people's estimates, so a wrong estimate gives a wrong forecast. The gain is that it shows a week after the estimate changes.</li>
<li>One blended cost rate for every role, and one day rate for changes. A real rate card has a rate per role.</li>
<li>Invoicing shows when an invoice may be raised. Payment terms, cash collected and revenue recognition are not modelled, and neither are penalties for delay.</li>
<li>Capacity spreads the work left evenly over the weeks left. A real plan would ask each lead for a weekly profile.</li>
<li>The check on status texts reads each figure with its kind, so a percentage must be a percentage computed that week. It cannot tell whether two real figures were swapped.</li>
<li>The status texts are written by templates. A language model could draft them through the same check, and none is wired in here.</li>
<li>One programme and one client. Several at once would need a shared view of people across them, which is the next thing I'd build.</li></ul>
<h3>Rules the code holds me to</h3>
<ul><li>Fees, margin effects and who decides are computed from the contract's rates. Nobody types them. <code>delivery/changes.py</code></li>
<li>A decision counts only for what it was taken on. <code>tests/test_changes.py</code></li>
<li>The programme manager cannot approve a change with a fee or a moved milestone. <code>delivery/changes.py::route</code></li>
<li>Time booked to a change before its approval is flagged, whatever workstream it sits in. <code>delivery/plan.py::traceability</code></li>
<li>The client pack is built from an allowed list of fields. Cost, margin and the changes we absorb are not on it. <code>delivery/pack.py::client_facts</code></li>
<li>No pack may quote a figure the programme did not compute that week, as that kind of figure. <code>delivery/pack.py::ungrounded</code></li>
<li>Nothing in the code writes to <code>contract/</code>, where the thresholds and the authority limits are kept. <code>tests/test_built_files.py</code></li></ul>"""


def held():
    """What stands behind the rules, counted from the files themselves."""
    root = HERE.parent
    rules = [ln for ln in (root / "CLAUDE.md").read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]
    refs = {ref for ln in rules for ref in re.findall(r"`([^`\s]+\.py(?:::\w+)?)`", ln)}
    lists = {}
    for node in ast.parse((root / "tests" / "test_house_rules.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List) and isinstance(node.targets[0], ast.Name):
            lists[node.targets[0].id] = len(node.value.elts)
    missing = [name for name in ("REFUSED", "EDITS_REFUSED", "ALLOWED") if name not in lists]
    if missing:
        raise ValueError(f"tests/test_house_rules.py no longer holds the lists {', '.join(missing)} that the page counts.")
    return {"rules": len(rules), "references": len(refs), "refused": lists["REFUSED"] + lists["EDITS_REFUSED"], "allowed": lists["ALLOWED"],
            "programme_files": len(list((root / "programme").iterdir()))}


def proof(p):
    found, k = breaks.run(p), held()
    caught = sum(b["caught"] for b in found)
    rows = "".join(
        f'<tr><td><b>{h(b["what"])}</b><br><span class="note">{h(b["where"])}</span></td>'
        f'<td><code>{h(b["before"])}</code><br><span class="note">became</span><br><code>{h(b["after"])}</code></td>'
        f'<td>{h(b["said"])}</td><td>{rag("green", "Caught") if b["caught"] else rag("red", "Not caught")}</td></tr>'
        for b in sorted(found, key=lambda b: not b["caught"])
    )
    return f"""
<h2>Break it, and see what the code says</h2>
<p class="lead">The code calls no model. It works out every fee, margin effect and required approver from the contract files. Below, the
programme is changed in ways it should not be, and each answer is what the code said when this page was built.</p>
<div class="cards"><div class="card green"><b>{caught} of {len(found)}</b><span>caught</span></div>
<div class="card red"><b>{len(found) - caught}</b><span>where the checks stop</span></div></div>
<div class="scroll breaks"><table><tr><th>What was changed</th><th>The edit</th><th>What the code said</th><th></th></tr>{rows}</table></div>
<p class="note">Where it stops is the same each time. A status text is checked figure by figure, so the check knows a figure is a real
figure of its kind, and not what it is said of or which way it points. Time booked without a change's id reads as contract work. Today a
person reading the pack and the timesheets catches these.</p>
<div class="two">
  <div class="box"><h3>How the rules are held</h3>
  <ul><li>{k["rules"]} rules in <code>CLAUDE.md</code>, each pointing at the code and tests behind it. A test fails if one of the {k["references"]} things they point at disappears.</li>
  <li>This repository is built with an AI coding tool working under a hook. The hook's tests cover {k["refused"]} refused commands and edits and {k["allowed"]} allowed ones.</li>
  <li>The hook reads commands and cannot see what a script does. Review of every pull request and a protected main branch are what stop a
  bad change. The contract files are held that way, since the code takes what they say as given.</li></ul></div>
  <div class="box"><h3>Run it on your own programme</h3>
  <ul><li>Two files describe what was signed. <code>contract/sow.toml</code> holds the fee, the days sold, the milestones and the rates.
  <code>contract/authority.toml</code> holds the margin floor, the tolerances and who may decide what.</li>
  <li>{k["programme_files"]} files are the programme as it runs, among them the plan, the timesheets, each lead's weekly estimate of the days left, the changes and the decisions.</li>
  <li>From those the code gives, every week, the forecast against each agreed date, the margin at completion, who has to decide each
  change, and two status packs from one set of facts.</li>
  <li>A team would bring its own rate card, its timesheet export and a named person for each deciding role.</li>
  <li>The contract and every figure on this page are invented.</li></ul></div>
</div>"""


# ---------------------------------------------------------------- page


def page(p):
    snaps = status.all_weeks(p)
    css = _font() + (HERE / "style.css").read_text(encoding="utf-8")
    js = (HERE / "page.js").read_text(encoding="utf-8")
    guide = json.dumps(
        {
            "title": "Start here",
            "look": "Look here",
            "steps": [{"tab": tab, "t": title, "el": el, "week": wk} for tab, title, el, wk in STEPS],
        }
    )
    last = p.last_week
    views = _per_week(
        snaps,
        lambda s: (
            f'<div class="views"><div class="view">What the client sees<b>{rag(s["rag"]["client_view"])}</b></div>'
            f'<div class="view">What we see inside<b>{rag(s["rag"]["internal_view"])}</b></div></div>'
        ),
    )
    tabs = "".join(f'<a href="#{tid}" data-t="{tid}">{h(name)}</a>' for tid, name in TABS)
    ticks = "".join(f"<span>{w}</span>" for w in range(1, last + 1))
    body = f"""
<section class="tab" id="contract">{contract_static(p)}{_per_week(snaps, contract_week)}</section>
<section class="tab" id="week"><h2>The programme this week</h2>
<p class="lead">Move the week at the top. Everything below is recomputed from the contract, the plan, the timesheets and what people reported up to that week.</p>
{_per_week(snaps, week_panel(p, snaps))}</section>
<section class="tab" id="changes">{changes_static(p)}{_per_week(snaps, changes_panel(p))}</section>
<section class="tab" id="capacity"><h2>Capacity</h2>
<p class="lead">Whether the people needed are there in the weeks they are needed, counting what they are promised to elsewhere.</p>
{_per_week(snaps, capacity_panel)}</section>
<section class="tab" id="packs"><h2>Two status packs from one set of facts</h2>
<p class="lead">The client's steering committee and my own management read the same milestones, dependencies and changes.
Cost, margin and capacity stay inside. The client pack is built from a list of allowed fields, so they can't slip into it.</p>
{_per_week(snaps, packs_panel)}</section>
<section class="tab" id="learned">{learned(p)}</section>
<section class="tab" id="proof">{proof(p)}</section>"""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>From a signed contract to a delivered programme</title><meta name="description" content="One fixed-fee programme followed for 16 weeks. Every change routed to whoever can decide it, and margin forecast every week."><meta property="og:type" content="website"><meta property="og:title" content="From signed contract to delivered programme"><meta property="og:description" content="One fixed-fee programme followed for 16 weeks. Every change routed to whoever can decide it, and margin forecast every week."><meta property="og:image" content="https://ferdinandozcc.github.io/sow-to-delivery/preview.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="description" content="A fixed-fee implementation programme followed week by week, from contract to plan, change control, and effort and margin against what was sold.">
<style>{css}</style></head><body>
<header><div class="in"><div><h1>From a signed contract to a delivered programme</h1>
<p>A fixed-fee implementation with a client and two partners, followed for {last} weeks. What was sold, what changed, who decided, and what it did to the dates and the margin.</p></div>
<div class="notice">Halden, Tallis, Oakmere and Veritrace are invented, and so is every figure. The method, the rules and the tests are real.</div></div></header>
<main>
<div class="clock"><div class="wk">{_per_week(snaps, lambda s: f"Week {s['week']} of {last}")}<small>move to follow the programme</small></div>
<div><input type="range" id="week" min="1" max="{last}" value="{START_WEEK}" step="1" aria-label="Week of the programme"><div class="ticks">{ticks}</div></div>
{views}</div>
<nav class="tabs" aria-label="Sections">{tabs}</nav>
{body}
</main>
<footer>Every figure on this page is computed by the code in <code>delivery/</code> from the files in <code>contract/</code> and <code>programme/</code>. Fictional data.</footer>
<script>window.GUIDE={guide};{js}</script>
</body></html>"""
