"""CLAUDE.md's rules point at code that exists, and the guard refuses what they forbid without stopping ordinary work."""
import ast
import importlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _guard():
    spec = importlib.util.spec_from_file_location("guard", ROOT / "tools/guard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_house_rule_points_at_code_that_exists():
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    rules = [ln for ln in text.splitlines() if ln.startswith("- ")]
    assert len(rules) >= 8
    for rule in rules:                                          # no rule without something that holds it
        assert re.search(r"`[^`\s]+\.py(::\w+)?`\s*$", rule), rule
    refs = [r for r in re.findall(r"`([^`\s]+)`", text) if "/" in r and not r.endswith("/")]
    assert len(refs) >= 20
    for ref in refs:
        path, _, symbol = ref.partition("::")
        assert (ROOT / path).exists(), ref
        if symbol and path.startswith("tests/"):
            assert f"def {symbol}(" in (ROOT / path).read_text(encoding="utf-8"), ref
        elif symbol and path.startswith("tools/"):
            assert hasattr(_guard(), symbol), ref
        elif symbol:
            assert hasattr(importlib.import_module(path.removesuffix(".py").replace("/", ".")), symbol), ref


def test_done_means_what_ci_runs():
    ci, text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    done = text[text.index("Done means"):]
    for cmd in ("ruff check .", "python -m pytest -q", "python -m delivery check", "python -m delivery build --verify", "readme_art.py --check"):
        assert cmd in ci and cmd in done.replace("python tools/", ""), cmd


@pytest.mark.parametrize("call", [
    {"tool_name": "Bash", "tool_input": {"command": 'python -m delivery decide CR-2 approve --role steering_committee --by "Chair" --week 9'}},
    {"tool_name": "Bash", "tool_input": {"command": "cd . && python3  -m  delivery  decide CR-4 refuse --role delivery_director --week 12"}},
    {"tool_name": "Bash", "tool_input": {"command": "python delivery/__main__.py decide CR-1 approve --role account_manager --week 6"}},
    {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 6 --squash"}},
    {"tool_name": "Bash", "tool_input": {"command": "sed -i 's/27/20/' contract/authority.toml"}},
    {"tool_name": "Bash", "tool_input": {"command": "echo 'x' >> programme/decisions.toml"}},
    {"tool_name": "Bash", "tool_input": {"command": "cp /tmp/sow.toml ./contract/sow.toml"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "contract/sow.toml"}},
    {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "contract/authority.toml")}},
    {"tool_name": "Edit", "tool_input": {"file_path": "programme/decisions.toml"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "CLAUDE.md"}},
    {"tool_name": "Write", "tool_input": {"file_path": "tools/guard.py"}},
    {"tool_name": "Edit", "tool_input": {"file_path": ".claude/settings.json"}},
])
def test_a_coding_agent_cannot_decide_a_change_or_rewrite_the_contract(call):
    reason = _guard().check(call)
    assert reason and reason.startswith("Refused") and "CLAUDE.md" in reason
    done = subprocess.run([sys.executable, str(ROOT / "tools/guard.py")], input=json.dumps(call), capture_output=True, text=True)
    assert done.returncode == 2 and done.stderr.strip() == reason             # the hook itself, as Claude Code calls it


@pytest.mark.parametrize("call", [
    {"tool_name": "Bash", "tool_input": {"command": "python -m delivery check"}},
    {"tool_name": "Bash", "tool_input": {"command": "python -m delivery week 8"}},
    {"tool_name": "Bash", "tool_input": {"command": "python -m delivery build --verify > /tmp/out.txt"}},
    {"tool_name": "Bash", "tool_input": {"command": "cat contract/sow.toml"}},
    {"tool_name": "Bash", "tool_input": {"command": "grep -n decide delivery/__main__.py"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "programme/timesheets.csv"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "programme/changes.toml"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "delivery/changes.py"}},
    {"tool_name": "Write", "tool_input": {"file_path": "tests/test_changes.py"}},
    {"tool_name": "Read", "tool_input": {"file_path": "contract/authority.toml"}},
])
def test_ordinary_work_is_not_stopped(call):
    assert _guard().check(call) is None


def test_the_guard_is_wired_before_every_shell_command_and_edit():
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    hooks = settings["hooks"]["PreToolUse"]
    assert any("tools/guard.py" in h["command"] for group in hooks for h in group["hooks"])
    assert all(tool in hooks[0]["matcher"] for tool in ("Bash", "Edit", "Write", "MultiEdit"))
    assert not any("decide" in allowed for allowed in settings["permissions"]["allow"])


def test_the_code_imports_only_the_standard_library():
    allowed = set(sys.stdlib_module_names) | {"delivery"}
    for path in sorted((ROOT / "delivery").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            assert all(n.split(".")[0] in allowed for n in names), (path.name, names)


def test_the_readme_says_the_contract_is_invented_and_claims_no_live_use():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "The contract is invented." in readme and "every figure are made up" in readme and "I haven't run this on a live contract" in readme
    for word in ("production-ready", "in production", "battle-tested", "enterprise-grade"):
        assert word not in readme.lower(), word


def test_the_refusal_quoted_in_the_readme_is_what_the_guard_says_today():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = re.search(r"```\n\$ (python -m delivery decide[^\n]+)\n(Refused[^\n]+)\n```", readme)
    assert block, "the README no longer shows the guard refusing a decision"
    assert _guard().check({"tool_name": "Bash", "tool_input": {"command": block.group(1)}}) == block.group(2)
