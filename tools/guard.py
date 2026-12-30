"""A Claude Code PreToolUse hook: a coding agent works under the same authority limits as the programme it models.

Claude Code sends the tool call as JSON on stdin. Exit 2 refuses it before it runs, and the reason on stderr goes back
to the model. Exit 0 lets it through. It refuses:
  - recording a decision on a change (`python -m delivery decide`): a decision is taken by the role allowed to take it;
  - editing the contract, the authority limits or the recorded decisions;
  - editing these rules, this guard or the hook settings.
The plan, the timesheets, the estimates, the changes and the code stay open to it, and the tests judge that work.
It is a seatbelt, not a security boundary: a script can get round it. CI and review are what stop a bad change.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTECTED = ("contract/", "programme/decisions.toml", "CLAUDE.md", "tools/guard.py", ".claude/settings.json")
DECISIONS = re.compile(r"-m\s+delivery\s+decide\b|delivery/__main__\.py\s+decide\b|gh\s+pr\s+(merge|review)\b")
WRITES = re.compile(r"(^|\s|;|&)(rm|mv|cp|tee|truncate|touch|sed\s+-i|perl\s+-pi)\b|>>?|git\s+(checkout|restore)\s+--?\s")


def _relative(path: str) -> str:
    p = Path(path.replace("\\", "/"))
    try:
        return p.resolve().relative_to(ROOT).as_posix() if p.is_absolute() else p.as_posix().removeprefix("./")
    except ValueError:
        return p.as_posix()


def _protected(path: str) -> str | None:
    rel = _relative(path)
    return next((x for x in PROTECTED if rel == x or (x.endswith("/") and rel.startswith(x))), None)


def check(call: dict) -> str | None:
    """The reason to refuse this tool call, or None to let it run."""
    tool, inp = call.get("tool_name", ""), call.get("tool_input") or {}
    if tool == "Bash":
        cmd = inp.get("command", "")
        if DECISIONS.search(cmd):
            return ("Refused: a decision on a change is taken by the role allowed to take it, and a pull request is merged by a person "
                    "(CLAUDE.md). Say in the pull request what should be decided and who decides it.")
        if WRITES.search(cmd):
            hit = next((h for h in map(_protected, re.findall(r"[\w./~-]+", cmd)) if h), None)
            if hit:
                return f"Refused: {hit} is not changed by a coding agent (CLAUDE.md). Propose the change in the pull request text."
        return None
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        hit = _protected(inp.get("file_path") or inp.get("notebook_path") or "")
        if hit:
            return f"Refused: {hit} is not changed by a coding agent (CLAUDE.md). Propose the change in the pull request text."
    return None


def main() -> int:
    try:
        call = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    reason = check(call)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
