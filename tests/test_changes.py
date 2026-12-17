import subprocess
import sys

from delivery import changes


def _change(p, cid):
    return next(c for c in p.changes if c["id"] == cid)


def test_the_fee_comes_from_the_contract_rate_and_is_never_typed(p):
    cr2 = _change(p, "CR-2")
    assert "fee_eur" not in cr2
    assert changes.impact(p, cr2)["fee_eur"] == cr2["days"] * p.contract["change_rate_eur_per_day"]
    assert changes.impact(p, _change(p, "CR-3"))["fee_eur"] == 0


def test_a_change_with_a_fee_needs_the_account_manager_and_the_committee(p):
    assert changes.route(p, _change(p, "CR-2")) == ["account_manager", "steering_committee"]


def test_a_moved_milestone_needs_the_committee(p):
    assert changes.route(p, _change(p, "CR-1")) == ["steering_committee"]


def test_a_large_change_we_absorb_needs_the_delivery_director(p):
    assert changes.route(p, _change(p, "CR-3")) == ["delivery_director"]


def test_only_a_small_change_with_no_fee_and_no_date_is_the_programme_managers(p):
    small = {**_change(p, "CR-3"), "id": "CR-9", "days": p.authority["programme_manager_max_days"]}
    assert changes.route(p, small) == ["programme_manager"]
    for cid in ("CR-1", "CR-2", "CR-3", "CR-4"):
        assert "programme_manager" not in changes.route(p, _change(p, cid))


def test_a_change_waits_until_everyone_who_must_decide_has(p):
    cr2 = _change(p, "CR-2")
    assert changes.state(p, cr2, 6)["waiting_for"] == ["account_manager", "steering_committee"]
    assert changes.state(p, cr2, 7)["waiting_for"] == ["steering_committee"]
    assert changes.state(p, cr2, 9)["status"] == "approved"


def test_a_decision_stops_counting_when_the_change_is_edited_afterwards(p):
    cr2 = _change(p, "CR-2")
    assert changes.state(p, cr2, 9)["status"] == "approved"
    cr2["days"] = 20
    state = changes.state(p, cr2, 9)
    assert state["status"] == "waiting"
    assert state["void_decisions"] == 2


def test_a_decision_by_someone_without_the_authority_does_not_count(p):
    cr2 = _change(p, "CR-2")
    p.decisions = [
        {
            "change": "CR-2",
            "week": 6,
            "role": "programme_manager",
            "by": "Me",
            "decision": "approve",
            "fingerprint": changes.fingerprint(p, cr2),
        }
    ]
    assert changes.state(p, cr2, 9)["status"] == "waiting"


def test_the_command_line_refuses_a_decision_from_the_wrong_role():
    run = subprocess.run(
        [sys.executable, "-m", "delivery", "decide", "CR-2", "approve", "--role", "programme_manager", "--by", "Me", "--week", "7"],
        capture_output=True,
        text=True,
    )
    assert run.returncode != 0
    assert "may not decide" in run.stderr


def test_a_deferred_change_adds_nothing_to_scope_fee_or_dates(p):
    assert changes.state(p, _change(p, "CR-4"), 11)["status"] == "deferred"
    assert "CR-4" not in changes.approved_ids(p, p.last_week)
