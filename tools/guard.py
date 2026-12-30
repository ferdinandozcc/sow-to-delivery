"""A Claude Code PreToolUse hook: a coding agent works under the same authority limits as the programme it models.

Claude Code sends the tool call as JSON on stdin. Exit 2 refuses it before it runs, and the reason on stderr goes back
to the model. Exit 0 lets it through. It refuses:
  - any `python -m delivery` command other than check, week and build, so recording a decision in any spelling;
  - approving or merging a pull request;
  - a shell command that names the contract, the recorded decisions, these rules, this guard or the hook settings,
    unless every part of it only reads;
  - an edit of one of those files, whatever way the path is written.
The plan, the timesheets, the estimates, the changes and the code stay open to it, and the tests judge that work.

What it cannot see: what a script it is asked to run does, what a patch or an archive holds, and any tool other than
the shell and the file editors. It is a seatbelt, not a security boundary. Review of every pull request and a rule on
the main branch are what stop a bad change.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTECTED = ("contract/", "programme/decisions.toml", "CLAUDE.md", "tools/guard.py", ".claude/settings.json")
MAY_RUN = ("check", "week", "build")                         # the only subcommands of `python -m delivery` left open
NAMED = re.compile(r"contract/|decisions\.toml|CLAUDE\.md|tools/guard\.py|\.claude/settings\.json")
ONLY_READS = {"cat", "head", "tail", "less", "more", "grep", "rg", "wc", "diff", "cmp", "ls", "stat", "file", "sort", "uniq", "cut",
              "nl", "tac", "sha256sum", "md5sum", "tree", "find", "ruff", "pytest", "echo", "printf", "test", "[", "true"}
GIT_READS = {"diff", "log", "show", "status", "blame", "grep", "ls-files", "rev-parse", "branch", "fetch", "add", "commit", "push"}
SEARCHES = {"grep", "rg"}
APPROVES = re.compile(r"\bgh\s+pr\s+merge\b(?!\s+(-h\b|--help\b))|\bgh\s+pr\s+review\b[^|;&]*(--approve|-a\b|--request-changes|-r\b)"
                      r"|\bgh\s+api\b[^|;&]*/(merge|reviews)\b|\bgit\s+merge\b[^|;&]*\bmain\b")
DELIVERY = re.compile(r"(?:-m\s+delivery|delivery/__main__\.py)(?:\s+(\S+))?")
WHY_DECIDE = ("Refused: a decision on a change is taken by the role allowed to take it, and a pull request is merged by a person "
              "(CLAUDE.md). Say in the pull request what should be decided and who decides it.")


def _inside(path: str, cwd: Path) -> str | None:
    """The protected entry this path falls under once it is resolved from `cwd`, dots, links and all."""
    if not path or path.startswith("-"):
        return None
    target = Path(os.path.expanduser(path.replace("\\", "/")))
    try:
        rel = (target if target.is_absolute() else cwd / target).resolve().relative_to(ROOT.resolve()).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None
    return next((x for x in PROTECTED if rel == x.rstrip("/") or (x.endswith("/") and rel.startswith(x))), None)


def _named(word: str, cwd: Path) -> str | None:
    paths = glob.glob(str(cwd / word)) if any(c in word for c in "*?[") else [word]
    return next((hit for hit in (_inside(p, cwd) for p in paths) if hit), None)


def _words(part: str) -> list[str]:
    return [w for w in re.split(r"""[\s"'=(){}<>,:`$]+""", part) if w]


def _reads_only(words: list[str], part: str) -> bool:
    words = [w for w in words if not re.fullmatch(r"\w+=.*", w)] or [""]
    first = words[0].rsplit("/", 1)[-1]
    if first in ONLY_READS:
        return not (first == "find" and re.search(r"-(exec|execdir|delete|ok)\b", part))
    if first == "git":
        return len(words) > 1 and words[1] in GIT_READS
    if first in ("sed", "awk"):
        return not re.search(r"\s-i\b|--in-place|-i\s*inplace", part)
    if re.fullmatch(r"python[\d.]*", first):
        return bool(re.search(r"-m\s+(pytest|delivery)\b", part))
    return False


def _shell(cmd: str) -> str | None:
    cwd = ROOT
    for part in re.split(r"&&|\|\||[;|\n]", cmd):
        part = part.strip()
        words = _words(part)
        if not words:
            continue
        first = words[0].rsplit("/", 1)[-1]
        if first == "cd" and len(words) > 1:
            cwd = (cwd / os.path.expanduser(words[1])).resolve()
            continue
        if first not in SEARCHES and not (first == "git" and len(words) > 1 and words[1] in ("log", "grep", "show")):
            if APPROVES.search(part):
                return WHY_DECIDE
            run = DELIVERY.search(part)
            if run and (run.group(1) or "").strip("\"'") not in MAY_RUN:
                return WHY_DECIDE
        targets = [t for t in re.findall(r"(?<![\d&])>>?\s*([^\s&|;]+)", part) if t not in ("/dev/null", "&1", "&2")]
        hit = next((h for h in (_named(t.strip("\"'"), cwd) for t in targets) if h), None)
        if not hit and first == "cp" and len(words) > 2:                    # a copy out of a protected place only reads it
            hit = _named(words[-1], cwd) or (_inside(".", cwd) if words[-1] in (".", "./") else None)
            if not hit:
                continue
        named = hit or next((h for h in (_named(w, cwd) for w in words) if h), None) or _inside(".", cwd)
        named = named or (NAMED.search(part).group().rstrip("/") if NAMED.search(part) else None)
        if hit or (named and not _reads_only(words, part)):
            return f"Refused: {hit or named} is not changed by a coding agent (CLAUDE.md). Propose the change in the pull request text."
    return None


def check(call: dict) -> str | None:
    """The reason to refuse this tool call, or None to let it run."""
    tool, inp = call.get("tool_name", ""), call.get("tool_input") or {}
    if tool == "Bash":
        return _shell(inp.get("command", ""))
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        hit = _inside(inp.get("file_path") or inp.get("notebook_path") or "", ROOT)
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
