"""What the page says the code caught and did not catch is what the code does, and nothing not caught is shown as caught."""
import copy
import importlib.util
import re
from pathlib import Path

import pytest

from delivery import breaks, changes, data, pack, plan, site, status

ROOT = Path(__file__).resolve().parent.parent
CAUGHT = {
    "A change is edited after it was approved": "CR-2 was approved and is now waiting. 3 decisions no longer count",
    "One of the approvals a change needs is taken out": "CR-2 is waiting. It needs",
    "A role that may not decide this change has an approval written in for it": "Programme manager decided CR-2 without the authority to.",
    "Time is booked to a change before anyone approved it": "3 days booked to CR-2 before it was approved.",
    "A cost figure is added to the pack the client reads": "The client's pack may not carry this figure: 272480 (eur).",
}
NOT_CAUGHT = {
    "Time for a change is booked without the change's id": "Nothing. Without its id the time reads as work the contract already covers.",
    "Two real percentages change places in the internal pack": "Nothing. Both are percentages the programme computed that week.",
    "A milestone is said to be forecast a week earlier than it is": "Nothing. Another fact of that week holds the same week number.",
    "A shortfall is written as room to spare": "Nothing. The fact is -3.5 days and the check does not read the sign.",
}


def test_each_break_is_computed_and_changes_nothing_on_disk_or_in_the_programme(loaded):
    before = copy.deepcopy(loaded)
    found = breaks.run(loaded)
    assert loaded == before and data.load() == before                       # a break works on a copy
    assert [b["what"] for b in found] == list(CAUGHT) + list(NOT_CAUGHT)      # a break added or dropped has to be named here
    for b in found:
        assert b["where"] and b["before"] != b["after"] and b["said"] and isinstance(b["caught"], bool)


def test_each_verdict_and_each_answer_is_the_one_the_code_gives_today(loaded):
    found = {b["what"]: b for b in breaks.run(loaded)}
    for what, said in CAUGHT.items():
        assert found[what]["caught"] and said in found[what]["said"], what
    for what, said in NOT_CAUGHT.items():
        assert not found[what]["caught"] and found[what]["said"] == said, what


def test_the_edits_shown_are_the_edits_made(loaded):
    found = {b["what"]: b for b in breaks.run(loaded)}
    swap = found["Two real percentages change places in the internal pack"]
    assert swap["before"] == "Margin at completion is forecast at 28%, against 31.5% as sold."
    assert swap["after"] == "Margin at completion is forecast at 31.5%, against 28% as sold."
    facts = pack.internal_facts(status.snapshot(loaded, breaks.WEEK))
    assert f"{dict(breaks._flat(facts))['delivery_cost_eur']:,.0f} euros" in found["A cost figure is added to the pack the client reads"]["after"]
    assert found["A milestone is said to be forecast a week earlier than it is"]["after"] == "forecast for week 10"
    assert any(v == 10 and "week" in k for k, v in breaks._flat(facts))        # so the answer the page gives for that miss is true
    assert found["A shortfall is written as room to spare"]["before"] == "is already 3.5 days of work under the floor"


def test_with_a_rule_switched_off_its_break_reads_not_caught(loaded, monkeypatch):
    """The word caught is worked out from what the code did, so it cannot outlive the rule."""
    real = changes.decisions_for
    monkeypatch.setattr(changes, "decisions_for", lambda p, c, w: [{**d, "valid": True} for d in real(p, c, w)])
    assert not breaks.edited_after_approval(loaded)["caught"]
    monkeypatch.setattr(changes, "decisions_for", real)
    monkeypatch.setattr(changes, "route", lambda p, c: ["delivery_director", "steering_committee"])
    assert not breaks.decision_removed(loaded)["caught"]
    monkeypatch.undo()
    real_trace = plan.traceability
    monkeypatch.setattr(plan, "traceability", lambda p, w: {**real_trace(p, w), "unauthorised": []})
    assert not breaks.booked_before_approval(loaded)["caught"]
    monkeypatch.setattr(breaks, "_check", lambda p: [])
    assert not breaks.decided_without_authority(loaded)["caught"]
    monkeypatch.setattr(pack, "ungrounded", lambda text, facts: [])
    assert not breaks.cost_in_client_pack(loaded)["caught"]


