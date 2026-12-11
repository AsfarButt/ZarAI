"""Independent registry and inventory regressions on an isolated database."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from core.catalog import load_forms
from core.contracts import Status
from core.data_files import ROOT
from services.croptrace import (CERTIFICATE_LABEL, aggregate_inventory, certificate, correct_harvest,
                                get_lot, record_sale, register_lot, reverse_sale, review_lot)
from storage.database import connect, import_references, initialize, reset_simulated_scenario
from storage.demo_seed import import_demo


class CropTraceAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='fasalhaq-croptrace-')
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'farmer.sqlite3'
        initialize(self.db)
        with closing(connect(self.db)) as connection:
            import_references(connection, ROOT / 'data')
            import_demo(connection, ROOT / 'data')
            reset_simulated_scenario(connection, 'FARM_COHORT_V1', 'S02_TEST', '2026-12-12T00:00:00Z')

    def register(self, actual=4800, **extra):
        return register_lot('S02_TEST', 'LOT_TEST', 'FARM_TEST', 'WHEAT_GRAIN', 'PK_PB_PBS_034',
                            'RABI', '2025-26', 3, actual, confirmed=True, db=self.db, **extra)

    def approved(self):
        self.assertEqual(self.register().status, Status.OK)
        result = review_lot('S02_TEST', 'LOT_TEST', True, 'Simulated reviewer reviewed declared harvest',
                            1, confirmed=True, db=self.db)
        self.assertEqual(result.status, Status.OK, result.errors)
        return result.data['lot_version']

    def sale(self, version, sale_id='SALE_TEST', quantity=2000, **extra):
        return record_sale('S02_TEST', 'LOT_TEST', sale_id, quantity, '77.5', 'local_buyer',
                            version, 'CONFIRM_' + sale_id, confirmed=True, db=self.db, **extra)

    def test_s02_t01_all_nine_categories_register_with_coverage(self):
        seen = set()
        for crop, form in load_forms().items():
            if form['category'] in seen:
                continue
            seen.add(form['category'])
            result = register_lot('S02_TEST', 'LOT_' + crop, 'FARM_' + crop, crop, 'PK_PB_PBS_034',
                                  'RABI', '2025-26', '3', None, confirmed=True, db=self.db)
            self.assertEqual(result.status, Status.OK, result.errors)
        self.assertEqual(len(seen), 9)

    def test_s02_t05_zero_and_unknown_stock_are_distinct(self):
        self.assertEqual(self.register(0).data['actual_kg'], 0)
        review_lot('S02_TEST', 'LOT_TEST', True, 'Confirmed zero harvest', 1,
                   resolve_flags=True, confirmed=True, db=self.db)
        self.assertEqual(self.sale(2).status, Status.BLOCKED)
        result = register_lot('S02_TEST', 'LOT_UNKNOWN', 'FARM_UNKNOWN', 'WHEAT_GRAIN', 'PK_PB_PBS_034',
                              'RABI', '2025-26', 3, None, confirmed=True, db=self.db)
        self.assertIsNone(result.data['actual_kg'])
        review_lot('S02_TEST', 'LOT_UNKNOWN', True, 'Estimate approved only', 1, confirmed=True, db=self.db)
        sale = record_sale('S02_TEST', 'LOT_UNKNOWN', 'SALE_UNKNOWN', 1, 10, 'local_buyer', 2,
                           'CONFIRM_UNKNOWN', confirmed=True, db=self.db)
        self.assertEqual(sale.status, Status.BLOCKED)

    def test_s02_t06_implausible_harvest_requires_resolution(self):
        registered = self.register(1000000)
        self.assertEqual(registered.data['review_state'], 'review_required')
        self.assertEqual(review_lot('S02_TEST', 'LOT_TEST', True, 'Insufficient resolution', 1,
                                    confirmed=True, db=self.db).status, Status.BLOCKED)
        self.assertEqual(self.sale(1).status, Status.BLOCKED)

    def test_s02_t07_duplicate_and_similar_lot(self):
        self.assertEqual(self.register().status, Status.OK)
        self.assertEqual(self.register().status, Status.OK)
        self.assertEqual(self.register(5000).status, Status.BLOCKED)
        similar = register_lot('S02_TEST', 'LOT_SIMILAR', 'FARM_TEST', 'WHEAT_GRAIN', 'PK_PB_PBS_034',
                               'RABI', '2025-26', 3, 4800, confirmed=True, db=self.db)
        self.assertIn('similar_registration_requires_review', similar.data['flags'])

    def test_s02_t08_rejection_and_correction(self):
        self.register()
        rejected = review_lot('S02_TEST', 'LOT_TEST', False, 'Correct actual harvest', 1, confirmed=True, db=self.db)
        self.assertEqual(rejected.data['status'], 'simulated_rejected')
        self.assertEqual(self.sale(2).status, Status.BLOCKED)
        corrected = correct_harvest('S02_TEST', 'LOT_TEST', 5000, 'Corrected fictional total', 2, confirmed=True, db=self.db)
        self.assertEqual(corrected.data['status'], 'pending_review')
        approved = review_lot('S02_TEST', 'LOT_TEST', True, 'Reviewed correction', 3, confirmed=True, db=self.db)
        self.assertEqual(approved.status, Status.OK)
        with closing(connect(self.db, readonly=True)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM verification_events WHERE scenario_id='S02_TEST'").fetchone()[0], 4)

    def test_s02_t09_explicit_approval_and_certificate(self):
        self.register()
        self.assertEqual(review_lot('S02_TEST', 'LOT_TEST', True, 'Review', 1, db=self.db).status, Status.BLOCKED)
        self.assertEqual(review_lot('S02_TEST', 'LOT_TEST', True, 'Review', 1,
                                    confirmed=True, actor_role='validator', db=self.db).status, Status.BLOCKED)
        reviewed = review_lot('S02_TEST', 'LOT_TEST', True, 'Fictional officer confirmation', 1, confirmed=True, db=self.db)
        self.assertEqual(reviewed.status, Status.OK)
        cert = certificate('S02_TEST', 'LOT_TEST', db=self.db)
        self.assertEqual(cert.data['label'], CERTIFICATE_LABEL)
        self.assertIn(CERTIFICATE_LABEL, cert.data['html'])
        self.assertEqual(cert.data['reviews'][-1]['reason'], 'Fictional officer confirmation')

    def test_s02_t20_partial_domestic_sale_conserves_production(self):
        version = self.approved()
        result = self.sale(version)
        self.assertEqual(result.status, Status.OK, result.errors)
        row = aggregate_inventory('S02_TEST', db=self.db).data['rows'][0]
        self.assertEqual((row['confirmed_kg'], row['farm_held_kg'], row['market_held_kg']), ('4800', '2800', '2000'))

    def test_s02_t21_replay_conflict_oversale_and_rollback(self):
        version = self.approved()
        result = self.sale(version)
        self.assertEqual(self.sale(version).status, Status.OK)
        self.assertEqual(self.sale(version, quantity=2001).status, Status.BLOCKED)
        self.assertEqual(self.sale(result.data['lot_version'], 'OVERSALE', 3000).status, Status.BLOCKED)
        with patch('services.croptrace.audit', side_effect=ValueError('injected failure after movement')):
            self.assertEqual(self.sale(result.data['lot_version'], 'ROLLBACK', 100).status, Status.BLOCKED)
        self.assertEqual(get_lot('S02_TEST', 'LOT_TEST', db=self.db).data['farm_held_kg'], '2800')
        with closing(connect(self.db, readonly=True)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM sales WHERE scenario_id='S02_TEST'").fetchone()[0], 1)

    def test_s02_t21_concurrent_writers_cannot_double_spend(self):
        version = self.approved()
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda name: self.sale(version, name, 3000), ['RACE_A', 'RACE_B']))
        self.assertEqual([r.status for r in results].count(Status.OK), 1)
        self.assertEqual(get_lot('S02_TEST', 'LOT_TEST', db=self.db).data['farm_held_kg'], '1800')

    def test_s02_t22_reversal_restores_stock_once(self):
        sale = self.sale(self.approved())
        result = reverse_sale('S02_TEST', 'SALE_TEST', 'REVERSE_TEST', 'Fictional correction',
                               sale.data['lot_version'], confirmed=True, db=self.db)
        self.assertEqual(result.status, Status.OK, result.errors)
        self.assertEqual(result.data['remaining_kg'], '4800')
        again = reverse_sale('S02_TEST', 'SALE_TEST', 'REVERSE_TEST', 'Fictional correction',
                              sale.data['lot_version'], confirmed=True, db=self.db)
        self.assertEqual(again.status, Status.OK)
        other = reverse_sale('S02_TEST', 'SALE_TEST', 'OTHER_REVERSE', 'Fictional correction',
                              result.data['lot_version'], confirmed=True, db=self.db)
        self.assertEqual(other.status, Status.BLOCKED)

    def test_s02_t23_correction_increments_harvest_and_reopens_review(self):
        sale = self.sale(self.approved())
        corrected = correct_harvest('S02_TEST', 'LOT_TEST', 5000, 'Updated declared harvest',
                                    sale.data['lot_version'], confirmed=True, db=self.db)
        self.assertEqual(corrected.data['status'], 'pending_review')
        row = aggregate_inventory('S02_TEST', db=self.db).data['rows'][0]
        self.assertEqual((row['confirmed_kg'], row['farm_held_kg'], row['market_held_kg']), ('5000', '3000', '2000'))
        blocked = correct_harvest('S02_TEST', 'LOT_TEST', 1000, 'Below transferred stock',
                                  corrected.data['lot_version'], confirmed=True, db=self.db)
        self.assertEqual(blocked.status, Status.BLOCKED)
        self.assertEqual(self.sale(corrected.data['lot_version'], 'AFTER_CORRECTION', 100).status, Status.BLOCKED)

    def test_s02_t26_restart_and_isolated_demo(self):
        self.sale(self.approved())
        with closing(connect(self.db)) as connection:
            reset_simulated_scenario(connection, 'S02_TEST', 'S02_RESET', '2026-12-12T02:00:00Z')
        self.assertEqual(aggregate_inventory('S02_RESET', db=self.db).data['rows'], [])
        self.assertEqual(aggregate_inventory('S02_TEST', db=self.db).data['rows'][0]['farm_held_kg'], '2800')
