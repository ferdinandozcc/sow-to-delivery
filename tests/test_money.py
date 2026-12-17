import pytest

from delivery import money, status


def test_margin_as_sold_follows_from_the_contract_and_the_cost_rate(p):
    sold = money.sold_margin(p)
    cost = p.contract["sold_days"] * p.commercials["cost_rate_eur_per_day"] + p.commercials["partner_costs_eur"]
    assert sold["margin_eur"] == p.contract["fee_eur"] - cost
    assert money.margin(p, 1)["margin_pct"] == pytest.approx(sold["margin_pct"])


def test_forecast_effort_is_booked_plus_left_in_every_workstream_and_week(p):
    for week in range(1, p.last_week + 1):
        for method in (money.RE_ESTIMATE, money.PLAN_HOLDS):
            for row in money.effort(p, week, method):
                assert row["forecast_days"] == row["actual_days"] + row["remaining_days"]
                assert row["variance_days"] == row["forecast_days"] - row["committed_days"]


def test_what_the_lead_says_is_left_replaces_the_plan(p):
    p.timesheets = [{"week": 1, "workstream": "integration", "days": 10.0, "change": None}]
    p.estimates = [{"week": 1, "workstream": "integration", "remaining_days": 200.0, "note": ""}]
    row = next(r for r in money.effort(p, 1) if r["id"] == "integration")
    assert (row["actual_days"], row["remaining_days"], row["forecast_days"]) == (10, 200, 210)
    assert row["rag"] == "red"
    assert next(r for r in money.effort(p, 1, money.PLAN_HOLDS) if r["id"] == "integration")["forecast_days"] == 140


def test_estimates_are_read_in_week_order_whatever_the_file_order(p):
    expected = money.effort(p, 10)
    p.estimates.reverse()
    assert money.effort(p, 10) == expected


def test_work_nobody_sold_and_nobody_authorised_is_never_green(p):
    p.changes.append({**p.changes[2], "id": "CR-8", "workstream": "side-job", "days": 0, "raised_week": 1})
    p.timesheets.append({"week": 2, "workstream": "side-job", "days": 9.0, "change": None})
    p.decisions.append({"change": "CR-8", "week": 1, "role": "programme_manager", "by": "Me", "decision": "approve", "fingerprint": ""})
    p.decisions[-1]["fingerprint"] = __import__("delivery.changes", fromlist=["x"]).fingerprint(p, p.changes[-1])
    row = next(r for r in money.effort(p, 3) if r["id"] == "side-job")
    assert row["committed_days"] == 0 and row["rag"] == "red"


def test_an_old_estimate_is_reduced_by_the_time_booked_since(p):
    p.estimates = [e for e in p.estimates if not (e["workstream"] == "integration" and e["week"] > 8)]
    row = next(r for r in money.effort(p, 9) if r["id"] == "integration")
    assert row["remaining_days"] == 92 - 28


def test_a_paid_change_adds_to_what_is_committed_and_an_absorbed_one_does_not(p):
    rows = {r["id"]: r for r in money.effort(p, 9)}
    assert rows["change-cr2"]["committed_days"] == 12
    assert rows["integration"]["committed_days"] == 140
    assert rows["integration"]["absorbed_days"] == 22


def test_the_floor_is_crossed_in_week_eight_and_never_again(p):
    floor = p.thresholds["margin_floor_pct"]
    below = [w for w in range(1, p.last_week + 1) if money.margin(p, w)["margin_pct"] < floor]
    assert below == [8]
    snap = status.snapshot(p, 8)
    assert snap["rag"]["margin"] == "red"
    assert snap["margin"]["headroom_days"] < 0
    asked = [d for d in snap["decisions_needed"] if d["change"] is None]
    assert asked and not asked[0]["for_client"]


