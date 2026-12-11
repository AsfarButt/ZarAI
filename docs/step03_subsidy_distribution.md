# Step 03 subsidy and distribution integration

Implemented in `services/subsidy.py` and `services/distribution.py`; migration 003 is required. All allocations, deliveries, recipients and retail estimates are fictional SIMULATED records.

`allocate_subsidy(eligible_lots, available_pkr)` is pure and returns a proposal dictionary. Each lot supplies `lot_id`, `crop_id`, `quantity_kg`, `landed_pkr_per_kg`, `ceiling_pkr_per_kg`; optional `target_pkr_per_kg`, ascending integer `priority`, `distribution_cap_kg`, `policy_cap_kg`. Spending is proportionate to useful support in each priority tier, rounded down to cents. Fractional-cent unspent cash remains available. This is a transparent allocation policy, not a learned welfare model.

`modeled_retail(landed_pkr_per_kg, subsidy_pkr_per_kg, distribution_pkr_per_kg, margin_pkr_per_kg, pass_through)` returns hypothetical baseline and supported retail costs. Pass-through must be explicitly supplied in [0,1]. No actual retail outcome is inferred.

Writes return ToolResult and require `confirmed=True`; all accept keyword `db`:

- `confirm_subsidy_allocation(scenario_id, plan_id, arrival_event_id, allocation_id, quantity_kg, subsidy_pkr_per_kg, channel, district_id, *, confirmed=False, db=DEFAULT_DB)`
- `record_distribution(scenario_id, allocation_id, event_id, quantity_kg, *, confirmed=False, db=DEFAULT_DB)`
- `cancel_allocation(scenario_id, allocation_id, event_id, *, confirmed=False, db=DEFAULT_DB)`
- `reconcile_distribution(scenario_id, *, db=DEFAULT_DB)` is read-only and returns arrived lots, enriched allocations and fund balances.

Explicit policy ceiling must exist in scenario policy settings (`support_cap_pkr_kg` or `subsidy_ceiling_pkr_kg`), or `allow_landed_cost_ceiling=true`. Optional `target_effective_pkr_kg` limits useful support; optional scenario `distribution_cap_kg` bounds cumulative delivered-plus-reserved mass. Channel and district are broad fictional labels, with no visitor PII.

Every write uses BEGIN IMMEDIATE. Confirmed arrival invoices establish landed unit costs. Allocation reserves stock and integer PKR cents; delivery pays fixed approved per-kg support. Cumulative payment rounds half-even to cents, and final delivery settles the approved commitment exactly. Cancellation releases only unpaid, undelivered remainder. Exact replay returns original receipt; changed payload is blocked. Immutable audit and ledger retain each transition. No completed delivery reversal is exposed: it requires a future audited downstream recovery workflow.

Independent pre/post write checks compare allocation commitments/payments/releases with fiscal ledger totals and enforce physical mass bounds. A mismatch blocks new spending. Distribution ownership transfer never rewrites annual production or deducts annual domestic use.

Reproduce: `.venv/Scripts/python.exe -m unittest tests.test_step03_distribution -v`.

Observed: 11 methods passed on real isolated SQLite databases, using actual P01 optimized/approved trade, export/collection and import/order/payment/arrival service transitions. Evidence: `reports/step03_distribution_tests.txt`. Tests cover original G03-21–28 and G03-30, with pending collection/arrival safeguards relevant to G03-19/20. The exact P11 pending case is covered by execution lane tests. Canonical lifecycle: 24M cash; reserve3Mkg at4.8; deliver1Mkg; cash19.2M, outstanding9.6M, available9.6M; cancel2Mkg; available19.2M; allocate/deliver4Mkg; finalcash0 and remainingstock0. No actual consumer outcomes were measured.

Step 04 must use these services rather than frontend financial calculations, preserve confirmation gates, display `ToolResult.errors`, label estimates and SIMULATED data, and keep projected fund receipts separate from available cash.
