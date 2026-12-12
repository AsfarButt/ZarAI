# ZarAI Step 04 integration results

Verdict: **DEGRADED GO**. Actual full regression:101 methods passed,0 failures,
0 errors (`step04_regression.txt`). This includes5 new coordinator integration
methods and2 portal methods. All thirty requirements are accounted for below;
the method count does not mean all thirty product requirements passed.

Executed in the existing Python3.12 venv, SQLite schema3, seed42 fixtures,
Step01 real sources and existing monthly retail model. No model retraining.
`python -m unittest discover -s tests -v` reproduces the suite.

Evidence abbreviations: I=`tests/test_step04_integration.py`; P=`tests/test_step04_portals.py`;
R=`reports/step04_regression.txt` (upstream tests actually rerun);
S=`reports/step04/integrated_smoke.json`; U=`reports/step04_portal_smoke.json`.
Every PASS refers to the stated software boundary; untested human/device
requirements remain unpassed. Tests use disposable databases; portal tests
create new fictional scenarios in the shared local database.

| Case | Status | Observed result / evidence |
|---|---|---|
| AT04-01 | NOT_RUN | Existing environment opens both portals with0 exceptions,U/P; clean installation not repeated |
| AT04-02 | PASS | Nine categories and separate paddy/milled forms asserted,I; full catalogue exposed in farmer controls |
| AT04-03 | PASS | Invalid input/unit rejection in rerun foundation and Step02 integration tests,R; no writes on invalid input |
| AT04-04 | PASS | Estimate-only/zero/unconfirmed stock cases rerun,R; actual unknown remains unavailable for sale |
| AT04-05 | PASS | Fresh4800kg registration, explicit simulated review and ZarAI certificate,I/S |
| AT04-06 | PASS | Implausible harvest, duplicate and correction/review cases rerun,R |
| AT04-07 | NOT_RUN | No live human Urdu utterance/device inference in this phase; inherited ASR0/10 raw scripted field matches remains a known failure |
| AT04-08 | NOT_RUN | Manual journey executes,S; actual microphone permission denial not exercised |
| AT04-09 | NOT_RUN | Existing dynamic TTS/manual fallback retained; human listening and numerical intelligibility not verified |
| AT04-10 | BLOCKED | No verified daily seven-day forecast. Existing model is monthly retail wheat, not wholesale/daily |
| AT04-11 | PASS | Unsupported forecast routed honestly through market agent,I; stale/mismatched quote tests rerun,R |
| AT04-12 | PASS | Actual local372000, mandi420120, difference48120, reference3501,I/S |
| AT04-13 | PASS | Changed local offer432000 selects local over420120 mandi,I |
| AT04-14 | PASS | Changed digest rejected; stale plan/scenario approval and switch clearing verified,I/P/R |
| AT04-15 | PASS | Sale1200 leaves3600 farmer-held,1200 buyer-held,4800 cohort,I |
| AT04-16 | PASS | Identical sale replay unchanged,3601 oversale rejected,I |
| AT04-17 | PASS | Same DB cohort adapter returns4.8t production after sale; government shared registry added,I/P |
| AT04-18 | NOT_RUN | Cohort/national isolation and immutable references tested,R; official national view unavailable because no verified official annual balances |
| AT04-19 | PASS | Coordinator invokes HiGHS:10000t maize export,5000t rice import, independently valid,I |
| AT04-20 | PASS | Proposal cash0; pending receipt/arrival gates rerun,I/R |
| AT04-21 | PASS | Actual850M gross,150M profit,30M public,120M retained,24M fund/6M unallocated,I/S/R |
| AT04-22 | PASS | Independent600M invoice,5Mkg arrival,4.8/kg support,115.2 effective landed,I/S/R |
| AT04-23 | PASS |24M commitment before delivery;24M paid and0 outstanding after delivery,I/S |
| AT04-24 | PASS | No-surplus P02/P03 actual solver cases rerun,R |
| AT04-25 | PASS | Finance300M gives2500t imports/2500t residual need, actual solver rerun,R |
| AT04-26 | PASS | Distribution replay/over-budget, stale plan and rollback/concurrency cases rerun,R |
| AT04-27 | PASS | Four report types generated with actual backend values and ZarAI/nonofficial labels,S; five files include policy CSV/HTML |
| AT04-28 | PASS | Genuine runtime traces, unsupported shell route, missing arguments, injected tool error, stale digest and12-call bound,I/S/P |
| AT04-29 | NOT_RUN | Portal/language switch0 exceptions,U; isolated reset/restart tests pass,R; full human Urdu/English accessibility not evaluated |
| AT04-30 | NOT_RUN | Local service journeys complete,S, no paid/network calls required; physical network disconnect and full human UI journey not tested |

### Branding

| Case | Status | Evidence |
|---|---|---|
| B04-01 | PASS | Unified page config/sidebar and both rendered titles use ZarAI,U/P |
| B04-02 | PASS | New certificate,valuation,receipt,policy exports use ZarAI and simulation notices,S; README updated |
| B04-03 | PASS | Targeted case-insensitive search of active app/portals/report renderers/README left only internal data/local/fasalhaq.sqlite3 path; historical documents/reports intentionally retained |
| B04-04 | PASS |101 regression methods pass after branding; integrated farmer/government smoke runs after rename,S/R |

Initial new integration tests had two test-adapter defects: acreage/approved
argument names and best_offer_id field. Fixed to actual signatures and reran
all5 methods successfully, followed by101-method regression. Initial cold
AppTest3-second timeout recovered with a bounded20-second test limit. No
business-rule assertion was weakened. All current outputs remain simulated;
no real income/consumer savings, government endorsement or forecast accuracy
improvement is claimed. Full translation, visual contrast/mobile/keyboard
audits and usability measurements are unperformed, not implied by test passes.

Acceptance totals: 7 NOT_RUN, 22 PASS, 1 BLOCKED. All four branding checks PASS.
