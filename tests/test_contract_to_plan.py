import pytest

from delivery import plan


def test_every_deliverable_in_the_contract_has_work_planned(p):
    assert plan.traceability(p, 1)["uncovered"] == []


def test_a_deliverable_nobody_planned_is_reported(p):
    p.deliverables.append({"id": "D99", "text": "Something sold and forgotten", "acceptance": "n/a"})
    assert plan.traceability(p, 1)["uncovered"] == ["D99"]


def test_a_task_with_no_clause_behind_it_is_unauthorised(p):
    p.tasks.append({"id": "T99", "name": "A favour for the client", "workstream": "configuration", "traces": [], "weeks": 1})
    assert [x["task"] for x in plan.traceability(p, 1)["unauthorised"]] == ["T99"]


def test_work_for_a_change_is_on_hold_until_the_change_is_approved(p):
    assert [x["task"] for x in plan.traceability(p, 6)["held"]] == ["T15"]
    assert plan.traceability(p, 9)["held"] == []
    assert "T15" not in {t["id"] for t in plan.schedule(p, 8)}
    assert "T15" in {t["id"] for t in plan.schedule(p, 9)}


def test_time_booked_to_a_change_before_its_approval_is_flagged(p):
    p.timesheets.append({"week": 7, "workstream": "change-cr2", "days": 3.0, "change": "CR-2"})
    assert "CR-2" in [x["task"] for x in plan.traceability(p, 12)["unauthorised"]]


def test_early_time_is_flagged_even_when_the_change_sits_in_a_contract_workstream(p):
    assert plan.traceability(p, p.last_week)["unauthorised"] == []
    p.timesheets.append({"week": 10, "workstream": "configuration", "days": 5.0, "change": "CR-4"})
    flagged = plan.traceability(p, p.last_week)["unauthorised"]
    assert [x["task"] for x in flagged] == ["CR-4"]
    assert "5 days" in flagged[0]["name"]


def test_time_booked_in_the_week_of_approval_or_later_is_fine(p):
    booked = [r for r in p.timesheets if r["change"] == "CR-3"]
    assert booked and min(r["week"] for r in booked) >= 8
    assert "CR-3" not in [x["task"] for x in plan.traceability(p, p.last_week)["unauthorised"]]


def test_reports_are_read_in_week_order_whatever_the_file_order(p):
    expected = plan.assumption_status(p, 5)
    p.log["assumption_report"].reverse()
    assert plan.assumption_status(p, 5) == expected


def test_a_task_added_later_is_planned_only_from_the_week_it_was_added(p):
    assert "T16" not in {t["id"] for t in plan.schedule(p, 9)}
    assert "T16" in {t["id"] for t in plan.schedule(p, 10)}


def test_a_circular_plan_is_refused(p):
    next(t for t in p.tasks if t["id"] == "T01")["after"] = ["T13"]
    with pytest.raises(ValueError, match="circular"):
        plan.schedule(p, 1)


def test_a_task_that_follows_work_not_yet_authorised_is_named(p):
    next(t for t in p.tasks if t["id"] == "T09")["after"] = ["T15"]
    with pytest.raises(ValueError, match="T09 follows T15"):
        plan.schedule(p, 3)


def test_a_milestone_with_no_task_keeps_its_agreed_date(p):
    for t in p.tasks:
        if t.get("milestone") == "M5":
            del t["milestone"]
    m5 = next(m for m in plan.milestones(p, 3) if m["id"] == "M5")
    assert m5["forecast_week"] == m5["agreed_week"]


def test_a_late_client_dependency_moves_the_forecast_not_the_agreed_date(p):
    before = {m["id"]: m for m in plan.milestones(p, 3)}
    after = {m["id"]: m for m in plan.milestones(p, 5)}
    assert before["M3"]["forecast_week"] == 10
    assert after["M3"]["forecast_week"] == 12
    assert after["M3"]["agreed_week"] == 10
    assert after["M3"]["rag"] == "red"


def test_an_approved_change_moves_the_agreed_date_from_its_milestone_on(p):
    ms = {m["id"]: m for m in plan.milestones(p, 6)}
    assert ms["M2"]["agreed_week"] == ms["M2"]["contract_week"]
    assert [ms[k]["agreed_week"] - ms[k]["contract_week"] for k in ("M3", "M4", "M5", "M6")] == [1, 1, 1, 1]


def test_the_programme_goes_live_on_the_agreed_date(p):
    live = next(m for m in plan.milestones(p, p.last_week) if m["id"] == "M5")
    assert live["accepted_week"] == live["agreed_week"] == live["contract_week"] + 1
