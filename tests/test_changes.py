import subprocess
import sys

import pytest

from delivery import changes, data


def _change(p, cid):
    return next(c for c in p.changes if c["id"] == cid)


def _decision(p, cid, role, week, decision="approve"):
    return {
        "change": cid,
        "week": week,
        "role": role,
        "by": "Someone",
        "decision": decision,
        "fingerprint": changes.fingerprint(p, _change(p, cid)),
    }


def test_the_fee_comes_from_the_contract_rate_and_is_never_typed(p):
    cr2 = _change(p, "CR-2")
    assert "fee_eur" not in cr2
    assert changes.impact(p, cr2)["fee_eur"] == cr2["days"] * p.contract["change_rate_eur_per_day"]
    assert changes.impact(p, _change(p, "CR-3"))["fee_eur"] == 0


def test_a_partners_charge_is_passed_through_at_cost(p):
    cr4 = _change(p, "CR-4")
    plain = changes.impact(p, {**cr4, "partner_cost_eur": 0})
    with_partner = changes.impact(p, cr4)
    assert with_partner["fee_eur"] - plain["fee_eur"] == cr4["partner_cost_eur"]
    assert with_partner["margin_eur"] == plain["margin_eur"]


def test_who_must_decide_follows_from_size_fee_and_dates(p):
    assert changes.route(p, _change(p, "CR-1")) == ["account_manager", "steering_committee"]
    assert changes.route(p, _change(p, "CR-2")) == ["delivery_director", "account_manager", "steering_committee"]
    assert changes.route(p, _change(p, "CR-3")) == ["delivery_director"]
    assert changes.route(p, _change(p, "CR-4")) == ["delivery_director", "account_manager", "steering_committee"]


def test_only_a_small_change_with_no_fee_and_no_date_is_the_programme_managers(p):
    small = {**_change(p, "CR-3"), "id": "CR-9", "days": p.authority["programme_manager_max_days"]}
    assert changes.route(p, small) == ["programme_manager"]
    for c in p.changes:
        assert "programme_manager" not in changes.route(p, c)


def test_a_change_waits_until_everyone_who_must_decide_has(p):
    cr2 = _change(p, "CR-2")
    assert changes.state(p, cr2, 6)["waiting_for"] == ["account_manager", "steering_committee"]
    assert changes.state(p, cr2, 7)["waiting_for"] == ["steering_committee"]
    assert changes.state(p, cr2, 9)["status"] == "approved"


@pytest.mark.parametrize(
    "field,value",
    [
        ("days", 20),
        ("title", "Multi-currency ledger"),
        ("chargeable", False),
        ("milestone_weeks", 1),
        ("basis", "X1"),
        ("workstream", "integration"),
    ],
)
def test_a_decision_stops_counting_when_what_it_was_taken_on_is_edited(p, field, value):
    cr2 = _change(p, "CR-2")
    assert changes.state(p, cr2, 9)["status"] == "approved"
    cr2[field] = value
    if field == "milestone_weeks":
        cr2["from_milestone"] = "M4"
    state = changes.state(p, cr2, 9)
    assert state["status"] == "waiting"
    assert state["void_decisions"] == 3


def test_a_change_in_the_rates_voids_decisions_on_paid_changes(p):
    p.contract["change_rate_eur_per_day"] += 50
    assert changes.state(p, _change(p, "CR-2"), 9)["status"] == "waiting"


def test_a_decision_by_someone_without_the_authority_does_not_count(p):
    p.decisions = [_decision(p, "CR-2", "programme_manager", 6)]
    state = changes.state(p, _change(p, "CR-2"), 9)
    assert state["status"] == "waiting" and state["decided_by"] == {}


def test_a_decision_dated_before_the_change_was_raised_is_ignored(p):
    p.decisions = [_decision(p, "CR-3", "delivery_director", 7)]
    assert changes.state(p, _change(p, "CR-3"), 9)["status"] == "waiting"


def test_one_refusal_outweighs_the_approvals(p):
    p.decisions = [
        _decision(p, "CR-2", "delivery_director", 6),
        _decision(p, "CR-2", "account_manager", 7),
        _decision(p, "CR-2", "steering_committee", 9, "reject"),
    ]
    assert changes.state(p, _change(p, "CR-2"), 9)["status"] == "rejected"


def test_when_a_role_decides_twice_its_latest_decision_counts_whatever_the_file_order(p):
    later, earlier = _decision(p, "CR-3", "delivery_director", 9), _decision(p, "CR-3", "delivery_director", 8, "defer")
    p.decisions = [later, earlier]
    assert changes.state(p, _change(p, "CR-3"), 8)["status"] == "deferred"
    assert changes.state(p, _change(p, "CR-3"), 9)["status"] == "approved"


def test_a_deferred_change_adds_nothing_to_scope_fee_or_dates(p):
    assert changes.state(p, _change(p, "CR-4"), 11)["status"] == "deferred"
    assert "CR-4" not in changes.approved_ids(p, p.last_week)


def _decide(*args):
    return subprocess.run([sys.executable, "-m", "delivery", "decide", *args], capture_output=True, text=True)


def test_the_command_line_refuses_a_decision_from_the_wrong_role():
    run = _decide("CR-2", "approve", "--role", "programme_manager", "--by", "Me", "--week", "7")
    assert run.returncode != 0 and "may not decide" in run.stderr


def test_the_command_line_refuses_a_decision_dated_before_the_change(tmp_path):
    run = _decide("CR-3", "approve", "--role", "delivery_director", "--by", "Me", "--week", "5", "--file", str(tmp_path / "d.toml"))
    assert run.returncode != 0 and "raised in week 8" in run.stderr


def test_a_recorded_decision_reads_back_even_with_quotes_in_the_note(tmp_path, p):
    target = tmp_path / "decisions.toml"
    note = 'She said "absorb it" and C:\\\\nothing else'
    run = _decide(
        "CR-3", "approve", "--role", "delivery_director", "--by", 'Ana "the boss"', "--week", "8", "--note", note, "--file", str(target)
    )
    assert run.returncode == 0, run.stderr
    read = data._toml(target)["decision"][0]
    assert read["note"] == note and read["by"] == 'Ana "the boss"'
    p.decisions = [read]
    assert changes.state(p, _change(p, "CR-3"), 8)["status"] == "approved"
