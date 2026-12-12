# ZarAI Step 04 handoff to Step 05

Verdict: **DEGRADED GO**. Safe integrated farmer and government service journeys
work in one application using one existing backend. Incomplete speech,
forecast, clean-install and human accessibility requirements are listed in
`reports/step04_test_results.md`; this is not full PRD completion.

The user explicitly approved ZarAI as the current product name. Public titles,
sidebar, both portal headings, README and new export headings use that exact
name. Original specification filenames, internal FasalHaq paths, database
filename, model IDs, historical reports, audit rows and Git history remain
unchanged. No new repository or production database was initialized.

Entry clock05:06:37 PKT on12 December2026; authorized earlier team confirmation
remains applicable, exact kickoff undocumented. Hard cutoff06:00 PKT; the
05:15 submission reserve is preserved by this compressed phase. No60-minute
allocation was assumed. No Step05 work or external publication was performed.

Existing Step01–03 handoffs, schema3/19-table storage, crop/market contracts,
source manifests, policy cases, Step02 model metrics and voice limitations
were inspected. At entry, reports/step02_smoke.json and several
reports/step03 files were modified externally; these changes are preserved
and excluded from this phase's commits. No model/source rebuild occurred.

## Run and reproduce

```powershell
cd A:\Hackathon
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m streamlit run app.py
.\.venv\Scripts\python -m scripts.step04_smoke
.\.venv\Scripts\python -m unittest discover -s tests -v
```

Dependencies remain requirements.txt and the existing optional voice assets.
Canonical shared database remains A:\Hackathon\data\local\fasalhaq.sqlite3,
schema3, foreign keys and atomic domain-service writes. Smoke/testing creates
temporary isolated fixtures; application views use that single canonical DB.
Portal tests fork fresh fictional scenarios; they do not delete old state.

## Implementation and contracts

`agents.orchestrator.MasterOrchestrator` owns the fixed registry of five
logical agents: farmer, verification, market, trade and stabilization.
`dispatch(agent, operation, args, confirmed_digest=None, db=...)` returns the
existing ToolResult. Named arguments are validated against actual signatures;
no SQL/shell/filepath or arbitrary callable route is exposed. Write routes
require a digest of unchanged canonical arguments and delegate all approval,
version, idempotency, capacity, stock, budget and transaction checks to the
existing services. Missing arguments yield needs_input; failures yield an
explicit error/blocked state. No write retry is automatic. Twelve tool calls
per decision and twelve retained trace entries bound work. `begin(context)`
resets the decision call budget and marks changed context stale. The ten
roadmap states are represented; runtime trace includes source IDs, input
digest, status and measured duration, not private reasoning or raw audio.

Root app.py uses the existing two view modules and one page config/backend.
Farmer valuation/sale and government proposal/execution/fund/distribution
use master routes in unified mode. Existing registration/review/reference
controls retain their authoritative direct service adapters. Verification
and market routes are also callable/tested in the master registry. These
are bounded state-based tools, not new trained LLMs. No fabricated AI output.

Farmer portal now restricts registration to cohort scenarios, supports loading
existing fictional lots, clears draft/voice on profile changes, persists the
last receipt for download, and handles speech failures with manual controls.
Government portal exposes shared cohort inventory, preserves separate annual
national simulation, restores stored plans, clears stale scenario approvals,
and edits compatible fictional FX/production settings. No verified official
national annual series is supplied; official mode is unavailable, not invented.
Opening-stock edit remains omitted because upstream whitelist excludes it.

No stock/financial rules were reimplemented. Actual integration checks:
4800kg harvest→1200kg sale leaves3600 farmer/1200 buyer/4800 total;
372000 local vs420120 mandi,48120 difference,3501/maund reference;
local3600/maund changes recommendation to local432000.
Government actual10000t export/5000t import,850M gross,150M profit,
30M collected public contribution,120M retained,24M allocated,6M unallocated,
600M independent import principal,5Mkg arrived,4.8/kg subsidy. Full delivery
pays24M with no outstanding commitment. Adverse inherited cases were rerun.

## D04 artifact map

| Deliverable | Actual path / status |
|---|---|
| D04-01 | app.py; README.md; actual dual-portal startup via AppTest |
| D04-02 | agents/orchestrator.py fixed registry,states,confirmation and trace |
| D04-03 | portals/farmer.py; working manual crop-to-sale services, voice degraded |
| D04-04 | portals/government.py; shared registry and real policy workflow |
| D04-05 | Existing storage/database.py/schema3 and service transactions; cross-portal tests in tests/test_step04_integration.py |
| D04-06 | Existing core/voice.py and bilingual controls; app.py language selection; listening/full translation incomplete |
| D04-07 | reports/step04/integrated_smoke.json actual trace; reports/step04_portal_smoke.json; tests/test_step04_portals.py |
| D04-08 | reports/step04/zarai_certificate.html,zarai_valuation.html,zarai_receipt.html,zarai_policy.html,zarai_policy.csv |
| D04-09 | scripts/step04_smoke.py; disposable fixtures and existing isolated reset APIs |
| D04-10 | reports/step04_test_results.md all30AT cases+4brand cases; reports/step04_regression.txt actual101pass |
| D04-11 | This handoff and genuine Git history |

## Limitations and QA ownership

Step05 must prioritize live Urdu input/listening, manual permission-denial
recovery, clear seven-day forecasting unavailability, full language toggle
behavior, actual mobile/keyboard/contrast usability, clean offline install,
physical network-off testing and complete human journeys. The current language
selector preserves session state but labels remain bilingual, not a full
translation. Human numeric pronunciation is unverified. Existing Whisper
Tiny/Base scripted recognition failures and correction mechanics remain in
Step02 evidence; no new speech success is claimed. Existing model is monthly
retail Lahore wheat, horizon1calendar month, gradeUNKNOWN, no calibrated
interval; selected persistence baseline and actual metrics remain under
reports/step02_model_metrics.json. No daily/wholesale seven-day model is ready.

Minimal Streamlit layout is functional; cosmetic charts and polished stepwise
navigation were not expanded under the deadline. Existing government safe
cancellation/fractional settlement limitations remain as Step03 documents.
No new dependencies, model downloads, deployment, real trade or financial
transmission were introduced. New HTML is escaped; policy CSV text cells are
formula guarded; simulation notices are prominent on all new reports.

Seven new tests pass (five master integration plus two portal integration);
full suite101pass/0fail/0error. Exact matrix distinguishes PASS,NOT_RUN,BLOCKED.
Initial test-adapter failures and bounded AppTest timeout recovery are recorded
there. Brand checksB04-01–04 pass at their stated boundaries. Use
`git log -8 --oneline` for genuine final revisions; brandingfc4c290,
farmer8062260/1a6be95, government0954539 precede integrated commits.
Next assignment is Step05 QA; do not replace validated engines with UI
constants or treat simulated cohort data as official national coverage.
