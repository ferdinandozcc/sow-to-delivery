import pytest

from delivery import money, status


def test_margin_as_sold_follows_from_the_contract_and_the_cost_rate(p):
    sold = money.sold_margin(p)
    cost = p.contract["sold_days"] * p.commercials["cost_rate_eur_per_day"] + p.commercials["partner_costs_eur"]
    assert sold["margin_eur"] == p.contract["fee_eur"] - cost
    assert money.margin(p, 1)["margin_pct"] == pytest.approx(sold["margin_pct"])


def test_forecast_effort_is_booked_plus_what_the_lead_says_is_left(p):
    row = next(r for r in money.effort(p, 8) if r["id"] == "integration")
    assert row["actual_days"] == 78
    assert row["remaining_days"] == 92
    assert row["forecast_days"] == 170
    assert row["rag"] == "red"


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
    assert any(d.get("internal") for d in snap["decisions_needed"])


def test_weekly_estimates_warn_before_the_timesheets_do(p):
    t = p.thresholds
    new = money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"])
    old_floor = money.first_week_below(p, money.PLAN_HOLDS, t["margin_floor_pct"])
    old_watch = money.first_week_below(p, money.PLAN_HOLDS, t["margin_watch_pct"])
    assert old_floor is None
    assert new < old_watch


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
