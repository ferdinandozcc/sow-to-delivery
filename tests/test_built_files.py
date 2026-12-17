import re
import subprocess
import sys

from delivery import data, readme, site

ROOT = data.ROOT


def test_the_data_holds_together():
    run = subprocess.run([sys.executable, "-m", "delivery", "check"], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout


def test_the_committed_page_is_what_the_code_builds(loaded):
    assert (ROOT / "docs" / "index.html").read_text(encoding="utf-8") == site.page(loaded)


def test_the_readme_table_is_what_the_code_computes(loaded):
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.START in text
    assert readme.refresh(text, loaded) == text


def test_every_step_of_the_guide_points_at_something_on_the_page(loaded):
    html = site.page(loaded)
    tabs = set(re.findall(r'<section class="tab" id="(\w+)"', html))
    for tab, _title, selector, week in site.STEPS:
        assert tab in tabs
        assert f'class="{selector[1:]}' in html or f" {selector[1:]}" in html, selector
        assert week is None or 1 <= week <= loaded.last_week


def test_the_rules_in_the_readme_name_code_and_tests_that_exist():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    refs = re.findall(r"`((?:delivery|tests)/[\w/]+\.py)(?:::(\w+))?`", text)
    assert refs
    for path, name in refs:
        source = (ROOT / path).read_text(encoding="utf-8")
        assert not name or f"def {name}(" in source, f"{path}::{name}"


def test_the_story_told_in_the_readme_is_the_one_the_data_tells(loaded):
    from delivery import money

    t = loaded.thresholds
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    sold, final = money.sold_margin(loaded)["margin_pct"], money.margin(loaded, loaded.last_week)["margin_pct"]
    old = money.first_week_below(loaded, money.PLAN_HOLDS, t["margin_watch_pct"])
    new = money.first_week_below(loaded, money.RE_ESTIMATE, t["margin_floor_pct"])
    assert f"for {loaded.last_week} weeks" in text
    assert round(sold - final, 1) == 3.5 and "three and a half points of margin" in text
    assert (old, new) == (12, 8) and "came in week 12" in text and "crossed the floor in week 8" in text
    assert old - new == 4 and "four weeks before the timesheets" in text
    r2 = next(r for r in loaded.risks if r["id"] == "R2")
    cr3 = next(c for c in loaded.changes if c["id"] == "CR-3")
    assert (r2["impact_days"], cr3["days"]) == (10, 22) and "at ten days and cost twenty-two" in text
    assert loaded.authority["programme_manager_max_days"] == 5 and "Anything over five days" in text


def test_nothing_in_the_code_writes_to_the_contract_folder(tmp_path):
    import hashlib

    def digest():
        return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((ROOT / "contract").iterdir())}

    before = digest()
    for args in (["check"], ["build", "--verify"], ["week", "8"]):
        subprocess.run([sys.executable, "-m", "delivery", *args], capture_output=True, text=True)
    args = ["decide", "CR-3", "approve", "--role", "delivery_director", "--by", "x", "--week", "8", "--file", str(tmp_path / "d.toml")]
    subprocess.run([sys.executable, "-m", "delivery", *args], capture_output=True, text=True)
    assert digest() == before
    for f in (ROOT / "delivery").glob("*.py"):
        if f.name != "data.py":
            assert '/ "contract"' not in f.read_text(encoding="utf-8"), f"{f.name} builds a path into contract/"


def test_the_check_names_what_is_wrong_with_broken_data(loaded):
    import copy

    from delivery.__main__ import check

    assert check(loaded) == []
    broken = copy.deepcopy(loaded)
    broken.milestones[0]["payment_pct"] += 5
    broken.tasks[1]["workstream"] = "nowhere"
    broken.tasks[2]["traces"] = ["D2", "D404"]
    broken.tasks.append(dict(broken.tasks[0]))
    broken.timesheets.append({"week": 3, "workstream": "discovery", "days": 1.0, "change": "CR-404"})
    broken.decisions.append({**broken.decisions[0], "role": "programme_manager", "by": "Me"})
    found = " | ".join(check(broken))
    for expected in (
        "do not add up to 100%",
        "unknown workstream, nowhere",
        "D404",
        "Two tasks are called T01",
        "unknown change, CR-404",
        "without the authority",
    ):
        assert expected in found, expected


def test_a_paying_milestone_has_a_deliverable_and_a_task(loaded):
    for m in loaded.milestones:
        assert [d for d in loaded.deliverables if d.get("milestone") == m["id"]], m["id"]
        assert [t for t in loaded.tasks if t.get("milestone") == m["id"]], m["id"]


def test_the_plan_and_the_chart_size_themselves_from_the_data(loaded):
    from delivery import status

    snaps = status.all_weeks(loaded)
    lo, hi = site.chart_bounds(loaded, snaps)
    values = [r[k] for s in snaps for r in s["margin_history"] for k in ("re-estimate", "plan-holds")]
    assert lo < min(values) and hi > max(values) and lo % 2 == 0 and hi % 2 == 0
    html = site.page(loaded)
    longest = max(t["finish"] for s in snaps for t in s["tasks"])
    assert f"repeat({max(longest, loaded.last_week) + 1},1fr)" in html
