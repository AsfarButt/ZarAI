"""Validation for fictional Step 01 fixture bundles, with independent checks."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from core.units import iso_date, money_minor_units, number, rate


class FixtureInvalid(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise FixtureInvalid(code)


def quote_availability(quote, crop, as_of):
    if quote['mass_unit'] != 'kg' or quote['price_unit'] != 'PKR/kg':
        return 'ambiguous_unit'
    if quote['crop_id'] != crop:
        return 'commodity_form_mismatch'
    if quote['observation_date'] != as_of:
        return 'stale_or_mismatched_quote_date'
    if not quote['transport_available']:
        return 'transport_unavailable'
    return None


def fixture_quote_net(quote):
    accepted = number(quote['accepted_kg'], 'quoted kg', positive=True)
    price = number(quote['price_pkr_per_kg'], 'price', positive=True)
    gross = accepted * price - number(quote['quality_deduction_pkr'], 'deduction')
    require(gross >= 0, 'deduction_exceeds_gross')
    require(quote['commission_base'] == 'gross_payable', 'unknown_commission_basis')
    costs = (gross * rate(quote['commission_rate']) + number(quote['transport_pkr'])
             + number(quote['other_cost_pkr']))
    return gross - costs


def validate_farm_record(record, scenario_id, forms):
    require(record['data_class'] == 'SIMULATED' and record['unit'] == 'kg', 'fictional_farm_provenance')
    as_of = iso_date(record['as_of']).isoformat()
    lot = record['lot']
    farmer = record['farmer']
    sale = record['sale']
    form = lot['crop_id']
    require(form in forms, 'unknown_crop_form')
    require(lot['farmer_id'] == farmer['farmer_id'] and lot['district_id'] == farmer['district_id'], 'farmer_lot_mismatch')
    require(farmer['farmer_id'].startswith('FARM_'), 'nonfictional_farmer_id')
    require(all(row['scenario_id'] == scenario_id for row in [lot, farmer, sale, *record['movements'],
                                                            *record['review_events']]), 'mixed_scenario_ids')
    actual = number(lot['actual_kg'], 'fictional actual', positive=True)
    area = number(lot['acres'], 'acres', positive=True)
    require(1 <= area <= 5, 'ordinary_farm_area_outside_configured_scope')
    calibration = record['calibration']
    require(calibration['data_class'] in {'ESTIMATED', 'SIMULATED'}, 'fictional_estimate_provenance')
    require(calibration['reference_id'] == lot['reference_id'], 'calibration_reference_mismatch')
    if calibration['data_class'] == 'ESTIMATED':
        require(bool(lot['reference_id']) and calibration['period'] < lot['period'], 'invalid_dated_reference')
    else:
        require(not lot['reference_id'] and calibration['source_id'] == lot['source_id'], 'fictional_assumption_provenance')
    base = number(calibration['yield_kg_per_acre'], 'calibration yield', positive=True) * area
    require(abs(number(lot['estimated_kg']) - base) <= Decimal('0.0005'), 'inconsistent_estimate')
    require(abs(actual - base * number(calibration['yield_multiplier'])) <= Decimal('0.5'), 'implausible_yield')
    require(lot['status'] == 'simulated_approved', 'sale_requires_simulated_approval')
    review = record['review_events'][-1]
    require(review['outcome'] == 'simulated_approved' and review['actor_role'] == 'simulated_officer'
            and all(item['lot_id'] == lot['lot_id'] for item in record['review_events']), 'explicit_officer_review_missing')

    qty = number(sale['accepted_kg'], 'sale kg', positive=True)
    require(qty <= actual, 'oversale')
    require(bool(sale['confirmation_id']) and sale['lot_id'] == lot['lot_id'], 'unconfirmed_sale')
    require(len(record['movements']) == 2, 'expected_one_harvest_and_one_sale_movement')
    harvest, transfer = record['movements']
    holder = f'farmer:{farmer["farmer_id"]}'
    require(harvest['movement_type'] == 'harvest' and harvest['to_holder'] == holder
            and harvest['from_holder'] is None and number(harvest['quantity_kg']) == actual, 'invalid_harvest_movement')
    require(transfer['movement_type'] == 'domestic_sale' and transfer['lot_id'] == harvest['lot_id'] == lot['lot_id']
            and sale['movement_id'] == transfer['movement_id'] and transfer['from_holder'] == holder
            and transfer['to_holder'].startswith('domestic_buyer:')
            and transfer['status'] == harvest['status'] == 'confirmed'
            and number(transfer['quantity_kg']) == qty, 'invalid_domestic_transfer')
    require(number(record['domestic_buyer_kg']) == qty and number(record['farmer_remaining_kg']) == actual - qty
            and number(record['domestic_total_kg']) == actual, 'domestic_stock_not_conserved')

    local, mandi = record['quotes']
    require(local['channel'] == 'local_buyer' and mandi['channel'] == 'mandi_buyer', 'invalid_quote_channels')
    for quote in (local, mandi):
        issue = quote_availability(quote, form, as_of)
        require(issue in {None, 'transport_unavailable'}, issue)
        require(quote['data_class'] == 'SIMULATED' and quote['source_id'] == lot['source_id'], 'fictional_quote_provenance')
        require(number(quote['accepted_kg']) == qty and quote['payment_terms'] == 'immediate', 'noncomparable_quantity_or_terms')
    require(local['grade'] == mandi['grade'], 'grade_mismatch')
    require(quote_availability(local, form, as_of) is None, 'local_quote_unavailable')
    if not mandi['transport_available']:
        expected = 'no_comparable_alternative'
    else:
        local_net, mandi_net = map(fixture_quote_net, (local, mandi))
        expected = 'local_better' if local_net > mandi_net else 'local_worse' if local_net < mandi_net else 'equal'
    require(record['comparison_outcome'] == expected, 'comparison_outcome_mismatch')
    selected = mandi if expected == 'local_worse' else local
    require(sale['buyer_category'] == selected['channel'] and
            number(sale['agreed_price_pkr_per_kg']) == number(selected['price_pkr_per_kg']), 'sale_quote_mismatch')


def validate_annual_balance(row, scenario, forms):
    start = iso_date(scenario['period_start'])
    end = iso_date(scenario['period_end'])
    basis = scenario['supply_basis']
    require(start.day == 1 and end == start.replace(year=start.year + 1) - timedelta(days=1), 'annual_period_mismatch')
    require(row['period_start'] == start.isoformat() and row['period_end'] == end.isoformat(), 'annual_period_mismatch')
    require(row['scenario_id'] == scenario['scenario_id'] and row['supply_basis'] == basis, 'mixed_supply_basis')
    require(row['crop_id'] in forms and row['unit'] == 't/year', 'invalid_annual_form_or_unit')
    require(row['data_class'] == scenario['data_class'] and row['source_id'] == scenario['source_id'], 'annual_provenance')
    require(basis in {'registered_cohort', 'national_simulation'}, 'out_of_scope_fixture_supply_basis')
    opening = number(row['opening_stock_t'])
    production = number(row['annual_production_t'])
    arrivals = number(row['arrived_import_t'])
    exports = number(row['executed_export_t'])
    losses = number(row['separately_accounted_losses_t'])
    requirement = number(row['domestic_requirement_t']) + number(row['protected_reserve_t'])
    available = opening + production + arrivals - exports - losses
    require(available >= 0, 'negative_annual_availability')
    return available - requirement


def validate_farm_dataset(bundle, forms):
    scenario = bundle['scenario']
    require(scenario['data_class'] == 'SIMULATED' and scenario['supply_basis'] == 'registered_cohort', 'fictional_cohort_basis')
    used = defaultdict(set)
    production = defaultdict(Decimal)
    lots = defaultdict(set)
    for record in bundle['records']:
        lot, sale, farmer = record['lot'], record['sale'], record['farmer']
        identifiers = [('lot', lot['lot_id']), ('registration', lot['registration_key']),
                       ('sale', sale['sale_id']), ('farmer', farmer['farmer_id']), ('confirmation', sale['confirmation_id'])]
        identifiers.extend(('movement', move['movement_id']) for move in record['movements'])
        identifiers.extend(('idempotency_key', move['idempotency_key']) for move in record['movements'])
        identifiers.extend(('review_event', event['event_id']) for event in record['review_events'])
        for kind, value in identifiers:
            require(bool(value) and value not in used[kind], f'duplicate_or_empty_{kind}')
            used[kind].add(value)
        validate_farm_record(record, scenario['scenario_id'], forms)
        form = lot['crop_id']
        production[form] += number(lot['actual_kg']) / 1000
        lots[form].add(lot['lot_id'])
    annual_forms = set()
    for row in bundle['annual_balances']:
        validate_annual_balance(row, scenario, forms)
        form = row['crop_id']
        require(form not in annual_forms and form in lots, 'duplicate_or_unregistered_annual_form')
        annual_forms.add(form)
        require(number(row['annual_production_t']) == production[form] and set(row['source_inputs']) == lots[form],
                'domestic_sale_changed_annual_production')
    require(annual_forms == set(production), 'missing_cohort_balance')


def validate_policy_case(case, forms):
    scenario = case['scenario']
    require(scenario['supply_basis'] == 'national_simulation' and scenario['data_class'] == 'SIMULATED', 'policy_fixture_basis')
    balances = {row['crop_id']: validate_annual_balance(row, scenario, forms) for row in case['annual_balances']}
    require(len(balances) == len(case['annual_balances']) == 2, 'policy_requires_two_distinct_forms')
    offers = {offer['direction']: offer for offer in case['offers']}
    require(set(offers) == {'export', 'import'} and len(case['offers']) == 2, 'policy_offer_directions')
    export, supplier = offers['export'], offers['import']
    require(export['crop_id'] != supplier['crop_id'], 'artificial_same_form_round_trip')
    for offer in offers.values():
        require(offer['scenario_id'] == scenario['scenario_id'] and offer['crop_id'] in balances, 'cross_scenario_offer')
        require(offer['is_available'] == 1 and offer['data_class'] == 'SIMULATED', 'unavailable_or_unlabeled_offer')
    fixture = case['curated_realization']
    exports = number(fixture['exported_t'])
    import_order = number(fixture['import_ordered_t'])
    arrivals = number(fixture['import_arrived_t'])
    delivered = number(fixture['delivered_kg'])
    require(exports <= min(max(Decimal(0), balances[export['crop_id']]), number(export['capacity_t'])), 'oversized_export')
    require(import_order <= min(max(Decimal(0), -balances[supplier['crop_id']]), number(supplier['capacity_t'])), 'oversized_import')
    require(delivered <= 1000 * arrivals <= 1000 * import_order, 'delivery_exceeds_arrived_or_ordered')
    require({crop: Decimal(value) for crop, value in fixture['pretrade_balance_t_by_form'].items()} == balances,
            'pretrade_balance_mismatch')
    rest = {export['crop_id']: max(Decimal(0), exports - balances[export['crop_id']]),
            supplier['crop_id']: max(Decimal(0), -balances[supplier['crop_id']] - arrivals)}
    require({crop: number(value) for crop, value in fixture['remaining_protected_shortfall_t_by_form'].items()} == rest,
            'protected_shortfall_mismatch')

    export_price = number(export['quote_pkr_per_t'], positive=True)
    procurement = number(export['procurement_pkr_per_t'])
    expenses = number(export['other_cost_pkr_per_t'])
    require(not exports or procurement >= number(export['farm_floor_pkr_per_t']), 'below_farmer_floor')
    require(money_minor_units(exports * (procurement + expenses)) <= scenario['working_capital_minor'], 'export_working_capital')
    profit = exports * (export_price - procurement - expenses)
    require(Decimal(fixture['commercial_profit_pkr']) == profit, 'commercial_profit_mismatch')
    projected = money_minor_units(max(profit, Decimal(0)) * rate(scenario['contribution_rate']))
    require(fixture['projected_contribution_minor'] == projected, 'projected_contribution_mismatch')
    collected = fixture['collected_contribution_minor']
    require(collected == (projected if fixture['collection_status'] == 'collected' else 0), 'uncollected_contribution_spent')
    require(fixture['uncollected_contribution_minor'] == projected - collected, 'uncollected_contribution_mismatch')
    receipt = money_minor_units(Decimal(collected) / 100 * rate(scenario['allocation_rate']))
    require(receipt == fixture['allocated_fund_receipt_minor'], 'fund_receipt_mismatch')

    usd = number(supplier['foreign_payable_usd_per_t'], positive=True)
    fx = number(scenario['fx_pkr_per_usd'], positive=True)
    landed_t = usd * fx + number(supplier['other_cost_pkr_per_t'])
    require(usd * fx == number(supplier['quote_pkr_per_t']), 'fx_conversion_mismatch')
    order_minor = money_minor_units(import_order * landed_t)
    order_usd = money_minor_units(import_order * usd)
    require(order_minor == fixture['order_financed_minor'] <= scenario['import_budget_minor'], 'independent_import_financing')
    require(order_usd == fixture['order_fx_minor_usd'] <= scenario['fx_budget_minor_usd'], 'foreign_exchange_budget')
    support = number(fixture['subsidy_pkr_per_kg'])
    require(support <= min(landed_t / 1000, number(scenario['policy_settings']['support_cap_pkr_kg'])), 'subsidy_cap')
    require(number(fixture['effective_landed_pkr_per_kg']) + support == landed_t / 1000, 'effective_cost_mismatch')
    committed, paid = fixture['committed_minor'], fixture['paid_minor']
    require(committed == money_minor_units(arrivals * 1000 * support) and paid == money_minor_units(delivered * support),
            'commitment_or_payment_mismatch')
    available = scenario['opening_fund_minor'] + receipt
    require(0 <= paid <= committed <= available, 'fund_overspend')
    require(fixture['cash_minor'] == available - paid and fixture['outstanding_minor'] == committed - paid
            and fixture['available_to_commit_minor'] == available - committed, 'fiscal_reconciliation_mismatch')

    events = case['illustrative_events']
    ids = {event['event_id'] for event in events}
    require(len(ids) == len(events) and all(event['scope'] == scenario['scenario_id'] and
            event['data_class'] == 'SIMULATED' and event['source_id'] == scenario['source_id']
            for event in events), 'duplicate_or_mislabeled_policy_event')
    kinds = [event['kind'] for event in events]
    require(len(kinds) == len(set(kinds)), 'duplicate_policy_stage')
    for gate, dependent in (('simulated_approval', 'export_execution'), ('simulated_approval', 'import_order'),
                            ('export_execution', 'contribution_collection'), ('contribution_collection', 'public_allocation_receipt'),
                            ('import_order', 'import_payment'), ('import_payment', 'import_arrival'),
                            ('import_arrival', 'distribution_delivery'), ('import_arrival', 'subsidy_commitment'),
                            ('subsidy_commitment', 'subsidy_payment'), ('distribution_delivery', 'subsidy_payment')):
        require(dependent not in kinds or (gate in kinds and kinds.index(gate) < kinds.index(dependent)), 'out_of_order_policy_event')


def validate_policy_dataset(bundle, forms):
    cases = bundle['cases']
    expected = {f'P{index:02d}' for index in range(1, 13)}
    require(len(cases) == len(expected) and {case['scenario']['scenario_id'] for case in cases} == expected, 'missing_policy_cases')
    for case in cases:
        validate_policy_case(case, forms)
