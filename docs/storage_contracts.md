# Step 01 storage and service boundary

The shared database is `data/local/fasalhaq.sqlite3`. Open it through
`storage.database.connect` for foreign keys, recursive immutability
triggers and explicit transactions. Read-only queries can use
`connect(path, readonly=True)`. [The initial migration](../storage/migrations/001_initial.sql)
creates 19 strict application tables and sets `PRAGMA user_version = 1`
through [the migration driver](../storage/database.py).

## Core joins and storage units

| Tables | Integration contract |
|---|---|
| `sources`, `crops` | Reference metadata and configured form keys. Slots and lookups use `crop_id` as a commodity form ID. |
| `yield_references` | `crop_id`, `district_id`, fiscal `period`, and `source_id`. Source area and production units and derived kg/acre are retained. `reference_id` is stable and supports evidence links. |
| `market_prices` | `crop_id`, `market_id`, `grade`, `quote_type`, `frequency`, `period_end`, and `source_id`. Exact decimal `price_pkr_per_kg` and the source price and unit are retained. Each homogeneous series has one observation per period. |
| `scenarios`, `annual_balances` | Use scenario ID/version and one 12-month period and basis. Annual rows are keyed by scenario and commodity form. Starting stock, production, arrived imports, executed exports and separate losses are separate tonnes fields. |
| `farmers_demo`, `crop_lots`, `verification_events` | Anonymous farmer and lot IDs scoped to a scenario. Estimates and nullable confirmed actual are separate. Simulated officer action is explicit. A reference ID can only link to the same form. |
| `inventory_movements`, `sales` | Positive kg, scoped idempotency and confirmation keys. A sale references the exact lot, amount and domestic inventory transfer in the same scenario. |
| `valuations`, `model_registry` | Reserved Step 02 records. Valuations link to scenario version and a lot with structured evidence. The registry is empty pending an actual training run. |
| `trade_offers`, `policy_plans`, `trade_events` | Offer form must exist in the same annual snapshot. Plan/version, offer/direction and realized stages have distinct records. |
| `fund_ledger`, `distribution_events` | Collections refer to a collected-contribution trade event. Distribution refers to an arrived-import trade event. Record exact PKR cents and unique event keys. |
| `audit_events` | Source normalization and scenario reset evidence with actor role and version. Payloads contain operating evidence only. |

Financial settlement is in integer PKR minor units (100/PKR), with one
half-even rounding at settlement. Explicit foreign budget amounts are in
integer USD cents. Exact unit prices and rates are canonical `TEXT` read with
`Decimal`. Reported and derived yield decimals also remain lossless as text.
Physical transaction masses use SQLite `REAL` with finite range checks.
The proposed later solver tolerance is 1e-6 tonnes. Calendar dates are ISO
YYYY-MM-DD. Scenario and event times use UTC ISO timestamps. Source timestamps
preserve their stated offset.

Reference rows are immutable. A changed reference edition needs a new stable
source identity and, when replacing the fixed seed, a fresh database or
migration. Replaying a conflicting row is an error and rolls back its import.
Scenario reset creates a new fictional scenario ID. For a policy snapshot, it
copies the starting annual inputs and offers. For a farmer registry, the new
cohort starts empty.

## Step 02 integration

[core/contracts.py](../core/contracts.py) defines typed request and response
shapes. Returning a `ToolResult` requires a status and input version. Attach a
scenario version for scoped actions and preserve all source identifiers,
assumptions and warnings. Use the [unit conversions](../core/units.py) and
[form validation](../core/catalog.py).

- For district yield lookup, prefer a dated matching form and district.
  Communicate that the stored PBS reference aggregates a fiscal year.
  Step 02 owns the user-facing lookup, correction and review workflow.
- Use the [split plan](../data/manifests/split_plan.json). Retail and wholesale
  quotes stay distinct even where the city label matches. Eight monthly retail
  candidates have sufficient screening history. Match grade, basis, timing,
  quantity and availability before comparing farm-gate and mandi options.
  Unsupported comparisons return a typed status.
- The Step 02 sale service must revalidate current lot approval, confirmed
  actual harvest, stock, input version and explicit confirmation in one
  atomic operation. The event ID protects retries. Step 01 provides verified
  fictional seed state and the persistence contract.
- Step 03 owns the independent constrained optimizer and the cash accounting
  and distribution validators. Policy examples supply staged fictional inputs
  and an independent oracle. Use the existing fields for separate budgets,
  reserves, collection, commitments and deliveries.

Proposals and reads confer no write authority. Local reports consume validated
results with provenance.
