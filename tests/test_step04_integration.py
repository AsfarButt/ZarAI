"""Actual five-route shared-backend integration and branding acceptance."""
from contextlib import closing
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agents.orchestrator import MasterOrchestrator,canonical
from core.branding import PRODUCT_NAME,spreadsheet_safe
from core.catalog import load_forms
from services.valuation import Offer,input_digest
from services.croptrace import aggregate_inventory,certificate
from services.farmer_reports import printable_report
from services.government_balance import load_snapshot,aggregate_crop_balance
from services.policy_scenarios import fork_policy_scenario
from storage.database import connect,reset_simulated_scenario
from tests.test_simulation_storage import seed_db


class IntegratedAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'shared.sqlite3';seed_db(self.db);self.master=MasterOrchestrator()
        with closing(connect(self.db)) as c:reset_simulated_scenario(c,'FARM_COHORT_V1','S04','2026-12-12T00:00:00Z')

    def call(self,agent,operation,args,write=False):
        self.master.begin({'agent':agent,'operation':operation,'args':canonical(args)})
        r=self.master.dispatch(agent,operation,args,confirmed_digest=input_digest(canonical(args)) if write else None,db=self.db)
        self.assertEqual(r.status,'ok',r.errors);return r.data

    def register(self):
        args=dict(scenario_id='S04',lot_id='LOT_S04',farmer_id='FARM_S04',crop_id='WHEAT_GRAIN',district_id='PK_PB_PBS_034',season='RABI',period='2025-26',acreage=3,actual_kg=4800)
        self.call('verification','register',args,True)
        self.call('verification','review',dict(scenario_id='S04',lot_id='LOT_S04',approved=True,reason='Fictional officer reviewed harvest',expected_version=1),True)

    def offers(self):
        local=Offer('local','WHEAT_GRAIN','equal', '4800','77.5','2026-12-12','fictional_farm_gate','STEP01_SIMULATION_V1','SIMULATED','0','0','0','0')
        return [local,replace(local,offer_id='mandi',price_pkr_per_kg='92.5',basis='fictional_wholesale',transport_pkr='12000',other_pkr='3000',commission_rate='0.02')]

    def test_AT04_12_13_actual_valuation_changed_decision(self):
        offers=self.offers();data=self.call('farmer','compare',dict(offers=offers,as_of='2026-12-12'))
        self.assertEqual([Decimal(r['net_pkr']) for r in data['options']],[372000,420120])
        self.assertEqual(Decimal(data['counteroffer_pkr_per_maund']),3501)
        offers[0]=replace(offers[0],price_pkr_per_kg='90')
        data=self.call('farmer','compare',dict(offers=offers,as_of='2026-12-12'))
        self.assertEqual(Decimal(data['options'][0]['net_pkr']),432000)
        self.assertEqual(data['best_offer_id'],'local')

    def test_AT04_05_15_16_17_shared_stock_and_reports(self):
        self.register()
        args=dict(scenario_id='S04',lot_id='LOT_S04',sale_id='SALE_S04',quantity_kg=1200,price_pkr_per_kg='77.5',buyer_category='local_buyer',expected_version=2,confirmation_id='CONFIRM_S04')
        receipt=self.call('farmer','record_sale',args,True)
        self.assertEqual(self.call('farmer','record_sale',args,True),receipt)
        over=dict(args,sale_id='OVER',quantity_kg=3601,expected_version=3,confirmation_id='OVER')
        self.assertEqual(self.master.dispatch('farmer','record_sale',over,confirmed_digest=input_digest(over),db=self.db).status,'blocked')
        row=aggregate_inventory('S04',db=self.db).data['rows'][0]
        self.assertEqual((row['confirmed_kg'],row['farm_held_kg'],row['market_held_kg']),('4800','3600','1200'))
        self.assertEqual(Decimal(aggregate_crop_balance(load_snapshot('S04',db=self.db))[0]['supply_t']),Decimal('4.8'))
        cert=certificate('S04','LOT_S04',db=self.db)
        self.assertIn('ZarAI',cert.data['html']);self.assertIn('NOT AN OFFICIAL',cert.data['html'])
        self.assertIn('ZarAI',printable_report('Sale receipt',receipt))

    def test_AT04_14_28_typed_routes_confirmation_failure_bounds(self):
        args=dict(scenario_id='S04',lot_id='missing')
        self.assertEqual(self.master.dispatch('verification','check',args,db=self.db).status,'blocked')
        self.assertEqual(self.master.dispatch('verification','check',{},db=self.db).status,'needs_input')
        self.assertEqual(self.master.dispatch('shell','execute',{'cmd':'bad'},db=self.db).status,'unsupported')
        self.assertEqual(self.master.dispatch('trade','approve',dict(plan_id='missing',event_id='x'),db=self.db).status,'blocked')
        self.assertEqual(self.master.dispatch('trade','approve',dict(plan_id='missing',event_id='x'),confirmed_digest='stale',db=self.db).status,'blocked')
        self.assertEqual(self.master.state,'stale')
        def broken(**kwargs):raise RuntimeError('injected transient read')
        self.master.registry[('verification','check')]=(broken,'read')
        self.assertEqual(self.master.dispatch('verification','check',args,db=self.db).status,'error')
        self.master.begin({'new':'decision'})
        for _ in range(12):self.master.dispatch('stabilization','fund',dict(scenario_id='P01'),db=self.db)
        self.assertEqual(self.master.dispatch('stabilization','fund',dict(scenario_id='P01'),db=self.db).status,'blocked')
        self.assertEqual(len(self.master.trace),12)

    def test_AT04_19_20_21_22_23_government_through_coordinator(self):
        plan=self.call('trade','propose',dict(scenario_id='P01'));pid=plan['plan_id']
        self.assertEqual([Decimal(row['quantity_t']) for row in plan['plan']['flows']],[10000,5000])
        self.assertEqual(self.call('stabilization','fund',dict(scenario_id='P01'))['cash_minor'],0)
        self.call('trade','approve',dict(plan_id=pid,event_id='APPROVE_S04'),True)
        for kind,offer,quantity,event,parent in [('export_executed','P01_EXPORT',10000,'EX',None),('contribution_collected','P01_EXPORT',10000,'COL','EX'),('import_ordered','P01_IMPORT',5000,'ORD',None),('import_paid','P01_IMPORT',5000,'PAY','ORD'),('import_arrived','P01_IMPORT',5000,'ARR','PAY')]:
            self.call('trade','event',dict(plan_id=pid,offer_id=offer,event_type=kind,quantity_t=quantity,event_id=event,parent_event_id=parent),True)
        self.assertEqual(self.call('stabilization','fund',dict(scenario_id='P01'))['cash_minor'],2400000000)
        self.call('stabilization','allocate',dict(scenario_id='P01',plan_id=pid,arrival_event_id='ARR',allocation_id='ALLOC',quantity_kg=5000000,subsidy_pkr_per_kg='4.8',channel='public_demo',district_id='DEMO'),True)
        before=self.call('stabilization','fund',dict(scenario_id='P01'));self.assertEqual(before['outstanding_minor'],2400000000)
        self.call('stabilization','deliver',dict(scenario_id='P01',allocation_id='ALLOC',event_id='DEL',quantity_kg=5000000),True)
        report=self.call('stabilization','report',dict(scenario_id='P01'))
        self.assertEqual(report['report']['fund']['paid_minor'],2400000000)
        self.assertEqual(report['report']['fund']['outstanding_minor'],0)
        self.assertIn('ZarAI',report['html']);self.assertIn('NOT AN OFFICIAL',report['html'])

    def test_AT04_02_11_market_coverage_and_B04_brand(self):
        self.assertEqual(len({r['category'] for r in load_forms().values()}),9)
        self.assertIn('RICE_PADDY',load_forms());self.assertIn('RICE_MILLED',load_forms())
        result=self.master.dispatch('market','forecast',dict(series_id='UNSUPPORTED',as_of='2026-12-12'),db=self.db)
        self.assertIn(result.status,{'unsupported','blocked','needs_input'})
        self.assertEqual(PRODUCT_NAME,'ZarAI');self.assertTrue(spreadsheet_safe('=1+1').startswith("'"))


if __name__=='__main__':unittest.main()
