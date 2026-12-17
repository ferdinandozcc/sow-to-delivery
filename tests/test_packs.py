import json

import pytest

from delivery import pack, status

INTERNAL_WORDS = ("margin", "cost", "capacity", "invoiceable", "effort", "absorb", "exposure", "headroom")


def test_the_client_pack_never_carries_cost_margin_capacity_or_risk(p):
    for week in range(1, p.last_week + 1):
        client = pack.packs(status.snapshot(p, week))["client"]
        blob = (json.dumps(client["facts"]) + client["text"]).lower()
        assert not [w for w in INTERNAL_WORDS if w in blob], week


def test_a_change_we_absorb_is_in_the_internal_pack_and_not_in_the_clients(p):
    packs = pack.packs(status.snapshot(p, 8))
    assert "CR-3" in [c["id"] for c in packs["internal"]["facts"]["changes"]]
    assert "CR-3" not in json.dumps(packs["client"]["facts"]) + packs["client"]["text"]


def test_a_change_we_absorb_stays_out_of_the_client_pack_while_it_waits_for_a_decision(p):
    p.decisions = [d for d in p.decisions if d["change"] != "CR-3"]
    snap = status.snapshot(p, 8)
    assert "CR-3" in [d["change"] for d in snap["decisions_needed"]]
    packs = pack.packs(snap)
    assert "CR-3" not in json.dumps(packs["client"]["facts"]) + packs["client"]["text"]
    assert "CR-3" in [d["change"] for d in packs["internal"]["facts"]["decisions_needed"]]


def test_a_waiting_change_of_our_own_does_not_colour_what_the_client_sees(p):
    before = status.snapshot(p, 8)["rag"]["client_view"]
    p.decisions = [d for d in p.decisions if d["change"] not in ("CR-3", "CR-2")]
    p.changes = [c for c in p.changes if c["id"] != "CR-2"]
    snap = status.snapshot(p, 8)
    assert [c["id"] for c in snap["changes"] if c["status"] == "waiting"] == ["CR-3"]
    assert snap["rag"]["scope"] == "amber"
    assert snap["rag"]["client_view"] == "green" != before


def test_a_fee_reaches_the_client_only_after_the_account_manager_has_quoted_it(p):
    def fee(week, which):
        facts = pack.packs(status.snapshot(p, week))[which]["facts"]
        return next(c for c in facts["changes"] if c["id"] == "CR-2")["fee_eur"]

    quoted = 12 * p.contract["change_rate_eur_per_day"]
    assert fee(6, "client") is None
    assert fee(6, "internal") == quoted
    assert fee(7, "client") == quoted


def test_the_committee_is_asked_only_once_our_own_side_has_decided(p):
    week7 = pack.packs(status.snapshot(p, 6))["client"]
    assert week7["facts"]["decisions_needed"] == []
    assert "being assessed on our side" in week7["text"]
    week8 = pack.packs(status.snapshot(p, 8))["client"]
    assert [d["change"] for d in week8["facts"]["decisions_needed"]] == ["CR-2"]
    assert "The committee is asked to decide CR-2" in week8["text"]


def test_both_packs_report_the_same_milestones(p):
    packs = pack.packs(status.snapshot(p, 8))
    assert packs["client"]["facts"]["milestones"] == packs["internal"]["facts"]["milestones"]


def test_figures_are_read_with_their_kind():
    text = (
        "Week 8. M3 is forecast for week 11, 2 weeks late. Over capacity in weeks 9, 10 and 11, "
        "short by 8 days. Margin 26.6%, 168,000 euros. CR-2 waits."
    )
    assert pack.figures_in(text) == [
        ("week", "9"),
        ("week", "10"),
        ("week", "11"),
        ("week", "8"),
        ("week", "11"),
        ("pct", "26.6"),
        ("eur", "168000"),
        ("days", "8"),
        ("weeks", "2"),
    ]


@pytest.mark.parametrize(
    "claim,caught",
    [
        (" Go-live is now week 19.", ["19 (week)"]),
        (" We expect to recover 3 weeks.", ["3 (weeks)"]),
        (" Margin is 15%.", ["15 (pct)"]),
        (" It will cost 11 days.", ["11 (days)"]),
        (" That is 5,000 euros.", ["5000 (eur)"]),
    ],
)
def test_a_figure_of_a_kind_the_programme_did_not_compute_is_caught(p, claim, caught):
    facts = pack.internal_facts(status.snapshot(p, 8))
    text = pack.write_internal(facts)
    assert pack.ungrounded(text, facts) == []
    assert pack.ungrounded(text + claim, facts) == caught


def test_the_check_cannot_tell_when_two_real_figures_are_swapped(p):
    """A known limit, written down so nobody reads more into the check than it does."""
    facts = pack.internal_facts(status.snapshot(p, 8))
    swapped = "Margin at completion is forecast at 31.5%, against 26.6% as sold."
    assert pack.ungrounded(swapped, facts) == []


def test_a_pack_with_an_invented_figure_is_refused(p, monkeypatch):
    monkeypatch.setattr(pack, "write_internal", lambda facts: "Margin at completion is forecast at 35.2%.")
    with pytest.raises(ValueError, match="35.2"):
        pack.packs(status.snapshot(p, 8))
