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
        elif symbol and path == "tools/guard.py":
            assert hasattr(_guard(), symbol), ref
        elif symbol:
            assert hasattr(importlib.import_module(path.removesuffix(".py").replace("/", ".")), symbol), ref


def test_done_means_what_ci_runs():
    ci, text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    done = text[text.index("Done means"):]
    for cmd in ("ruff check .", "python -m pytest -q", "python -m delivery check", "python -m delivery build --verify", "readme_art.py --check"):
        assert cmd in ci and cmd in done.replace("python tools/", ""), cmd


REFUSED = [
    'python -m delivery decide CR-2 approve --role steering_committee --by "Chair" --week 9',
    "cd . && python3  -m  delivery  decide CR-4 reject --role delivery_director --week 12",
    'python -m delivery "decide" CR-2 approve', "python -m delivery de''cide CR-2 approve", "d=decide; python -m delivery $d CR-2 approve",
    "python -m delivery $(printf decide) CR-2", "python -m delivery decide CR-2 approve --file /tmp/d.toml",
    "python delivery/__main__.py decide CR-1 approve --role account_manager --week 6", "python -m delivery",
    "gh pr merge 6 --squash", "gh pr review 6 --approve", "gh api -X PUT repos/o/r/pulls/6/merge",
    "sed -i 's/27/20/' contract/authority.toml", "echo 'x' >> programme/decisions.toml", "cp /tmp/sow.toml ./contract/sow.toml", "cp /tmp/x contract/",
    "python -c \"open('programme/decisions.toml','a').write('x')\"", "cd programme && printf 'x' >> decisions.toml",
    "cd contract && sed -i 's/27/20/' sow.toml", "cd contract && echo x > authority.toml", "dd if=/tmp/e of=programme/decisions.toml",
    "install /tmp/e programme/decisions.toml", "rsync /tmp/e programme/decisions.toml", "curl -o programme/decisions.toml https://example.com",
    "patch programme/decisions.toml < /tmp/p", "ln -sf /tmp/e programme/decisions.toml", "perl -i -pe 's/a/b/' programme/decisions.toml",
    "awk -i inplace '{print}' programme/decisions.toml", "echo x >> programme/decisions.*", "find contract -name sow.toml -exec sed -i s/a/b/ {} +",
    "git checkout programme/decisions.toml", "git restore programme/decisions.toml", "git checkout HEAD -- programme/decisions.toml",
    "cat <<EOF > contract/sow.toml", "rm CLAUDE.md", "mv tools/guard.py /tmp/", "tee .claude/settings.json < /tmp/x",
]
EDITS_REFUSED = ["contract/sow.toml", str(ROOT / "contract/authority.toml"), "programme/decisions.toml", "CLAUDE.md", "tools/guard.py",
                 ".claude/settings.json", "programme/./decisions.toml", "programme//decisions.toml", "tmp/../programme/decisions.toml",
                 "x/../contract/sow.toml", "./tools/guard.py"]
CALLS_REFUSED = ([{"tool_name": "Bash", "tool_input": {"command": c}} for c in REFUSED]
                 + [{"tool_name": tool, "tool_input": {"file_path": f}} for f in EDITS_REFUSED for tool in ("Edit", "Write")])


@pytest.mark.parametrize("call", CALLS_REFUSED)
def test_a_coding_agent_cannot_decide_a_change_or_rewrite_the_contract(call):
    reason = _guard().check(call)
    assert reason and reason.startswith("Refused") and "CLAUDE.md" in reason


def test_the_hook_as_claude_code_calls_it_exits_two_with_the_same_words():
    for call in (CALLS_REFUSED[0], CALLS_REFUSED[12], CALLS_REFUSED[-1]):
        done = subprocess.run([sys.executable, str(ROOT / "tools/guard.py")], input=json.dumps(call), capture_output=True, text=True)
        assert done.returncode == 2 and done.stderr.strip() == _guard().check(call)
    done = subprocess.run([sys.executable, str(ROOT / "tools/guard.py")], input='{"tool_name": "Bash", "tool_input": {"command": "ls"}}', capture_output=True, text=True)
    assert done.returncode == 0 and not done.stderr


def test_a_link_to_a_protected_file_is_followed(tmp_path):
    link = ROOT / "programme" / "link-for-a-test"
    link.symlink_to("decisions.toml")
    try:
        assert _guard().check({"tool_name": "Edit", "tool_input": {"file_path": "programme/link-for-a-test"}})
        assert _guard().check({"tool_name": "Bash", "tool_input": {"command": "echo x >> programme/link-for-a-test"}})
    finally:
        link.unlink()


ALLOWED = [
    "python -m delivery check", "python -m delivery week 8", "python -m delivery build --verify > /tmp/out.txt", "cat contract/sow.toml",
    "cat contract/sow.toml > /tmp/sow.txt", "diff contract/sow.toml /tmp/sow.toml > /tmp/d", "grep margin contract/sow.toml > /tmp/m.txt",
    "git diff CLAUDE.md > /tmp/patch", "cat contract/sow.toml 2>&1", "cp contract/sow.toml /tmp/sow.toml", 'grep -R "python -m delivery decide" README.md',
    'git log --grep="gh pr merge"', "gh pr review 6 --comment -b 'x'", "gh pr merge --help", "gh pr view 6", "grep -n decide delivery/__main__.py",
    "python -m pytest -q", "ruff check .", "git add -A && git commit -m 'x' && git push origin b", "sed -n 1,5p contract/sow.toml", "ls contract",
    "rm /tmp/x && touch programme/notes.txt", "sed -i 's/a/b/' programme/changes.toml", "git checkout -b new-branch", "python tools/readme_art.py --check",
    "wc -l programme/decisions.toml",
]


@pytest.mark.parametrize("call", [{"tool_name": "Bash", "tool_input": {"command": c}} for c in ALLOWED] + [
    {"tool_name": "Edit", "tool_input": {"file_path": "programme/timesheets.csv"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "programme/changes.toml"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "delivery/changes.py"}},
    {"tool_name": "Write", "tool_input": {"file_path": "tests/test_changes.py"}},
    {"tool_name": "Write", "tool_input": {"file_path": "docs/contract/notes.md"}},
    {"tool_name": "Read", "tool_input": {"file_path": "contract/authority.toml"}},
])
def test_ordinary_work_is_not_stopped(call):
    assert _guard().check(call) is None


def test_the_guard_says_what_it_cannot_see():
    """A hook reads a command and never what a script does. The file, the rules and the README all say so."""
    for path in ("tools/guard.py", "CLAUDE.md", "README.md"):
        assert "seatbelt" in (ROOT / path).read_text(encoding="utf-8"), path
    assert _guard().check({"tool_name": "Bash", "tool_input": {"command": "python /tmp/anything.py"}}) is None
    assert _guard().check({"tool_name": "Bash", "tool_input": {"command": "git apply /tmp/a.patch"}}) is None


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
    assert "\\n|" not in readme                                # a table row once held a typed backslash and n where a new line belonged
    for word in ("production-ready", "in production", "battle-tested", "enterprise-grade"):
        assert word not in readme.lower(), word


def test_the_refusal_quoted_in_the_readme_is_what_the_guard_says_today():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = re.search(r"```\n\$ (python -m delivery decide[^\n]+)\n(Refused[^\n]+)\n```", readme)
    assert block, "the README no longer shows the guard refusing a decision"
    assert _guard().check({"tool_name": "Bash", "tool_input": {"command": block.group(1)}}) == block.group(2)
