"""Real SQLite and service transition acceptance checks; all transactions fictional."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.contracts import Status
from services.subsidy import allocate_subsidy, modeled_retail
from services.distribution import (confirm_subsidy_allocation, record_distribution,
                                   cancel_allocation, reconcile_distribution)
from services.trade_execution import create_plan, approve_simulated_plan, record_trade_event, get_fund_balance
from storage.database import connect
from tests.test_simulation_storage import seed_db


class SubsidyAcceptance(unittest.TestCase):
    def lot(self, identifier='rice', quantity=5000000, ceiling=10, priority=0):
        return dict(lot_id=identifier,crop_id='RICE_MILLED',quantity_kg=quantity,
                    landed_pkr_per_kg=120,ceiling_pkr_per_kg=ceiling,priority=priority)

    def test_g03_21_canonical_support(self):
        result=allocate_subsidy([self.lot()],24000000)
        row=result['allocations'][0]
        self.assertEqual(row['subsidy_pkr_per_kg'],'4.8')
        self.assertEqual(row['effective_landed_pkr_per_kg'],'115.2')
        self.assertEqual(result['remaining_pkr'],'0')

    def test_g03_22_partial_quantity_cap(self):
        result=allocate_subsidy([self.lot(quantity=2000000,ceiling='4.8')],24000000)
        self.assertEqual(result['allocated_pkr'],'9600000')
        self.assertEqual(result['remaining_pkr'],'14400000')

    def test_g03_24_zero_mass_budget_and_useful_caps(self):
        self.assertIsNone(allocate_subsidy([self.lot(quantity=0)],24)['allocations'][0]['subsidy_pkr_per_kg'])
        self.assertEqual(allocate_subsidy([self.lot()],0)['allocated_pkr'],'0')
        lot=self.lot(ceiling=200);lot['target_pkr_per_kg']=118
        self.assertEqual(allocate_subsidy([lot],999999999)['allocations'][0]['subsidy_pkr_per_kg'],'2')
        lot=self.lot();lot['distribution_cap_kg']=100;lot['policy_cap_kg']=50
        self.assertEqual(allocate_subsidy([lot],999999999)['allocated_pkr'],'500')
        self.assertEqual(allocate_subsidy([self.lot(ceiling=200)],999999999)['allocations'][0]['effective_landed_pkr_per_kg'],'0')
        with self.assertRaises(ValueError):allocate_subsidy([self.lot(quantity=-1)],24)

    def test_g03_23_same_tier_proportional_priority(self):
        rice=self.lot('rice',1000000,4)
        wheat=self.lot('wheat',2000000,3)
        result=allocate_subsidy([rice,wheat],5000000)
        self.assertEqual([r['allocated_pkr'] for r in result['allocations']],['2000000','3000000'])
        rice['priority']=1
        result=allocate_subsidy([rice,wheat],5000000)
        self.assertEqual([r['allocated_pkr'] for r in result['allocations']],['0','5000000'])

    def test_g03_30_pass_through_model(self):
        for fraction,expected in [('0','135'),('0.75','131.4'),('1','130.2')]:
            result=modeled_retail(120,'4.8',10,5,fraction)
            self.assertEqual(result['modeled_retail_pkr_per_kg'],expected)
            self.assertEqual(result['data_class'],'SIMULATED')
        with self.assertRaises(ValueError):modeled_retail(120,5,10,5,'1.1')


class DistributionAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='fasalhaq-distribution-')
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'test.sqlite3'
        seed_db(self.db)
        self.plan=self.ok(create_plan('P01',db=self.db))['plan_id']
        self.ok(approve_simulated_plan(self.plan,'approve',confirmed=True,db=self.db))

    def ok(self,result):
        self.assertEqual(result.status,Status.OK,result.errors)
        return result.data

    def event(self,kind,quantity,event_id,parent=None):
        offer='P01_EXPORT' if kind in {'export_executed','contribution_collected'} else 'P01_IMPORT'
        return self.ok(record_trade_event(self.plan,offer,kind,quantity,event_id,
            confirmed=True,parent_event_id=parent,db=self.db))

    def ready(self,arrived=5000,collect=True):
        self.event('export_executed',10000,'export')
        if collect:self.event('contribution_collected',10000,'receipt','export')
        self.event('import_ordered',5000,'order')
        self.event('import_paid',5000,'paid','order')
        self.event('import_arrived',arrived,'arrival','paid')

    def allocate(self,identifier='a',quantity=3000000,rate='4.8',arrival='arrival',**kwargs):
        return confirm_subsidy_allocation('P01',self.plan,arrival,identifier,quantity,rate,
            'public_distribution','DISTRICT_DEMO',db=self.db,confirmed=kwargs.get('confirmed',True))

    def test_g03_25_27_partial_delivery_cancel_and_final_reconciliation(self):
        self.ready()
        self.ok(self.allocate())
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['available_minor'],960000000)
        self.ok(record_distribution('P01','a','deliver1',1000000,confirmed=True,db=self.db))
        fund=self.ok(get_fund_balance('P01',db=self.db))
        self.assertEqual((fund['cash_minor'],fund['outstanding_minor'],fund['available_minor']),
                         (1920000000,960000000,960000000))
        row=self.ok(reconcile_distribution('P01',db=self.db))['arrivals'][0]
        self.assertEqual((row['delivered_kg'],row['reserved_undelivered_kg'],row['unallocated_kg']),
                         ('1000000','2000000','2000000'))
        self.ok(cancel_allocation('P01','a','cancel',confirmed=True,db=self.db))
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['available_minor'],1920000000)
        self.ok(self.allocate('b',4000000))
        self.ok(record_distribution('P01','b','deliver2',4000000,confirmed=True,db=self.db))
        result=self.ok(reconcile_distribution('P01',db=self.db))
        self.assertEqual(result['arrivals'][0]['unallocated_kg'],'0')
        self.assertEqual(result['arrivals'][0]['physical_remaining_kg'],'0')
        self.assertEqual(result['fund']['cash_minor'],0)
        self.assertEqual(result['fund']['paid_minor'],2400000000)
        with closing(connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT annual_production_t FROM annual_balances WHERE scenario_id='P01' AND crop_id='RICE_MILLED'").fetchone()[0],75000)

    def test_g03_19_20_24_arrival_cash_ceiling_confirmation_gates(self):
        self.assertEqual(self.allocate().status,Status.BLOCKED)
        self.ready(arrived=2500,collect=False)
        for result in [self.allocate(),self.allocate(quantity=1),self.allocate(rate=11),self.allocate(confirmed=False)]:
            self.assertEqual(result.status,Status.BLOCKED)
        self.event('contribution_collected',10000,'receipt','export')
        self.assertEqual(self.allocate(quantity=2500001).status,Status.BLOCKED)
        self.ok(self.allocate(quantity=2000000))
        self.assertEqual(self.allocate('over',600000).status,Status.BLOCKED)

    def test_g03_26_exact_replay_conflict_and_excess_delivery(self):
        self.ready();first=self.ok(self.allocate())
        self.assertEqual(self.ok(self.allocate()),first)
        self.assertEqual(self.allocate(quantity=1).status,Status.BLOCKED)
        args=('P01','a','delivery',1000000)
        first=self.ok(record_distribution(*args,confirmed=True,db=self.db))
        self.assertEqual(self.ok(record_distribution(*args,confirmed=True,db=self.db)),first)
        self.assertEqual(record_distribution('P01','a','delivery',2,confirmed=True,db=self.db).status,Status.BLOCKED)
        self.assertEqual(record_distribution('P01','a','excess',3000000,confirmed=True,db=self.db).status,Status.BLOCKED)
        first=self.ok(cancel_allocation('P01','a','cancel',confirmed=True,db=self.db))
        self.assertEqual(self.ok(cancel_allocation('P01','a','cancel',confirmed=True,db=self.db)),first)
        self.assertEqual(record_distribution('P01','a','late',1,confirmed=True,db=self.db).status,Status.BLOCKED)

    def test_arrived_but_unallocated_mass_reconciles(self):
        self.ready()
        data=self.ok(reconcile_distribution('P01',db=self.db))
        self.assertEqual(data['arrivals'][0]['delivered_kg'],'0')
        self.assertEqual(data['arrivals'][0]['reserved_undelivered_kg'],'0')
        self.assertEqual(data['arrivals'][0]['unallocated_kg'],'5000000')

    def test_g03_28_transaction_rollback(self):
        self.ready();self.ok(self.allocate())
        before=self.ok(get_fund_balance('P01',db=self.db))
        with patch('services.distribution.ledger',side_effect=ValueError('injected ledger failure')):
            self.assertEqual(record_distribution('P01','a','failed',1000000,confirmed=True,db=self.db).status,Status.BLOCKED)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db)),before)
        self.assertEqual(self.ok(reconcile_distribution('P01',db=self.db))['arrivals'][0]['delivered_kg'],'0')

    def test_g03_28_concurrent_reservations_serialize(self):
        self.ready()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda name:self.allocate(name),['one','two']))
        self.assertEqual(sum(result.status==Status.OK for result in results),1)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['outstanding_minor'],1440000000)

    def test_reconciliation_mismatch_blocks_new_spending(self):
        self.ready();self.ok(self.allocate())
        with closing(connect(self.db)) as c:
            c.execute("UPDATE distribution_events SET subsidy_committed_minor=subsidy_committed_minor-1 WHERE scenario_id='P01' AND allocation_id='a'")
        self.assertEqual(reconcile_distribution('P01',db=self.db).status,Status.BLOCKED)
        self.assertEqual(record_distribution('P01','a','delivery',1,confirmed=True,db=self.db).status,Status.BLOCKED)


if __name__=='__main__':unittest.main()
