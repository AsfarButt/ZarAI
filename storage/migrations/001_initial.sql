-- FasalHaq shared SQLite v1. Every transactional reference carries scenario_id.
-- Decimal text preserves source and unit-price precision. Settlement integers are PKR cents.

CREATE TABLE sources (
    source_id TEXT PRIMARY KEY NOT NULL CHECK (length(source_id) > 0),
    publisher TEXT NOT NULL,
    url TEXT NOT NULL,
    terms_url TEXT NOT NULL,
    license_terms TEXT NOT NULL CHECK (length(license_terms) > 0),
    version TEXT NOT NULL,
    retrieved_at TEXT,
    raw_file TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK (sha256 = '' OR (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*')),
    data_class TEXT NOT NULL CHECK (data_class IN ('REAL','ESTIMATED','SIMULATED','USER_REPORTED')),
    status TEXT NOT NULL CHECK (status IN ('usable','limited','blocked','not_required')),
    retrieval_status TEXT NOT NULL,
    pipeline_role TEXT NOT NULL,
    notes TEXT NOT NULL,
    raw_rows INTEGER CHECK (raw_rows >= 0),
    accepted_rows INTEGER NOT NULL CHECK (accepted_rows >= 0),
    quarantined_rows INTEGER NOT NULL CHECK (quarantined_rows >= 0),
    deduplicated_rows INTEGER NOT NULL CHECK (deduplicated_rows >= 0),
    excluded_rows INTEGER NOT NULL CHECK (excluded_rows >= 0),
    excluded_counts TEXT NOT NULL CHECK (json_valid(excluded_counts)),
    inspected_schema TEXT NOT NULL,
    coverage TEXT NOT NULL CHECK (json_valid(coverage)),
    UNIQUE (source_id, data_class)
) STRICT;

CREATE TABLE crops (
    crop_id TEXT PRIMARY KEY NOT NULL CHECK (length(crop_id) > 0),
    category TEXT NOT NULL CHECK (category IN (
        'WHEAT','RICE','MAIZE','COTTON','SUGARCANE','POTATO','ONION','TOMATO','PULSES'
    )),
    form TEXT NOT NULL,
    label_en TEXT NOT NULL,
    label_ur TEXT NOT NULL,
    aliases TEXT NOT NULL,
    mass_unit TEXT NOT NULL CHECK (mass_unit = 'kg'),
    perishability TEXT NOT NULL CHECK (perishability IN ('low','medium','high')),
    conversion_basis TEXT NOT NULL,
    yield_coverage TEXT NOT NULL CHECK (yield_coverage IN ('district_reference','unavailable')),
    price_coverage TEXT NOT NULL CHECK (price_coverage IN ('dated_reference','unavailable')),
    forecast_coverage TEXT NOT NULL CHECK (forecast_coverage IN ('candidate','unsupported')),
    wholesale_price_coverage TEXT NOT NULL CHECK (wholesale_price_coverage IN ('dated_reference','unavailable')),
    source_id TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class = 'ESTIMATED'),
    scope TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit = 'kg'),
    version TEXT NOT NULL,
    UNIQUE (category, form),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE yield_references (
    reference_id TEXT PRIMARY KEY NOT NULL CHECK (length(reference_id) > 0),
    crop_id TEXT NOT NULL REFERENCES crops (crop_id),
    district_id TEXT NOT NULL,
    district_name TEXT NOT NULL,
    period TEXT NOT NULL CHECK (period GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    season TEXT NOT NULL,
    period_basis TEXT NOT NULL,
    area_acres TEXT NOT NULL CHECK (length(area_acres) BETWEEN 1 AND 80 AND area_acres NOT GLOB '*[^0-9.]*'
        AND area_acres NOT GLOB '*.*.*' AND area_acres NOT LIKE '.%' AND area_acres NOT LIKE '%.'
        AND (area_acres = '0' OR area_acres NOT LIKE '0%' OR area_acres LIKE '0.%')
        AND (area_acres NOT LIKE '%.%' OR area_acres NOT LIKE '%0') AND area_acres <> '0'),
    production_kg TEXT NOT NULL CHECK (length(production_kg) BETWEEN 1 AND 80 AND production_kg NOT GLOB '*[^0-9.]*'
        AND production_kg NOT GLOB '*.*.*' AND production_kg NOT LIKE '.%' AND production_kg NOT LIKE '%.'
        AND (production_kg = '0' OR production_kg NOT LIKE '0%' OR production_kg LIKE '0.%')
        AND (production_kg NOT LIKE '%.%' OR production_kg NOT LIKE '%0')),
    yield_kg_per_acre TEXT NOT NULL CHECK (length(yield_kg_per_acre) BETWEEN 1 AND 80 AND yield_kg_per_acre NOT GLOB '*[^0-9.]*'
        AND yield_kg_per_acre NOT GLOB '*.*.*' AND yield_kg_per_acre NOT LIKE '.%' AND yield_kg_per_acre NOT LIKE '%.'
        AND (yield_kg_per_acre = '0' OR yield_kg_per_acre NOT LIKE '0%' OR yield_kg_per_acre LIKE '0.%')
        AND (yield_kg_per_acre NOT LIKE '%.%' OR yield_kg_per_acre NOT LIKE '%0')),
    original_area TEXT NOT NULL,
    original_area_unit TEXT NOT NULL,
    original_production TEXT NOT NULL,
    original_production_unit TEXT NOT NULL,
    original_yield TEXT NOT NULL,
    original_yield_unit TEXT NOT NULL,
    reported_commodity TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_row TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class = 'REAL'),
    scope TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit = 'kg/acre'),
    derivation TEXT NOT NULL,
    quality_flag TEXT NOT NULL,
    UNIQUE (reference_id, crop_id),
    UNIQUE (source_id, crop_id, district_id, period, season),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE market_prices (
    price_id TEXT PRIMARY KEY NOT NULL CHECK (length(price_id) > 0),
    crop_id TEXT NOT NULL REFERENCES crops (crop_id),
    market_id TEXT NOT NULL,
    market_name TEXT NOT NULL,
    observation_date TEXT NOT NULL CHECK (length(observation_date) = 10 AND date(observation_date, '+0 days') IS observation_date),
    period_start TEXT NOT NULL CHECK (length(period_start) = 10 AND date(period_start, '+0 days') IS period_start),
    period_end TEXT NOT NULL CHECK (length(period_end) = 10 AND date(period_end, '+0 days') IS period_end),
    frequency TEXT NOT NULL CHECK (frequency IN ('daily','monthly')),
    grade TEXT NOT NULL CHECK (length(grade) > 0),
    quote_type TEXT NOT NULL CHECK (quote_type IN ('retail_observed','wholesale_published_average','wholesale_fqp')),
    price_pkr_per_kg TEXT NOT NULL CHECK (length(price_pkr_per_kg) BETWEEN 1 AND 80 AND price_pkr_per_kg NOT GLOB '*[^0-9.]*'
        AND price_pkr_per_kg NOT GLOB '*.*.*' AND price_pkr_per_kg NOT LIKE '.%' AND price_pkr_per_kg NOT LIKE '%.'
        AND (price_pkr_per_kg = '0' OR price_pkr_per_kg NOT LIKE '0%' OR price_pkr_per_kg LIKE '0.%')
        AND (price_pkr_per_kg NOT LIKE '%.%' OR price_pkr_per_kg NOT LIKE '%0') AND price_pkr_per_kg <> '0'),
    original_value TEXT NOT NULL,
    original_unit TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (currency = 'PKR'),
    source_id TEXT NOT NULL,
    source_row TEXT NOT NULL,
    reported_commodity TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class = 'REAL'),
    scope TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit = 'PKR/kg'),
    derivation TEXT NOT NULL,
    quality_flag TEXT NOT NULL,
    CHECK (observation_date BETWEEN period_start AND period_end),
    CHECK ((frequency = 'daily' AND period_start = period_end) OR
           (frequency = 'monthly' AND substr(period_start, 9, 2) = '01'
            AND period_end = date(period_start, '+1 month', '-1 day'))),
    UNIQUE (source_id, crop_id, market_id, period_end, grade, quote_type, frequency),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE scenarios (
    scenario_id TEXT PRIMARY KEY NOT NULL CHECK (length(scenario_id) > 0),
    scenario_version INTEGER NOT NULL CHECK (scenario_version > 0),
    parent_scenario_id TEXT REFERENCES scenarios (scenario_id),
    label TEXT NOT NULL,
    period_start TEXT NOT NULL CHECK (length(period_start) = 10 AND date(period_start, '+0 days') IS period_start),
    period_end TEXT NOT NULL CHECK (length(period_end) = 10 AND date(period_end, '+0 days') IS period_end),
    supply_basis TEXT NOT NULL CHECK (supply_basis IN ('registered_cohort','official_reference','national_simulation')),
    coverage TEXT NOT NULL CHECK (length(coverage) > 0),
    fx_pkr_per_usd TEXT CHECK (length(fx_pkr_per_usd) BETWEEN 1 AND 80 AND fx_pkr_per_usd NOT GLOB '*[^0-9.]*'
        AND fx_pkr_per_usd NOT GLOB '*.*.*' AND fx_pkr_per_usd NOT LIKE '.%' AND fx_pkr_per_usd NOT LIKE '%.'
        AND (fx_pkr_per_usd = '0' OR fx_pkr_per_usd NOT LIKE '0%' OR fx_pkr_per_usd LIKE '0.%')
        AND (fx_pkr_per_usd NOT LIKE '%.%' OR fx_pkr_per_usd NOT LIKE '%0') AND fx_pkr_per_usd <> '0'),
    fx_basis TEXT,
    opening_fund_minor INTEGER NOT NULL CHECK (opening_fund_minor >= 0),
    import_budget_minor INTEGER NOT NULL CHECK (import_budget_minor >= 0),
    fx_budget_minor_usd INTEGER NOT NULL CHECK (fx_budget_minor_usd >= 0),
    working_capital_minor INTEGER NOT NULL CHECK (working_capital_minor >= 0),
    contribution_rate TEXT NOT NULL CHECK (length(contribution_rate) BETWEEN 1 AND 80 AND contribution_rate NOT GLOB '*[^0-9.]*'
        AND contribution_rate NOT GLOB '*.*.*' AND contribution_rate NOT LIKE '.%' AND contribution_rate NOT LIKE '%.'
        AND (contribution_rate = '0' OR contribution_rate NOT LIKE '0%' OR contribution_rate LIKE '0.%')
        AND (contribution_rate NOT LIKE '%.%' OR contribution_rate NOT LIKE '%0') AND (contribution_rate IN ('0','1') OR contribution_rate LIKE '0.%')),
    allocation_rate TEXT NOT NULL CHECK (length(allocation_rate) BETWEEN 1 AND 80 AND allocation_rate NOT GLOB '*[^0-9.]*'
        AND allocation_rate NOT GLOB '*.*.*' AND allocation_rate NOT LIKE '.%' AND allocation_rate NOT LIKE '%.'
        AND (allocation_rate = '0' OR allocation_rate NOT LIKE '0%' OR allocation_rate LIKE '0.%')
        AND (allocation_rate NOT LIKE '%.%' OR allocation_rate NOT LIKE '%0') AND (allocation_rate IN ('0','1') OR allocation_rate LIKE '0.%')),
    policy_settings TEXT NOT NULL CHECK (json_valid(policy_settings)),
    source_id TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class IN ('REAL','ESTIMATED','SIMULATED','USER_REPORTED')),
    created_at TEXT NOT NULL CHECK (length(created_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', created_at, '+0 seconds') IS created_at),
    CHECK (substr(period_start, 9, 2) = '01' AND period_end = date(period_start, '+12 months', '-1 day')),
    CHECK ((fx_pkr_per_usd IS NULL AND fx_basis IS NULL) OR
           (fx_pkr_per_usd IS NOT NULL AND length(coalesce(fx_basis, '')) > 0)),
    CHECK (supply_basis <> 'national_simulation' OR data_class = 'SIMULATED'),
    CHECK (parent_scenario_id IS NULL OR parent_scenario_id <> scenario_id),
    UNIQUE (scenario_id, scenario_version),
    UNIQUE (scenario_id, period_start, period_end, supply_basis),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE farmers_demo (
    scenario_id TEXT NOT NULL REFERENCES scenarios (scenario_id),
    farmer_id TEXT NOT NULL CHECK (farmer_id GLOB 'FARM_*'),
    district_id TEXT NOT NULL,
    assisted_mode INTEGER NOT NULL CHECK (assisted_mode IN (0,1)),
    created_at TEXT NOT NULL CHECK (length(created_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', created_at, '+0 seconds') IS created_at),
    PRIMARY KEY (scenario_id, farmer_id)
) STRICT;

CREATE TABLE crop_lots (
    scenario_id TEXT NOT NULL,
    lot_id TEXT NOT NULL CHECK (length(lot_id) > 0),
    farmer_id TEXT NOT NULL,
    crop_id TEXT NOT NULL REFERENCES crops (crop_id),
    district_id TEXT NOT NULL,
    season TEXT NOT NULL,
    period TEXT NOT NULL,
    acres REAL NOT NULL CHECK (acres > 0 AND acres < 1e30),
    estimated_kg REAL NOT NULL CHECK (estimated_kg >= 0 AND estimated_kg < 1e30),
    actual_kg REAL CHECK (actual_kg >= 0 AND actual_kg < 1e30),
    source_id TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class IN ('SIMULATED','USER_REPORTED','ESTIMATED')),
    reference_id TEXT,
    registration_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','pending_review','simulated_approved','simulated_rejected')),
    created_at TEXT NOT NULL CHECK (length(created_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', created_at, '+0 seconds') IS created_at),
    updated_at TEXT NOT NULL CHECK (length(updated_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', updated_at, '+0 seconds') IS updated_at),
    CHECK (updated_at >= created_at),
    PRIMARY KEY (scenario_id, lot_id),
    UNIQUE (scenario_id, registration_key),
    FOREIGN KEY (scenario_id, farmer_id) REFERENCES farmers_demo (scenario_id, farmer_id),
    FOREIGN KEY (reference_id, crop_id) REFERENCES yield_references (reference_id, crop_id),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE verification_events (
    scenario_id TEXT NOT NULL,
    event_id TEXT NOT NULL CHECK (length(event_id) > 0),
    lot_id TEXT NOT NULL,
    flags TEXT NOT NULL CHECK (json_valid(flags)),
    outcome TEXT NOT NULL CHECK (outcome IN ('flagged','pending_review','simulated_approved','simulated_rejected','corrected')),
    reason TEXT NOT NULL CHECK (length(reason) > 0),
    actor_role TEXT NOT NULL CHECK (actor_role IN ('validator','simulated_officer','assisted_user')),
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    CHECK (outcome NOT IN ('simulated_approved','simulated_rejected') OR actor_role = 'simulated_officer'),
    PRIMARY KEY (scenario_id, event_id),
    FOREIGN KEY (scenario_id, lot_id) REFERENCES crop_lots (scenario_id, lot_id)
) STRICT;

CREATE TABLE valuations (
    scenario_id TEXT NOT NULL,
    valuation_id TEXT NOT NULL,
    lot_id TEXT NOT NULL,
    scenario_version INTEGER NOT NULL,
    model_id TEXT REFERENCES model_registry (model_id),
    reference_ids TEXT NOT NULL CHECK (json_valid(reference_ids)),
    normalized_inputs TEXT NOT NULL CHECK (json_valid(normalized_inputs)),
    costs TEXT NOT NULL CHECK (json_valid(costs)),
    result TEXT NOT NULL CHECK (json_valid(result)),
    uncertainty TEXT NOT NULL CHECK (json_valid(uncertainty)),
    as_of TEXT NOT NULL CHECK (length(as_of) = 10 AND date(as_of, '+0 days') IS as_of),
    PRIMARY KEY (scenario_id, valuation_id),
    FOREIGN KEY (scenario_id, lot_id) REFERENCES crop_lots (scenario_id, lot_id),
    FOREIGN KEY (scenario_id, scenario_version) REFERENCES scenarios (scenario_id, scenario_version)
) STRICT;

CREATE TABLE inventory_movements (
    scenario_id TEXT NOT NULL,
    movement_id TEXT NOT NULL,
    lot_id TEXT NOT NULL,
    movement_type TEXT NOT NULL CHECK (movement_type IN ('harvest','domestic_sale','adjustment','reversal')),
    quantity_kg REAL NOT NULL CHECK (quantity_kg > 0 AND quantity_kg < 1e30),
    from_holder TEXT,
    to_holder TEXT,
    status TEXT NOT NULL CHECK (status IN ('confirmed','voided')),
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    idempotency_key TEXT NOT NULL,
    reverses_movement_id TEXT,
    CHECK (from_holder IS NOT to_holder),
    CHECK ((movement_type = 'reversal') = (reverses_movement_id IS NOT NULL)),
    CHECK (reverses_movement_id IS NULL OR reverses_movement_id <> movement_id),
    CHECK (movement_type <> 'domestic_sale' OR
           (from_holder IS NOT NULL AND from_holder GLOB 'farmer:FARM_*'
            AND to_holder IS NOT NULL AND to_holder GLOB 'domestic_buyer:*' AND status = 'confirmed')),
    PRIMARY KEY (scenario_id, movement_id),
    UNIQUE (scenario_id, idempotency_key),
    UNIQUE (scenario_id, reverses_movement_id),
    UNIQUE (scenario_id, lot_id, movement_id),
    UNIQUE (scenario_id, lot_id, movement_id, movement_type, quantity_kg),
    FOREIGN KEY (scenario_id, lot_id) REFERENCES crop_lots (scenario_id, lot_id),
    FOREIGN KEY (scenario_id, lot_id, reverses_movement_id)
        REFERENCES inventory_movements (scenario_id, lot_id, movement_id)
) STRICT;

CREATE TABLE sales (
    scenario_id TEXT NOT NULL,
    sale_id TEXT NOT NULL,
    lot_id TEXT NOT NULL,
    buyer_category TEXT NOT NULL CHECK (buyer_category IN ('local_buyer','mandi_buyer','cooperative')),
    accepted_kg REAL NOT NULL CHECK (accepted_kg > 0 AND accepted_kg < 1e30),
    agreed_price_pkr_per_kg TEXT NOT NULL CHECK (length(agreed_price_pkr_per_kg) BETWEEN 1 AND 80 AND agreed_price_pkr_per_kg NOT GLOB '*[^0-9.]*'
        AND agreed_price_pkr_per_kg NOT GLOB '*.*.*' AND agreed_price_pkr_per_kg NOT LIKE '.%' AND agreed_price_pkr_per_kg NOT LIKE '%.'
        AND (agreed_price_pkr_per_kg = '0' OR agreed_price_pkr_per_kg NOT LIKE '0%' OR agreed_price_pkr_per_kg LIKE '0.%')
        AND (agreed_price_pkr_per_kg NOT LIKE '%.%' OR agreed_price_pkr_per_kg NOT LIKE '%0') AND agreed_price_pkr_per_kg <> '0'),
    agreed_terms TEXT NOT NULL CHECK (json_valid(agreed_terms)),
    movement_id TEXT NOT NULL,
    movement_type TEXT NOT NULL DEFAULT 'domestic_sale' CHECK (movement_type = 'domestic_sale'),
    confirmation_id TEXT NOT NULL CHECK (length(confirmation_id) > 0),
    confirmed_at TEXT NOT NULL CHECK (length(confirmed_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', confirmed_at, '+0 seconds') IS confirmed_at),
    PRIMARY KEY (scenario_id, sale_id),
    UNIQUE (scenario_id, movement_id),
    UNIQUE (scenario_id, confirmation_id),
    FOREIGN KEY (scenario_id, lot_id) REFERENCES crop_lots (scenario_id, lot_id),
    FOREIGN KEY (scenario_id, lot_id, movement_id, movement_type, accepted_kg)
        REFERENCES inventory_movements (scenario_id, lot_id, movement_id, movement_type, quantity_kg)
) STRICT;

CREATE TABLE annual_balances (
    scenario_id TEXT NOT NULL,
    crop_id TEXT NOT NULL REFERENCES crops (crop_id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    supply_basis TEXT NOT NULL,
    opening_stock_t REAL NOT NULL CHECK (opening_stock_t >= 0 AND opening_stock_t < 1e30),
    annual_production_t REAL NOT NULL CHECK (annual_production_t >= 0 AND annual_production_t < 1e30),
    arrived_import_t REAL NOT NULL CHECK (arrived_import_t >= 0 AND arrived_import_t < 1e30),
    executed_export_t REAL NOT NULL CHECK (executed_export_t >= 0 AND executed_export_t < 1e30),
    separately_accounted_losses_t REAL NOT NULL CHECK (separately_accounted_losses_t >= 0 AND separately_accounted_losses_t < 1e30),
    domestic_requirement_t REAL NOT NULL CHECK (domestic_requirement_t >= 0 AND domestic_requirement_t < 1e30),
    protected_reserve_t REAL NOT NULL CHECK (protected_reserve_t >= 0 AND protected_reserve_t < 1e30),
    source_id TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class IN ('REAL','ESTIMATED','SIMULATED','USER_REPORTED')),
    source_inputs TEXT NOT NULL CHECK (json_valid(source_inputs)),
    unit TEXT NOT NULL CHECK (unit = 't/year'),
    PRIMARY KEY (scenario_id, crop_id),
    FOREIGN KEY (scenario_id, period_start, period_end, supply_basis)
        REFERENCES scenarios (scenario_id, period_start, period_end, supply_basis),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE trade_offers (
    scenario_id TEXT NOT NULL,
    offer_id TEXT NOT NULL,
    crop_id TEXT NOT NULL,
    partner_label TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (direction IN ('export','import')),
    quote_pkr_per_t TEXT NOT NULL CHECK (length(quote_pkr_per_t) BETWEEN 1 AND 80 AND quote_pkr_per_t NOT GLOB '*[^0-9.]*'
        AND quote_pkr_per_t NOT GLOB '*.*.*' AND quote_pkr_per_t NOT LIKE '.%' AND quote_pkr_per_t NOT LIKE '%.'
        AND (quote_pkr_per_t = '0' OR quote_pkr_per_t NOT LIKE '0%' OR quote_pkr_per_t LIKE '0.%')
        AND (quote_pkr_per_t NOT LIKE '%.%' OR quote_pkr_per_t NOT LIKE '%0') AND quote_pkr_per_t <> '0'),
    procurement_pkr_per_t TEXT NOT NULL CHECK (length(procurement_pkr_per_t) BETWEEN 1 AND 80 AND procurement_pkr_per_t NOT GLOB '*[^0-9.]*'
        AND procurement_pkr_per_t NOT GLOB '*.*.*' AND procurement_pkr_per_t NOT LIKE '.%' AND procurement_pkr_per_t NOT LIKE '%.'
        AND (procurement_pkr_per_t = '0' OR procurement_pkr_per_t NOT LIKE '0%' OR procurement_pkr_per_t LIKE '0.%')
        AND (procurement_pkr_per_t NOT LIKE '%.%' OR procurement_pkr_per_t NOT LIKE '%0')),
    other_cost_pkr_per_t TEXT NOT NULL CHECK (length(other_cost_pkr_per_t) BETWEEN 1 AND 80 AND other_cost_pkr_per_t NOT GLOB '*[^0-9.]*'
        AND other_cost_pkr_per_t NOT GLOB '*.*.*' AND other_cost_pkr_per_t NOT LIKE '.%' AND other_cost_pkr_per_t NOT LIKE '%.'
        AND (other_cost_pkr_per_t = '0' OR other_cost_pkr_per_t NOT LIKE '0%' OR other_cost_pkr_per_t LIKE '0.%')
        AND (other_cost_pkr_per_t NOT LIKE '%.%' OR other_cost_pkr_per_t NOT LIKE '%0')),
    foreign_payable_usd_per_t TEXT NOT NULL CHECK (length(foreign_payable_usd_per_t) BETWEEN 1 AND 80 AND foreign_payable_usd_per_t NOT GLOB '*[^0-9.]*'
        AND foreign_payable_usd_per_t NOT GLOB '*.*.*' AND foreign_payable_usd_per_t NOT LIKE '.%' AND foreign_payable_usd_per_t NOT LIKE '%.'
        AND (foreign_payable_usd_per_t = '0' OR foreign_payable_usd_per_t NOT LIKE '0%' OR foreign_payable_usd_per_t LIKE '0.%')
        AND (foreign_payable_usd_per_t NOT LIKE '%.%' OR foreign_payable_usd_per_t NOT LIKE '%0')),
    capacity_t REAL NOT NULL CHECK (capacity_t >= 0 AND capacity_t < 1e30),
    farm_floor_pkr_per_t TEXT NOT NULL CHECK (length(farm_floor_pkr_per_t) BETWEEN 1 AND 80 AND farm_floor_pkr_per_t NOT GLOB '*[^0-9.]*'
        AND farm_floor_pkr_per_t NOT GLOB '*.*.*' AND farm_floor_pkr_per_t NOT LIKE '.%' AND farm_floor_pkr_per_t NOT LIKE '%.'
        AND (farm_floor_pkr_per_t = '0' OR farm_floor_pkr_per_t NOT LIKE '0%' OR farm_floor_pkr_per_t LIKE '0.%')
        AND (farm_floor_pkr_per_t NOT LIKE '%.%' OR farm_floor_pkr_per_t NOT LIKE '%0')),
    grade TEXT NOT NULL,
    quote_basis TEXT NOT NULL,
    commercial_terms TEXT NOT NULL CHECK (json_valid(commercial_terms)),
    is_available INTEGER NOT NULL CHECK (is_available IN (0,1)),
    as_of TEXT NOT NULL CHECK (length(as_of) = 10 AND date(as_of, '+0 days') IS as_of),
    source_id TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class = 'SIMULATED'),
    PRIMARY KEY (scenario_id, offer_id),
    UNIQUE (scenario_id, offer_id, direction),
    FOREIGN KEY (scenario_id, crop_id) REFERENCES annual_balances (scenario_id, crop_id),
    FOREIGN KEY (source_id, data_class) REFERENCES sources (source_id, data_class)
) STRICT;

CREATE TABLE policy_plans (
    scenario_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    scenario_version INTEGER NOT NULL,
    input_digest TEXT NOT NULL CHECK (length(input_digest) = 64 AND input_digest NOT GLOB '*[^0-9a-f]*'),
    objective_order TEXT NOT NULL CHECK (json_valid(objective_order)),
    solver_status TEXT NOT NULL CHECK (solver_status IN ('optimal','feasible_partial','infeasible','blocked','error')),
    planned_flows TEXT NOT NULL CHECK (json_valid(planned_flows)),
    planned_costs TEXT NOT NULL CHECK (json_valid(planned_costs)),
    unmet_needs TEXT NOT NULL CHECK (json_valid(unmet_needs)),
    validation TEXT NOT NULL CHECK (json_valid(validation)),
    created_at TEXT NOT NULL CHECK (length(created_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', created_at, '+0 seconds') IS created_at),
    PRIMARY KEY (scenario_id, plan_id),
    FOREIGN KEY (scenario_id, scenario_version) REFERENCES scenarios (scenario_id, scenario_version)
) STRICT;

CREATE TABLE trade_events (
    scenario_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    offer_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (direction IN ('export','import')),
    event_type TEXT NOT NULL CHECK (event_type IN (
        'approved','export_executed','contribution_collected','import_ordered','import_paid','import_arrived','canceled'
    )),
    quantity_t REAL NOT NULL CHECK (quantity_t >= 0 AND quantity_t < 1e30),
    farmer_procurement_minor INTEGER NOT NULL CHECK (farmer_procurement_minor >= 0),
    other_expenses_minor INTEGER NOT NULL CHECK (other_expenses_minor >= 0),
    gross_export_minor INTEGER NOT NULL CHECK (gross_export_minor >= 0),
    commercial_profit_minor INTEGER NOT NULL,
    contribution_minor INTEGER NOT NULL CHECK (contribution_minor >= 0),
    import_invoice_minor INTEGER NOT NULL CHECK (import_invoice_minor >= 0),
    status TEXT NOT NULL CHECK (status IN ('recorded','settled','pending','canceled')),
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    confirmation_id TEXT NOT NULL,
    CHECK (contribution_minor = 0 OR commercial_profit_minor >= contribution_minor),
    CHECK (event_type NOT IN ('export_executed','contribution_collected') OR direction = 'export'),
    CHECK (event_type NOT IN ('import_ordered','import_paid','import_arrived') OR direction = 'import'),
    PRIMARY KEY (scenario_id, event_id),
    UNIQUE (scenario_id, idempotency_key),
    UNIQUE (scenario_id, plan_id, event_id),
    UNIQUE (scenario_id, plan_id, event_id, event_type),
    FOREIGN KEY (scenario_id, plan_id) REFERENCES policy_plans (scenario_id, plan_id),
    FOREIGN KEY (scenario_id, offer_id, direction) REFERENCES trade_offers (scenario_id, offer_id, direction)
) STRICT;

CREATE TABLE fund_ledger (
    scenario_id TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    trade_event_id TEXT,
    entry_type TEXT NOT NULL CHECK (entry_type IN ('receipt','commitment','payment','release','reversal')),
    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
    currency TEXT NOT NULL CHECK (currency = 'PKR'),
    idempotency_key TEXT NOT NULL,
    reverses_entry_id TEXT,
    receipt_event_type TEXT DEFAULT NULL CHECK (receipt_event_type = 'contribution_collected'),
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    CHECK (entry_type <> 'receipt' OR (trade_event_id IS NOT NULL AND receipt_event_type IS 'contribution_collected')),
    CHECK (entry_type = 'receipt' OR receipt_event_type IS NULL),
    CHECK ((entry_type = 'reversal') = (reverses_entry_id IS NOT NULL)),
    CHECK (reverses_entry_id IS NULL OR reverses_entry_id <> entry_id),
    PRIMARY KEY (scenario_id, entry_id),
    UNIQUE (scenario_id, idempotency_key),
    UNIQUE (scenario_id, reverses_entry_id),
    FOREIGN KEY (scenario_id, plan_id) REFERENCES policy_plans (scenario_id, plan_id),
    FOREIGN KEY (scenario_id, plan_id, trade_event_id) REFERENCES trade_events (scenario_id, plan_id, event_id),
    FOREIGN KEY (scenario_id, plan_id, trade_event_id, receipt_event_type)
        REFERENCES trade_events (scenario_id, plan_id, event_id, event_type),
    FOREIGN KEY (scenario_id, reverses_entry_id) REFERENCES fund_ledger (scenario_id, entry_id)
) STRICT;
CREATE UNIQUE INDEX fund_one_receipt_per_collected_event
    ON fund_ledger (scenario_id, trade_event_id) WHERE entry_type = 'receipt';

CREATE TABLE distribution_events (
    scenario_id TEXT NOT NULL,
    allocation_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    arrived_trade_event_id TEXT NOT NULL,
    arrival_event_type TEXT NOT NULL DEFAULT 'import_arrived' CHECK (arrival_event_type = 'import_arrived'),
    import_lot_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    district_id TEXT NOT NULL,
    planned_kg REAL NOT NULL CHECK (planned_kg >= 0 AND planned_kg < 1e30),
    arrived_kg REAL NOT NULL CHECK (arrived_kg >= 0 AND arrived_kg < 1e30),
    distributed_kg REAL NOT NULL CHECK (distributed_kg >= 0 AND distributed_kg < 1e30),
    subsidy_committed_minor INTEGER NOT NULL CHECK (subsidy_committed_minor >= 0),
    subsidy_paid_minor INTEGER NOT NULL CHECK (subsidy_paid_minor >= 0),
    status TEXT NOT NULL CHECK (status IN ('allocated','delivered','paid','partially_delivered','released')),
    idempotency_key TEXT NOT NULL,
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    CHECK (planned_kg <= arrived_kg AND distributed_kg <= planned_kg),
    CHECK (subsidy_paid_minor <= subsidy_committed_minor),
    CHECK (subsidy_paid_minor = 0 OR distributed_kg > 0),
    PRIMARY KEY (scenario_id, allocation_id),
    UNIQUE (scenario_id, idempotency_key),
    FOREIGN KEY (scenario_id, plan_id, arrived_trade_event_id, arrival_event_type)
        REFERENCES trade_events (scenario_id, plan_id, event_id, event_type)
) STRICT;

CREATE TABLE model_registry (
    model_id TEXT PRIMARY KEY NOT NULL,
    algorithm TEXT NOT NULL,
    model_version TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources (source_id),
    training_data_version TEXT NOT NULL,
    features TEXT NOT NULL CHECK (json_valid(features)),
    split_dates TEXT NOT NULL CHECK (json_valid(split_dates)),
    metrics TEXT NOT NULL CHECK (json_valid(metrics)),
    coverage TEXT NOT NULL CHECK (json_valid(coverage)),
    artifact_path TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL CHECK (length(artifact_sha256) = 64 AND artifact_sha256 NOT GLOB '*[^0-9a-f]*'),
    created_at TEXT NOT NULL CHECK (length(created_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', created_at, '+0 seconds') IS created_at)
) STRICT;

CREATE TABLE audit_events (
    audit_event_id TEXT PRIMARY KEY NOT NULL,
    scenario_id TEXT REFERENCES scenarios (scenario_id),
    source_id TEXT REFERENCES sources (source_id),
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    transition TEXT NOT NULL,
    tool TEXT NOT NULL,
    tool_version TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    occurred_at TEXT NOT NULL CHECK (length(occurred_at) = 20 AND strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at, '+0 seconds') IS occurred_at),
    validation_outcome TEXT NOT NULL,
    details TEXT NOT NULL CHECK (json_valid(details)),
    CHECK (scenario_id IS NOT NULL OR source_id IS NOT NULL)
) STRICT;

CREATE INDEX yield_form_district_period ON yield_references (crop_id, district_id, period);
CREATE INDEX prices_series_dates ON market_prices (crop_id, market_id, quote_type, grade, period_end);
CREATE INDEX movements_by_lot ON inventory_movements (scenario_id, lot_id, occurred_at);
CREATE INDEX trade_by_offer ON trade_events (scenario_id, offer_id, occurred_at);
CREATE INDEX distribution_by_arrival ON distribution_events (scenario_id, arrived_trade_event_id);
CREATE INDEX audit_scenario_time ON audit_events (scenario_id, occurred_at);

CREATE TRIGGER sources_no_update BEFORE UPDATE ON sources
BEGIN SELECT RAISE(ABORT, 'sources is immutable'); END;
CREATE TRIGGER sources_no_delete BEFORE DELETE ON sources
BEGIN SELECT RAISE(ABORT, 'sources is immutable'); END;

CREATE TRIGGER crops_no_update BEFORE UPDATE ON crops
BEGIN SELECT RAISE(ABORT, 'crops is immutable'); END;
CREATE TRIGGER crops_no_delete BEFORE DELETE ON crops
BEGIN SELECT RAISE(ABORT, 'crops is immutable'); END;

CREATE TRIGGER yield_references_no_update BEFORE UPDATE ON yield_references
BEGIN SELECT RAISE(ABORT, 'yield_references is immutable'); END;
CREATE TRIGGER yield_references_no_delete BEFORE DELETE ON yield_references
BEGIN SELECT RAISE(ABORT, 'yield_references is immutable'); END;

CREATE TRIGGER market_prices_no_update BEFORE UPDATE ON market_prices
BEGIN SELECT RAISE(ABORT, 'market_prices is immutable'); END;
CREATE TRIGGER market_prices_no_delete BEFORE DELETE ON market_prices
BEGIN SELECT RAISE(ABORT, 'market_prices is immutable'); END;
