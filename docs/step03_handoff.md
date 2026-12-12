# Step 03 working handoff

Step 03 started at 04:47:15 PKT on 12 December 2026 in the authorized existing
repository A:\Hackathon, on main at eb92b9d3deb40083fc183ea64625f51d0c75a5e4.
The official kickoff remains undocumented. The confirmed hard cutoff is
06:00 PKT and the final 45-minute submission allocation begins at 05:15 PKT.
The normal 60-minute phase cannot fit before that allocation. This phase uses
the roadmap's compressed strategy, with isolated parallel solver, execution
and distribution ownership and one integration owner.

The existing modification to reports/step02_smoke.json was present at entry
and is preserved outside the Step 03 commits. The Step 01 and Step 02
handoffs, source manifests, schema, policy fixture configuration, current
registry, market model evidence and test results were inspected. The upstream
49-test suite was executed before government implementation. The Step 02
voice limitations persist and are outside this phase's repair scope.

## Contract map

The existing shared SQLite file is data/local/fasalhaq.sqlite3. It starts this
phase at schema v2. The current storage connection enables foreign keys and
uses explicit BEGIN IMMEDIATE transactions. The existing scenarios,
annual_balances, trade_offers, policy_plans, trade_events, fund_ledger,
distribution_events and audit_events are reused. Source and commodity tables
remain immutable. The government services use the shared ToolResult envelope.

The farm interface is services.croptrace.aggregate_inventory. It reports
confirmed, estimated, farmer-held and market-held quantities by commodity form
in kg and tonnes, scoped to registered_cohort. Domestic sales preserve
production. Policy fixtures P01–P12 contain separate fictional national-style
annual snapshots. Import principal is PKR cents, FX budget is USD cents,
public fund is PKR cents, and trade quantities are metric tonnes. No registered
cohort is added to an official or national-style snapshot.

The installed SciPy/HiGHS solver is reused. Step 02's real monthly retail
forecast is preserved as a separate coverage-limited market service. Government
offer prices, procurement floors, FX, demand and rates come from explicitly
fictional policy settings. Planning does not create receipts or arrivals.

## Work ledger

W01 inspected prior evidence and confirmed the remaining clock. Entry permits
the fixture-based policy engine and the verified registry read adapter.
W02–W07 execution results, acceptance statuses and release details are recorded
below when the implementation is validated.

## Exit verdict and observed evidence

PASS for the assigned deterministic government vertical slice. All 32 assigned
acceptance cases have executed passing evidence, mapped explicitly to 45 test
methods in `reports/step03/evaluation.json` and `test_results.md`. The final
whole-repository suite passed 94 tests, zero failures/errors; its actual log is
`reports/step03/full_regression.txt`. These test counts do not resolve the prior
Step 02 voice acceptance failures T18/T19. No real government trade, tax,
delivery, savings or government endorsement is claimed.

The compressed implementation reached final regression before
05:15 PKT, preserving the 05:15 submission-buffer boundary and 06:00 cutoff.
The applicable cutoff is the team's conservative decision, not a newly
verified organizer announcement. No Step 04 implementation was started.

### Work-package ledger

| Package | Owner and actual evidence | Status |
|---|---|---|
| W01 | Integration owner inspected existing repository, prior handoffs, shared schema/data/models and clock; existing venv and SciPy used | PASS |
| W02 | Solver owner implemented scoped annual balance/registry adapter and eligible normalized offers; G03-01–05 | PASS |
| W03 | Solver owner implemented three sequential HiGHS objectives and independent raw-input validation; P01–P12 and G03-06–15/29 | PASS |
| W04 | Execution owner implemented additive schema3 migration, confirmed parent-linked settlement and append-only fiscal/trade histories; 11 execution methods | PASS |
| W05 | Distribution owner implemented capped/tiered proposals, atomic commitments, partial delivery/cancellation and reconciliation; 12 distribution methods | PASS |
| W06 | Integration owner implemented bounded state-based agents, shared-db Streamlit interface, isolated runner and CSV/HTML reports; actual portal fork/solve/approve smoke had zero exceptions | PASS |
| W07 | 45 Step03 methods, all32 mapped cases, all12 actual solves, 94 full regression methods; actual Git commits and this handoff | PASS |

