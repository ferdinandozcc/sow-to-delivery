# CLAUDE.md

Only what isn't obvious from the code. Each rule ends with the code and tests that stand behind it, and
`tests/test_house_rules.py` fails if one of those references disappears. A reference shows where a rule is held. It does
not prove the rule can never be broken.

- Nobody types a fee, a margin effect or an approver. They follow from the contract's rates and the authority limits. `delivery/changes.py::impact` `delivery/changes.py::route` `tests/test_changes.py::test_the_fee_comes_from_the_contract_rate_and_is_never_typed` `tests/test_changes.py::test_who_must_decide_follows_from_size_fee_and_dates`
- A decision is taken by the role allowed to take it, and a pull request is approved and merged by a person. A coding agent never runs `python -m delivery decide`, never edits `programme/decisions.toml` and never merges. `tools/guard.py::check` `tests/test_house_rules.py::test_a_coding_agent_cannot_decide_a_change_or_rewrite_the_contract` `tests/test_changes.py::test_a_decision_by_someone_without_the_authority_does_not_count`
- `contract/` holds the fee, the days sold, the margin floor, the tolerances and who decides what. The code never writes there and a coding agent does not edit it. `tools/guard.py::PROTECTED` `tests/test_built_files.py::test_nothing_in_the_code_writes_to_the_contract_folder`
- A decision counts only for what it was taken on. Edit the scope, the payer, the days, the fee or the dates afterwards and it is void. `delivery/changes.py::fingerprint` `tests/test_changes.py::test_a_decision_stops_counting_when_what_it_was_taken_on_is_edited`
- Work for a change waits until the change is approved, and time booked before that is flagged. `delivery/plan.py::traceability` `tests/test_contract_to_plan.py::test_time_booked_to_a_change_before_its_approval_is_flagged`
- The client pack is built from a list of allowed fields and never carries cost, margin, capacity or risk. `delivery/pack.py::client_facts` `tests/test_packs.py::test_the_client_pack_never_carries_cost_margin_capacity_or_risk`
- A status text quotes only figures the programme computed that week, as that kind of figure, or the pack is refused. The check does not tell two real figures swapped, and nothing may say it does. `delivery/pack.py::ungrounded` `tests/test_packs.py::test_a_figure_of_a_kind_the_programme_did_not_compute_is_caught` `tests/test_packs.py::test_a_pack_with_an_invented_figure_is_refused` `tests/test_packs.py::test_the_check_cannot_tell_when_two_real_figures_are_swapped`
- `docs/index.html`, the results table in the README and the images under `docs/readme/` are built, never edited by hand. `tests/test_built_files.py::test_the_committed_page_is_what_the_code_builds` `tests/test_built_files.py::test_the_readme_table_is_what_the_code_computes` `tools/readme_art.py`
- The contract, the companies, the people and every figure are invented, and the README says so and claims no live use. `tests/test_house_rules.py::test_the_readme_says_the_contract_is_invented_and_claims_no_live_use`
- These rules, the guard and the hook settings are not edited by a coding agent. `tools/guard.py::PROTECTED` `tests/test_house_rules.py::test_a_coding_agent_cannot_decide_a_change_or_rewrite_the_contract`
- What the README quotes the guard as saying is what the guard says today. `tests/test_house_rules.py::test_the_refusal_quoted_in_the_readme_is_what_the_guard_says_today`
- `delivery/` is standard library only. `tests/test_house_rules.py::test_the_code_imports_only_the_standard_library`

Done means `ruff check .`, `python -m pytest -q`, `python -m delivery check`, `python -m delivery build --verify` and
`python tools/readme_art.py --check` pass. `.github/workflows/ci.yml`

`tools/guard.py` is wired as a Claude Code hook (`.claude/settings.json`). It refuses the commands and edits above
in the forms it can read. It cannot see what a script, a patch or another tool does. It is a seatbelt, not a security
boundary. Review of every pull request and a rule on the main branch are what stop a bad change.
