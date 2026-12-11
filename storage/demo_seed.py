"""Import validated fictional seed inputs only; illustrative policy events stay in fixtures."""

from collections import defaultdict

from core.catalog import load_forms
from core.data_files import read_json, sha256_file
from core.simulation_validation import validate_farm_dataset, validate_policy_dataset
from storage.database import compact_json, insert_exact, transaction


JSON_COLUMNS = {
    'scenarios': ('policy_settings',), 'verification_events': ('flags',),
    'annual_balances': ('source_inputs',), 'sales': ('agreed_terms',),
    'trade_offers': ('commercial_terms',),
}
REAL_COLUMNS = {
    'crop_lots': ('acres', 'estimated_kg', 'actual_kg'),
    'inventory_movements': ('quantity_kg',), 'sales': ('accepted_kg',),
    'annual_balances': ('opening_stock_t', 'annual_production_t', 'arrived_import_t', 'executed_export_t',
                        'separately_accounted_losses_t', 'domestic_requirement_t', 'protected_reserve_t'),
    'trade_offers': ('capacity_t',),
}


def encode_rows(table, originals):
    for original in originals:
        row = dict(original)
        for field in JSON_COLUMNS.get(table, ()):
            row[field] = compact_json(row[field])
        for field in REAL_COLUMNS.get(table, ()):
            if row[field] is not None:
                row[field] = float(row[field])
        yield row


def import_demo(connection, data_root):
    farm = read_json(data_root / 'simulated/farm_scenarios.json')
    policy = read_json(data_root / 'simulated/annual_policy_cases.json')
    if farm['reference_sha256'] != sha256_file(data_root / 'processed/yield_references.csv'):
        raise ValueError('fictional farm bundle references a different normalized yield snapshot')
    forms = load_forms()
    validate_farm_dataset(farm, forms)
    validate_policy_dataset(policy, forms)
    records = defaultdict(list)
    records['scenarios'].append(farm['scenario'])
    for bundle in policy['cases']:
        records['scenarios'].append(bundle['scenario'])
        records['annual_balances'].extend(bundle['annual_balances'])
        records['trade_offers'].extend(bundle['offers'])
    records['annual_balances'].extend(farm['annual_balances'])
    for fixture in farm['records']:
        records['farmers_demo'].append(fixture['farmer'])
        records['crop_lots'].append(fixture['lot'])
        records['verification_events'].extend(fixture['review_events'])
        records['inventory_movements'].extend(fixture['movements'])
        records['sales'].append(fixture['sale'])
    table_order = ('scenarios', 'farmers_demo', 'crop_lots', 'verification_events',
                   'inventory_movements', 'sales', 'annual_balances', 'trade_offers')
    with transaction(connection):
        return {table: insert_exact(connection, table, encode_rows(table, records[table])) for table in table_order}
