# Step 02 implementation handoff

The release verdict is **DEGRADED GO**. The farmer registry, review,
valuation and inventory services work, with the remaining voice quality
requirements recorded as failed acceptance cases. A real monthly retail
forecast candidate was trained and evaluated. Persistence won validation.

Work began at 04:26:36 PKT on 12 December 2026, from clean commit
`671fb76622d5a7a2ed76372193baf040235cb65a` on `main` in `A:\Hackathon`.
The team's prior authorization and 06:00 PKT hard cutoff apply. The exact
official kickoff remains undocumented. The final evidence time and Git
commit are recorded by the release log. The 05:15 PKT submission allocation
remains reserved. The phase used the roadmap's parallel lanes with isolated
market, voice and CropTrace file owners and one integration owner.

## Work packages and artifacts

W01 verified all Step 01 artifacts, current database and 18 passing foundation
checks. W02–W05 implemented and exercised registration, review, market
inference, valuation and atomic inventory updates. W06 supplied the runnable
Streamlit farmer screen and isolated command-line workflow. W07 ran the
acceptance suite and documented the remaining requirements.

| Artifact | Status | Actual paths |
|---|---|---|
| S02-D01 | DELIVERED | `README.md`, existing requirements, genuine local commits |
| S02-D02 | DELIVERED | `services/croptrace.py`, `storage/migrations/002_farmer.sql` |
| S02-D03 | DELIVERED with monthly retail coverage | `models/market.py`, `scripts/train_market.py` |
| S02-D04 | DELIVERED | `reports/step02_model_metrics.json`, `data/local/models/`, SQLite `model_registry` |
| S02-D05 | DELIVERED | `services/valuation.py`, `services/farmer_reports.py` |
| S02-D06 | DELIVERED | `services/croptrace.py`, shared SQLite sales, movements and audit |
| S02-D07 | PARTIAL | `core/voice.py`, `reports/step02_voice.json`. ASR executes but raw field recovery failed the synthetic benchmark. Human capture and listening remain unverified. |
| S02-D08 | DELIVERED with bounded deterministic workflows | `agents/farmer.py` exposes FarmerAgent, VerificationAgent and MarketAgent |
| S02-D09 | DELIVERED | `portals/farmer.py`, `scripts/farmer_smoke.py` |
| S02-D10 | DELIVERED | `tests/test_step02_*.py`, `reports/step02_test_results.md`, `reports/step02_unittest.log` |
| S02-D11 | DELIVERED | This handoff, plus the model and voice evidence |

## Shared database and APIs

The canonical database remains `data/local/fasalhaq.sqlite3`. Schema v2
adds `crop_lots.lot_version` and append-only stock, sale and verification
triggers. Existing references and table names persist. Initialization
migrates v1 in place. The foundation persistence test now checks the current
schema version while retaining all its idempotency and integrity assertions.

`services.croptrace` uses the existing shared `ToolResult` envelope and
structured dictionaries. Functions accept `db=` for isolated tests.

- `estimate_crop_yield(crop_id, district_id, season, acres, as_of)` returns a
  dated district reference and its source, period and availability warning.
  Fiscal-year aggregates have unspecified season. Missing compatible
  references return unsupported. The nonnullable legacy estimate column
  stores zero when unavailable, with a null reference and review flag.
- `register_lot(scenario_id, lot_id, farmer_id, crop_id, district_id, season,
  period, acreage, actual_kg=None, confirmed=False)` requires confirmed
  material fields, uses all nine categories and creates pending review.
  Exact replay is idempotent. Similar registrations and assumed yield-ratio
  limits flag review. Confirmed actual zero stays distinct from unknown.
- `review_lot(..., approved, reason, expected_version, confirmed=False,
  resolve_flags=False)` requires explicit simulated officer confirmation.
  Flagged approvals need explicit resolution. `certificate` returns the
  mandatory simulation label and printable HTML.
- `correct_harvest(..., actual_kg, reason, expected_version, confirmed=False)`
  appends only the physical delta and reopens review. It refuses correction
  below stock already transferred.
- `record_sale(..., sale_id, quantity_kg, price_pkr_per_kg, buyer_category,
  expected_version, confirmation_id, confirmed=False, terms=None)` requires
  approved actual stock. It locks writes, checks current version and stock,
  and atomically inserts sale, movement and audit. Exact replay returns the
  receipt. Changed replay payloads, oversale and stale versions are blocked.
  FarmerAgent binds confirmation to a SHA-256 of the current sale payload.
- `reverse_sale(scenario_id, sale_id, reversal_id, reason, expected_version,
  confirmed=False)` checks downstream stock and appends one linked reversal.
