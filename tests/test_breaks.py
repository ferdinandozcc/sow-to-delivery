"""What the page says the code caught and missed is what the code does, and a missed break is never shown as caught."""
import copy
import importlib.util
import re
from pathlib import Path

from delivery import breaks, data, pack, site

ROOT = Path(__file__).resolve().parent.parent


def test_each_break_is_computed_and_changes_nothing_on_disk_or_in_the_programme(loaded):
    before = copy.deepcopy(loaded)
    found = breaks.run(loaded)
    assert loaded == before and data.load() == before                       # a break works on a copy
    assert len(found) == len(breaks.BREAKS) >= 6
    for b in found:
        assert b["what"] and b["where"] and b["before"] != b["after"] and b["said"] and isinstance(b["caught"], bool)


def test_the_four_rules_hold_and_the_two_things_the_check_cannot_tell_are_shown_as_missed(loaded):
    found = {b["what"]: b for b in breaks.run(loaded)}
    for what in ("A change is edited after it was approved", "Time is booked to a change before anyone approved it",
                 "A role that may not decide this change records an approval", "A cost figure is added to the pack the client reads"):
        assert found[what]["caught"], what
    assert "3 decisions no longer count" in found["A change is edited after it was approved"]["said"]
    assert "without the authority" in found["A role that may not decide this change records an approval"]["said"]
    for what in ("Two real percentages change places in the internal pack", "A milestone is said to be forecast a week earlier than it is"):
        assert not found[what]["caught"] and found[what]["said"].startswith("Nothing."), what


def test_a_break_the_code_misses_is_never_shown_as_caught(loaded, monkeypatch):
    page = site.proof(loaded)
    found = breaks.run(loaded)
    assert page.count(">Caught<") == sum(b["caught"] for b in found) and page.count(">Missed<") == sum(not b["caught"] for b in found)
    assert f"<b>{sum(b['caught'] for b in found)} of {len(found)}</b>" in page
    monkeypatch.setattr(breaks, "run", lambda p: [{**b, "caught": False} for b in found])
    assert ">Caught<" not in site.proof(loaded) and f"<b>0 of {len(found)}</b>" in site.proof(loaded)


def test_the_counts_on_how_the_rules_are_held_come_from_the_files():
    k = site.held()
    rules = [ln for ln in (ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]
    spec = importlib.util.spec_from_file_location("house", ROOT / "tests/test_house_rules.py")
    house = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(house)
    assert k["rules"] == len(rules) >= 10 and k["references"] >= 20
    assert k["refused"] == len(house.REFUSED) + len(house.EDITS_REFUSED) and k["allowed"] == len(house.ALLOWED)


def test_with_a_rule_switched_off_its_break_reads_missed(loaded, monkeypatch):
    """The word caught is worked out from what the code did, so it cannot outlive the rule."""
    from delivery import changes, plan
    real = changes.decisions_for
    monkeypatch.setattr(changes, "decisions_for", lambda p, c, w: [{**d, "valid": True} for d in real(p, c, w)])
    assert not breaks.edited_after_approval(loaded)["caught"]
    monkeypatch.setattr(changes, "decisions_for", real)
    real_trace = plan.traceability
    monkeypatch.setattr(plan, "traceability", lambda p, w: {**real_trace(p, w), "unauthorised": []})
    assert not breaks.booked_before_approval(loaded)["caught"]
    monkeypatch.setattr(pack, "ungrounded", lambda text, facts: [])
    assert not breaks.cost_in_client_pack(loaded)["caught"]


def test_the_page_and_the_readme_claim_no_readiness_and_say_no_model_is_called(loaded):
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert "No model is called anywhere in this repository." in page and "Nobody has run a programme with this." in page
    for text in (re.sub(r"<[^>]+>", " ", page), (ROOT / "README.md").read_text(encoding="utf-8")):
        for phrase in ("production-ready", "production ready", "in production", "ready for production", "battle-tested", "enterprise-grade"):
            assert phrase not in text.lower(), phrase
