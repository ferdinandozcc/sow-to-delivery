"""Command line.

python -m delivery check            the data holds together
python -m delivery week 8           the programme as it stood in a week
python -m delivery build            write docs/index.html and the table in the README
python -m delivery build --verify   fail if either is out of date
python -m delivery decide CR-2 approve --role steering_committee --by "Name" --week 9
"""

import argparse
import json
import sys
from pathlib import Path

from delivery import changes, data, money, pack, plan, readme, site, status

ROOT = data.ROOT


def _duplicates(items):
    seen, twice = set(), []
    for x in items:
        if x in seen:
            twice.append(x)
        seen.add(x)
    return twice


def check(p):
    """Everything that would make the figures wrong without anything crashing."""
    problems = []
    own = {w["id"] for w in p.workstreams}
    ids = own | {c["workstream"] for c in p.changes}
    change_ids = {c["id"] for c in p.changes}
    clause_ids = {d["id"] for d in p.deliverables}
    milestone_ids = {m["id"] for m in p.milestones}
    task_ids = {t["id"] for t in p.tasks}
    if sum(w["sold_days"] for w in p.workstreams) != p.contract["sold_days"]:
        problems.append("Days sold by workstream do not add up to the contract")
    if sum(m["payment_pct"] for m in p.milestones) != 100:
        problems.append("Milestone payments do not add up to 100%")
    for name, items in (("task", p.tasks), ("milestone", p.milestones), ("deliverable", p.deliverables), ("change", p.changes)):
        problems += [f"Two {name}s are called {x}" for x in _duplicates([i["id"] for i in items])]
    for m in p.milestones:
        if m["payment_pct"] and not [d for d in p.deliverables if d.get("milestone") == m["id"]]:
            problems.append(f"{m['id']} releases a payment and no deliverable is attached to it")
        if not [t for t in p.tasks if t.get("milestone") == m["id"]]:
            problems.append(f"{m['id']} has no task that leads to it")
    for t in p.tasks:
        if t["workstream"] not in ids:
            problems.append(f"{t['id']} is in an unknown workstream, {t['workstream']}")
        problems += [
            f"{t['id']} names {x}, which is neither a clause nor a change" for x in t["traces"] if x not in clause_ids | change_ids
        ]
        problems += [f"{t['id']} follows {x}, which does not exist" for x in t.get("after", []) if x not in task_ids]
        if t.get("milestone") and t["milestone"] not in milestone_ids:
            problems.append(f"{t['id']} leads to an unknown milestone, {t['milestone']}")
    for r in p.timesheets:
        if r["workstream"] not in ids:
            problems.append(f"Time booked to an unknown workstream, {r['workstream']}")
        if r["change"] and r["change"] not in change_ids:
            problems.append(f"Time booked to an unknown change, {r['change']}")
    problems += [f"Estimate for an unknown workstream, {r['workstream']}" for r in p.estimates if r["workstream"] not in ids]
    for c in p.changes:
        if c["workstream"] not in own and not any(r["change"] == c["id"] for r in p.timesheets if r["workstream"] == c["workstream"]):
            if any(r["workstream"] == c["workstream"] for r in p.timesheets):
                problems.append(f"Time in {c['workstream']} does not carry the id of {c['id']}")
    for d in p.decisions:
        change = next((c for c in p.changes if c["id"] == d["change"]), None)
        if not change:
            problems.append(f"Decision on unknown change {d['change']}")
        elif d["role"] not in changes.route(p, change):
            problems.append(f"{d['by']} decided {d['change']} without the authority to")
        elif d["week"] < change["raised_week"]:
            problems.append(f"{d['by']} decided {d['change']} before it was raised")
    if problems:
        return problems
    for w in range(1, p.last_week + 1):
        trace = plan.traceability(p, w)
        problems += [f"Week {w}. Deliverable {x} has no work planned" for x in trace["uncovered"]]
        problems += [f"Week {w}. {x['task']}, {x['name']}" for x in trace["unauthorised"]]
        pack.packs(status.snapshot(p, w))
    return sorted(set(problems))


