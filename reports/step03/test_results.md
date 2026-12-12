# Step 03 actual acceptance evidence

Executed 45 test methods: 45 passed, 0 failed, 0 errors.
Acceptance cases may link to several independently executed methods. Simulation fixture results are not real-world outcomes.

| Acceptance case | Status | Executed evidence methods |
|---|---|---|
| G03-01 | PASS | test_G03_01_registry_domestic_sale_conserves_annual_production |
| G03-02 | PASS | test_G03_02_correction_once_and_estimates_separate |
| G03-03 | PASS | test_G03_03_04_scope_and_canonical_balance |
| G03-04 | PASS | test_G03_03_04_scope_and_canonical_balance |
| G03-05 | PASS | test_G03_05_invalid_raw_inputs |
| G03-06 | PASS | test_G03_06_canonical_and_no_mutation |
| G03-07 | PASS | test_G03_07_no_surplus |
| G03-08 | PASS | test_G03_08_loss_making_export |
| G03-09 | PASS | test_G03_09_farmer_floor |
| G03-10 | PASS | test_G03_10_full_import_finance |
| G03-11 | PASS | test_G03_11_separate_fx |
| G03-12 | PASS | test_G03_12_supplier_cap |
| G03-13 | PASS | test_G03_13_restrictions_and_shared_cap |
| G03-14 | PASS | test_G03_14_demand_loss_shocks_and_stale_digest; test_stale_inputs_and_plan_snapshot |
| G03-15 | PASS | test_G03_15_cost_shock |
| G03-16 | PASS | test_canonical_profit_collection_and_fund |
| G03-17 | PASS | test_partial_collection_and_parent_limits |
| G03-18 | PASS | test_zero_contribution_and_zero_allocation_distinct |
| G03-19 | PASS | test_canonical_profit_collection_and_fund; test_g03_19_20_24_arrival_cash_ceiling_confirmation_gates |
| G03-20 | PASS | test_g03_19_20_24_arrival_cash_ceiling_confirmation_gates |
| G03-21 | PASS | test_g03_21_canonical_support; test_order_payment_arrival_and_invoice |
| G03-22 | PASS | test_g03_22_partial_quantity_cap |
| G03-23 | PASS | test_g03_23_same_tier_proportional_priority |
| G03-24 | PASS | test_g03_24_zero_mass_budget_and_useful_caps; test_g03_19_20_24_arrival_cash_ceiling_confirmation_gates |
| G03-25 | PASS | test_g03_25_27_partial_delivery_cancel_and_final_reconciliation |
| G03-26 | PASS | test_g03_26_exact_replay_conflict_and_excess_delivery |
| G03-27 | PASS | test_g03_25_27_partial_delivery_cancel_and_final_reconciliation |
| G03-28 | PASS | test_g03_28_concurrent_reservations_serialize; test_g03_28_transaction_rollback; test_concurrent_replay_credits_once |
| G03-29 | PASS | test_G03_29_tampering_rejected |
| G03-30 | PASS | test_G03_30_exact_declared_pass_through; test_g03_30_pass_through_model |
| G03-31 | PASS | test_G03_31_report_complete_partial_and_blocked |
| G03-32 | PASS | test_G03_32_restart_fork_and_source_isolation; test_realized_snapshot_resources_and_arrivals_once |

## Actual policy solves

| Scenario | Status | Export t | Import t | Protected unmet t | Solver seconds |
|---|---|---:|---:|---:|---:|
| P01 | optimal | 10000.000000 | 5000.000000 | 0 | 0.003288 |
| P02 | optimal | 0 | 5000.000000 | 0 | 0.003021 |
| P03 | optimal | 0 | 5000.000000 | 0 | 0.002823 |
| P04 | optimal | 0 | 5000.000000 | 0 | 0.003537 |
| P05 | optimal | 10000.000000 | 5000.000000 | 0 | 0.003884 |
| P06 | feasible_partial | 10000.000000 | 2500.000000 | 2500.000000 | 0.002947 |
| P07 | feasible_partial | 4000.000000 | 2000.000000 | 3000.000000 | 0.003097 |
| P08 | feasible_partial | 10000.000000 | 5000.000000 | 5000.000000 | 0.003278 |
| P09 | optimal | 4000.000000 | 5000.000000 | 0 | 0.003246 |
| P10 | feasible_partial | 10000.000000 | 4000.000000 | 1000.000000 | 0.003313 |
| P11 | optimal | 10000.000000 | 5000.000000 | 0 | 0.004086 |
| P12 | optimal | 10000.000000 | 5000.000000 | 0 | 0.002916 |

Observed median solver time: 0.003262 seconds. This is local fixture timing, not a production SLA.

Identical-input no-intervention and feasible-trade-without-subsidy baselines, raw totals and independent validations are in evaluation.json.

Earlier repaired failures: old positional SQL fixture after schema migration; missing cohort adapter; runner approval-ID collision on repeated runs; UTF-16 test-log scan. Final logs supersede those failures, without claiming they never occurred.
