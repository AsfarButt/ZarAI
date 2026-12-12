# ZarAI Step 05 frozen candidate handoff

Release verdict: **DEGRADED GO**, not full PRD completion. Actual final full
suite108/108 methods passed; five affected theme/portal methods passed after
the final inherited-color repair. All36Q05,8UX05 and25 original PRD acceptance
requirements are individually accounted for in reports/step05_test_results.md.
Q05:33PASS,1FAIL,2NOT_RUN. UX05:3PASS,1FAIL,4NOT_RUN. Original PRD crosswalk
does not waive speech, forecasting or physical-offline requirements.

## Authorization, time, environment and freeze

Existing main repository A:\Hackathon, entry commit7b293f8. Authorized build
confirmation from the team remains in docs/kickoff.md; exact official kickoff
is unknown. Step05 entry05:17:39PKT,12December2026. Conservative hard cutoff
06:00PKT remains binding; no06:30extension assumed. The original45-minute
submission reserve had already begun before this assignment. A compressed
8–12minute QA/refinement pass was used, with feature freeze before05:29,
leaving more than31minutes before cutoff. This does not pretend the original
30-minute QA or full45-minute submission allocation remains available.

Frozen feature commits include5089cc7(evaluation),74802ff(portal help),
7b9c402(shared theme) and d3d76a4(QA/contrast repair) visible in
`git log -5 --oneline`. Final evidence/handoff commits follow; use HEAD for
the complete frozen candidate. No new feature work after this handoff;
only explicitly assigned critical/demo-blocking repairs with targeted tests.
The local annotated tag `zarai-rc-step05` identifies the complete frozen
candidate including this evidence. It is a degraded release, not full approval.
No Step06 rehearsal, public publication or Step07 submission was performed.

Python3.12.10, Windows11 build26300, Intel64 Family6 Model197; existing venv
and cached local model/data only. Canonical database remains
A:\Hackathon\data\local\fasalhaq.sqlite3, schema3 and19tables. No migrations,
new dependencies, trained model changes, source acquisitions or remote APIs.
Sources, model hashes and chronology were checked in real execution.
Preexisting modifications to reports/step02_smoke.json and several Step03
reports remain unstaged and excluded from this phase; do not overwrite them.

## Reproducibility

```powershell
cd A:\Hackathon
.\.venv\Scripts\python -m streamlit run app.py
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m scripts.evaluate_release
.\.venv\Scripts\python -m scripts.qa_voice
.\.venv\Scripts\python -m scripts.qa_e2e
```

All evaluation/transaction fixtures are disposable and seed42. Existing
isolated reset forks a fresh fictional scenario, never deletes source/history.
`scripts.qa_e2e` denies socket.socket.connect while running actual local
farmer and government master-tool workflows, reinitializes the same temporary
SQLite file and verifies persisted inventory, then exports actual reports.
Physical Wi-Fi/browser disconnection remains untested to protect submission
connectivity. Installation and source acquisition still require documented
initial access; local cached runtime does not imply live current prices.

## Actual evidence and deliverables

W01 inspected the live repository, clock, prior handoffs and desktop baseline.
W02 reran deterministic integrity tests; W03 reproduced model/policy/value
evaluation and synthetic speech while shared UI owners refined existing
controls. W04 executed network-denied local E2E and actual desktop inspection.
W05 retested integrated portals and repaired theme-dependent help text color.
W06 froze the genuine candidate and consolidated the full status/defect ledger.
These packages overlapped within the compressed window; no nominal30-minute
completion or human testing time is invented.

| ID | Actual artifact |
|---|---|
| D05-01 | reports/step05_test_results.md:36Q05/8UX05/25PRD crosswalk and actual statuses |
| D05-02 | Existing unittest runner; tests/test_step05_evaluation.py,tests/test_step05_ui.py; reports/step05_regression.txt final108pass; step05_baseline_regression.txt initialintegrationfailure |
| D05-03 | reports/model_evaluation.csv,step05_evaluation.json:verified42-real-observation holdout reproduction |
| D05-04 | reports/farmer_value_benchmark.csv:V1–V5 actual backend correctness/compute timings, no human time-savings claim |
| D05-05 | Voice/accessibility section in reports/step05_test_results.md, raw reports/step05_voice.json and actual visual inspection notes |
| D05-06 | reports/policy_evaluation.csv:12actual validated solves, source hashes, budgets and same-input baselines |
| D05-07 | reports/e2e_evidence/e2e_results.json plus zarai_certificate.html,zarai_valuation.html,zarai_receipt.html,zarai_policy.html,zarai_policy.csv |
| D05-08 | Defect log section consolidated in reports/step05_test_results.md |
| D05-09 | Release readiness section consolidated in reports/step05_test_results.md and this freeze record |
| D05-10 | Six judging criteria/allowed claims section in reports/step05_test_results.md |
| D05-11 | This handoff, frozen Git history and exact reproduction commands |

