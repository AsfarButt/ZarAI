"""Create reproducible fictional farm and curated policy inputs for Step 01."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

import numpy as np

from core.catalog import load_forms
from core.data_files import ROOT, read_csv, read_json, sha256_file, write_json
from core.simulation_validation import validate_farm_dataset, validate_policy_dataset
from core.units import decimal_text, number, rate
from scripts.policy_fixtures import annual_row, create_policy_cases


def draw_integer(rng, bounds):
    low, high = bounds
    if low < 0 or high < low:
        raise ValueError('invalid inclusive generator bounds')
    return int(rng.integers(low, high + 1))


def latest_reference_by_form(path, before_period):
    selected = defaultdict(dict)
    for row in read_csv(path):
        if row['data_class'] != 'REAL':
            raise ValueError('simulation calibration requires source-labeled real references')
        if row['period'] >= before_period or number(row['yield_kg_per_acre']) < 1:
            continue
        crop = row['crop_id']
        district = row['district_id']
        prior = selected[crop].get(district)
        if prior is None or row['period'] > prior['period']:
            selected[crop][district] = row
    return {crop: [rows[key] for key in sorted(rows)] for crop, rows in selected.items()}


def make_cohort(config):
    return dict(
        scenario_id='FARM_COHORT_V1', scenario_version=1, parent_scenario_id=None,
        label='Fictional Punjab smallholder cohort', period_start=config['period_start'],
        period_end=config['period_end'], supply_basis='registered_cohort',
        coverage='Seeded fictional records only; no estimate of Punjab or Pakistan enrollment',
        fx_pkr_per_usd=None, fx_basis=None, opening_fund_minor=0, import_budget_minor=0,
        fx_budget_minor_usd=0, working_capital_minor=0, contribution_rate='0', allocation_rate='0',
        policy_settings={'hypothetical': True, 'scope': 'fictional cohort only'},
        source_id=config['simulation_source_id'], data_class='SIMULATED', created_at=config['simulated_timestamp'],
    )


def make_quotes(rng, config, crop, assumption, outcome, qty):
    mandi_unit = Decimal(draw_integer(rng, assumption['quote_pkr_per_kg']))
    commission_rate = rate(config['commission_rate'])
    freight_per_kg = Decimal(draw_integer(rng, config['freight_pkr_per_kg']))
    other_per_kg = Decimal(draw_integer(rng, config['other_selling_cost_pkr_per_kg']))
    net_unit = mandi_unit * (1 - commission_rate) - freight_per_kg - other_per_kg
    bounds = [int(number(x) * 100) for x in config['comparison_margin_pkr_per_kg']]
    variation = min(Decimal(draw_integer(rng, bounds)) / 100, net_unit / 2)
    local_unit = net_unit
    if outcome == 'local_better':
        local_unit += variation
    elif outcome == 'local_worse':
        local_unit -= variation
    if local_unit <= 0:
        raise ValueError('configured costs and margin made the fictional local quote nonpositive')
    common = dict(crop_id=crop, grade='SIMULATED_EQUAL_GRADE', accepted_kg=qty, mass_unit='kg',
                  observation_date=config['as_of'], data_class='SIMULATED', source_id=config['simulation_source_id'],
                  price_unit='PKR/kg', payment_terms='immediate', quality_deduction_pkr='0')
    local = dict(common, channel='local_buyer', basis='fictional_farm_gate', price_pkr_per_kg=decimal_text(local_unit),
                 transport_available=True, transport_pkr='0', other_cost_pkr='0', commission_rate='0',
                 commission_base='gross_payable')
    mandi = dict(common, channel='mandi_buyer', basis='fictional_wholesale', price_pkr_per_kg=decimal_text(mandi_unit),
                 transport_available=outcome != 'no_comparable_alternative',
                 transport_pkr=decimal_text(freight_per_kg * qty), other_cost_pkr=decimal_text(other_per_kg * qty),
                 commission_rate=decimal_text(commission_rate), commission_base='gross_payable')
    return [local, mandi]


def make_review_events(scenario_id, lot_id, date_time, needs_correction):
    events = [('pending_review', 'validator', 'Fictional lot submitted', [])]
    if needs_correction:
        events.extend([
            ('simulated_rejected', 'simulated_officer', 'Fictional initial declaration incomplete', ['incomplete_draft']),
            ('corrected', 'assisted_user', 'Fictional declaration corrected', []),
            ('pending_review', 'validator', 'Corrected fictional lot submitted', []),
        ])
    events.append(('simulated_approved', 'simulated_officer', 'Explicit simulated review recorded', []))
    return [dict(scenario_id=scenario_id, event_id=f'REVIEW_{lot_id}_{idx:02d}', lot_id=lot_id, outcome=outcome,
                 actor_role=actor_role, reason=reason, flags=flags, occurred_at=date_time)
            for idx, (outcome, actor_role, reason, flags) in enumerate(events, start=1)]


def make_farm_record(rng, config, scenario, references, index, crop, outcome):
    scenario_id = scenario['scenario_id']
    source_id = scenario['source_id']
    date_time = config['simulated_timestamp']
    assumption = config['crop_assumptions'][crop]
    candidate_refs = references.get(crop, ())
    reference = candidate_refs[int(rng.integers(len(candidate_refs)))] if candidate_refs else None
    district = reference['district_id'] if reference else config['district_fallback']
    base_yield = number(reference['yield_kg_per_acre'] if reference else assumption['hypothetical_yield_kg_per_acre'],
                        'reference yield', positive=True)
    acreage = Decimal(draw_integer(rng, config['area_hundredths_acre'])) / 100
    multiplier = Decimal(draw_integer(rng, config['yield_multiplier_hundredths'])) / 100
    estimate = (acreage * base_yield).quantize(Decimal('0.001'), rounding=ROUND_HALF_EVEN)
    actual = int((acreage * base_yield * multiplier).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    fraction = Decimal(draw_integer(rng, config['sale_share_hundredths'])) / 100
    if index % config['whole_harvest_when_index_multiple_of'] == 0:
        fraction = Decimal(1)
    quantity = max(1, int(actual * fraction))
    farmer_id = f'FARM_{index:06d}'
    lot_id = f'LOT_{index:06d}'
    farmer = dict(scenario_id=scenario_id, farmer_id=farmer_id, district_id=district,
                  assisted_mode=int(index % 2 == 0), created_at=date_time)
    estimate_class = 'ESTIMATED' if reference else 'SIMULATED'
    reference_id = reference['reference_id'] if reference else None
    lot = dict(scenario_id=scenario_id, lot_id=lot_id, farmer_id=farmer_id, crop_id=crop,
               district_id=district, season=assumption['season'], period=config['crop_period'],
               acres=decimal_text(acreage), estimated_kg=decimal_text(estimate), actual_kg=actual,
               source_id=source_id, data_class='SIMULATED', reference_id=reference_id,
               registration_key=f'{farmer_id}:{crop}:{config["crop_period"]}', status='simulated_approved',
               created_at=date_time, updated_at=date_time)
    calibration = dict(reference_id=reference_id, data_class=estimate_class, basis='real district lookup' if reference
                       else 'explicit hypothetical assumption', source_id=reference['source_id'] if reference else source_id,
                       period=reference['period'] if reference else config['crop_period'], scope=district,
                       yield_kg_per_acre=decimal_text(base_yield), unit='kg/acre',
                       yield_multiplier=decimal_text(multiplier), derivation='acres multiplied by yield reference')
    reviews = make_review_events(scenario_id, lot_id, date_time,
                                 index % config['corrected_review_when_index_multiple_of'] == 0)
    quotes = make_quotes(rng, config, crop, assumption, outcome, quantity)
    selected = quotes[1] if outcome == 'local_worse' else quotes[0]
    holder = f'farmer:{farmer_id}'
    buyer = f'domestic_buyer:{selected["channel"]}:{index:06d}'
    harvest_event = dict(scenario_id=scenario_id, movement_id=f'MOVE_H_{index:06d}', lot_id=lot_id,
                         movement_type='harvest', quantity_kg=actual, from_holder=None, to_holder=holder,
                         status='confirmed', occurred_at=date_time, idempotency_key=f'HARVEST:{lot_id}', reverses_movement_id=None)
    sale_event = dict(scenario_id=scenario_id, movement_id=f'MOVE_D_{index:06d}', lot_id=lot_id,
                      movement_type='domestic_sale', quantity_kg=quantity, from_holder=holder, to_holder=buyer,
                      status='confirmed', occurred_at=date_time, idempotency_key=f'DOMESTIC_SALE:{lot_id}', reverses_movement_id=None)
    sale = dict(scenario_id=scenario_id, sale_id=f'SALE_{index:06d}', lot_id=lot_id,
                buyer_category=selected['channel'], accepted_kg=quantity,
                agreed_price_pkr_per_kg=selected['price_pkr_per_kg'],
                agreed_terms={'payment': 'immediate', 'simulated': True},
                movement_id=sale_event['movement_id'], movement_type='domestic_sale',
                confirmation_id=f'CONFIRM_{index:06d}', confirmed_at=date_time)
    return dict(
        data_class='SIMULATED', source_id=source_id, scope=f'fictional_cohort:{scenario_id}',
        as_of=config['as_of'], unit='kg', quote_calibration='all quote prices and expenses are hypothetical',
        comparison_outcome=outcome, farmer=farmer, lot=lot, calibration=calibration,
        review_events=reviews, quotes=quotes, movements=[harvest_event, sale_event], sale=sale,
        farmer_remaining_kg=actual - quantity, domestic_buyer_kg=quantity, domestic_total_kg=actual,
    )


def cohort_balances(scenario, records, config):
    lots_by_form = defaultdict(list)
    for record in records:
        lot = record['lot']
        lots_by_form[lot['crop_id']].append(lot)
    balances = []
    for crop, lots in sorted(lots_by_form.items()):
        production = Decimal(sum(lot['actual_kg'] for lot in lots)) / 1000
        demand = production * rate(config['cohort_demand_share'])
        reserve = production * rate(config['cohort_reserve_share'])
        balances.append(annual_row(scenario, crop, decimal_text(production), decimal_text(demand),
                                   decimal_text(reserve), inputs=(lot['lot_id'] for lot in lots)))
    return balances


def generate(config_path, policy_path, data_root, output_dir):
    config = read_json(config_path)
    policy_config = read_json(policy_path)
    reference_path = data_root / 'processed/yield_references.csv'
    references = latest_reference_by_form(reference_path, config['crop_period'])
    forms = load_forms()
    scenario = make_cohort(config)
    crops = tuple(config['crop_assumptions'])
    outcomes = config['outcomes']
    rng = np.random.Generator(np.random.PCG64(config['seed']))
    records = [make_farm_record(rng, config, scenario, references, index + 1, crops[index % len(crops)],
                                outcomes[(index // len(crops)) % len(outcomes)])
               for index in range(config['farm_count'])]
    farm_bundle = dict(version=config['version'], seed=config['seed'], numpy_version=np.__version__,
                       config_sha256=sha256_file(config_path), reference_sha256=sha256_file(reference_path),
                       scenario=scenario, annual_balances=cohort_balances(scenario, records, config), records=records)
    policy_cases = create_policy_cases(policy_config, scenario['source_id'])
    policy_bundle = dict(version=policy_config['version'], config_sha256=sha256_file(policy_path), cases=policy_cases)
    validate_farm_dataset(farm_bundle, forms)
    validate_policy_dataset(policy_bundle, forms)
    if set(crops) != {record['lot']['crop_id'] for record in records}:
        raise ValueError('farm simulation did not cover every configured crop')
    if set(outcomes) != {record['comparison_outcome'] for record in records}:
        raise ValueError('farm simulation did not cover every comparison case')
    write_json(output_dir / 'farm_scenarios.json', farm_bundle)
    write_json(output_dir / 'annual_policy_cases.json', policy_bundle)
    count = Counter(record['comparison_outcome'] for record in records)
    calibrated = sum(record['lot']['reference_id'] is not None for record in records)
    print(f'{len(records)} fictional farm cases, {calibrated} with a real yield reference, outcomes {dict(count)}')
    print(f'{len(policy_cases)} curated policy inputs and {len(farm_bundle["annual_balances"])} fictional cohort balances')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'data/config/simulation.json')
    parser.add_argument('--policy-config', type=Path, default=ROOT / 'data/config/policy_cases.json')
    parser.add_argument('--data-root', type=Path, default=ROOT / 'data')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/simulated')
    args = parser.parse_args()
    generate(args.config, args.policy_config, args.data_root, args.output_dir)


if __name__ == '__main__':
    main()
