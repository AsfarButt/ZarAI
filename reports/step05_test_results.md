# ZarAI Step 05 QA and freeze evidence

Verdict: **DEGRADED GO**. Final full regression executed108 methods with0
failures/errors (`step05_regression.txt`). Seven new evaluation/theme methods
supplement the101 prior methods. Software tests do not imply full speech,
visual, mobile or real-world acceptance. Read every incomplete row below.

Run context: main repository A:\Hackathon, entry7b293f8, schema3/19 tables,
Python3.12.10, Windows11, existing cached sources/models, seed42. Entry clock
05:17:39 PKT,12 December2026; cutoff06:00 PKT. The45-minute original reserve
had already begun. The requested compressed QA/refinement was timeboxed to
freeze about05:28, leaving about32 minutes for remaining competition work.
Exact official kickoff remains undocumented. No event extension assumed.

## Acceptance ledger

All rows refer to execution during Step05 against unchanged authoritative
services plus the scoped presentation changes. Evidence: R=step05_regression.txt;
E=step05_evaluation.json and CSVs; V=step05_voice.json;
X=e2e_evidence/e2e_results.json and generated reports;
U=tests/test_step05_ui.py and visual observations below.
All fixtures are fictional except explicitly REAL held-out model observations.
PASS is limited to the stated boundary. NOT_RUN is not a pass.

| ID | Status | Independent expected and actual result / evidence |
|---|---|---|
| Q05-01 | PASS | Current app launched, isolated fixture and actual commit identified; portal AppTest/R |
| Q05-02 | PASS | Source provenance/rights/real-vs-generated separation checked by rerun foundation/release tests,R; sources.csv retained |
| Q05-03 | PASS | Nine categories, distinct forms,120maunds=4800kg and3700/40=92.5 verified,R |
| Q05-04 | PASS | Independent4500kg estimate oracle and actual4800 replacement/estimate distinction verified,R; real district reference is not forced to1500 |
| Q05-05 | PASS | Unknown unit, abnormal harvest and duplicate rejection/review tested,R |
| Q05-06 | PASS | Explicit approval/rejection/correction, unapproved sale block and nonofficial certificate tested,R/X |
| Q05-07 | PASS | V1 actual372000/420120/48120/3501,E/X |
| Q05-08 | PASS | V2 local+11880,V3 local+4880,V4 tie, independently asserted,E |
| Q05-09 | PASS | V5 alternative unavailable without fake counteroffer; stale/mismatched quote rejection,E/R |
| Q05-10 | PASS | Sale1200 leaves3600 farmer/1200 buyer/4800 total,R/X |
| Q05-11 | PASS | Oversale, replay/conflict, rollback and concurrent writer tests,R |
| Q05-12 | PASS |4800→5000 increases production once by200kg; cohort/national separation,R |
| Q05-13 | PASS | Canonical10000t export/5000t import independently valid;12/12 fixtures valid,E/R |
| Q05-14 | PASS | No-surplus, negative margin and zero contribution/allocation tests,R/E |
| Q05-15 | PASS | Farmer floor, restricted route, buyer and shared caps checked,R |
| Q05-16 | PASS |300M finance limits2500t, explicit supplier3000t variant and separateFX tests,R; actualP07 fixture is2000t cap |
| Q05-17 | PASS | Tampered solver output and stale scenario approval rejected,R |
| Q05-18 | PASS | Actual cash0 before collection; partial4000t public12M/fund9.6M,R |
| Q05-19 | PASS |850M gross/150M profit/30M public/24M fund/120M retained,R/X |
| Q05-20 | PASS |600M import principal separately funded; arrival gate;5Mkg at4.8 support/115.2 effective landed,R/X |
| Q05-21 | PASS | Partial delivery cash19.2M/outstanding9.6M/available9.6M/unallocated2Mkg,R |
| Q05-22 | PASS | Replay unchanged,cancel releases9.6M,final totalpaid24M/stock0,R |
| Q05-23 | PASS | Unarrived/over-budget/over-mass allocations refused, rollback and reconciliation,R |
| Q05-24 | PASS | Real data/artifact/split hashes verified, chronology and future-feature perturbation checked,E |
| Q05-25 | PASS |42 real monthly holdout predictions reproduced; model and matched baselines reported without retuning,E |
| Q05-26 | PASS | Unsupported daily/wholesale and stale quote states honest; no synthetic forecast,R |
| Q05-27 | FAIL | Actual10 synthetic ASR probes raw0/10; corrected scripted fields10/10; dynamic audio generated, human listening/microphone unverified,V |
| Q05-28 | NOT_RUN | Ambiguity/cancel/unconfirmed write tests pass,R; real microphone-denial/device path not performed |
| Q05-29 | PASS | Five allowlisted routes, malformed args, failure, stale digest and12-call bound tested,R/X; no auto write retry |
| Q05-30 | PASS | Actual manual-input farmer and government service journeys through master execute,R/X; live human full UI journey not claimed |
| Q05-31 | PASS | Four report types/five files generated from actual values withZarAI/source/simulation labels,X |
| Q05-32 | PASS | Network socket connection denied during local service journeys; SQLite reinitialize preserved state,X; physical Wi-Fi/browser-offline untested |
| Q05-33 | PASS | Current release secret/privacy/rights/source checks rerun,R; restricted raw sources and model/audio binaries remain ignored |
| Q05-34 | PASS |5/5 fictional backend assessments correct; human/manual paired timing NOT_MEASURED,E |
| Q05-35 | PASS |12 actual policy solves with same-input baselines; pass-through135/131.4/130.2 tested,E/R |
| Q05-36 | NOT_RUN | Actual compute latency and manual controls tested; complete keyboard/mobile/Urdu/screen-reader usability not verified |

