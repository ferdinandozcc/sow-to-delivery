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
    p.timesheets.append({"week": 7, "workstream": "change-cr2", "days": 3.0})
    assert "CR-2" in [x["task"] for x in plan.traceability(p, 12)["unauthorised"]]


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
