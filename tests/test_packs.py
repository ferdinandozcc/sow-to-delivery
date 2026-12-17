import json

import pytest

from delivery import pack, status

INTERNAL_WORDS = ("margin", "cost", "capacity", "invoiceable", "effort", "absorb")


def test_the_client_pack_never_carries_cost_margin_or_capacity(p):
    for week in range(1, p.last_week + 1):
        client = pack.packs(status.snapshot(p, week))["client"]
        blob = (json.dumps(client["facts"]) + client["text"]).lower()
        assert not [w for w in INTERNAL_WORDS if w in blob], week


def test_a_change_we_absorb_for_our_own_estimate_is_not_shown_to_the_client(p):
    client = pack.packs(status.snapshot(p, 8))["client"]["facts"]
    internal = status.snapshot(p, 8)["changes"]
    assert "CR-3" in [c["id"] for c in internal]
    assert "CR-3" not in [c["id"] for c in client["changes"]]


def test_a_fee_reaches_the_client_only_after_the_account_manager_has_quoted_it(p):
    def fee(week):
        facts = pack.packs(status.snapshot(p, week))["client"]["facts"]
        return next(c for c in facts["changes"] if c["id"] == "CR-2")["fee_eur"]

    assert fee(6) is None
    assert fee(7) == 12 * p.contract["change_rate_eur_per_day"]


def test_both_packs_report_the_same_milestones(p):
    packs = pack.packs(status.snapshot(p, 8))
    assert packs["client"]["facts"]["milestones"] == packs["internal"]["facts"]["milestones"]


def test_a_number_the_programme_did_not_compute_is_caught(p):
    facts = pack.client_facts(status.snapshot(p, 8))
    text = pack.write_client(facts)
    assert pack.ungrounded(text, facts) == []
    assert pack.ungrounded(text + " We expect to recover 3 weeks.", facts) == []  # 3 is a real week number
    assert pack.ungrounded(text + " Go-live is now week 19.", facts) == ["19"]


def test_a_pack_with_an_invented_figure_is_refused(p, monkeypatch):
    monkeypatch.setattr(pack, "write_internal", lambda facts: "Margin at completion is forecast at 35.2%.")
    with pytest.raises(ValueError, match="35.2"):
        pack.packs(status.snapshot(p, 8))
