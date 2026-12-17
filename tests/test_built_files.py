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
    assert (old, new) == (11, 8) and "came in week 11" in text and "crossed the floor in week 8" in text
    assert old - new == 3 and "three weeks before the timesheets" in text
