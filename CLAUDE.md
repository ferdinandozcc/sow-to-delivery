# CLAUDE.md

Only what isn't obvious from the code. Each rule ends with the code or test that enforces it, and
`tests/test_house_rules.py` fails if one of those references disappears.

- Nobody types a fee, a margin effect or an approver. They follow from the contract's rates and the authority limits. `delivery/changes.py::impact` `delivery/changes.py::route` `tests/test_changes.py::test_the_fee_comes_from_the_contract_rate_and_is_never_typed` `tests/test_changes.py::test_who_must_decide_follows_from_size_fee_and_dates`
- A decision is taken by the role allowed to take it. A coding agent never runs `python -m delivery decide` and never edits `programme/decisions.toml`. `tools/guard.py::check` `tests/test_house_rules.py::test_a_coding_agent_cannot_decide_a_change_or_rewrite_the_contract` `tests/test_changes.py::test_a_decision_by_someone_without_the_authority_does_not_count`
- `contract/` holds the fee, the days sold, the margin floor, the tolerances and who decides what. Nothing writes there, neither the code nor a coding agent. `tools/guard.py::PROTECTED` `tests/test_built_files.py::test_nothing_in_the_code_writes_to_the_contract_folder`
- A decision counts only for what it was taken on. Edit the scope, the payer, the days, the fee or the dates afterwards and it is void. `delivery/changes.py::fingerprint` `tests/test_changes.py::test_a_decision_stops_counting_when_what_it_was_taken_on_is_edited`
- Work for a change waits until the change is approved, and time booked before that is flagged. `delivery/plan.py::traceability` `tests/test_contract_to_plan.py::test_time_booked_to_a_change_before_its_approval_is_flagged`
- The client pack is built from a list of allowed fields and never carries cost, margin, capacity or risk. `delivery/pack.py::client_facts` `tests/test_packs.py::test_the_client_pack_never_carries_cost_margin_capacity_or_risk`
- A status text quotes only figures the programme computed that week, as that kind of figure. The check does not tell two real figures swapped, and nothing may say it does. `delivery/pack.py::ungrounded` `tests/test_packs.py::test_the_check_cannot_tell_when_two_real_figures_are_swapped`
- `docs/index.html`, the results table in the README and the images under `docs/readme/` are built, never edited by hand. `tests/test_built_files.py::test_the_committed_page_is_what_the_code_builds` `tests/test_built_files.py::test_the_readme_table_is_what_the_code_computes`
- The contract, the companies, the people and every figure are invented and the README says so. No real client, employer or person. `tests/test_house_rules.py::test_the_readme_says_the_contract_is_invented_and_claims_no_live_use`
- `delivery/` is standard library only. `tests/test_house_rules.py::test_the_code_imports_only_the_standard_library`

Done means `ruff check .`, `python -m pytest -q`, `python -m delivery check`, `python -m delivery build --verify` and
`python tools/readme_art.py --check` pass. `.github/workflows/ci.yml`

`tools/guard.py` is wired as a Claude Code hook (`.claude/settings.json`). It refuses the commands and edits above
before they run. It is a seatbelt, not a security boundary.
