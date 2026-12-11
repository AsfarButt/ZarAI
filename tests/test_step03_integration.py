"""Cross-module acceptance checks using actual isolated database state."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from decimal import Decimal
from tests.test_simulation_storage import seed_db
from storage.database import connect,reset_simulated_scenario,initialize
from services.croptrace import register_lot,review_lot,record_sale,correct_harvest
from services.government_balance import load_snapshot,aggregate_crop_balance
from services.trade_execution import create_plan,approve_simulated_plan,record_trade_event
from services.policy_scenarios import fork_policy_scenario
from services.policy_reports import export_policy_report
from services.subsidy import modeled_retail
from agents.government import TradeAgent,StabilizationAgent


class GovernmentIntegration(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'government.sqlite3';seed_db(self.db)

    def ok(self,result):
        self.assertEqual(result.status,'ok',result.errors);return result.data

    def registry(self):
        with closing(connect(self.db)) as c:
            reset_simulated_scenario(c,'FARM_COHORT_V1','G03_COHORT','2026-12-12T00:00:00Z')
        self.ok(register_lot('G03_COHORT','L','FARM_G03','WHEAT_GRAIN','PK_PB_PBS_034','RABI','2025-26',3,4800,confirmed=True,db=self.db))
        self.ok(review_lot('G03_COHORT','L',True,'Reviewed fictional harvest',1,confirmed=True,db=self.db))

    def test_G03_01_registry_domestic_sale_conserves_annual_production(self):
        self.registry()
        self.ok(record_sale('G03_COHORT','L','SALE',2000,'77.5','local_buyer',2,'CONFIRM',confirmed=True,db=self.db))
        snap=load_snapshot('G03_COHORT',db=self.db)
        row=next(r for r in snap['registry']['rows'] if r['crop_id']=='WHEAT_GRAIN')
        self.assertEqual((row['confirmed_kg'],row['farm_held_kg'],row['market_held_kg']),('4800','2800','2000'))
        self.assertEqual(Decimal(aggregate_crop_balance(snap)[0]['supply_t']),Decimal('4.8'))

    def test_G03_02_correction_once_and_estimates_separate(self):
        self.registry()
        self.ok(correct_harvest('G03_COHORT','L',5000,'Correct total',2,confirmed=True,db=self.db))
        self.ok(review_lot('G03_COHORT','L',True,'Reviewed corrected harvest',3,confirmed=True,db=self.db))
        self.ok(register_lot('G03_COHORT','EST','FARM_EST','WHEAT_GRAIN','PK_PB_PBS_034','RABI','2025-26',3,None,confirmed=True,db=self.db))
        for _ in range(2):
            snap=load_snapshot('G03_COHORT',db=self.db)
            self.assertEqual(Decimal(aggregate_crop_balance(snap)[0]['supply_t']),Decimal('5'))
            self.assertGreater(Decimal(snap['registry']['rows'][0]['estimated_kg']),0)

    def test_G03_30_exact_declared_pass_through(self):
        for rate,price in [('0','135'),('0.75','131.4'),('1','130.2')]:
            self.assertEqual(modeled_retail(120,'4.8',8,7,rate)['modeled_retail_pkr_per_kg'],price)

    def test_G03_31_report_complete_partial_and_blocked(self):
        blocked_report=self.ok(export_policy_report('P01',db=self.db))
        self.assertEqual(blocked_report['report']['readiness'],'no_validated_plan')
        for sid in ['P01','P06']:
            self.ok(create_plan(sid,db=self.db))
            result=self.ok(export_policy_report(sid,db=self.db));report=result['report']
            self.assertEqual(report['scenario']['scenario_id'],sid)
            self.assertTrue(report['sources']);self.assertTrue(report['independent_plan_validation'][0]['valid'])
            self.assertIn('SIMULATED',result['html']);self.assertIn('source_id',result['csv'])
            self.assertGreater(len(list(csv.reader(io.StringIO(result['csv'])))),5)
        agent=TradeAgent();proposed=self.ok(agent.propose('P01',db=self.db))
        blocked=agent.approve(proposed['plan_id'],'notconfirmed',db=self.db)
        self.assertEqual(blocked.status,'blocked')
        blocked_report=self.ok(export_policy_report('P01',proposal_result=blocked,db=self.db))
        self.assertEqual(blocked_report['report']['action_result']['status'],'blocked')
        self.assertIn('explicit simulated plan approval required',blocked_report['csv'])
        self.assertTrue(StabilizationAgent().observe('P01',db=self.db)['distribution'].data['valid'])
        self.assertEqual(agent.execute(proposed['plan_id'],'P01_EXPORT','export_executed',1,'unconfirmed',db=self.db).status,'blocked')
        self.assertEqual(StabilizationAgent().propose('P01',[{'lot_id':'unarrived','quantity_kg':1}],db=self.db).status,'needs_input')

    def test_G03_32_restart_fork_and_source_isolation(self):
        with closing(connect(self.db)) as c:
            before=[tuple(r) for r in c.execute('SELECT * FROM sources')]
        new=fork_policy_scenario('P01','REVISED',scenario_changes={'import_budget_minor':30000000000},db=self.db)
        first=self.ok(create_plan(new,db=self.db));initialize(self.db)
        self.assertEqual(load_snapshot(new,db=self.db)['scenario']['import_budget_minor'],30000000000)
        self.assertEqual(first['plan']['solver_status'],'feasible_partial')
        self.assertEqual(load_snapshot('P01',db=self.db)['scenario']['import_budget_minor'],60000000000)
        with closing(connect(self.db)) as c:
            self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM sources')],before)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_replanning_uses_booked_partial_fx_cents(self):
        plan=self.ok(create_plan('P01',db=self.db))['plan_id']
        self.ok(approve_simulated_plan(plan,'FX_APPROVE',confirmed=True,db=self.db))
        order=self.ok(record_trade_event(plan,'P01_IMPORT','import_ordered','0.000085714','O',confirmed=True,db=self.db))
        for event in ('PAY1','PAY2'):
            self.ok(record_trade_event(plan,'P01_IMPORT','import_paid','0.000042857',event,parent_event_id='O',confirmed=True,db=self.db))
        self.assertEqual(order['fx_minor_usd'],3)
        snapshot=load_snapshot('P01',db=self.db)
        self.assertEqual(snapshot['scenario']['fx_budget_minor_usd'],175000000-3)


if __name__=='__main__':unittest.main()