def test_a_margin_is_judged_at_the_precision_it_is_shown_at(p):
    for week in range(1, p.last_week + 1):
        for method in (money.RE_ESTIMATE, money.PLAN_HOLDS):
            shown = money.margin(p, week, method)["margin_pct"]
            assert shown == round(shown, 1)
    watch = p.thresholds["margin_watch_pct"]
    assert money.margin(p, 11, money.PLAN_HOLDS)["margin_pct"] == watch
    assert money.margin(p, 11, money.PLAN_HOLDS)["rag"] == "green"


def test_headroom_is_the_days_the_margin_can_lose_before_the_floor(p):
    m = money.margin(p, 5)
    extra = m["headroom_days"] * p.commercials["cost_rate_eur_per_day"]
    assert (m["margin_eur"] - extra) / m["fee_eur"] * 100 == pytest.approx(p.thresholds["margin_floor_pct"])


def test_a_risk_counts_while_it_is_open_and_stops_when_it_happens_or_closes(p):
    def open_ids(week):
        return [r["id"] for r in money.risk_register(p, week)["risks"] if r["status"] == "open"]

    assert open_ids(3) == ["R1", "R3"]
    assert open_ids(4) == ["R3"]
    assert open_ids(9) == []
    reg = money.risk_register(p, 5)
    assert reg["exposure_days"] == pytest.approx(0.4 * 10 + 0.3 * 6)
    assert [s["week"] for s in money.risk_register(p, 8)["surprises"]] == [8]
    assert money.risk_register(p, 7)["surprises"] == []


def test_a_risk_is_on_the_register_before_it_happens(p):
    for r in p.risks:
        if "happened_week" in r:
            assert r["raised_week"] < r["happened_week"]


def test_weekly_estimates_warn_before_the_timesheets_do(p):
    t = p.thresholds
    new = money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"])
    old_floor = money.first_week_below(p, money.PLAN_HOLDS, t["margin_floor_pct"])
    old_watch = money.first_week_below(p, money.PLAN_HOLDS, t["margin_watch_pct"])
    assert old_floor is None
    assert old_watch - new >= 3


def test_at_the_end_the_forecast_is_simply_what_was_booked(p):
    rows = money.effort(p, p.last_week)
    assert all(r["remaining_days"] == 0 for r in rows)
    assert money.totals(rows)["forecast_days"] == sum(r["days"] for r in p.timesheets)


def test_a_change_fee_is_invoiced_with_the_next_milestone_accepted(p):
    snap = status.snapshot(p, p.last_week)
    lines = {x["milestone"]: x["amount_eur"] for x in snap["invoicing"]["lines"]}
    fee = p.contract["fee_eur"]
    assert lines["M2"] == fee * 0.20
    assert lines["M3"] == fee * 0.20 + 12 * p.contract["change_rate_eur_per_day"]
    assert snap["invoicing"]["invoiceable_eur"] == snap["invoicing"]["contract_value_eur"]


def test_a_change_fee_approved_after_the_last_milestone_is_still_invoiced(p):
    from delivery import changes

    late = {**next(c for c in p.changes if c["id"] == "CR-2"), "id": "CR-7", "raised_week": 16, "workstream": "change-cr7"}
    p.changes.append(late)
    next(a for a in p.log["acceptance"] if a["milestone"] == "M6")["week"] = 15
    fp = changes.fingerprint(p, late)
    for role in changes.route(p, late):
        p.decisions.append({"change": "CR-7", "week": 16, "role": role, "by": "Someone", "decision": "approve", "fingerprint": fp})
    inv = status.snapshot(p, 16)["invoicing"]
    assert "CR-7" in [x["milestone"] for x in inv["lines"]]
    assert inv["invoiceable_eur"] == inv["contract_value_eur"]


def test_invoices_follow_the_order_of_acceptance_not_of_the_contract(p):
    for a in p.log["acceptance"]:
        if a["milestone"] == "M4":
            a["week"] = 10
    lines = {x["milestone"]: x["amount_eur"] for x in status.snapshot(p, p.last_week)["invoicing"]["lines"]}
    fee = p.contract["fee_eur"]
    assert lines["M4"] == fee * 0.20 + 12 * p.contract["change_rate_eur_per_day"]
    assert lines["M3"] == fee * 0.20