Parallel implementation occurred after the initial contract inspection, as
permitted by the compressed playbook. Results, rather than the original
60-minute schedule, determine the exit verdict. Observed local median solve
time across the twelve final fixture solves was 0.002975 seconds. Raw per-case
times and both baseline definitions are preserved in evaluation.json; this
is not a production performance claim.

### Artifact index (all paths relative to A:\Hackathon)

| ID | Actual artifacts |
|---|---|
| D03-01 | `services/government_balance.py`; registry integration tests in `tests/test_step03_integration.py` |
| D03-02 | `normalized_offers` in `services/government_balance.py`; existing `data/config/policy_cases.json`, `data/simulated/annual_policy_cases.json` |
| D03-03 | `services/trade_optimizer.py`, `tests/test_step03_solver.py` |
| D03-04 | `services/trade_execution.py`, `storage/migrations/003_policy.sql`, `tests/test_step03_execution.py` |
| D03-05 | `fund_snapshot`/`get_fund_balance` in `services/trade_execution.py`; shared `fund_ledger` table |
| D03-06 | `services/subsidy.py`; `docs/step03_subsidy_distribution.md` |
| D03-07 | `services/distribution.py`, `tests/test_step03_distribution.py` |
| D03-08 | `agents/government.py`; actual `reports/step03/agent_trace.json`, bounded `.trace` observations and ToolResult boundaries |
| D03-09 | `portals/government.py`, `scripts/government_smoke.py`, `services/policy_reports.py`; `reports/step03/policy_report.csv`, `policy_report.html`, `government_smoke.json`, `portal_smoke.json` |
| D03-10 | `scripts/evaluate_government.py`; `reports/step03/evaluation.json`, `test_results.md`, `acceptance_tests.txt`, `full_regression.txt` |
| D03-11 | This file, README government startup instructions and Git history |

### Observed numeric oracle

Canonical maize safe surplus is 10,000 t; milled-rice protected deficit is
5,000 t. The actual HiGHS plan exports/imports those quantities with zero
planned protected unmet need. Financing 300M PKR restricts imports to2,500 t;
landed cost150,000 PKR/t restricts the600M budget to4,000 t. Supplier, route,
procurement floor, FX and shared-cap adverse cases are in the mapped tests.

Full simulated export books850M PKR gross,600M procurement,100M expenses,
150M profit,30M public contribution,120M retained private profit. Actual
collection allocates24M to the fund and leaves6M public receipt unallocated
to that fund. Partial4,000 t books60M profit,12M public contribution,
9.6M fund and48M retained private profit. Projected contributions cannot be
spent before collection. Rice's600M full principal and1.75M USD foreign
payable are financed separately from the subsidy fund.

The full arrival is5M kg;24M support gives4.8 PKR/kg and115.2 effective
landed PKR/kg. Retail baseline135 yields modeled135/131.4/130.2 at
0%/75%/100% declared pass-through. Those are hypothetical outcomes.

The partial-delivery test reserves3M kg, delivers1M, then verifies cash19.2M,
outstanding9.6M, available9.6M, reserved2M kg and unallocated2M kg.
Cancellation releases2M kg and9.6M outstanding commitment; final4M kg
delivery costs19.2M. Total subsidy paid24M; cash and import-lot stock finish
zero. Domestic distribution never deducts national production or demand a
second time.

The reproducible full smoke scenario in the current evidence is
`POLICY_cb0df0347f51`, plan `PLAN_ec855f299d134a16a00eb532f1c6410d`, in
`A:\Hackathon\data\local\government_smoke.sqlite3`. Each new smoke invocation
creates a fresh scenario; random identifiers/timestamps may differ, while
the deterministic flows, invoices, fund and mass arithmetic remain the same.

### Stable Step 04 integration contracts

