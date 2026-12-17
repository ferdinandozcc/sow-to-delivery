from delivery import capacity, status


def test_a_shortage_is_seen_the_week_before_it_starts(p):
    assert capacity.conflicts(p, 6) == []
    ahead = capacity.conflicts(p, 7)
    assert [c["role"] for c in ahead] == ["Integration engineers"]
    assert ahead[0]["weeks"] == [8, 9, 10]


def test_days_promised_elsewhere_count_until_they_are_released(p):
    role = next(r for r in capacity.by_role(p, 7) if r["id"] == "integration")
    assert [c["elsewhere"] for c in role["weeks"] if c["week"] in (8, 9, 10)] == [8, 8, 8]
    role = next(r for r in capacity.by_role(p, 8) if r["id"] == "integration")
    assert [c["elsewhere"] for c in role["weeks"] if c["week"] in (8, 9, 10)] == [0, 0, 0]


def test_work_left_after_a_tasks_last_week_lands_in_the_week_after(p):
    for t in p.tasks:
        if t["id"] == "T16":
            t["added_week"] = 99
    role = next(r for r in capacity.by_role(p, 11) if r["id"] == "integration")
    week12 = next(c for c in role["weeks"] if c["week"] == 12)
    assert week12["this_programme"] == 12 and not week12["past"]


def test_a_gate_stays_shut_while_a_change_waits_for_a_decision(p):
    gates = {g["id"]: g for g in status.snapshot(p, 10)["gates"]}
    assert not gates["G2"]["passed"]
    waiting = next(c for c in gates["G2"]["criteria"] if "waiting" in c["text"])
    assert not waiting["ok"] and waiting["detail"] == "CR-4"


def test_gates_pass_in_order_and_all_by_the_end(p):
    first = {}
    for w in range(1, p.last_week + 1):
        for g in status.snapshot(p, w)["gates"]:
            if g["passed"]:
                first.setdefault(g["id"], w)
    assert list(first) == ["G1", "G2", "G3", "G4"]
    assert list(first.values()) == sorted(first.values())


def test_handover_needs_two_weeks_of_hypercare(p):
    gates = {g["id"]: g for g in status.snapshot(p, 15)["gates"]}
    assert not gates["G4"]["passed"]