- `aggregate_inventory(scenario_id, approved_only=False)` returns rows with
  confirmed, estimated, farm-held and market-held kg and corresponding tonnes.
  The aliases `registered_production_by_crop`, `estimated_production_by_crop`,
  `farm_held_stock` and `market_held_stock` return the same complete envelope.
  The read scope is explicitly registered cohort. Domestic sales preserve
  confirmed production. Step 03 must choose its annual basis separately.

`compare_sale_options` in `services.valuation` accepts typed `Offer` objects
and returns each expense, net, feasible ranking and conditional counteroffer.
Unknown material costs return needs-input. Incompatible forms, grades,
dates, quantities, access or payment timing exclude an alternative.
Quality deductions precede the explicitly declared commission base.
The independent validator recomputes expense totals from the raw inputs.
Changed offers produce a new input digest. `save_valuation` requires the
confirmed digest and current lot version. All monetary calculations use
Decimal and settlement uses the existing minor-unit convention.

The actual canonical call produced local net 372000, mandi net 420120,
additional proceeds 48120, and the conditional reference 3501 PKR/maund.
Transport 65000 made the local offer better by 4880. With local 1% commission
and 1000 fixed costs, the conditional gross reference rounded to 3544.78.
These are fictional fixture outcomes.

## Real market intelligence

The model uses the existing WFP Lahore wheat grain monthly retail series
`SERIES_3b4c5892c69e85b968b429ab`. There are 136 usable training examples
(2008-08 to 2019-11), 41 validation examples (2019-12 to 2023-04), and
42 untouched test examples (2023-05 to 2026-10). Calendar lags and rolling
windows use values known at each origin. Publication timing remains an
explicit source limitation.

| Algorithm | Validation MAE | Test MAE | Test RMSE |
|---|---:|---:|---:|
| Gradient Boosting | 30.3111 | 65.1310 | 68.4855 |
| Persistence, selected | 4.1034 | 5.1760 | 7.4068 |
| Seasonal naive | 17.1785 | 33.1229 | 35.7315 |

Errors are PKR/kg. No prediction interval was evaluated. The trusted locally
trained artifact and full provenance are registered in SQLite and
`reports/step02_model_metrics.json`. Retraining reproduces the artifact hash.
`get_market_prices` matches form, grade, market and price basis with period
end on or before as-of and explicit freshness. `forecast_market_price`
supports the registered one-month retail horizon. Seven-day and wholesale
forecasts remain unsupported because the available wholesale history is
sparse. The artifact directory is excluded from Git.

## Voice and accessibility

`core.voice` implements local Base ASR with Tiny fallback, in-memory dynamic eSpeak NG Urdu
synthesis, conservative slot parsing, two-attempt correction fallback and
transient explicit confirmation. Editing a slot clears its old confirmation.
The UI has voice capture, transcript correction, spoken-result audio and
manual controls. Confirmation keys change with material inputs.

The 10 event-scripted synthetic utterances had **0/10 raw ASR field matches**
on both Tiny and a bounded recovery attempt with multilingual Base.
All 10 scripted manual corrections were parsed and explicitly confirmed.
This measures correction mechanics. Dynamic report audio was generated
locally. Human speech, live microphone capture, listening intelligibility
and numeric pronunciation remain unverified. T18 and T19 are recorded as
failed full acceptance requirements. Use assisted entry for the demo.
The existing MIT Whisper model and separately installed eSpeak NG credits
remain in README. No visitor recording or model weights enter Git.
The Base model is pinned to revision
`ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`. Acquire it with
`python -m core.voice --fetch-base`. Its 145,217,532-byte weights and the
other three required assets passed SHA-256 verification. Both benchmark
reports remain under `reports/step02_voice*.json`.

## Reproduction and next assignment

From `A:\Hackathon` with the existing venv and Step 01 data run

```powershell
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.train_market
.\.venv\Scripts\python -m scripts.farmer_smoke
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m streamlit run portals/farmer.py
```

The smoke runner creates and removes an isolated temporary database. Its
`S02_SMOKE` scenario completes registration, review, confirmed valuation,
2000 kg sale, replay and reversal. It writes evidence JSON, and keeps audio
in memory. The Streamlit app uses the shared local database and supports
creating a fresh isolated farmer scenario through the interface.

Step 03 can consume `aggregate_inventory` and existing policy snapshots
without creating a second registry. Its annual basis must remain explicit.
Step 04 can import the farmer services, reports, market functions and voice
state. Full spoken-input acceptance and a suitable permitted daily wholesale
forecast series remain open. The existing model registry and schema v2
should be reused. Optional yield regression, Isolation Forest, extra model
comparators and measured manual-versus-app time savings were deferred.
