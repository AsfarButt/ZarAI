import copy
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from decimal import Decimal
from pathlib import Path

from core.catalog import load_forms
from core.data_files import ROOT, read_json, sha256_file
from core.simulation_validation import (FixtureInvalid, quote_availability, validate_annual_balance,
                                        validate_farm_dataset, validate_farm_record, validate_policy_case,
                                        validate_policy_dataset)
from scripts.generate_simulation import generate
from storage.database import (SCHEMA_VERSION, TABLE_KEYS, connect, import_references, initialize, insert_exact,
                              reset_simulated_scenario, transaction)
from storage.demo_seed import import_demo

DATA = ROOT / 'data'


def seed_db(path):
    initialize(path)
    with closing(connect(path)) as connection:
        import_references(connection, DATA)
        import_demo(connection, DATA)


def snapshot(connection, table, scenario=None):
    query = f'SELECT * FROM {table}'
    values = ()
    if scenario is not None:
        query += ' WHERE scenario_id = ?'
        values = (scenario,)
    return [tuple(row) for row in connection.execute(query + ' ORDER BY rowid', values)]


class SimulationAndStorageAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.forms = load_forms()
        cls.farm = read_json(DATA / 'simulated/farm_scenarios.json')
        cls.policy = read_json(DATA / 'simulated/annual_policy_cases.json')
        cls.policies = {case['scenario']['scenario_id']: case for case in cls.policy['cases']}
        cls.temp = tempfile.TemporaryDirectory(prefix='fasalhaq-test-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.db = Path(cls.temp.name) / 'foundation.sqlite3'
        seed_db(cls.db)

    def test_fnd_09_reproducible_seed_and_source_snapshot(self):
        config = DATA / 'config/simulation.json'
        policy = DATA / 'config/policy_cases.json'
        self.assertEqual(self.farm['seed'], 42)
        self.assertEqual(self.farm['config_sha256'], sha256_file(config))
        self.assertEqual(self.farm['reference_sha256'], sha256_file(DATA / 'processed/yield_references.csv'))
        with tempfile.TemporaryDirectory(prefix='fasalhaq-generate-') as directory:
            first, second = (Path(directory) / part for part in ('first', 'second'))
            with redirect_stdout(io.StringIO()):
                generate(config, policy, DATA, first)
                generate(config, policy, DATA, second)
            for name in ('farm_scenarios.json', 'annual_policy_cases.json'):
                with self.subTest(file=name):
                    self.assertEqual(sha256_file(first / name), sha256_file(second / name))
                    self.assertEqual(sha256_file(first / name), sha256_file(DATA / 'simulated' / name))

    def test_fnd_10_scenario_diversity_and_stress_cases(self):
        required_outcomes = {'local_better', 'local_worse', 'equal', 'no_comparable_alternative'}
        farms = self.farm['records']
        self.assertGreaterEqual(len(farms), 200)
        self.assertEqual({row['comparison_outcome'] for row in farms}, required_outcomes)
        forms = {row['lot']['crop_id'] for row in farms}
        self.assertEqual(len({self.forms[form]['category'] for form in forms}), 9)
        for form in forms:
            self.assertEqual({row['comparison_outcome'] for row in farms if row['lot']['crop_id'] == form}, required_outcomes)
        self.assertTrue(any(row['farmer_remaining_kg'] == 0 for row in farms))
        self.assertTrue(any(row['farmer_remaining_kg'] > 0 for row in farms))
        self.assertEqual(set(self.policies), {f'P{i:02d}' for i in range(1, 13)})
        expect = {
            'P01': (10000, 5000, 5000), 'P02': (0, 5000, 5000), 'P03': (0, 5000, 5000),
            'P04': (0, 5000, 5000), 'P05': (10000, 5000, 5000), 'P06': (10000, 2500, 2500),
            'P07': (4000, 2000, 2000), 'P08': (10000, 5000, 5000), 'P09': (4000, 5000, 5000),
            'P10': (10000, 4000, 4000), 'P11': (10000, 5000, 5000), 'P12': (10000, 5000, 2500),
        }
        for case_id, quantities in expect.items():
            with self.subTest(case=case_id):
                case = self.policies[case_id]
                actual = case['curated_realization']
                self.assertEqual(tuple(int(actual[key]) for key in ('exported_t', 'import_ordered_t', 'import_arrived_t')), quantities)
                self.assertEqual(set(case['comparison_baselines']), {'no_intervention', 'feasible_trade_without_cross_subsidy'})
        self.assertEqual(self.policies['P02']['curated_realization']['allocated_fund_receipt_minor'], 0)
        self.assertEqual(self.policies['P03']['annual_balances'][0]['protected_reserve_t'], 20000)
        p04 = self.policies['P04']['offers'][0]
        self.assertEqual(int(p04['quote_pkr_per_t']) - int(p04['procurement_pkr_per_t']) - int(p04['other_cost_pkr_per_t']), -5000)
        self.assertEqual(self.policies['P05']['curated_realization']['allocated_fund_receipt_minor'], 0)
        self.assertEqual(self.policies['P08']['annual_balances'][1]['domestic_requirement_t'], 85000)
        self.assertEqual(self.policies['P09']['annual_balances'][0]['separately_accounted_losses_t'], 6000)
        self.assertEqual(self.policies['P10']['curated_realization']['landed_pkr_per_kg'], '150')
        pending = self.policies['P11']['curated_realization']
        self.assertGreater(pending['projected_contribution_minor'], 0)
        self.assertEqual((pending['paid_minor'], pending['allocated_fund_receipt_minor']), (0, 0))
        self.assertEqual(pending['uncollected_contribution_minor'], 3000000000)
        partial = self.policies['P12']['curated_realization']
        self.assertEqual((partial['delivered_kg'], partial['available_to_commit_minor'], partial['outstanding_minor']),
                         ('1500000', 0, 960000000))
        for name, rice_shortfall in (('P06', '2500'), ('P07', '3000'), ('P08', '5000'), ('P10', '1000'), ('P12', '2500')):
            self.assertEqual(self.policies[name]['curated_realization']['remaining_protected_shortfall_t_by_form']['RICE_MILLED'],
                             rice_shortfall)

    def test_fnd_11_normal_data_and_isolated_invalid_fixtures(self):
        validate_farm_dataset(self.farm, self.forms)
        validate_policy_dataset(self.policy, self.forms)
        invalid = read_json(DATA / 'fixtures/invalid_farm_cases.json')
        self.assertEqual(invalid['scope'], 'isolated_test_only')
        sample = self.farm['records'][0]
        scenario_id = self.farm['scenario']['scenario_id']
        executed_fixtures = []
        for definition in invalid['fixtures']:
            change = definition['change']
            record = copy.deepcopy(sample)
            with self.subTest(case=definition['id']):
                match change:
                    case 'duplicate_lot' | 'duplicate_sale':
                        bundle = copy.deepcopy(self.farm)
                        field = 'lot_id' if change == 'duplicate_lot' else 'sale_id'
                        key = 'lot' if change == 'duplicate_lot' else 'sale'
                        bundle['records'][1][key][field] = sample[key][field]
                        with self.assertRaises(FixtureInvalid) as result:
                            validate_farm_dataset(bundle, self.forms)
                    case 'unavailable_transport':
                        record['quotes'][1]['transport_available'] = False
                        self.assertEqual(quote_availability(record['quotes'][1], record['lot']['crop_id'], record['as_of']),
                                         definition['expected_issue'])
                        record['comparison_outcome'] = definition['expected_comparison']
                        validate_farm_record(record, scenario_id, self.forms)
                        executed_fixtures.append(definition['id'])
                        continue
                    case _:
                        match change:
                            case 'ambiguous_mass_unit':
                                record['quotes'][1]['mass_unit'] = definition['value']
                            case 'stale_quote':
                                record['quotes'][1]['observation_date'] = definition['value']
                            case 'mismatched_form':
                                record['quotes'][1]['crop_id'] = definition['value']
                            case 'unconfirmed_sale':
                                record['sale']['confirmation_id'] = ''
                            case 'implausible_actual_yield':
                                record['lot']['actual_kg'] *= definition['multiplier']
                            case 'oversale':
                                record['sale']['accepted_kg'] = record['lot']['actual_kg'] + definition['excess_kg']
                            case _:
                                self.fail(f'unmapped invalid fixture: {change}')
                        with self.assertRaises(FixtureInvalid) as result:
                            validate_farm_record(record, scenario_id, self.forms)
                self.assertEqual(result.exception.code, definition['expected_issue'])
                executed_fixtures.append(definition['id'])
        self.assertEqual(len(executed_fixtures), 9)
        with closing(connect(self.db, readonly=True)) as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM sales').fetchone()[0], len(self.farm['records']))
            self.assertEqual(connection.execute('SELECT count(*) FROM trade_events').fetchone()[0], 0)

    def test_fnd_12_init_twice_persistence_and_constraints_enabled(self):
        with closing(connect(self.db, readonly=True)) as connection:
            before = {table: snapshot(connection, table) for table in TABLE_KEYS}
        for _ in range(2):
            self.assertEqual(initialize(self.db), SCHEMA_VERSION)
            with closing(connect(self.db)) as connection:
                import_references(connection, DATA)
                import_demo(connection, DATA)
        with closing(connect(self.db, readonly=True)) as connection:
            tables = {row['name'] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            self.assertEqual(tables, set(TABLE_KEYS))
            self.assertEqual(len(tables), 19)
            self.assertEqual(connection.execute('PRAGMA foreign_keys').fetchone()[0], 1)
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual({table: snapshot(connection, table) for table in TABLE_KEYS}, before)
            self.assertGreater(len(before['market_prices']), 0)
            self.assertGreater(len(before['crop_lots']), 0)
            self.assertFalse(before['model_registry'])

    def test_fnd_13_invalid_keys_quantity_transactions_and_immutable_refs(self):
        with closing(connect(self.db)) as connection:
            before = {table: snapshot(connection, table) for table in ('inventory_movements', 'sales', 'market_prices', 'audit_events')}
            base = dict(connection.execute('SELECT * FROM inventory_movements LIMIT 1').fetchone())
            invalid = [dict(base, scenario_id='MISSING_SCENARIO'),
                       dict(base, movement_id='DUPLICATE_EVENT_KEY'),
                       dict(base, movement_id='NEGATIVE_MASS', idempotency_key='INVALID_MASS', quantity_kg=-1.0),
                       dict(base, movement_id='INFINITE_MASS', idempotency_key='INVALID_INF', quantity_kg=float('inf'))]
            for change in invalid:
                with self.subTest(change=change['movement_id']):
                    with self.assertRaises(sqlite3.IntegrityError), transaction(connection):
                        columns = ', '.join(change)
                        connection.execute(f'INSERT INTO inventory_movements ({columns}) VALUES ({", ".join("?" for _ in change)})',
                                           tuple(change.values()))
            with self.assertRaises(sqlite3.IntegrityError), transaction(connection):
                connection.execute("UPDATE market_prices SET price_pkr_per_kg='1' WHERE rowid=1")
            with self.assertRaises(sqlite3.IntegrityError), transaction(connection):
                connection.execute('INSERT OR REPLACE INTO market_prices SELECT * FROM market_prices WHERE rowid=1')
            before_audit = len(before['audit_events'])
            with self.assertRaises(sqlite3.IntegrityError), transaction(connection):
                event = dict(connection.execute('SELECT * FROM audit_events LIMIT 1').fetchone(), audit_event_id='ROLLBACK_TEST')
                insert_exact(connection, 'audit_events', [event])
                self.assertEqual(connection.execute('SELECT count(*) FROM audit_events').fetchone()[0], before_audit + 1)
                connection.execute('UPDATE inventory_movements SET quantity_kg=0 WHERE rowid=1')
            self.assertEqual({table: snapshot(connection, table) for table in before}, before)
            with self.assertRaisesRegex(sqlite3.IntegrityError, 'FOREIGN KEY'), transaction(connection):
                connection.execute('''
                    INSERT INTO policy_plans (scenario_id,plan_id,scenario_version,input_digest,objective_order,
                        solver_status,planned_flows,planned_costs,unmet_needs,validation,created_at) VALUES ('P01','ISOLATED_PLAN',1,?,
                        '[]','feasible_partial','{}','{}','{}','{}','2026-01-01T08:00:00Z')
                ''', ('0' * 64,))
                connection.execute('''
                    INSERT INTO trade_events (scenario_id,event_id,plan_id,offer_id,idempotency_key,direction,event_type,
                        quantity_t,farmer_procurement_minor,other_expenses_minor,gross_export_minor,commercial_profit_minor,
                        contribution_minor,import_invoice_minor,status,occurred_at,confirmation_id)
                        VALUES ('P01','PENDING_EXPORT','ISOLATED_PLAN','P01_EXPORT',
                        'PENDING_EXPORT','export','export_executed',10,60000000,10000000,85000000,
                        15000000,3000000,0,'pending','2026-01-01T08:00:00Z','ISOLATED_CONFIRMATION')
                ''')
                connection.execute('''
                    INSERT INTO fund_ledger VALUES ('P01','UNFUNDED_RECEIPT','ISOLATED_PLAN','PENDING_EXPORT',
                        'receipt',3000000,'PKR','UNFUNDED_RECEIPT',NULL,'contribution_collected','2026-01-01T08:00:00Z')
                ''')
            for table in ('trade_events', 'fund_ledger', 'policy_plans'):
                self.assertEqual(snapshot(connection, table), [])

    def test_fnd_14_reset_isolation_and_immutable_references(self):
        with tempfile.TemporaryDirectory(prefix='fasalhaq-isolation-') as directory:
            path = Path(directory) / 'isolated.sqlite3'
            with closing(connect(self.db, readonly=True)) as original, closing(connect(path)) as copy_db:
                original.backup(copy_db)
                reference_tables = ('sources', 'crops', 'yield_references', 'market_prices')
                before = {table: snapshot(copy_db, table) for table in reference_tables}
                other = snapshot(copy_db, 'annual_balances', 'P02')
                old = snapshot(copy_db, 'annual_balances', 'P01')
                old_farm = snapshot(copy_db, 'sales', 'FARM_COHORT_V1')
                reset_simulated_scenario(copy_db, 'P01', 'P01_RESET', '2026-01-02T00:00:00Z')
                reset_simulated_scenario(copy_db, 'FARM_COHORT_V1', 'FARM_RESET', '2026-01-02T00:00:00Z')
                with self.assertRaises(ValueError):
                    reset_simulated_scenario(copy_db, 'P01', 'P01_RESET', '2026-01-02T00:00:00Z')
                self.assertEqual(snapshot(copy_db, 'annual_balances', 'P02'), other)
                self.assertEqual(snapshot(copy_db, 'annual_balances', 'P01'), old)
                self.assertEqual(snapshot(copy_db, 'sales', 'FARM_COHORT_V1'), old_farm)
                self.assertEqual([row[1:] for row in snapshot(copy_db, 'annual_balances', 'P01_RESET')], [row[1:] for row in old])
                self.assertEqual(snapshot(copy_db, 'annual_balances', 'FARM_RESET'), [])
                self.assertEqual(snapshot(copy_db, 'sales', 'FARM_RESET'), [])
                self.assertEqual({table: snapshot(copy_db, table) for table in reference_tables}, before)

    def test_fnd_15_scoped_annual_accounting_and_domestic_transfer(self):
        case = self.policies['P01']
        maize, rice = case['annual_balances']
        self.assertEqual(validate_annual_balance(maize, case['scenario'], self.forms), Decimal(10000))
        self.assertEqual(validate_annual_balance(rice, case['scenario'], self.forms), Decimal(-5000))
        for wrong in (dict(maize, supply_basis='official_reference'), dict(maize, period_end='2025-12-31')):
            with self.assertRaises(FixtureInvalid):
                validate_annual_balance(wrong, case['scenario'], self.forms)
        bad = copy.deepcopy(case)
        bad['offers'][1]['crop_id'] = 'RICE_PADDY'
        with self.assertRaises(FixtureInvalid):
            validate_policy_case(bad, self.forms)
        with closing(connect(self.db, readonly=True)) as connection:
            ledgers = connection.execute('''
                SELECT crop_id, SUM(actual_kg) AS harvested, SUM(accepted_kg) AS domestic_sales
                FROM crop_lots JOIN sales USING (scenario_id, lot_id)
                WHERE scenario_id='FARM_COHORT_V1' GROUP BY crop_id
            ''').fetchall()
            for row in ledgers:
                actual = connection.execute('''
                    SELECT annual_production_t, executed_export_t, supply_basis FROM annual_balances
                    WHERE scenario_id='FARM_COHORT_V1' AND crop_id=?
                ''', (row['crop_id'],)).fetchone()
                self.assertAlmostEqual(actual['annual_production_t'] * 1000, row['harvested'], places=6)
                self.assertGreater(row['domestic_sales'], 0)
                self.assertEqual(actual['executed_export_t'], 0)
                self.assertEqual(actual['supply_basis'], 'registered_cohort')

    def test_fnd_16_independent_roadmap_arithmetic(self):
        examples = read_json(DATA / 'fixtures/worked_examples.json')
        farmer = examples['farmer']
        inp = {key: Decimal(value) for key, value in farmer['inputs'].items()}
        want = {key: Decimal(value) for key, value in farmer['expected'].items()}
        q = inp['actual_harvest_maunds']
        local = q * inp['local_price_pkr_per_maund']
        mandi = q * inp['mandi_price_pkr_per_maund']
        commission = mandi * inp['mandi_commission_rate']
        costs = commission + inp['mandi_transport_pkr'] + inp['mandi_other_cost_pkr']
        net = mandi - costs
        actual = q * inp['kg_per_maund']
        expected = dict(estimated_harvest_kg=inp['acreage'] * inp['reference_yield_kg_per_acre'],
                        actual_harvest_kg=actual, local_price_pkr_per_kg=inp['local_price_pkr_per_maund'] / inp['kg_per_maund'],
                        mandi_price_pkr_per_kg=inp['mandi_price_pkr_per_maund'] / inp['kg_per_maund'], local_net_pkr=local,
                        mandi_gross_pkr=mandi, mandi_commission_pkr=commission, mandi_costs_pkr=costs, mandi_net_pkr=net,
                        additional_pkr=net - local, additional_percentage_rounded=((net - local) * 100 / local).quantize(Decimal('0.01')),
                        equivalent_pkr_per_maund=net / q, equivalent_pkr_per_kg=net / actual,
                        farmer_stock_kg=actual - inp['domestic_sale_kg'], domestic_buyer_stock_kg=inp['domestic_sale_kg'],
                        combined_domestic_stock_kg=actual)
        self.assertEqual(expected, want)
        higher = farmer['variants']['higher_local_quote']
        self.assertEqual(q * Decimal(higher['replacement_pkr_per_maund']) - net, Decimal(higher['local_advantage_pkr']))
        higher_freight = farmer['variants']['higher_transport']
        self.assertEqual(local - (net + inp['mandi_transport_pkr'] - Decimal(higher_freight['replacement_pkr'])),
                         Decimal(higher_freight['local_advantage_pkr']))
        self.assertEqual(q * Decimal(farmer['variants']['tie']['local_pkr_per_maund']) - net, 0)

        policy = examples['policy']
        setup = {key: Decimal(value) for key, value in policy['inputs'].items() if key not in {'maize_form', 'rice_form', 'assumptions'}}
        expected = {key: Decimal(value) for key, value in policy['expected'].items()}
        safe = setup['maize_supply_t'] - setup['maize_demand_t'] - setup['maize_reserve_t']
        need = setup['rice_demand_t'] + setup['rice_reserve_t'] - setup['rice_supply_t']
        gross = safe * setup['export_quote_pkr_per_t']
        procurement = safe * setup['export_procurement_pkr_per_t']
        expenses = safe * setup['other_export_cost_pkr_per_t']
        profit = gross - procurement - expenses
        levy = profit * setup['contribution_rate']
        allocated = levy * setup['collected_receipt_allocation_rate']
        kg = need * Decimal(1000)
        landed = setup['rice_landed_pkr_per_kg']
        independent = dict(safe_export_t=safe, import_need_t=need, export_gross_pkr=gross, farmer_procurement_pkr=procurement,
                           export_expenses_pkr=expenses, commercial_profit_pkr=profit, contribution_pkr=levy,
                           retained_profit_pkr=profit-levy, allocated_collected_fund_pkr=allocated,
                           unallocated_government_pkr=levy-allocated, independent_import_financing_pkr=kg*landed,
                           landed_pkr_per_kg=landed, subsidy_pkr_per_kg=allocated/kg,
                           effective_landed_pkr_per_kg=landed-allocated/kg)
        self.assertEqual(independent, expected)
        modeled = self.policies['P01']['curated_realization']
        self.assertEqual(Decimal(modeled['commercial_profit_pkr']), profit)
        self.assertEqual(Decimal(modeled['collected_contribution_minor']) / 100, levy)
        self.assertEqual(Decimal(modeled['allocated_fund_receipt_minor']) / 100, allocated)
        self.assertEqual(Decimal(modeled['order_financed_minor']) / 100, kg * landed)
        self.assertEqual(Decimal(modeled['subsidy_pkr_per_kg']), allocated / kg)
        self.assertEqual(Decimal(modeled['effective_landed_pkr_per_kg']), landed - allocated / kg)