def show(p, week):
    s = status.snapshot(p, week)
    m = s["margin"]
    print(f"Week {week}. Client view {s['rag']['client_view']}, internal view {s['rag']['internal_view']}.")
    for ms in s["milestones"]:
        state = f"accepted week {ms['accepted_week']}" if ms["accepted_week"] else f"forecast week {ms['forecast_week']}"
        print(f"  {ms['id']} agreed week {ms['agreed_week']}, {state}")
    t = s["effort_total"]
    print(f"  Effort {t['forecast_days']:.0f} days at completion against {t['committed_days']:.0f} committed")
    print(f"  Margin {m['margin_pct']:.1f}% at completion, {s['sold_margin']['margin_pct']:.1f}% as sold")
    for c in s["changes"]:
        print(f"  {c['id']} {c['status']}, needs {', '.join(c['needs'])}")
    print(pack.packs(s)["client"]["text"])


def decide(p, args):
    """Record a decision by someone entitled to take it. A role may decide again, and its latest decision counts."""
    change = next((c for c in p.changes if c["id"] == args.change), None)
    if not change:
        sys.exit(f"No change called {args.change}")
    needed = changes.route(p, change)
    if args.role not in needed:
        sys.exit(f"{p.roles.get(args.role, args.role)} may not decide {args.change}. It needs: {', '.join(needed)}")
    if args.week < change["raised_week"]:
        sys.exit(f"{args.change} was raised in week {change['raised_week']}. It cannot be decided in week {args.week}")
    if "\n" in args.by + args.note:
        sys.exit("Keep the name and the note on one line")
    entry = (
        f'\n[[decision]]\nchange = "{args.change}"\nweek = {args.week}\nrole = "{args.role}"\nby = {json.dumps(args.by)}\n'
        f'decision = "{args.decision}"\nfingerprint = "{changes.fingerprint(p, change)}"\nnote = {json.dumps(args.note)}\n'
    )
    path = Path(args.file) if args.file else ROOT / "programme" / "decisions.toml"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(entry)
    print(f"Recorded in {path.name}.")


def build(p, verify):
    targets = {
        ROOT / "docs" / "index.html": site.page(p),
        ROOT / "README.md": readme.refresh((ROOT / "README.md").read_text(encoding="utf-8"), p),
    }
    stale = []
    for path, text in targets.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(path.name)
            if not verify:
                path.parent.mkdir(exist_ok=True)
                path.write_text(text, encoding="utf-8")
    if verify and stale:
        sys.exit(f"Out of date, run python -m delivery build: {', '.join(stale)}")
    print("Up to date." if not stale else f"Wrote {', '.join(stale)}.")


def main():
    parser = argparse.ArgumentParser(prog="delivery")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    w = sub.add_parser("week")
    w.add_argument("n", type=int)
    b = sub.add_parser("build")
    b.add_argument("--verify", action="store_true")
    d = sub.add_parser("decide")
    d.add_argument("change")
    d.add_argument("decision", choices=["approve", "defer", "reject"])
    d.add_argument("--role", required=True)
    d.add_argument("--by", required=True)
    d.add_argument("--week", type=int, required=True)
    d.add_argument("--note", default="")
    d.add_argument("--file", help="write to another decisions file, for trying things out")
    args = parser.parse_args()
    p = data.load()
    if args.cmd == "check":
        problems = check(p)
        for x in problems:
            print("PROBLEM", x)
        final = money.margin(p, p.last_week)
        print(f"{len(problems)} problems. {p.last_week} weeks, final margin {final['margin_pct']:.1f}%.")
        sys.exit(1 if problems else 0)
    elif args.cmd == "week":
        show(p, args.n)
    elif args.cmd == "build":
        build(p, args.verify)
    else:
        decide(p, args)


if __name__ == "__main__":
    main()
