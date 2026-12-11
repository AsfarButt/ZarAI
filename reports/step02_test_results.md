# Step 02 acceptance results

The software regression suite ran 49 tests successfully, including all
18 foundation tests. The roadmap acceptance matrix has **25 PASS, 2 FAIL,
0 NOT RUN** across its 27 cases. T18 and T19 remain failed full voice
requirements because the measured input recognition failed and human
playback verification is absent.

The tests use isolated SQLite files. The Streamlit AppTest additionally
created its own fictional scenario through the reset service and exercised
registration, explicit review, confirmed costs and a 2000 kg sale through
the actual interface. It left 2800 kg farmer stock and 2000 kg buyer stock.
That scenario remains in the local database as auditable fictional evidence.

- [Regression output](step02_unittest.log)
- [Command-line workflow](step02_smoke.json)
- [Actual interface action evidence](step02_ui.json)
- [Model metrics and splits](step02_model_metrics.json)
- [Market edge cases](step02_model_smoke.json)
- [Measured voice failures and recovery](step02_voice.json)

| Case | Independent expected behavior | Actual observation and evidence | Status |
|---|---|---|---|
| S02-T01 | Nine categories register with distinct forms | All nine registered through shared CropTrace service. Unsupported yields remain flagged. CropTrace tests. | PASS |
| S02-T02 | Units normalize independently | 1 ha = 2.47105 acres, 120 maunds = 4800 kg, 3100/maund = 77.5/kg. Integration test. | PASS |
| S02-T03 | Invalid input refuses writes | Negative and NaN acreage rejected with zero lot writes; unknown bag weights require clarification. Integration and voice tests. | PASS |
| S02-T04 | Estimate and actual remain separate | Independent 3×1500 fixture remains 4500. Real sourced UI estimate was 4597.023800121537, actual 4800. Valuation uses actual 4800. Integration and foundation oracle tests. | PASS |
| S02-T05 | Actual zero and unknown differ | Zero was preserved. Both zero-stock and unknown-harvest sales were blocked. CropTrace test. | PASS |
| S02-T06 | Implausible harvest requires review | Million-kg declaration flagged; sale and unresolved approval blocked. CropTrace test. | PASS |
| S02-T07 | Duplicate ID and similar record | Exact registration replay verified; conflicting replay blocked. Similar record independently flagged. CropTrace test. | PASS |
| S02-T08 | Rejected lot can be corrected | Rejection blocked sale. Correction preserved review history and resubmission. CropTrace test. | PASS |
| S02-T09 | Explicit review and certificate label | Missing confirmation blocked. Successful officer review saved role/reason/time and the mandatory non-official simulation label. | PASS |
| S02-T10 | As-of and comparable form | Lookup returned dated wheat, excluded future observations and paddy mismatch, with stale metadata. Market and integration checks. | PASS |
| S02-T11 | Real trained candidate and baseline | Real WFP monthly wheat candidate trained on 136 examples, validated on 41, tested on 42. Persistence selected by validation MAE. Actual metrics in model report. | PASS |
| S02-T12 | Past-only inference and supported horizon | Future-target mutation left origin features unchanged. Only the declared one-month retail horizon is supported. A request for seven days was refused. Seven-day wholesale coverage remains an unmet project requirement. | PASS |
| S02-T13 | Unsupported model refuses | Unknown/paddy series and unsupported horizons returned unsupported. Stale current-month history returned needs-input. | PASS |
| S02-T14 | Canonical net, delta and reference | Service computed 420120 net, 48120 incremental and 3501/maund reference using Decimal. | PASS |
| S02-T15 | High freight reverses choice | 65000 transport gave 367120 mandi net and −4880 relative to local. | PASS |
| S02-T16 | Counteroffer includes local charges | 1% local commission and 1000 fixed cost gave 3544.78/maund after display rounding. | PASS |
| S02-T17 | Missing cost, access or zero mass | Missing cost returned needs-input. Unavailable transport excluded mandi. Zero comparable quantity returned needs-input. | PASS |
| S02-T18 | Successful local spoken input, confirmation and field recovery | Actual ASR ran on 10 synthetic Urdu samples. Raw field exact matches were 0/10. Scripted manual corrections confirmed 10/10. Human microphone input remains untested. | FAIL |
| S02-T19 | Correct dynamic audible Urdu result | Dynamic waveform generated from calculated amounts. Human playback, intelligibility and numeric pronunciation were unverified. | FAIL |
| S02-T20 | Partial domestic ownership transfer | 4800 kg production, sale 2000, farm2800, buyer2000. Both service and UI paths exercised. | PASS |
| S02-T21 | Replay, oversale, concurrent write and rollback | Exact replay created no second movement. Conflicting replay, oversale, injected failure and two concurrent writers preserved stock and atomic state. | PASS |
| S02-T22 | Reversal restores once | Linked reversal restored farmer4800/buyer0. Repetition had no second effect. History stayed append-only. | PASS |
| S02-T23 | Harvest correction changes only delta | 4800→5000 appended200 and reopened review. Correction below transferred stock blocked. | PASS |
| S02-T24 | Changed inputs invalidate confirmation | Changed costs changed valuation digest and preferred option. Altered sale price with old digest blocked before a DB call. Tampered valuation arithmetic failed independent validation. | PASS |
| S02-T25 | Report matches source and results | Printable certificate and valuation data retain dates, units, simulation labels, source IDs and actual calculated amounts. Integrated report checks passed. | PASS |
| S02-T26 | Cached restart and isolated reset | SQLite reopened with persistent records. Reset created new fictional scope while preserving existing source and other scenario state. | PASS |
| S02-T27 | Privacy, credits and audit | Existing foundation scan and audit checks passed with the new files. Audio is processed in memory, model artifacts remain local and certificate explicitly disclaims official status. | PASS |

The one-month horizon adaptation follows the inherited observed monthly
retail data. It provides no evidence of a seven-day wholesale forecast.
The voice benchmark's synthetic input and scripted correction do not
measure human speech recognition or general farmer usability.

## Failure and retest record

The first integrated regression found the foundation test's hardcoded
schema-v1 expectation after the v2 migration. It now checks the current
supported schema version, while preserving all restart, replay, FK and
integrity checks. The repaired complete suite passed.

The first voice parser test missed an explicit alternative-district phrase.
The parser now returns clarification for alternatives and passed the
seven voice regression tests. The ASR quality failure persisted and is
retained in the final acceptance matrix.

A bounded recovery downloaded and verified multilingual Base with CPU int8
inference. The same ten synthetic examples still had zero raw field
matches. Both Tiny and Base benchmark evidence are retained. Assisted
correction remains the operating fallback.

The UI startup, source lookup action and complete registration-to-sale
path ran through Streamlit AppTest with zero application exceptions.
Human microphone and playback tests remain required for voice release.

## Reproduce the checks

```powershell
.\.venv\Scripts\python -m scripts.train_market
.\.venv\Scripts\python -m scripts.farmer_smoke
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m tests.test_step02_voice
```