These are substantive consolidated deliverables, not eleven empty shell files.
Actual full logs and initial failure evidence remain preserved. Parallel
portal imports temporarily preceded the ui module, causing two startup test
failures in the first101-method run; dependency integration restored startup,
then all108methods passed. No accounting assertion was weakened.

## Verified outcomes and presentation boundaries

TESTED SOFTWARE:5/5 fictional backend valuations correct, including local
wins,65k transport,tie and unavailable alternative. V1:372000 local,
420120 mandi,48120 difference,3501/maund reference. Domestic1200kg sale
leaves3600 farmer/1200 buyer and4800 cohort. Replay,oversale,correction,
stale confirmation,rollback and concurrency checks pass. Compute median
0.0002997s excludes human input/audio; human/manual time savings unmeasured.

TESTED REAL DATA:42monthly wheat retail holdout observations, May2023–Oct2026,
training136/validation41/test42, artifact/data/split checksums verified, no
retraining or test tuning. Gradient boosting MAE65.1310/RMSE68.4855PKR/kg
versus persistence5.17595/7.40679; candidate skill−1158.34%. Persistence remains
selected. No daily seven-day wholesale forecast or calibrated interval exists.

TESTED SYNTHETIC POLICY:12/12 fresh independently valid plans. Canonical
10000t maize export/5000t rice import,850M gross/150M profit/30M public,
120M private/24M fund/6M unallocated. Full600M import principal independently
financed;5Mkg eligible only after arrival;4.8/kg support,115.2 effective landed.
Final delivery paid24M with0outstanding/cash. Partial delivery/cancellation
oracles and adverse finance/FX/floor/cap cases pass. Median solve0.00459215s,
max0.0205191s, local fixture timings. Baselines separate trade's shortage
reduction from subsidy's conditional cost reduction. Retail135/131.4/130.2
at0/75/100%pass-through are hypothetical, not observed market outcomes.

SPEECH LIMITATION:Fresh ten adapted synthetic slot probes raw0/10 recognized
fields, scripted correction confirmation10/10. Dynamic WAV generated for
3501/maund and48120 difference, with no independent listening/intelligibility
verification. No human microphone sample, mic-denial, fluent review or touch
test. Manual controls remain usable; never present corrections as ASR accuracy.

## Visual refinement and incomplete UX

Shared ui/theme.py and .streamlit/config.toml define muted green/neutral
tokens, local SegoeUI/Arabic fallbacks, responsive heading sizes, visible
focus and reduced-motion behavior. Native help covers30farmer/39government
controls; six key questions additionally have reusable8pxred markers,
anchored hover/focus help and native details keyboard/tap controls.
Labels,keys,values,scenario state,validation and service calls are preserved.
Actual AppTest verified both portals, solve/approve/stale-scenario behavior,
and acreage4 surviving English selection. Language remains bilingual, not a
complete translation. Source/units/simulation warnings stay inline.

Actual Chrome desktop baseline/revised screenshots were inspected through
computer-use (displayed in the session; no invented screenshot filenames).
Revised farmer heading and help tooltip were visible; click opened concise
English+Urdu help,Space closed it without data changes. Government rendering
and scope/cash labels were inspected. Existing browser retained dark-theme
preference; light defaults need new server/reload or Light selection. Fixed
help text gray was changed to inherit native color after that observation.
This minor repair passed component and portal tests; full visual contrast
needs further inspection. Native dark JSON detail panels are still dense.

Exact cursor-following positioning,Escape/outside dismissal,360px viewport,
touch,screen-reader and comprehensive keyboard/Urdu readability testing are
not complete. UX05-04 remains FAIL despite useful anchored fallback.
No actual modern-phone performance or certified accessibility claim.

## Remaining priorities, owners and safe fallback

No observed unresolved P0financial/inventory/privacy failure. P1:poor ASR and
absent seven-day wholesale model remain visible; manual entry and dated
reference/monthly persistence are safe fallbacks, not feature completion.
P2:exact help behavior,mobile/fulltranslation/dark contrast/dense details
remain documented. Technical lead owns final release decision; no human
reviewer availability was assumed or invented.

If assigned Step06, rehearse the known-good manual-input path and adverse
finance case, verify target machine theme and audio, and change only demo-
blocking defects with retests. Step07 still needs public permitted GitHub,
truthful description/station card/credits,two-minute backup video and actual
Devpost confirmation. None is represented as already completed here.
Do not let late optional UI/model work consume the remaining cutoff margin.