Q05 totals:33 PASS,1 FAIL,2 NOT_RUN. Applicable36; executed34, passing33/34
executed and33/36 applicable. No critical stock/cash/confirmation invariant
failed, but critical microphone-denial case remains incomplete. No full GO.

## UX05 ledger and actual visual observations

| ID | Status | Evidence and limitation |
|---|---|---|
| UX05-01 | PASS | Actual Chrome rendered ZarAI farmer and government routes; native navigation/simulation disclosures and smaller heading observed |
| UX05-02 | NOT_RUN | Shared light palette/local fonts/focus and token contrast tests pass,U; existing browser retained dark preference; full rendered contrast/glyph audit incomplete |
| UX05-03 | NOT_RUN | Portal functional tests and acreage4 language-switch persistence pass;360px/mobile and fullhuman primary journeys not tested |
| UX05-04 | FAIL | Actual red marker/anchored farmer tooltip opens above trigger; exact cursor tracking, delay and Escape/outside dismissal not implemented; government hover not manually tested |
| UX05-05 | NOT_RUN | Actual farmer click opens help and Space closes it without changed3acre/4800kg values; touch/screenreader/fullkeyboard route not tested |
| UX05-06 | PASS | Actual farmer explanation rendered one concise English line plus Urdu line; curated English help<=22words tested; narrow/zoom wrapping unverified |
| UX05-07 | PASS | Canonical, stale/confirmation, stock/fund and report regressions pass after presentation edits,R/X |
| UX05-08 | NOT_RUN | Actual baseline/revised desktop observations recorded; all loading/error/mobile states not exhaustively inspected |

UX totals:3 PASS,1 FAIL,4 NOT_RUN. These are eight requirements, not eight
additional automated test methods. Exact requested help behavior is partial.

Actual visual inspection used the existing Chrome window at localhost:8501
with960×1152 window screenshots displayed directly by computer-use tools.
Baseline: dark preference, oversized farmer heading, duplicate prominent
notices, plain controls. Revised: smaller heading, crop registration grouping,
native help icons, red marker at upper right of an adjacent help row, anchored
dark tooltip with readable white bilingual copy. Clicking Acres help exposed
role=tooltip and matching bilingual explanation; Space removed it. Values
remained3acres/4800kg. Government route rendered scope/year, canonical balances
and zero collected fund; it still exposes detailed JSON panels rather than a
fully polished analytical summary. No screenshots were fabricated or saved
under invented paths; this paragraph is the retained inspection record.

Initial browser-host discovery was unavailable; native Chrome inspection
recovered after refreshing target focus/state. No personal profile content
or browser screenshots are committed. Browser theme preference remained dark;
new light config may require a fresh/restarted server or selecting Light.
Help legend contrast was weak under dark preference; inherited text color
replaces fixed gray. This final small repair was unit/AppTest retested, with
rendered dark contrast still requiring visual confirmation. Exact red-dot
cursor tracking/Escape behavior remains deliberately unclaimed.

## PRD AT-01–25 crosswalk

PASS requires all mapped implemented software checks; missing required speech
and actual physical offline checks are not waived by backend success.

