"""Local policy report exports assembled from live validated services and ledgers."""

from contextlib import closing
from datetime import datetime, timezone
import csv
import io
import json
from html import escape
from uuid import uuid4

from core.contracts import Status, ToolResult
from core.branding import PRODUCT_NAME, SIMULATION_NOTICE, spreadsheet_safe
from storage.database import DEFAULT_DB, connect


def export_policy_report(scenario_id, *, proposal_result=None, db=DEFAULT_DB):
    from services.government_balance import load_snapshot, aggregate_crop_balance
    from services.trade_execution import get_fund_balance
    from services.distribution import reconcile_distribution
    from services.trade_optimizer import validate_policy_plan

    snapshot = load_snapshot(scenario_id, db=db)
    funds = get_fund_balance(scenario_id, db=db)
    distribution = reconcile_distribution(scenario_id, db=db)
    with closing(connect(db,readonly=True)) as connection:
        plans = [dict(row) for row in connection.execute('SELECT * FROM policy_plans WHERE scenario_id=? ORDER BY created_at',(scenario_id,))]
        trade_events = [dict(row) for row in connection.execute('SELECT * FROM trade_events WHERE scenario_id=? ORDER BY rowid',(scenario_id,))]
        fiscal_events = [dict(row) for row in connection.execute('SELECT * FROM fund_ledger WHERE scenario_id=? ORDER BY rowid',(scenario_id,))]
        distribution_events = [dict(row) for row in connection.execute('SELECT * FROM distribution_events WHERE scenario_id=? ORDER BY rowid',(scenario_id,))]
        source_ids = {row['source_id'] for row in snapshot['balances']} | {row['source_id'] for row in snapshot['offers']}
        sources = [dict(row) for row in connection.execute('SELECT * FROM sources') if row['source_id'] in source_ids]
    validations = []
    for row in plans:
        if row.get('input_snapshot') and row.get('plan_output'):
            validations.append(dict(plan_id=row['plan_id'],**validate_policy_plan(json.loads(row['input_snapshot']),json.loads(row['plan_output']))))
    exports=[row for row in trade_events if row['event_type']=='export_executed']
    collections=[row for row in trade_events if row['event_type']=='contribution_collected']
    fiscal_summary={key:sum(row[key] for row in exports) for key in
                   ('gross_export_minor','farmer_procurement_minor','other_expenses_minor','commercial_profit_minor')}
    projected=sum(row['contribution_minor'] for row in exports)
    collected=sum(row['contribution_minor'] for row in collections)
    allocated=sum(row['amount_minor'] for row in fiscal_events if row['entry_type']=='receipt')
    fiscal_summary.update(projected_public_contribution_minor=projected,collected_public_contribution_minor=collected,
        retained_private_profit_minor=fiscal_summary['commercial_profit_minor']-projected,
        allocated_fund_receipts_minor=allocated,unallocated_collected_public_receipt_minor=collected-allocated,
        paid_import_principal_minor=sum(row['import_invoice_minor'] for row in trade_events if row['event_type']=='import_paid'))
    report = dict(report_id='POLICY_REPORT_'+uuid4().hex,scenario_id=scenario_id,
                  observed_at_utc=datetime.now(timezone.utc).isoformat(),scenario=snapshot['scenario'],
                  current_annual_balances=aggregate_crop_balance(snapshot),offers=snapshot['offers'],sources=sources,
                  plans=plans,trade_events=trade_events,fund_ledger=fiscal_events,allocations=distribution_events,
                  fund=funds.data,distribution=distribution.data,independent_plan_validation=validations,
                  fiscal_summary=fiscal_summary,readiness='validated' if plans and all(v['valid'] for v in validations) else 'no_validated_plan',
                  action_result=None if proposal_result is None else {'status':str(proposal_result.status),'data':proposal_result.data,'errors':list(proposal_result.errors)},
                  warnings=list(funds.errors)+list(distribution.errors),
                  product_name=PRODUCT_NAME,
                  label=PRODUCT_NAME+' — '+SIMULATION_NOTICE+' — FICTIONAL TRADE AND FISCAL EVENTS',
                  limitations=['Hypothetical national-style or explicit cohort scope.',
                               'Effective landed cost and modeled retail outcomes require declared pass-through assumptions.',
                               'No verified real consumer savings or executed external trade.'])
    html = '<!doctype html><html><meta charset="utf-8"><style>body{font:18px sans-serif;margin:32px}pre{white-space:pre-wrap}</style>'
    html += '<title>'+PRODUCT_NAME+' policy report</title><h1>'+escape(report['label'])+'</h1><pre>'+escape(json.dumps(report,ensure_ascii=False,indent=2,default=str))+'</pre></html>'
    stream = io.StringIO(newline='')
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(['row_type','scenario_id','data_json'])
    writer.writerow(['branding',spreadsheet_safe(scenario_id),json.dumps({'product_name':PRODUCT_NAME,'notice':SIMULATION_NOTICE},ensure_ascii=False)])
    for kind in ('current_annual_balances','offers','plans','trade_events','fund_ledger','allocations','sources'):
        for row in report[kind]:
            writer.writerow([kind,spreadsheet_safe(scenario_id),json.dumps(row,ensure_ascii=False,sort_keys=True,default=str)])
    for kind in ('scenario','fund','distribution','fiscal_summary','readiness','action_result','independent_plan_validation','limitations','warnings'):
        writer.writerow([kind,spreadsheet_safe(scenario_id),json.dumps(report[kind],ensure_ascii=False,sort_keys=True,default=str)])
    return ToolResult(Status.OK,'step03-v1',data={'report':report,'html':html,'csv':stream.getvalue()})
