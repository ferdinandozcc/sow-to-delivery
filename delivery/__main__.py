"""Command line.

python -m delivery check            the data holds together
python -m delivery week 8           the programme as it stood in a week
python -m delivery build            write docs/index.html and the table in the README
python -m delivery build --verify   fail if either is out of date
python -m delivery decide CR-2 approve --role steering_committee --by "Name" --week 9
"""

import argparse
import sys

from delivery import changes, data, money, pack, plan, readme, site, status

ROOT = data.ROOT


def check(p):
    problems = []
    ids = {w["id"] for w in p.workstreams} | {c["workstream"] for c in p.changes}
    if sum(w["sold_days"] for w in p.workstreams) != p.contract["sold_days"]:
        problems.append("Days sold by workstream do not add up to the contract")
    if sum(m["payment_pct"] for m in p.milestones) != 100:
        problems.append("Milestone payments do not add up to 100%")
    for r in p.timesheets + p.estimates:
        if r["workstream"] not in ids:
            problems.append(f"Unknown workstream {r['workstream']}")
    for d in p.decisions:
        change = next((c for c in p.changes if c["id"] == d["change"]), None)
        if not change:
            problems.append(f"Decision on unknown change {d['change']}")
        elif d["role"] not in changes.route(p, change):
            problems.append(f"{d['by']} decided {d['change']} without the authority to")
    trace = plan.traceability(p, p.last_week)
    problems += [f"Deliverable {x} has no work planned" for x in trace["uncovered"]]
    problems += [f"{x['task']}: {x['name']}" for x in trace["unauthorised"]]
    for w in range(1, p.last_week + 1):
        pack.packs(status.snapshot(p, w))
    return problems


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
    change = next((c for c in p.changes if c["id"] == args.change), None)
    if not change:
        sys.exit(f"No change called {args.change}")
    needed = changes.route(p, change)
    if args.role not in needed:
        sys.exit(f"{p.roles.get(args.role, args.role)} may not decide {args.change}. It needs: {', '.join(needed)}")
    entry = (
        f'\n[[decision]]\nchange = "{args.change}"\nweek = {args.week}\nrole = "{args.role}"\nby = "{args.by}"\n'
        f'decision = "{args.decision}"\nfingerprint = "{changes.fingerprint(p, change)}"\nnote = "{args.note}"\n'
    )
    with open(ROOT / "programme" / "decisions.toml", "a", encoding="utf-8") as fh:
        fh.write(entry)
    print(f"Recorded. {args.change} is now {changes.state(data.load(), change, args.week)['status']}.")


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