def test_the_id_is_really_taken_off_the_line(loaded, monkeypatch):
    seen = []
    monkeypatch.setattr(breaks, "_check", lambda p: seen.append(sum(not t["change"] for t in p.timesheets)) or [])
    breaks.booked_without_its_id(loaded)
    assert seen[1] == seen[0] + 1                                            # one more line without an id after the edit than before


def test_with_a_stronger_check_a_break_reads_caught(loaded, monkeypatch):
    """The three status-text breaks will flip the day the check learns what a figure is said of. This shows the page follows."""
    monkeypatch.setattr(pack, "ungrounded", lambda text, facts: ["x"])
    for make in (breaks.swapped, breaks.other_week, breaks.shortfall_said_as_room):
        assert make(loaded)["caught"] and make(loaded)["said"].startswith("The pack is refused.")


def test_a_break_that_can_no_longer_be_made_stops_the_build_and_says_so(loaded, monkeypatch):
    monkeypatch.setattr(pack, "write_internal", lambda facts: "Week 9. Nothing to report.")
    for make in (breaks.swapped, breaks.other_week, breaks.shortfall_said_as_room):
        with pytest.raises(ValueError, match="can no longer be made"):
            make(loaded)


def test_what_is_not_caught_is_never_shown_as_caught_and_the_counts_follow(loaded, monkeypatch):
    found = breaks.run(loaded)
    page = site.proof(loaded)
    assert page.count(">Caught<") == len(CAUGHT) and page.count(">Not caught<") == len(NOT_CAUGHT)
    assert f"<b>{len(CAUGHT)} of {len(found)}</b><span>caught</span>" in page and f"<b>{len(NOT_CAUGHT)}</b><span>where the checks stop</span>" in page
    assert page.index(">Caught<") < page.index(">Not caught<") and page.rindex(">Caught<") < page.index(">Not caught<")
    for caught in (False, True):
        monkeypatch.setattr(breaks, "run", lambda p, c=caught: [{**b, "caught": c} for b in found])
        other = site.proof(loaded)
        assert (">Caught<" in other) is caught and (">Not caught<" in other) is not caught
        assert f"<b>{len(found) if caught else 0} of {len(found)}</b>" in other


def test_the_counts_on_how_the_rules_are_held_come_from_the_files():
    k = site.held()
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    rules = [ln for ln in text.splitlines() if ln.startswith("- ")]
    spec = importlib.util.spec_from_file_location("house", ROOT / "tests/test_house_rules.py")
    house = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(house)
    assert k["rules"] == len(rules) >= 10
    assert k["references"] == len({r for ln in rules for r in re.findall(r"`([^`\s]+\.py(?:::\w+)?)`", ln)}) >= 20
    assert k["refused"] == len(house.REFUSED) + len(house.EDITS_REFUSED) and k["allowed"] == len(house.ALLOWED)
    assert k["programme_files"] == len(list((ROOT / "programme").iterdir()))
    guard = house._guard()                                                   # the lists counted are the ones the guard is run on
    assert all(guard.check({"tool_name": "Bash", "tool_input": {"command": c}}) for c in house.REFUSED)
    assert not any(guard.check({"tool_name": "Bash", "tool_input": {"command": c}}) for c in house.ALLOWED)


READY = re.compile(r"production|battle.tested|enterprise.grade|client.ready|live.ready|turnkey|\bproven\b", re.I)


def test_the_tab_and_the_readme_claim_no_readiness_and_the_tab_says_no_model_is_called(loaded):
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    built = page[page.index('<section class="tab" id="proof">'):]
    assert site.proof(loaded) in built                                       # the committed tab is the one the code builds
    assert "The code calls no model." in built and "are invented." in built
    for text in (re.sub(r"<[^>]+>", " ", site.proof(loaded)), re.sub(r"<[^>]+>", " ", page), (ROOT / "README.md").read_text(encoding="utf-8")):
        assert not READY.search(text), READY.search(text)