`load_snapshot(scenario_id, db=...)` returns scenario, balances, offers,
optional registry, original resource totals and scope warnings. It subtracts
booked payment/working-capital cents and used capacities for replanning;
exports and actual arrivals affect physical supply once. It never adds a
registered cohort to national/official annual production. A domestic sale
changes ownership, not aggregate cohort production. Missing cohort annual
policy rows default demand/reserve to zero with an explicit warning; they
are a production view, not evidence of national exportability.

`aggregate_crop_balance(snapshot)`, `normalized_offers(snapshot)`,
`optimize_trade_plan(snapshot)` and `validate_policy_plan(snapshot, plan)`
are read-only calculations. The solver uses sequential domestic unmet,
reserve unmet and net trade cost objectives; configured farmer procurement
floors are hard constraints, not a claim to optimal farmer income. Physical
validator tolerance is1e-6 t, monetary comparison tolerance0.01 PKR. Trade
quantities are stored as REAL at the existing SQL boundary; calculations use
Decimal and integer cents for actual money. Solver flow serialization uses
six decimal places; execution applies tighter physical/current-budget gates.

All consequential service writes return the shared ToolResult and require
`confirmed=True`. Errors block without changing the transaction:

```python
create_plan(scenario_id, db=db)
approve_simulated_plan(plan_id, event_id, confirmed=True, db=db)
record_trade_event(plan_id, offer_id, event_type, quantity_t, event_id,
                   parent_event_id=None, confirmed=True, db=db)
get_fund_balance(scenario_id, db=db)
cancel_plan(plan_id, event_id, confirmed=True, db=db)
confirm_subsidy_allocation(scenario_id, plan_id, arrival_event_id,
    allocation_id, quantity_kg, subsidy_pkr_per_kg, channel, district_id,
    confirmed=True, db=db)
record_distribution(scenario_id, allocation_id, event_id, quantity_kg,
                    confirmed=True, db=db)
cancel_allocation(scenario_id, allocation_id, event_id, confirmed=True, db=db)
reconcile_distribution(scenario_id, db=db)
export_policy_report(scenario_id, proposal_result=None, db=db)
```

Allowed trade transitions are export_executed, contribution_collected,
import_ordered, import_paid and import_arrived. Collection parents an export,
payment parents an order, arrival parents a payment. Each parent settles only
its remaining quantity. Approval/cancellation confirmation IDs must be unique
across the database; trade IDs are scenario-scoped. One approved plan per
scenario prevents overlapping authority. Historical scenario inputs are
fingerprinted and stale approval is rejected. `fork_policy_scenario` creates
an isolated editable fictional scenario with a new version and parent ID;
it does not carry old executions into a revised hypothetical run.

`allocate_subsidy(eligible_lots, available_pkr)` is a pure proposal with
declared caps and ascending priority tiers, proportional within a tier.
`modeled_retail(...)` requires explicit distribution cost, margin and
pass-through. Actual reservations recheck landed/target/policy ceilings,
arrived unallocated mass and collected available cash inside BEGIN IMMEDIATE.
Payment reduces cash and outstanding together; release reduces outstanding,
not cash. Independent reconciliation compares the ledger and allocation rows.

TradeAgent observes inputs, handles missing input, proposes, validates and
offers confirmed approval/execution. StabilizationAgent observes actual cash
and mass, proposes support for named arrivals and confirms an unchanged
payload digest. These are bounded deterministic tool workflows, not trained
language models. No arbitrary generated SQL/shell is exposed. UI confirmation
keys bind changing terms. `.trace` is bounded in-memory evidence; consequential
accepted writes also have persistent shared audit entries.

Schema migration3 is additive, retains all19 existing tables and references,
adds plan snapshots/state, trade parent/digest/FX fields and distribution
release/rate fields. Trade and fund histories reject UPDATE/DELETE. Existing
foundation SQL tests now name columns explicitly to remain migration-safe.
No new package, model training, source acquisition or credentials were needed.
Step02 real monthly retail wheat assets and source files remain unchanged.

### Reproducibility

Run from `A:\Hackathon` using the existing Python3.12 environment and permitted
foundation assets. `requirements.txt` already pins the dependencies, including
SciPy/HiGHS and Streamlit. Initial source acquisition/normalization commands
remain documented in README; the government runtime itself is offline.

