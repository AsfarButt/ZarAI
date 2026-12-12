# ZarAI Step 06 stabilization and release readiness

Verdict: **DEGRADED GO**. Recovery commit8edf8ab5f8e77779c17fddeca6fddd5636bad0d2
and annotated tagzarai-rc-step05 were verified and preserved. Entry05:39:59PKT,
12December2026; conservative cutoff06:00. A compressed stabilization window
was used to retain submission time. No Step07 publication or submission.

## Actual acceptance ledger

Final regression: **109 tests passed, zero failures/errors**, exit0.
R=step06_regression.log(final), I=step06_initial_regression.log(baseline),
A=step06_audit.json, V=step06_voice.json, C=step06_confirmation_before.json,
E=step06/rehearsal.json and step06/e2e/*.
Fixture/model/schema conventions are unchanged from Step05: seed42, schema3,
19tables, real monthly wheat sources, fictional farm/policy transactions.

| ID | Status | Expected and observed / evidence |
|---|---|---|
| S06-01 | PASS | Correct repo/main/HEAD,tag target and cutoff resolved; dirty prior reports preserved,A |
| S06-02 | PASS | FailedQ05-27;unrunQ05-28/36. FailedUX05-04;unrunUX05-02/03/05/08 found in actual ledger |
| S06-03 | PASS | compileall owned roots0,pip check0;fresh local server and restart health200/200;both portal AppTests,E/R/A |
| S06-04 | PASS | Reproduced quantity-edit confirmation defect and repaired with bound checkbox;targeted regression passes,C/R |
| S06-05 | NOT_RUN | Critical automated gates rerun;actual microphone-denial portion ofQ05-28 stillunperformed;safe manual/no-unconfirmed-write gates tested |
| S06-06 | PASS | Two original synthetic samples:custom/directdecode identical wrong transcript;correct-text parser2/2. No proven decoder/parser defect,A |
| S06-07 | PASS | Same unchanged ten synthetic slot probes actually rerun:0/10raw,10/10scripted corrected,V. Improvement objective unmet,Q05-27 remainsFAIL |
| S06-08 | NOT_RUN | Ambiguous/empty audio,cancel and confirmation tests rerun;real browser microphone permission denial notperformed |
| S06-09 | FAIL | Supported anchored/native help retained;cursor-following/Escape/outside/fulltouch requirement stillincomplete;priorUXledger preserved |
| S06-10 | PASS | Initial108methods passed;final suite includes one new correction regression,actual result inR |
| S06-11 | PASS | Final5/5 V1–V5 exact valuations/decisions correct,E |
| S06-12 | PASS |3600farmer/1200buyer/4800cohort and replay/rollback/approval/isolation rerun,R/E |
| S06-13 | PASS |12/12 actual policy plans independentlyvalid,finance/reserve/FX/floor/cap gates rerun,R/E |
| S06-14 | PASS | Full actual simulated receipts/arrival/allocation/delivery;24Mpaid,0outstanding;partial19.2M/9.6M/9.6M oracle rerun,R/E |
| S06-15 | PASS | Monthly persistence retained;model/source/leakage/unsupported horizon tests rerun,R;no daily ML claim |
| S06-16 | PASS | Actual AppTest farmer valuation and government fresh-scenario solver;full domain lifecycle and four new report types,E |
| S06-17 | PASS | Fresh temporary server start/restart200/200,SQLite persistence/reset tests and socket-blocked services,E/R. Physical Wi-Fi off untested |
| S06-18 | PASS | Release privacy/credits/secret tests rerun,R;no personal audio/model binaries/data-rights changes |
| S06-19 | NOT_RUN | Automated UI+domain rehearsal executed in3.669447s,E;human narrated120-second/video/mic rehearsal notperformed |
| S06-20 | PASS | Genuine repair/evidence commits and new release tag,unchangedStep05recoverypoint;handoff docs/step06_handoff.md |

Totals:16PASS,1FAIL,3NOT_RUN. Execution of the benchmark is a passed
measurement(S06-07), not success of speech recognition. No full GO claim.
All36Q05,8UX05 and25PRD statuses are individually carried forward in
step06_previous_checks.md, distinguishing final automated reruns from
previous visual observations and still-unrun human/device checks. Q05 remains
33PASS/1FAIL/2NOT_RUN;UX05 remains3PASS/1FAIL/4NOT_RUN.

## Defect log (D06-02 consolidated)

STAB-01 / P1 FIXED:Corrected kilograms used the prior officer-review checkbox,
whose key omitted correction mass. Actual AppTest before patch:checkedTrue
remainedTrue after correction changed to5000kg;no write executed,C. Added a
separate correction checkbox bound to scenario,lot,lotversion,quantity,reason.
Now quantity edits clear confirmation. The same callback reran after rejection,
erasing its actionable warning;rerun now happens only after success. New
test_step06_stability verifies stale confirmation clears and warning remains.
Files:portals/farmer.py,tests/test_step06_stability.py.

STAB-02 / P1 OPEN:Poor raw synthetic Urdu recognition. Cached pinned Base
model,languageur,transcribe,beam5,temp0 produce incorrect transcripts under
both custom16kPCM and direct decoder for two probes. Synthesized original
samples were22050Hz,mono,0.44/0.66s. Correct source-text parser2/2,full scripted
confirmation10/10. Failure is at synthetic-audio/ASR boundary;short eSpeak
acoustics is an unconfirmed contributor. No safe proven runtime patch found;
do not fuzzy-map wrong transcripts to benchmark answers. Manual confirmation
remains mandatory;no model/download/selection change.

STAB-03 / P2 OPEN:Exact cursor-relative help/Escape/outside behavior remains
unsupported by current safe HTMLdetails/native help. Touch,screenreader,
360px/fullkeyboard and actualmicdenial notexecuted. Prior evidence remains
qualified;no additional screenshot or compliance claim.

No additional syntax,missingimport,dependency,SQL-integrity,stock/cash
invariant failure was observed within the bounded audit. This does not assert
the entire codebase is bug-free. First PowerShell tag revision expression was
unquoted and parsed incorrectly;quoted revision was verified correctly without
any mutation. Static checks excluded .venv/model/thirdparty directories.

## Speech and accessibility (D06-03 consolidated)

Baseline0/10raw;finalsame-input0/10raw;manual scripted10/10. Full benchmark
outputs include actual modelhash/revision,transcripts/slot results andlatency,V.
No visitor/raw personal audio stored. Waveform generation for3501and48120
does not verify intelligibility. Existing manual controls,labelunits and
numeric confirmation work. No human speech or microphone permission claim.
No timing/model result or denominator was changed to make speech appear fixed.

## Release readiness (D06-07 consolidated)

Safe core flow remains usable;no observed unresolved dangerous financial,
inventory,privacy or confirmation path afterrepair. RemainsDEGRADED GO due to
speech,seven-day forecast coverage and unrun UX/device requirements. Persistence
selection is unchanged. Current real-data evidence and poor candidate vs naive
metrics remain intact;no field income,national stock,government adoption or
consumer price benefit claimed. Socket-blocked local runtime is not a physical
Wi-Fi/browser-offline or clean-install test. No submission was performed.
