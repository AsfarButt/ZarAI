"""Independent boundary checks for the integrated farmer services."""

from contextlib import closing
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from dataclasses import replace

from core.data_files import ROOT, read_json
from core.units import acres, mass_kg, price_pkr_per_kg
from models.market import DEFAULT_SERIES, examples, features_at, get_market_prices, get_series, monthly_index, series_rows
from scripts.farmer_smoke import execute
from services.croptrace import register_lot
from storage.database import connect, initialize, import_references, reset_simulated_scenario
from storage.demo_seed import import_demo


class IntegrationAcceptance(unittest.TestCase):
    def test_s02_t02_unit_contracts(self):
        self.assertEqual(acres(1,'ha'), Decimal('2.47105'))
        self.assertEqual(mass_kg(120,'maund'),4800)
        self.assertEqual(price_pkr_per_kg(3100,'PKR/40 kg'),Decimal('77.5'))

    def test_s02_t03_invalid_input_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'test.sqlite3'
            initialize(db)
            with closing(connect(db)) as connection:
                import_references(connection, ROOT/'data')
                import_demo(connection, ROOT/'data')
                reset_simulated_scenario(connection,'FARM_COHORT_V1','S02_BAD','2026-12-12T00:00:00Z')
            for area in ('-1','NaN'):
                result=register_lot('S02_BAD','LOT_BAD','FARM_BAD','WHEAT_GRAIN','PK_PB_PBS_034',
                                    'RABI','2025-26',area,confirmed=True,db=db)
                self.assertEqual(result.status,'blocked')
            with closing(connect(db,readonly=True)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM crop_lots WHERE scenario_id='S02_BAD'").fetchone()[0],0)

    def test_s02_t04_estimate_actual_and_t25_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            result=execute(Path(directory)/'smoke.sqlite3')
        self.assertNotEqual(result['registered']['estimated_kg'],result['registered']['actual_kg'])
        self.assertEqual(result['registered']['actual_kg'],4800)
        self.assertEqual(result['valuation']['quantity_kg'],'4800')
        self.assertGreater(result['dynamic_audio_bytes'],0)
        self.assertEqual(Decimal(result['sale']['remaining_kg']),2800)
        self.assertEqual(Decimal(result['reversal']['remaining_kg']),4800)
        self.assertIn('NOT AN OFFICIAL CERTIFICATE',result['certificate_label'])
        self.assertTrue(result['valuation']['source_ids'])
        self.assertTrue(result['valuation']['simulation'])

    def test_s02_t10_asof_and_form(self):
        result=get_market_prices('WHEAT_GRAIN','PK_PB_PBS_CITY_LAH','2024-07-31',
                                 'average_quality','wholesale_published_average')
        self.assertEqual(result.status,'ok')
        absent=get_market_prices('RICE_PADDY','PK_PB_PBS_CITY_LAH','2024-07-31',
                                 'average_quality','wholesale_published_average')
        self.assertNotEqual(absent.status,'ok')

    def test_s02_t11_t12_real_model_metrics_and_future_feature_independence(self):
        metrics=read_json(ROOT/'reports/step02_model_metrics.json')
        self.assertEqual(metrics['splits']['test']['count'],42)
        self.assertLess(metrics['splits']['train']['end'],metrics['splits']['validation']['start'])
        self.assertLess(metrics['splits']['validation']['end'],metrics['splits']['test']['start'])
        chosen=min(metrics['validation'],key=lambda key:metrics['validation'][key]['mae'])
        self.assertEqual(metrics['selected'],chosen)
        with closing(connect(readonly=True)) as connection:
            rows=series_rows(connection,get_series(DEFAULT_SERIES))
        sample=examples(rows)[-1]
        from datetime import date
        origin=monthly_index(date.fromisoformat(sample['origin_date']))
        values={monthly_index(date.fromisoformat(row['period_end'])):float(row['price_pkr_per_kg']) for row in rows}
        before=features_at(values,origin)
        values[origin+1]=999999
        self.assertEqual(features_at(values,origin),before)

    def test_s02_t13_unsupported_inference(self):
        from models.market import forecast_market_price
        self.assertEqual(forecast_market_price('RICE_PADDY','2026-10-31').status,'unsupported')
        self.assertEqual(forecast_market_price(DEFAULT_SERIES,'2026-10-31',horizon=7).status,'unsupported')