| PRD | Status | Q05 evidence / limit |
|---|---|---|
| AT-01 | FAIL |27/28/30; full voice incomplete |
| AT-02 | FAIL |03/05/27/28; correction works, recognition does not |
| AT-03 | PASS |03, rerun nine-category registration |
| AT-04 | PASS |03/04 |
| AT-05 | PASS |05/29 |
| AT-06 | PASS |05/06 plus confirmation gates; microphone-denial separately untested |
| AT-07 | PASS |06/31 |
| AT-08 | PASS |07 |
| AT-09 | PASS |08 |
| AT-10 | PASS |09/26 |
| AT-11 | BLOCKED |02/24/25/26 monthly model evidenced; required seven-day wholesale coverage absent |
| AT-12 | PASS |10/11 |
| AT-13 | PASS |04/12 |
| AT-14 | PASS |12/13 |
| AT-15 | PASS |13/19/20/35 |
| AT-16 | PASS |14 |
| AT-17 | PASS |14/18 |
| AT-18 | PASS |15/16/20 |
| AT-19 | PASS |18/23 |
| AT-20 | PASS |20/21/22/23 |
| AT-21 | PASS |17/29 |
| AT-22 | PASS |30/31 |
| AT-23 | NOT_RUN |01/32; socket-blocked services verified, physical Wi-Fi/browser test not performed |
| AT-24 | PASS |01/12/32; persistent DB and isolated reset |
| AT-25 | PASS |02/33 |

## Data, model, speech and value evidence

Reproduced42 REAL wheat retail observations, Lahore, UNKNOWN grade, horizon1
calendar month, test May2023–October2026. Trained gradient boosting MAE65.1310,
RMSE68.4855PKR/kg; persistence MAE5.17595,RMSE7.40679. Candidate skill−1158.34%.
Persistence remains selected from prior validation, not test retuning.
No seven-day model, calibrated interval or nine-crop accuracy claim.

TESTED:5/5 supported fictional backend valuation tasks correct. Compute-only
median0.0002997s, max0.002111s; input/manual/audio time excluded. Manual-vs-app
time savings NOT_MEASURED. Twelve policy solves median0.00459215s,
max0.0205191s on this Windows/Intel local environment. No phone SLA claim.
SIMULATED: V1 potential difference48120PKR, V2 local wins11880,V3 local wins4880;
trade resolves5000t rice shortage, collected24M subsidizes eligible5Mkg by4.8/kg.
Subsidy affects cost, not production. No real farmer/consumer outcome measured.

`step05_voice.json`: ten adapted existing slot-level synthetic eSpeak probes,
not verbatim U01–U10 live human turns. Actual Faster-Whisper cached Base
recognition raw0/10, scripted manual corrections10/10. Dynamic waveform
generated for3501 and48120; no human intelligibility/listening claim. Audio
remains in memory. Mic permission, touch, real speaker and fluent review
remain unverified. Manual controls and explicit confirmations remain available.

## Defect log / release readiness (D05-05,08,09 consolidated)

| Defect | Severity/status | Reproducer, mitigation and evidence |
|---|---|---|
| QA-01 | P1 OPEN | Raw ASR0/10; use explicit manual correction/entry; fullvoice fails,V |
| QA-02 | P1 OPEN | Seven-day wholesale request unavailable; show dated/monthly/reference-only coverage,E |
| QA-03 | P2 OPEN | Exact cursor-relative tooltip/Escape/outside not supported by chosen safe native fallback; no fullUX04claim |
| QA-04 | P2 OPEN |360px/touch/screenreader/complete translation untested; preserve bilingual native controls |
| QA-05 | P1 FIXED | During parallel integration portals importedui before module existed; first regression101had2startupfailures. Module added; final108/108 passes. Initial log retained |
| QA-06 | P2 REPAIRED/PARTIAL | Fixedgray help legend weak under actual dark preference; inherit native text color, retest; exactpixel audit pending |
| QA-07 | P2 OPEN | Government JSON detail remains dense; cosmetic summary refinement deferred afterfreeze |

No unresolved dangerous financial/inventory write defect was observed. Full
GO is withheld due to mandatory speech/coverage and unrun accessibility tests.
Old Step02/03 dirty reports present at entry are untouched and unstaged.
No new dependency, CDN font, model, API, schema or data source introduced.

## Judging evidence (D05-10 consolidated)

Technical: real tool calls, independent HiGHS validation,108-method regression,
shared SQLite stock/fund conservation and runtime traces. Originality: combined
transaction valuation/registry/trade-subsidy workflow; no uniqueness claim.
Usefulness:5/5 backend tasks and conditional economic examples, not field
savings or human time reduction. Accessibility: local processing/manual
fallback/bilingual controls and native help; voice failure disclosed. Scale:
configurable forms, provenance/shared state; official adoption and representative
national coverage remain future. UI/UX: shared restrained tokens/help and
actual desktop observations, with explicit mobile/interaction limitations.
No published judging weights, win probability or official endorsement claimed.
