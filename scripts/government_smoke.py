"""Offline reproducible government workflow; creates an isolated seeded SQLite file."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse
import json
from contextlib import closing
from core.data_files import ROOT
from storage.database import initialize,connect,import_references
from storage.demo_seed import import_demo
from services.policy_scenarios import fork_policy_scenario
from services.trade_execution import create_plan,approve_simulated_plan,record_trade_event,get_fund_balance
from services.distribution import confirm_subsidy_allocation,record_distribution,reconcile_distribution
from services.policy_reports import export_policy_report


def run(db, output):
    initialize(db)
    with closing(connect(db)) as c:
        import_references(c,ROOT/'data');import_demo(c,ROOT/'data')
    def ok(result):
        if result.status!='ok':raise RuntimeError(result.errors)
        return result.data
    sid=fork_policy_scenario('P01',db=db)
    plan=ok(create_plan(sid,db=db));pid=plan['plan_id']
    ok(approve_simulated_plan(pid,sid+'_approval',confirmed=True,db=db))
    events=[]
    for kind,offer,qty,key,parent in [
        ('export_executed','P01_EXPORT',10000,'export',None),
        ('contribution_collected','P01_EXPORT',10000,'collected','export'),
        ('import_ordered','P01_IMPORT',5000,'order',None),
        ('import_paid','P01_IMPORT',5000,'payment','order'),
        ('import_arrived','P01_IMPORT',5000,'arrival','payment')]:
        events.append(ok(record_trade_event(pid,offer,kind,qty,key,confirmed=True,parent_event_id=parent,db=db)))
    cash=ok(get_fund_balance(sid,db=db))
    assert cash['cash_minor']==2400000000
    ok(confirm_subsidy_allocation(sid,pid,'arrival','allocation',5000000,'4.8','public_demo','DEMO_DISTRICT',confirmed=True,db=db))
    ok(record_distribution(sid,'allocation','delivery',5000000,confirmed=True,db=db))
    reconciliation=ok(reconcile_distribution(sid,db=db))
    assert reconciliation['fund']['cash_minor']==0
    report=ok(export_policy_report(sid,db=db))
    output.mkdir(parents=True,exist_ok=True)
    for suffix in ('html','csv'):(output/('policy_report.'+suffix)).write_text(report[suffix],encoding='utf-8')
    result=dict(scenario_id=sid,plan_id=pid,solver=plan['plan']['solver'],
        flows=plan['plan']['flows'],totals=plan['plan']['totals'],before_delivery=cash,
        final=reconciliation,events=events,db=str(db.resolve()),simulation_only=True)
    (output/'government_smoke.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'scenario_id':sid,'cash_before_minor':cash['cash_minor'],
        'cash_final_minor':reconciliation['fund']['cash_minor'],'valid':reconciliation['valid']}))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',type=Path,default=ROOT/'data/local/government_smoke.sqlite3')
    parser.add_argument('--output',type=Path,default=ROOT/'reports/step03')
    args=parser.parse_args();run(args.db,args.output)
