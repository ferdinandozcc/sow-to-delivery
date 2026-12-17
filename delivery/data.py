"""Load the contract, the plan and what happened. Nothing here computes anything."""

import csv
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _toml(path):
    with open(path, "rb") as fh:
        return tomllib.load(fh)


def _csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@dataclass
class Programme:
    contract: dict
    parties: list
    workstreams: list
    milestones: list
    deliverables: list
    assumptions: list
    exclusions: list
    commercials: dict
    thresholds: dict
    authority: dict
    roles: dict
    tasks: list
    timesheets: list
    estimates: list
    changes: list
    decisions: list
    log: dict
    team: dict
    risks: list
    surprises: list
    last_week: int = field(default=0)

    def workstream_name(self, ws_id):
        for ws in self.workstreams:
            if ws["id"] == ws_id:
                return ws["name"]
        for change in self.changes:
            if change["workstream"] == ws_id:
                return f"{change['id']}, {change['title']}"
        return ws_id


def load(root=ROOT):
    sow = _toml(root / "contract" / "sow.toml")
    rules = _toml(root / "contract" / "authority.toml")
    timesheets = [
        {"week": int(r["week"]), "workstream": r["workstream"], "days": float(r["days"]), "change": r["change"] or None}
        for r in _csv(root / "programme" / "timesheets.csv")
    ]
    estimates = [
        {
            "week": int(r["week"]),
            "workstream": r["workstream"],
            "remaining_days": float(r["remaining_days"]),
            "note": r["note"],
        }
        for r in _csv(root / "programme" / "estimates.csv")
    ]
    decisions_path = root / "programme" / "decisions.toml"
    decisions = _toml(decisions_path).get("decision", []) if decisions_path.exists() else []
    risks = _toml(root / "programme" / "risks.toml")
    return Programme(
        contract=sow["contract"],
        parties=sow["party"],
        workstreams=sow["workstream"],
        milestones=sow["milestone"],
        deliverables=sow["deliverable"],
        assumptions=sow["assumption"],
        exclusions=sow["exclusion"],
        commercials=rules["commercials"],
        thresholds=rules["thresholds"],
        authority=rules["authority"],
        roles=rules["roles"],
        tasks=_toml(root / "programme" / "plan.toml")["task"],
        timesheets=timesheets,
        estimates=estimates,
        changes=_toml(root / "programme" / "changes.toml")["change"],
        decisions=decisions,
        log=_toml(root / "programme" / "log.toml"),
        team=_toml(root / "programme" / "team.toml"),
        risks=risks.get("risk", []),
        surprises=risks.get("surprise", []),
        last_week=max(r["week"] for r in timesheets),
    )
