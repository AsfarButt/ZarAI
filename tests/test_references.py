import subprocess
import unittest
from collections import Counter
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

from core.catalog import load_forms, require_same_form, resolve_form
from core.data_files import ROOT, read_csv, read_json, sha256_file
from core.references import PriceInput, normalize_price, resolve_price_duplicates
from core.split_plan import summarize_series
from core.units import acres, foreign_price_pkr_per_tonne, mass_kg, money_minor_units, price_pkr_per_kg, rate, yield_kg_per_acre

DATA = ROOT / 'data'


def price_fixture():
    return PriceInput('ISOLATED_TEST_INPUT', 'row_1', 'WHEAT_GRAIN', 'FIXTURE_MARKET', 'Fictional market',
                      '2026-01-01', 'test_grade', 'wholesale_fqp', 'daily', '3700', 'PKR/40 kg', 'Wheat grain')


class ReferenceAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.forms = load_forms()
        cls.manifest = {row['source_id']: row for row in read_csv(DATA / 'manifests/sources.csv')}
        cls.yields = list(read_csv(DATA / 'processed/yield_references.csv'))
        cls.prices = list(read_csv(DATA / 'processed/market_prices.csv'))

    def test_fnd_01_authorization_and_resources(self):
        kickoff = (ROOT / 'docs/kickoff.md').read_text(encoding='utf-8')
        for phrase in ('team confirmed', '06:00 PKT', 'official kickoff is undocumented', 'A:\\Hackathon',
                       'Python 3.12.10', 'SQLite 3.49.1', 'Git 2.56.1'):
            self.assertIn(phrase.lower(), kickoff.lower())
        output = subprocess.check_output(
            ['git', 'log', '--reverse', '--format=%cI', '--', 'docs/kickoff.md', 'storage/migrations/001_initial.sql'],
            cwd=ROOT, encoding='utf-8',
        )
        local_start = datetime.fromisoformat('2026-12-12T03:39:27+05:00')
        cutoff = datetime.fromisoformat('2026-12-12T06:00:00+05:00')
        self.assertTrue(output.splitlines())
        self.assertTrue(all(local_start <= datetime.fromisoformat(raw) < cutoff for raw in output.splitlines()[:2]))

    def test_fnd_02_actual_source_files_and_rights(self):
        actual_by_source = Counter(row['source_id'] for row in self.prices + self.yields)
        for source in self.manifest.values():
            sid = source['source_id']
            with self.subTest(source=sid):
                self.assertTrue(source['license_terms'])
                self.assertEqual(actual_by_source[sid], int(source['accepted_rows']))
                if source['pipeline_role'] in {'yield', 'price'}:
                    path = DATA / 'raw' / source['raw_file']
                    self.assertGreater(path.stat().st_size, 0)
                    self.assertEqual(sha256_file(path), source['sha256'])
                    self.assertTrue(source['terms_url'] and source['inspected_schema'])
                    self.assertGreater(actual_by_source[sid], 0)
                    self.assertEqual(int(source['raw_rows']), int(source['accepted_rows']) + int(source['excluded_rows'])
                                     + int(source['quarantined_rows']) + int(source['deduplicated_rows']))
        self.assertEqual(self.manifest['AMIS_DAILY_MIRROR_2026_07']['status'], 'blocked')
        pbs_lahore = next(row for row in self.prices if row['market_id'] == 'PK_PB_PBS_CITY_LAH'
                          and row['crop_id'] == 'WHEAT_GRAIN' and row['period_end'] == '2024-07-31')
        self.assertEqual(pbs_lahore['original_value'], '7625.00')
        self.assertEqual(pbs_lahore['price_pkr_per_kg'], '76.25')
        pbs_faisalabad = next(row for row in self.yields if row['district_id'] == 'PK_PB_PBS_034'
                             and row['crop_id'] == 'WHEAT_GRAIN' and row['period'] == '2024-25')
        self.assertEqual(Decimal(pbs_faisalabad['area_acres']), Decimal('612820.4'))
        self.assertAlmostEqual(float(pbs_faisalabad['yield_kg_per_acre']), 1532.341, places=2)

    def test_fnd_03_nine_categories_and_form_coverage(self):
        actual = {row['category'] for row in self.forms.values()}
        self.assertEqual(actual, {'WHEAT', 'RICE', 'MAIZE', 'COTTON', 'SUGARCANE', 'POTATO', 'ONION', 'TOMATO', 'PULSES'})
        split_pairs = [('RICE_PADDY', 'RICE_MILLED'), ('MAIZE_DRY_GRAIN', 'MAIZE_FRESH_COBS'),
                       ('COTTON_SEED', 'COTTON_LINT'), ('SUGARCANE_CANE', 'SUGARCANE_REFINED_SUGAR'),
                       ('PULSES_CHICKPEA', 'PULSES_LENTIL'), ('POTATO_FRESH', 'POTATO_STORED'), ('ONION_FRESH', 'ONION_STORED')]
        for left, right in split_pairs:
            with self.subTest(forms=(left, right)):
                self.assertNotEqual(self.forms[left]['form'], self.forms[right]['form'])
                self.assertEqual(self.forms[left]['category'], self.forms[right]['category'])
        self.assertEqual(resolve_form('گندم', self.forms), 'WHEAT_GRAIN')
        self.assertEqual(resolve_form('دھان', self.forms), 'RICE_PADDY')
        catalog = {row['crop_id']: row for row in read_csv(DATA / 'processed/crop_catalog.csv')}
        self.assertEqual(set(catalog), set(self.forms))
        self.assertEqual(catalog['RICE_PADDY']['forecast_coverage'], 'unsupported')
        self.assertEqual(catalog['RICE_PADDY']['price_coverage'], 'unavailable')
        self.assertEqual(catalog['WHEAT_GRAIN']['wholesale_price_coverage'], 'dated_reference')

    def test_fnd_04_independent_unit_and_yield_values(self):
        self.assertEqual(mass_kg('120', 'maund'), Decimal(4800))
        self.assertEqual(mass_kg('1', 't'), Decimal(1000))
        self.assertEqual(acres('1', 'ha'), Decimal('2.47105'))
        self.assertEqual(yield_kg_per_acre(4500, 3), Decimal(1500))
        self.assertEqual(price_pkr_per_kg('3700', 'PKR/40 kg'), Decimal('92.50'))
        self.assertEqual(price_pkr_per_kg('11599.71', 'PKR/100 kg'), Decimal('115.9971'))
        self.assertEqual(foreign_price_pkr_per_tonne(350, 'USD/t', fx_pkr_per_usd=280, fx_basis='fixture'), Decimal(98000))
        self.assertEqual(money_minor_units('1.005'), 100)
        self.assertEqual(money_minor_units('1.015'), 102)

    def test_fnd_05_invalid_or_ambiguous_unit_form_and_values(self):
        for value, unit in [('4', 'sack'), ('7', 'cob'), ('NaN', 'kg'), ('Infinity', 'kg'), ('-1', 'kg')]:
            with self.subTest(value=value, unit=unit), self.assertRaises(ValueError):
                mass_kg(value, unit)
        for wrong in ('rice', 'مکئی', 'unknown'):
            with self.subTest(alias=wrong), self.assertRaises(ValueError):
                resolve_form(wrong, self.forms)
        with self.assertRaisesRegex(ValueError, 'forms differ'):
            require_same_form('RICE_PADDY', 'RICE_MILLED', self.forms)
        with self.assertRaises(ValueError):
            normalize_price(replace(price_fixture(), unit='PKR/bag'), self.forms)
        with self.assertRaises(ValueError):
            foreign_price_pkr_per_tonne(200, 'USD/t', fx_pkr_per_usd=0, fx_basis='fixture')
        with self.assertRaises(ValueError):
            yield_kg_per_acre(4500, 0)
        with self.assertRaises(ValueError):
            rate('1.001')

    def test_fnd_06_duplicate_and_conflict_audit(self):
        raw = price_fixture()
        first = normalize_price(raw, self.forms)
        identical = normalize_price(replace(raw, source_row='row_2', value='3700.00'), self.forms)
        conflict = normalize_price(replace(raw, source_row='row_3', value='3800'), self.forms)
        kept, audit = resolve_price_duplicates([first, identical])
        self.assertEqual(kept, [first])
        self.assertEqual([(row['source_row'], row['outcome']) for row in audit], [('row_2', 'deduplicated')])
        kept, audit = resolve_price_duplicates([first, identical, conflict])
        self.assertEqual(kept, [])
        self.assertEqual({row['source_row'] for row in audit}, {'row_1', 'row_2', 'row_3'})
        self.assertEqual({row['reason'] for row in audit}, {'conflicting_price_duplicate'})

    def test_fnd_07_provenance_and_real_series_exclusion(self):
        for row in self.yields + self.prices:
            self.assertEqual(row['data_class'], 'REAL')
            self.assertEqual(self.manifest[row['source_id']]['data_class'], 'REAL')
            for field in ('source_id', 'source_row', 'scope', 'unit', 'derivation', 'reported_commodity'):
                self.assertTrue(row[field], field)
            self.assertTrue(row.get('observation_date', row.get('period')))
        prices = [row for row in self.prices if row['source_id'] == 'WFP_PAK_FOOD_2026_12']
        self.assertEqual({row['quote_type'] for row in prices}, {'retail_observed'})
        self.assertEqual({row['grade'] for row in prices}, {'UNKNOWN'})
        with self.assertRaises(ValueError):
            normalize_price(replace(price_fixture(), data_class='SIMULATED'), self.forms)
        with self.assertRaises(ValueError):
            summarize_series([dict(self.prices[0], data_class='SIMULATED')])
        simulated = read_json(DATA / 'simulated/farm_scenarios.json')['records']
        classes = {row['calibration']['data_class'] for row in simulated}
        self.assertEqual(classes, {'ESTIMATED', 'SIMULATED'})
        self.assertEqual({row['data_class'] for row in simulated}, {'SIMULATED'})

    def test_fnd_08_actual_chronology_and_no_future_fill(self):
        plan = read_json(DATA / 'manifests/split_plan.json')
        self.assertEqual(plan, summarize_series(self.prices))
        candidates = [row for row in plan['series'] if row['status'] == 'forecast_candidate']
        self.assertGreater(len(candidates), 0)
        self.assertEqual({series['quote_type'] for series in candidates}, {'retail_observed'})
        self.assertTrue(any(series['quote_type'].startswith('wholesale') and series['status'] == 'reference_only'
                            for series in plan['series']))
        self.assertEqual(plan['lag_periods'], [1, 7, 30])
        self.assertEqual(plan['feature_modes']['daily']['horizon'], 7)
        self.assertEqual(plan['feature_modes']['monthly']['horizon'], 1)
        for series in candidates:
            key = '|'.join((series['source_id'], series['quote_type'], series['frequency']))
            self.assertEqual(series['split_cutoffs'], plan['common_cutoffs'][key])
            split = series['splits']
            self.assertLess(split['train']['end'], split['validation']['start'])
            self.assertLess(split['validation']['end'], split['test']['start'])
            comparable = [row for row in self.prices if all(row[column] == series[column] for column in
                          ('source_id', 'crop_id', 'market_id', 'grade', 'quote_type', 'frequency'))]
            periods = {row['period_end'] for row in comparable}
            indices = {int(period[:4]) * 12 + int(period[5:7]) for period in periods}
            for result in split.values():
                aligned = [value for value in periods if result['start'] <= value <= result['end']]
                exact = 0
                for target in aligned:
                    origin = int(target[:4]) * 12 + int(target[5:7]) - 1
                    if {origin, origin - 1, origin - 7, origin - 30} <= indices:
                        exact += 1
                self.assertEqual(result['count'], len(aligned))
                self.assertEqual(result['all_required_lags'], exact)
                self.assertTrue(date.fromisoformat(result['start']))
