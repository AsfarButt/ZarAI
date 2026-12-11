"""Actual HiGHS acceptance checks; mutations are isolated in-memory snapshots."""
from copy import deepcopy
from decimal import Decimal as D
import json
import unittest
import tempfile
from pathlib import Path
from contextlib import closing

from services.government_balance import load_snapshot, aggregate_crop_balance, normalized_offers, snapshot_digest
from services.trade_optimizer import optimize_trade_plan, validate_policy_plan


class GovernmentSolverTests(unittest.TestCase):
    def solve(self, scenario='P01', snapshot=None):
        plan=optimize_trade_plan(snapshot or load_snapshot(scenario))
        self.assertTrue(plan['validation']['valid'], plan['validation'])
        return plan

    def quantity(self, plan, direction):
        return sum((D(row['quantity_t']) for row in plan['flows'] if row['direction']==direction),D(0))

    def unmet(self, plan, crop='RICE_MILLED'):
        return next(D(row['protected_unmet_t']) for row in plan['unmet_needs'] if row['crop_id']==crop)

    def test_G03_01_02_live_registry_and_holder_transfer(self):
        from core.data_files import ROOT
        from services.croptrace import register_lot,review_lot,record_sale,correct_harvest
        from storage.database import initialize,connect,import_references,reset_simulated_scenario
        from storage.demo_seed import import_demo
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'cohort.sqlite3';initialize(db)
            with closing(connect(db)) as connection:
                import_references(connection,ROOT/'data');import_demo(connection,ROOT/'data')
                reset_simulated_scenario(connection,'FARM_COHORT_V1','G03_COHORT','2026-12-12T00:00:00Z')
            result=register_lot('G03_COHORT','G03_LOT','FARM_G03','WHEAT_GRAIN','PK_PB_PBS_034',
                                'RABI','2025-26',3,2400,confirmed=True,db=db)
            self.assertEqual(result.status,'ok',result.errors)
            snapshot=load_snapshot('G03_COHORT',db)
            self.assertEqual(D(snapshot['balances'][0]['annual_production_t']),D('2.4'))
            self.assertTrue(snapshot['warnings'])
            reviewed=review_lot('G03_COHORT','G03_LOT',True,'Simulated declared harvest reviewed',1,confirmed=True,db=db)
            self.assertEqual(reviewed.status,'ok',reviewed.errors)
            sale=record_sale('G03_COHORT','G03_LOT','G03_SALE',1000,'80','local_buyer',2,'G03_CONFIRM',confirmed=True,db=db)
            self.assertEqual(sale.status,'ok',sale.errors)
            self.assertEqual(D(load_snapshot('G03_COHORT',db)['balances'][0]['annual_production_t']),D('2.4'))
            corrected=correct_harvest('G03_COHORT','G03_LOT',3000,'Correction of simulated declared harvest',3,confirmed=True,db=db)
            self.assertEqual(corrected.status,'ok',corrected.errors)
            self.assertEqual(D(load_snapshot('G03_COHORT',db)['balances'][0]['annual_production_t']),D('3'))

    def test_G03_03_04_scope_and_canonical_balance(self):
        snapshot=load_snapshot('P01'); rows={r['crop_id']:r for r in aggregate_crop_balance(snapshot)}
        self.assertEqual(D(rows['MAIZE_DRY_GRAIN']['safe_export_t']),10000)
        self.assertEqual(D(rows['RICE_MILLED']['import_need_t']),5000)
        snapshot['balances'][0]['supply_basis']='official_reference'
        with self.assertRaises(ValueError):aggregate_crop_balance(snapshot)

    def test_G03_05_invalid_raw_inputs(self):
        mutations=[('annual_production_t',-1),('unit','kg'),('crop_id','RICE_PADDY_INVALID'),('period_end','2025-12-31')]
        for field,value in mutations:
            snapshot=load_snapshot('P01');snapshot['balances'][0][field]=value
            with self.subTest(field=field), self.assertRaises(ValueError):aggregate_crop_balance(snapshot)
        for fx in ('0','-1','NaN'):
            snapshot=load_snapshot('P01');snapshot['scenario']['fx_pkr_per_usd']=fx
            with self.subTest(fx=fx),self.assertRaises(ValueError):self.solve(snapshot=snapshot)
        for field,value in [('quote_pkr_per_t',None),('grade','UNKNOWN'),('crop_id','RICE_PADDY_INVALID'),('as_of','2025-12-31')]:
            snapshot=load_snapshot('P01');snapshot['offers'][0][field]=value
            accepted,excluded=normalized_offers(snapshot)
            self.assertEqual(len(excluded),1)

    def test_G03_06_canonical_and_no_mutation(self):
        snapshot=load_snapshot('P01');before=deepcopy(snapshot);plan=self.solve(snapshot=snapshot)
        self.assertEqual(snapshot,before)
        self.assertEqual(self.quantity(plan,'export'),10000);self.assertEqual(self.quantity(plan,'import'),5000)
        self.assertEqual(self.unmet(plan),0)
        self.assertEqual(D(plan['totals']['commercial_profit_pkr']),150000000)
        self.assertEqual(D(plan['totals']['projected_fund_pkr']),24000000)
        self.assertEqual(plan['solver'],'scipy.optimize.linprog/HiGHS')

    def test_G03_07_no_surplus(self):
        for scenario in ('P02','P03'):
            plan=self.solve(scenario);self.assertEqual(self.quantity(plan,'export'),0)
            self.assertEqual(D(plan['totals']['projected_contribution_pkr']),0)

    def test_G03_08_loss_making_export(self):
        plan=self.solve('P04');self.assertEqual(self.quantity(plan,'export'),0)
        self.assertEqual(D(plan['totals']['projected_contribution_pkr']),0)

    def test_G03_09_farmer_floor(self):
        snapshot=load_snapshot('P01');snapshot['offers'][0]['farm_floor_pkr_per_t']='65000'
        self.assertEqual(self.quantity(self.solve(snapshot=snapshot),'export'),0)

    def test_G03_10_full_import_finance(self):
        plan=self.solve('P06');self.assertEqual(self.quantity(plan,'import'),2500)
        self.assertEqual(self.unmet(plan),2500);self.assertEqual(D(plan['totals']['import_invoice_pkr']),300000000)

    def test_G03_11_separate_fx(self):
        snapshot=load_snapshot('P01');snapshot['scenario']['fx_budget_minor_usd']=35000000
        plan=self.solve(snapshot=snapshot)
        self.assertEqual(self.quantity(plan,'import'),1000);self.assertEqual(self.unmet(plan),4000)
        self.assertEqual(D(plan['totals']['import_fx_usd']),350000)

    def test_G03_12_supplier_cap(self):
        snapshot=load_snapshot('P01');snapshot['offers'][1]['capacity_t']=3000
        plan=self.solve(snapshot=snapshot)
        self.assertEqual(self.quantity(plan,'import'),3000);self.assertEqual(self.unmet(plan),2000)

    def test_G03_13_restrictions_and_shared_cap(self):
        snapshot=load_snapshot('P01');offer=deepcopy(snapshot['offers'][1]);offer['offer_id']='SECOND_IMPORT'
        snapshot['offers'].append(offer)
        snapshot['scenario']['policy_settings']['shared_caps']=[{'offer_ids':['P01_IMPORT','SECOND_IMPORT'],'capacity_t':'2500'}]
        plan=self.solve(snapshot=snapshot);self.assertEqual(self.quantity(plan,'import'),2500)
        snapshot['offers'][0]['is_available']=0
        self.assertEqual(self.quantity(self.solve(snapshot=snapshot),'export'),0)
        terms=json.loads(snapshot['offers'][1]['commercial_terms']);terms['restricted']=True
        snapshot['offers'][1]['commercial_terms']=terms
        accepted,excluded=normalized_offers(snapshot)
        self.assertTrue(any(r['offer_id']=='P01_IMPORT' for r in excluded))

    def test_G03_14_demand_loss_shocks_and_stale_digest(self):
        self.assertEqual(self.unmet(self.solve('P08')),5000)
        self.assertEqual(self.quantity(self.solve('P09'),'export'),4000)
        snapshot=load_snapshot('P01');plan=self.solve(snapshot=snapshot)
        snapshot['balances'][0]['separately_accounted_losses_t']=6000
        self.assertFalse(validate_policy_plan(snapshot,plan)['valid'])

    def test_G03_15_cost_shock(self):
        plan=self.solve('P10');self.assertEqual(self.quantity(plan,'import'),4000)
        self.assertEqual(self.unmet(plan),1000)

    def test_G03_29_tampering_rejected(self):
        snapshot=load_snapshot('P01');plan=self.solve(snapshot=snapshot)
        for field,value in [('quantity_t','10001'),('crop_id','RICE_MILLED'),('quantity_t','NaN')]:
            altered=deepcopy(plan);altered['flows'][0][field]=value
            self.assertFalse(validate_policy_plan(snapshot,altered)['valid'])
        altered=deepcopy(plan);altered['totals']['projected_fund_pkr']='25000000'
        self.assertFalse(validate_policy_plan(snapshot,altered)['valid'])

    def test_P01_P12_all_actual_solutions_validate(self):
        for index in range(1,13):
            with self.subTest(scenario=index):self.solve('P'+str(index).zfill(2))

    def test_realized_snapshot_resources_and_arrivals_once(self):
        from core.data_files import ROOT
        from storage.database import initialize,connect,import_references,reset_simulated_scenario
        from storage.demo_seed import import_demo
        from services.trade_execution import create_plan,approve_simulated_plan,record_trade_event
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'policy.sqlite3';initialize(db)
            with closing(connect(db)) as connection:
                import_references(connection,ROOT/'data');import_demo(connection,ROOT/'data')
                reset_simulated_scenario(connection,'P01','G03_RESOURCE','2026-12-12T00:00:00Z')
            created=create_plan('G03_RESOURCE',db=db);self.assertEqual(created.status,'ok',created.errors)
            pid=created.data['plan_id']
            approved=approve_simulated_plan(pid,'R_APPROVE',confirmed=True,db=db)
            self.assertEqual(approved.status,'ok',approved.errors)
            offers=load_snapshot('G03_RESOURCE',db)['offers']
            export=next(r['offer_id'] for r in offers if r['direction']=='export')
            imp=next(r['offer_id'] for r in offers if r['direction']=='import')
            for offer,event,q,identifier,parent in [(export,'export_executed',10000,'R_EXPORT',None),
                 (imp,'import_ordered',5000,'R_ORDER',None),(imp,'import_paid',5000,'R_PAID','R_ORDER'),
                 (imp,'import_arrived',1000,'R_ARRIVED','R_PAID')]:
                result=record_trade_event(pid,offer,event,q,identifier,confirmed=True,parent_event_id=parent,db=db)
                self.assertEqual(result.status,'ok',result.errors)
            repeated=record_trade_event(pid,imp,'import_arrived',1000,'R_ARRIVED',confirmed=True,parent_event_id='R_PAID',db=db)
            self.assertEqual(repeated.status,'ok',repeated.errors)
            snapshot=load_snapshot('G03_RESOURCE',db)
            self.assertEqual(snapshot['scenario']['import_budget_minor'],0)
            self.assertEqual(snapshot['scenario']['fx_budget_minor_usd'],0)
            self.assertEqual(snapshot['scenario']['working_capital_minor'],0)
            self.assertEqual(snapshot['resource_totals_minor']['import_budget_minor'],60000000000)
            self.assertTrue(all(D(r['capacity_t'])==0 for r in snapshot['offers']))
            rice=next(r for r in aggregate_crop_balance(snapshot) if r['crop_id']=='RICE_MILLED')
            self.assertEqual(D(rice['supply_t']),76000)
            self.assertEqual(self.quantity(self.solve(snapshot=snapshot),'import'),0)


if __name__=='__main__':unittest.main()
