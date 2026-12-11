"""Independent accounting and replay checks against isolated fictional inputs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from core.contracts import Status
from core.data_files import ROOT
from services.trade_execution import (approve_simulated_plan,cancel_plan,create_plan,
                                      get_fund_balance,record_trade_event)
from storage.database import connect,initialize,import_references
from storage.demo_seed import import_demo


class TradeExecutionAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='fasalhaq-trade-')
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'policy.sqlite3'
        initialize(self.db)
        with closing(connect(self.db)) as connection:
            import_references(connection,ROOT/'data')
            import_demo(connection,ROOT/'data')
        result=create_plan('P01',db=self.db)
        self.assertEqual(result.status,Status.OK,result.errors)
        self.plan=result.data['plan_id']

    def approve(self):
        result=approve_simulated_plan(self.plan,'APPROVE',confirmed=True,db=self.db)
        self.assertEqual(result.status,Status.OK,result.errors)

    def event(self,kind,quantity,event_id,parent=None,offer=None,**kwargs):
        result=record_trade_event(self.plan,offer or ('P01_EXPORT' if kind in ('export_executed','contribution_collected') else 'P01_IMPORT'),
            kind,quantity,event_id,confirmed=True,parent_event_id=parent,db=self.db,**kwargs)
        return result

    def ok(self,result):
        self.assertEqual(result.status,Status.OK,result.errors)
        return result.data

    def test_confirmation_and_single_active_plan(self):
        self.assertEqual(approve_simulated_plan(self.plan,'A',db=self.db).status,Status.BLOCKED)
        self.assertEqual(self.event('export_executed',100,'E').status,Status.BLOCKED)
        self.approve()
        second=self.ok(create_plan('P01',db=self.db))['plan_id']
        self.assertEqual(approve_simulated_plan(second,'B',confirmed=True,db=self.db).status,Status.BLOCKED)

    def test_canonical_profit_collection_and_fund(self):
        self.approve()
        executed=self.ok(self.event('export_executed',10000,'E'))
        self.assertEqual(executed['gross_export_minor'],85000000000)
        self.assertEqual(executed['farmer_procurement_minor'],60000000000)
        self.assertEqual(executed['other_expenses_minor'],10000000000)
        self.assertEqual(executed['commercial_profit_minor'],15000000000)
        self.assertEqual(executed['contribution_minor'],3000000000)
        self.assertEqual(executed['commercial_profit_minor']-executed['contribution_minor'],12000000000)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],0)
        self.ok(self.event('contribution_collected',10000,'C','E'))
        fund=self.ok(get_fund_balance('P01',db=self.db))
        self.assertEqual(fund['cash_minor'],2400000000)
        self.assertEqual(fund['available_minor'],2400000000)
        with closing(connect(self.db)) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE fund_ledger SET amount_minor=1 WHERE entry_type='receipt'")

    def test_partial_collection_and_parent_limits(self):
        self.approve()
        self.ok(self.event('export_executed',4000,'E'))
        self.assertEqual(self.event('contribution_collected',4001,'BAD','E').status,Status.BLOCKED)
        self.ok(self.event('contribution_collected',2000,'C1','E'))
        self.ok(self.event('contribution_collected',2000,'C2','E'))
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],960000000)
        self.assertEqual(self.event('contribution_collected',1,'C3','E').status,Status.BLOCKED)

    def test_replay_identical_and_conflicting(self):
        self.approve()
        first=self.ok(self.event('export_executed',4000,'E'))
        replay=self.ok(self.event('export_executed',4000,'E'))
        self.assertEqual(first,replay)
        self.assertEqual(self.event('export_executed',4001,'E').status,Status.BLOCKED)
        self.ok(self.event('contribution_collected',4000,'C','E'))
        self.ok(self.event('contribution_collected',4000,'C','E'))
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],960000000)

    def test_order_payment_arrival_and_invoice(self):
        self.approve()
        self.assertEqual(self.event('import_arrived',1,'NO_PARENT').status,Status.BLOCKED)
        order=self.ok(self.event('import_ordered',5000,'O'))
        self.assertEqual(order['import_invoice_minor'],60000000000)
        self.assertEqual(self.event('import_arrived',1,'BAD','O').status,Status.BLOCKED)
        paid=self.ok(self.event('import_paid',5000,'PAY','O'))
        self.assertEqual(paid['fx_minor_usd'],175000000)
        self.ok(self.event('import_arrived',3000,'ARR1','PAY'))
        self.ok(self.event('import_arrived',2000,'ARR2','PAY'))
        self.assertEqual(self.event('import_arrived',1,'ARR3','PAY').status,Status.BLOCKED)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],0)

    def test_stale_inputs_and_plan_snapshot(self):
        with closing(connect(self.db)) as connection:
            connection.execute("UPDATE scenarios SET contribution_rate='0.3' WHERE scenario_id='P01'")
        self.assertEqual(approve_simulated_plan(self.plan,'A',confirmed=True,db=self.db).status,Status.BLOCKED)

    def test_approved_quantity_and_append_only(self):
        self.approve()
        self.assertEqual(self.event('export_executed',10001,'BAD').status,Status.BLOCKED)
        self.ok(self.event('export_executed',10000,'E'))
        with closing(connect(self.db)) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE trade_events SET quantity_t=1 WHERE event_id='E'")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM trade_events WHERE event_id='E'")

    def test_concurrent_replay_credits_once(self):
        self.approve()
        self.ok(self.event('export_executed',10000,'E'))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _: self.event('contribution_collected',10000,'C','E'),range(2)))
        for result in results:self.ok(result)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],2400000000)

    def test_cancellation_preserves_settled_history(self):
        self.approve()
        self.ok(self.event('export_executed',4000,'E'))
        self.assertEqual(cancel_plan(self.plan,'CANCEL',confirmed=True,db=self.db).status,Status.BLOCKED)
        self.ok(self.event('contribution_collected',4000,'C','E'))
        self.ok(cancel_plan(self.plan,'CANCEL',confirmed=True,db=self.db))
        self.ok(cancel_plan(self.plan,'CANCEL',confirmed=True,db=self.db))
        self.assertEqual(self.event('export_executed',1,'NEW').status,Status.BLOCKED)
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['cash_minor'],960000000)

    def test_zero_contribution_and_zero_allocation_distinct(self):
        with closing(connect(self.db)) as connection:
            connection.execute("UPDATE scenarios SET allocation_rate='0' WHERE scenario_id='P01'")
        self.plan=self.ok(create_plan('P01',db=self.db))['plan_id']
        self.approve()
        self.ok(self.event('export_executed',10000,'E'))
        self.ok(self.event('contribution_collected',10000,'C','E'))
        fund=self.ok(get_fund_balance('P01',db=self.db))
        self.assertEqual(fund['collected_contribution_minor'],3000000000)
        self.assertEqual(fund['collected_receipts_minor'],0)
        plan=self.ok(create_plan('P05',db=self.db))['plan_id']
        self.ok(approve_simulated_plan(plan,'P05_A',confirmed=True,db=self.db))
        for kind,event,parent in [('export_executed','P05_E',None),('contribution_collected','P05_C','P05_E')]:
            self.ok(record_trade_event(plan,'P05_EXPORT',kind,10000,event,parent_event_id=parent,confirmed=True,db=self.db))
        zero=self.ok(get_fund_balance('P05',db=self.db))
        self.assertEqual(zero['collected_contribution_minor'],0)
        self.assertEqual(zero['cash_minor'],0)

    def test_fractional_settlement_preserves_parent_cents(self):
        self.approve()
        rounded=self.ok(self.event('export_executed','0.000001','ROUNDING'))
        self.assertEqual(rounded['commercial_profit_minor'],rounded['gross_export_minor']-rounded['farmer_procurement_minor']-rounded['other_expenses_minor'])
        parent=self.ok(self.event('export_executed','0.00001','E'))
        first=self.ok(self.event('contribution_collected','0.000005','C1','E'))
        second=self.ok(self.event('contribution_collected','0.000005','C2','E'))
        for key in ('commercial_profit_minor','contribution_minor','gross_export_minor','farmer_procurement_minor','other_expenses_minor'):
            self.assertEqual(first[key]+second[key],parent[key],key)
        self.assertEqual([first['contribution_minor'],second['contribution_minor']],[2,1])
        self.assertEqual(self.ok(get_fund_balance('P01',db=self.db))['collected_receipts_minor'],2)
        order=self.ok(self.event('import_ordered','0.00000025','O'))
        p1=self.ok(self.event('import_paid','0.000000125','PAY1','O'))
        p2=self.ok(self.event('import_paid','0.000000125','PAY2','O'))
        self.assertEqual([p1['import_invoice_minor'],p2['import_invoice_minor']],[2,1])
        self.assertEqual(p1['import_invoice_minor']+p2['import_invoice_minor'],order['import_invoice_minor'])
        self.assertEqual(p1['fx_minor_usd']+p2['fx_minor_usd'],order['fx_minor_usd'])


if __name__=='__main__':unittest.main()
