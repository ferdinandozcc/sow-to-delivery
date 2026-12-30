# From a signed contract to a delivered programme

<a href="https://ferdinandozcc.github.io/sow-to-delivery/"><img src="docs/header.gif" alt="A short walk through the page" width="100%"></a>

How I would run a fixed-fee implementation so that late clients, extra requests and wrong estimates stay in the open. This repository follows one programme for 16 weeks.

**[▶ Open the live page](https://ferdinandozcc.github.io/sow-to-delivery/)** · move the week at the top and the whole page is recomputed for that week

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/scorecard-dark.svg"><img src="docs/readme/scorecard-light.svg" alt="16 weeks, one fixed-fee programme, five questions answered every week. 31.5% to 28.0% margin, as sold and as delivered, the floor is 27%. Week 8 first warning on margin, week 12 if you wait for the timesheets. 4 changes raised, 3 approved, each by the person allowed to decide." width="100%"></picture>

The programme went live a week after the contract date and gave back three and a half points of margin. The week the client's delay made the date impossible, a change request was on the steering committee's table with the contract clause it rested on. The week the forecast margin crossed the floor, it went to the delivery director with options, four weeks before the timesheets alone would have shown anything.

## How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/flow-dark.svg"><img src="docs/readme/flow-light.svg" alt="From the signed contract to the weekly pack. The contract (fee, days sold, milestones and who decides what), The plan (every task names the clause it delivers), The week (days booked, and days each lead says are left), A change (priced by the rules and sent to who may decide it), Two packs (the client one carries no cost or margin)." width="100%"></picture>

Nobody types a fee, a margin effect or an approver. They follow from the contract. A decision counts only for what it was taken on, and work for a change waits until the change is approved.

## Use it for your programme

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/adapt-dark.svg"><img src="docs/readme/adapt-light.svg" alt="Your contract. One file with the fee, the days sold, the milestones, the assumptions and the exclusions. Your authority limits. Who may decide what, the margin floor and the tolerances, kept apart from the plan they judge. Your programme. Plan, timesheets, estimates of work left, changes and risks, as plain files anyone can read. Your packs. A client pack built from a list of allowed fields, and an internal one with cost, margin and risk." width="100%"></picture>

## Try it

```
pip install -e ".[dev]"
python -m delivery check          # the data holds together
python -m delivery week 8         # the programme as it stood in a week
python -m pytest -q
```

The contract is invented. Tallis implements trade accounts and supplier payments for Halden Trade Supplies, with Oakmere Bank holding the money and Veritrace checking the merchants. The companies, the people and every figure are made up. I haven't run this on a live contract. It is how I would set one up, written so the rules can be read and tested.

## The detail

<details><summary><b>The problem, and the five questions it answers every week</b></summary>

A fixed-fee implementation is sold as a scope, a set of dates and a number of days. From the day it is signed, three things start to drift. The client is late with something it owes. Somebody asks for a thing that was never in the contract. An estimate turns out to be wrong. Each of them moves a date or eats margin, and the person running the programme is usually the first to know and rarely the one allowed to decide.\n\n1. Is everything we sold planned, and is everything planned something we sold?
2. Where are the dates against what the contract says, and whose delay is it?
3. Who has to decide each change, and what does it do to the fee, the dates and the margin?
4. What will this cost by the end, and is that still above the margin we are allowed to accept?
5. What could still go wrong, and how much room is left to absorb it?

</details>

<details><summary><b>The programme as sold and as it happened</b></summary>

<!-- results:start -->
| | As sold | What happened |
|---|---|---|
| Go-live | Week 13 | Week 14, the date agreed in CR-1 |
| Effort | 480 days | 524 days, 12 of them paid for as a change |
| Contract value | €420,000 | €431,400 |
| Margin | 31.5% | 28.0% |
| Lowest forecast margin | Floor at 27% | 26.6% in week 8 |
| Changes raised |  | 4, of which 3 approved, 1 deferred |
| First warning on margin | Week 12, assuming the plan holds | Week 8, from weekly estimates of work left |
<!-- results:end -->\n\nThat table is written by the code from the same data as the page, and a test fails if it is out of date.

</details>

<details><summary><b>The rules the code holds me to</b></summary>

Each rule names the code that applies it, and a test fails without it.

- **Nobody types a fee, a margin effect or an approver.** They follow from the contract's change rate, the cost rate and the authority limits. `delivery/changes.py::impact` `tests/test_changes.py`
- **The programme manager raises changes and decides only the small ones that move nothing contractual.** Anything over five days needs the delivery director, who says whether we can do it or absorb it. A fee or a moved milestone needs the account manager, who owns the offer and the payment dates, and then the steering committee. `delivery/changes.py::route`
- **A decision counts only for what it was taken on.** That is the scope as described, who pays, the days, the fee and the dates. Edit any of them afterwards and the decision is void. `delivery/changes.py::fingerprint`
- **Work for a change waits until the change is approved.** Time booked to a change carries its id, and any of it booked before approval is flagged, whatever workstream it sits in. Time for a change that somebody books without the id can't be told apart from contract work. `delivery/plan.py::traceability` `tests/test_contract_to_plan.py`
- **The client pack cannot carry cost, margin, capacity or risk exposure.** It is built from a list of allowed fields. A change we absorb for our own estimate is not in it, and a fee appears only once the account manager has quoted it. `delivery/pack.py::client_facts` `tests/test_packs.py`
- **A status text may only quote figures the programme computed that week, as that kind of figure.** A percentage has to be a percentage that was computed, and the same for euros, days and weeks. The check can't tell whether two real figures were swapped. `delivery/pack.py::ungrounded`
- **Nothing in the code writes to `contract/`.** The margin floor, the tolerances and the authority limits are kept there, apart from the plan and the timesheets they judge. `tests/test_built_files.py`
- **A coding agent works under the same limits.** This repository is built with an AI coding tool. A hook refuses the forms it can read of recording a decision, merging a pull request, or editing the contract, the authority limits and the decisions already recorded. The rules it works by are in [CLAUDE.md](CLAUDE.md), each with the code and tests that stand behind it. `tools/guard.py::check` `tests/test_house_rules.py`

Asked to run the command that records a decision, the hook answers this and the command does not run.

```
$ python -m delivery decide CR-2 approve --role steering_committee --by "Name, role" --week 9
Refused: a decision on a change is taken by the role allowed to take it, and a pull request is merged by a person (CLAUDE.md). Say in the pull request what should be decided and who decides it.
```

The hook is a seatbelt. It reads a command and cannot see what a script or a patch does. Review of every pull request, and a rule on the main branch that only a person can set, are what stop a bad change.

</details>

<details><summary><b>What failed, and what replaced it</b></summary>

My first forecast of effort at completion took the days sold, or the days booked once they went past. On this data it never crossed the margin floor, and its first sign of trouble came in week 12, when the days were already spent.

It was replaced by a weekly figure from each workstream lead for the days left to do, with a one-line reason. The forecast is booked plus left, and it crossed the floor in week 8. Both are still computed and drawn on the same chart, so the gap stays visible.

The risk register has its own miss. The reconciliation problem was on it at ten days and cost twenty-two. The bank's request for more compliance evidence was not on it at all. Both are shown on the page as they happened.

</details>

<details><summary><b>What this does not do</b></summary>

- It starts from a signed contract. Writing one, or judging whether it was a good deal, is outside it.
- It forecasts from people's estimates, so a wrong estimate gives a wrong forecast.
- It uses one blended cost rate for every role and one day rate for changes. A real rate card has a rate per role.
- Invoicing shows when an invoice may be raised. Payment terms, cash collected, revenue recognition and penalties for delay are not modelled.
- The contract has no separate contingency. The room between the forecast margin and the floor is the only buffer, and the page shows it in days.
- Capacity spreads the work left evenly over the weeks left. A real plan would ask each lead for a weekly profile.
- The status texts come from templates. A language model could draft them through the same check on figures, and none is wired in here.
- It covers one programme and one client. Several at once need a shared view of people across them, which is what I'd build next.

</details>

<details><summary><b>Run it, and record a decision</b></summary>

```
pip install -e ".[dev]"
python -m delivery check          # the data holds together
python -m delivery week 8         # the programme as it stood in a week
python -m delivery build          # rebuild docs/index.html and the table above
python -m pytest -q
```

It needs only Python's standard library. To record a decision as someone entitled to take it:

```
python -m delivery decide CR-2 approve --role steering_committee --by "Name, role" --week 9
```

It refuses if that role may not decide that change, or if the week is before the change was raised.

</details>

<details><summary><b>Where things are</b></summary>

| Path | What it holds |
|---|---|
| `contract/sow.toml` | The statement of work, with the fee, days sold, milestones and payments, deliverables, assumptions and exclusions |
| `contract/authority.toml` | Cost rate, margin floor, tolerances and who may decide what |
| `programme/plan.toml` | Tasks, each naming the contract clause it delivers |
| `programme/timesheets.csv` and `estimates.csv` | Days booked, and days each lead says are left |
| `programme/changes.toml` and `decisions.toml` | Change requests, and decisions by the people who may take them |
| `programme/risks.toml` | The risk register, and what happened without being on it |
| `programme/log.toml` | What was reported each week, from dependencies to acceptances and actions |
| `programme/team.toml` | Roles, weekly capacity and what they are promised to elsewhere |
| `delivery/` | The code. `plan.py` for dates, `money.py` for effort, margin and risk, `changes.py`, `capacity.py`, `status.py` for the week, `pack.py` for the two packs, `site.py` for the page |
| `CLAUDE.md`, `tools/guard.py`, `.claude/settings.json` | The rules a coding agent works by here, and the hook that refuses what they forbid |
| `tools/readme_art.py`, `docs/readme/` | The images in this file, drawn from the same data as the page, with a check in CI |
| `tools/header.py` | Rebuilds the animation at the top of this file from the built page |

The page uses the Schibsted Grotesk typeface, embedded so it looks the same offline. Its SIL Open Font License is in `delivery/fonts/`.

</details>