```powershell
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.government_smoke
.\.venv\Scripts\python -m scripts.evaluate_government
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m streamlit run portals/government.py
```

An isolated alternative is
`python -m scripts.government_smoke --db data/local/new_policy.sqlite3 --output reports/new_policy`.
Do not destructively reset the shared database. All test databases use
temporary isolated fixtures. SQLite files, downloaded model binaries and audio
remain ignored in Git. The portal smoke creates a new fictional scenario in
the shared database; its ID is recorded in portal_smoke.json. It verified
initial render, fork, solve and explicit approval with zero exceptions.
Human end-to-end usability, accessibility and microphone testing remain
unverified here; full portal polish is deferred to its assigned phase.

### Recovery record and remaining limitations

Earlier full suite73 had one schema-fixture error caused by positional INSERT;
the test was repaired with explicit columns, preserving its FK assertions.
Initial root registry tests used invalid anonymous IDs and were corrected to
the existing FARM_ contract. The adapter was fixed to synthesize missing
cohort annual views. Repeated smoke initially collided on a global approval
ID; the runner now scopes it with the fresh scenario ID. Replanning was fixed
to subtract booked FX cents rather than independently round partial quantities.
Recording the actual agent-driven trace then exposed an empty-allocation
reconciliation failure for an arrived shipment. Decimal zero accumulators
fixed that edge case; a dedicated regression test and the complete agent
workflow both passed. The final full suite includes this additional test.

Two subsequent full regression attempts failed the repository log scan:
UTF-16 PowerShell output, then whitespace in the converted log. Both were
corrected without weakening the release test. Earlier failures remain in
full_regression_initial.txt and full_regression_whitespace_failure.txt; the
final full_regression.txt passes94/94. The earlier41-method Step03 log is
retained at reports/step03_tests.txt; final45-method evidence supersedes it.
The earlier successful93-test run is retained separately as
full_regression_93_pass.txt. The final test/evaluation commands completed
before05:05 PKT, leaving more than55 minutes to the conservative cutoff and
more than10 minutes before the reserved submission buffer.

Known limitations and deferred work:

- All national policy inputs/offers are fictional, not verified official
  balances or binding commercial terms. No live agency integrations exist.
- Cohort demand/reserve must be configured explicitly before treating its
  computed balance as actionable. Missing comparable offers block a flow.
- Plan closure requires executed exports collected and ordered imports fully
  arrived. There is no shipment cancellation/refund or reversal of completed
  subsidized deliveries; unsafe corrections stay unavailable. Unexecuted
  authority and undelivered subsidy reservations can be canceled safely.
- Extremely small fractional collection splits can hit existing per-row
  contribution<=profit checks and fail safely with full rollback. Cumulative
  ordinary partial settlement conserves parent cents and is tested.
- Government agents use state-based tools, without optional LLM narration.
  There are no claims of new forecasting accuracy or improved farmer income.
- Minimal government UI and service/report flows work. Combined farmer and
  government orchestration, production authentication, polished Urdu
  accessibility and formal user evaluation are not implemented in this phase.
- Prior voice T18/T19 limitations and monthly-retail forecast coverage remain
  as described in docs/step02_handoff.md. No downstream phase was implemented.

### Git and next ownership

Genuine Step03 development commits include fa735aa (distribution), 537ef14
(execution), 9864175 (solver), 8c2ad90 and5cb5451 (cent reconciliation), and
21e1d1f (government integration). Final evidence/documentation commits follow
those. The validated final engine/runner commit is45b51e8; use
`git log -10 --oneline` for the final documentation revision. The
preexisting reports/step02_smoke.json modification is deliberately unstaged
and excluded from Step03 commits.

Step04 should consume these services and the farmer tools with one explicit
scenario/database context, display coverage and realized-vs-planned state,
use typed tool arguments and binding confirmation, and integrate the existing
CSV/HTML downloads. Preserve the independent validator and stock/fund gates.
Never turn the cohort production view into invented national surplus. Keep
the stable simulation labels, source IDs, source credits and retained audit
history. Do not claim end-user speech acceptance based on the unit suite.
