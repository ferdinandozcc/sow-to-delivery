![A short walk through the page](docs/header.gif)

# From a signed contract to a delivered programme

**[Open the live page](https://ferdinandozcc.github.io/sow-to-delivery/)**

A fixed-fee implementation is sold as a scope, a set of dates and a number of days. From the day it is signed, three things start to drift. The client is late with something it owes. Somebody asks for a thing that was never in the contract. An estimate turns out to be wrong. Each of them moves a date or eats margin, and the person running the programme is usually the first to know and rarely the one allowed to decide.

This repository follows one programme for 16 weeks and shows how I'd keep those three things in the open. It answers four questions every week.

1. Is everything we sold planned, and is everything planned something we sold?
2. Where are the dates against what the contract says, and whose delay is it?
3. Who has to decide each change, and what does it do to the fee, the dates and the margin?
4. What will this cost by the end, and is that still above the margin we are allowed to accept?

Everything runs on an invented contract. Tallis implements trade accounts and supplier payments for Halden Trade Supplies, with Oakmere Bank holding the money and Veritrace checking the merchants. None of them exist and every figure is made up. The method, the rules and the tests are real.

## What happened to this programme

<!-- results:start -->
| | As sold | What happened |
|---|---|---|
| Go-live | Week 13 | Week 14, the date agreed in CR-1 |
| Effort | 480 days | 524 days, 12 of them paid for as a change |
| Contract value | €420,000 | €431,400 |
| Margin | 31.5% | 28.0% |
| Lowest forecast margin | Floor at 27% | 26.6% in week 8 |
| Changes raised |  | 4, of which 3 approved, 1 deferred |
| First warning on margin | Week 11, assuming the plan holds | Week 8, from weekly estimates of work left |
<!-- results:end -->

That table is written by the code from the same data as the page. A test fails if it is out of date.

It is not a clean win. The programme went live a week after the contract date and gave back three and a half points of margin. What I'd defend is the way it got there. The week the client's delay made the date impossible, a change request was on the steering committee's table with the contract clause it rested on. The week the forecast margin crossed the floor, it went to the delivery director with options, three weeks before the timesheets alone would have shown anything.

## How to read the page

Move the week at the top and the whole page is recomputed for that week. The steps under it walk through the story, and each one opens the right tab and points at where to look.

| Step | What it shows |
|---|---|
| Read the contract as a plan | Each deliverable with the tasks that deliver it, what the other parties owe, and what is out of scope |
| Week 5, the client is late | The forecast moves two weeks. The agreed date does not move until someone with the authority moves it |
| Who may decide a change | A request outside the contract becomes a change with a fee, and the work waits on hold |
| Week 8, margin under the floor | An estimate was wrong. The forecast crosses the floor and the decision goes up |
| See the shortage a week early | The integration engineers are promised to another programme in the weeks they are needed most |
| Two packs from one set of facts | What goes to the client's steering committee, and what stays inside |
| How it ended | Dates, effort and margin against what was sold |
| Which forecast warned in time | Two ways of forecasting, side by side |

## The rules the code holds me to

Each rule names the code that applies it and the test that fails without it.

- **Nobody types a fee, a margin effect or an approver.** They follow from the contract's change rate, the cost rate and the authority limits. `delivery/changes.py::impact` `tests/test_changes.py`
- **The programme manager raises changes and does not decide them**, unless there is no fee, no milestone moves and the change is small. A fee needs the account manager and the steering committee. A moved milestone needs the steering committee. A large change we absorb needs the delivery director. `delivery/changes.py::route`
- **A decision counts only for the figures it was taken on.** Edit the change afterwards and the decision is void. `delivery/changes.py::fingerprint`
- **Work for a change waits until the change is approved**, and time booked to it earlier is flagged. `delivery/plan.py::traceability` `tests/test_contract_to_plan.py`
- **The client pack cannot carry cost, margin or capacity.** It is built from a list of allowed fields. A change we absorb for our own mistake is not in it either, and a fee appears only once the account manager has quoted it. `delivery/pack.py::client_facts` `tests/test_packs.py`
- **No status text may quote a number the programme did not compute that week.** `delivery/pack.py::ungrounded`
- **The thresholds are not edited by what they judge.** The margin floor, the tolerances and the authority limits live in `contract/authority.toml`, apart from the plan and the timesheets.

## What failed, and what replaced it

My first forecast of effort at completion took the days sold, or the days booked once they went past. It looked reasonable and it was useless. On this data it never crossed the margin floor, and its first sign of trouble came in week 11, when the days were already spent.

What replaced it is a weekly figure from each workstream lead for the days left to do, with a one-line reason. The forecast is booked plus left. That crossed the floor in week 8. Both are still computed and drawn on the same chart, so the gap stays visible. The lesson is an old one. Timesheets tell you what has happened, and only the person doing the work knows what is left.

## What this does not do

- It starts from a signed contract. It doesn't write one or judge whether it was a good deal.
- It forecasts from people's estimates. If they are wrong it is wrong, only sooner and in the open.
- Capacity spreads the work left evenly over the weeks left. A real plan would ask each lead for a weekly profile.
- The status texts come from templates. A language model could draft them through the same check on figures, and none is wired in here.
- One programme and one client. Several at once need a shared view of people across them, which is what I'd build next.
- I haven't run this on a live contract. It is how I would set one up, built so the rules can be read and tested.

## Run it

```
pip install -e ".[dev]"
python -m delivery check          # the data holds together
python -m delivery week 8         # the programme as it stood in a week
python -m delivery build          # rebuild docs/index.html and the table above
python -m pytest -q
```

Python's standard library only. To record a decision as someone entitled to take it:

```
python -m delivery decide CR-2 approve --role steering_committee --by "Name, role" --week 9
```

It refuses if that role may not decide that change.

## Where things are

| Path | What it holds |
|---|---|
| `contract/sow.toml` | The statement of work, with the fee, days sold, milestones and payments, deliverables, assumptions and exclusions |
| `contract/authority.toml` | Cost rate, margin floor, tolerances and who may decide what |
| `programme/plan.toml` | Tasks, each naming the contract clause it delivers |
| `programme/timesheets.csv` and `estimates.csv` | Days booked, and days each lead says are left |
| `programme/changes.toml` and `decisions.toml` | Change requests, and decisions by the people who may take them |
| `programme/log.toml` | What was reported each week, from dependencies to acceptances and actions |
| `programme/team.toml` | Roles, weekly capacity and what they are promised to elsewhere |
| `delivery/` | The code. `plan.py` for dates, `money.py` for effort and margin, `changes.py`, `capacity.py`, `status.py` for the week, `pack.py` for the two packs, `site.py` for the page |
| `tools/header.py` | Rebuilds the animation at the top of this file from the built page |

The page uses the Schibsted Grotesk typeface, embedded so it looks the same offline. Its SIL Open Font License is in `delivery/fonts/`.
