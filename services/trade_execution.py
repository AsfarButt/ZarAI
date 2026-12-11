"""Confirmed simulated trade transitions over immutable plan snapshots."""

from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from functools import wraps
import hashlib
import json
import sqlite3
from uuid import uuid4

from core.contracts import Status, ToolResult
from core.units import number, rate, money_minor_units, decimal_text
from storage.database import DEFAULT_DB, connect, transaction, compact_json, insert_exact


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def digest(payload):
    return hashlib.sha256(compact_json(payload).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def boundary(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return ToolResult(Status.OK, 'step03-v1', data=fn(*args, **kwargs),
                              assumptions=('Fictional government policy and simulated transactions.',))
        except (ValueError, KeyError, TypeError, sqlite3.IntegrityError) as exc:
            return ToolResult(Status.BLOCKED, 'step03-v1', errors=(str(exc),))
    return call


def audit(connection, scenario_id, entity_id, transition, payload, event_id=None):
    insert_exact(connection, 'audit_events', [dict(audit_event_id=event_id or 'POLICY_AUDIT_'+uuid4().hex,
        scenario_id=scenario_id,source_id='STEP01_SIMULATION_V1',entity_type='policy',entity_id=entity_id,
        transition=transition,tool=transition,tool_version='step03-v1',actor_role='simulated_policy_officer',
        occurred_at=now(),validation_outcome='accepted',details=compact_json(payload))])


def base_fingerprint(connection, scenario_id):
    scenario=connection.execute('SELECT * FROM scenarios WHERE scenario_id=?',(scenario_id,)).fetchone()
    require(scenario is not None,'scenario does not exist')
    annual=[dict(row) for row in connection.execute('SELECT * FROM annual_balances WHERE scenario_id=? ORDER BY crop_id',(scenario_id,))]
    offers=[dict(row) for row in connection.execute('SELECT * FROM trade_offers WHERE scenario_id=? ORDER BY offer_id',(scenario_id,))]
    return digest(dict(scenario=dict(scenario),annual=annual,offers=offers))


def plan_row(connection, plan_id):
    row=connection.execute('SELECT * FROM policy_plans WHERE plan_id=?',(plan_id,)).fetchone()
    require(row is not None,'plan not found')
    return row


def current_plan(connection, plan_id):
    row=plan_row(connection,plan_id)
    output=json.loads(row['plan_output'])
    require(output['_base_fingerprint']==base_fingerprint(connection,row['scenario_id']), 'scenario inputs changed; use a fresh plan')
    return row,output,json.loads(row['input_snapshot'])


def fund_snapshot(connection, scenario_id):
    scenario=connection.execute('SELECT * FROM scenarios WHERE scenario_id=?',(scenario_id,)).fetchone()
    require(scenario is not None,'scenario does not exist')
    amounts={kind:0 for kind in ('receipt','commitment','payment','release')}
    for row in connection.execute('SELECT entry_type,amount_minor FROM fund_ledger WHERE scenario_id=?',(scenario_id,)):
        require(row['entry_type'] in amounts,'unsupported fiscal reversal requires review')
        amounts[row['entry_type']]+=row['amount_minor']
    cash=scenario['opening_fund_minor']+amounts['receipt']-amounts['payment']
    outstanding=amounts['commitment']-amounts['payment']-amounts['release']
    require(cash>=0 and outstanding>=0 and cash>=outstanding,'fund reconciliation failed')
    exported=connection.execute("SELECT coalesce(sum(contribution_minor),0) FROM trade_events WHERE scenario_id=? AND event_type='export_executed'",(scenario_id,)).fetchone()[0]
    collected=connection.execute("SELECT coalesce(sum(contribution_minor),0) FROM trade_events WHERE scenario_id=? AND event_type='contribution_collected'",(scenario_id,)).fetchone()[0]
    return dict(scenario_id=scenario_id,opening_minor=scenario['opening_fund_minor'],collected_receipts_minor=amounts['receipt'],
        collected_contribution_minor=collected,projected_contribution_minor=exported,
        cash_minor=cash,outstanding_minor=outstanding,available_minor=cash-outstanding,
        available_to_commit_minor=cash-outstanding,paid_minor=amounts['payment'],released_minor=amounts['release'])


@boundary
def get_fund_balance(scenario_id, *, db=DEFAULT_DB):
    with closing(connect(db,readonly=True)) as connection:
        return fund_snapshot(connection,scenario_id)


@boundary
def create_plan(scenario_id, *, db=DEFAULT_DB):
    from services.government_balance import load_snapshot
    from services.trade_optimizer import optimize_trade_plan, validate_policy_plan
    with closing(connect(db,readonly=True)) as connection:
        original_base=base_fingerprint(connection,scenario_id)
    snapshot=load_snapshot(scenario_id,db=db)
    output=optimize_trade_plan(snapshot)
    validation=validate_policy_plan(snapshot,output)
    require(validation['valid'],str(validation.get('errors')))
    identifier='PLAN_'+uuid4().hex
    output['plan_id']=identifier
    scenario=snapshot['scenario']
    with closing(connect(db)) as connection,transaction(connection):
        require(connection.execute('SELECT scenario_version FROM scenarios WHERE scenario_id=?',(scenario_id,)).fetchone()[0]==scenario['scenario_version'],'scenario version changed')
        require(original_base==base_fingerprint(connection,scenario_id),'scenario inputs changed while solving')
        require(digest(load_snapshot(scenario_id,db=db))==digest(snapshot),'realized inventory changed while solving')
        output['_base_fingerprint']=base_fingerprint(connection,scenario_id)
        row=dict(scenario_id=scenario_id,plan_id=identifier,scenario_version=scenario['scenario_version'],
            input_digest=digest(snapshot),objective_order=compact_json(output.get('objective_order',[])),
            solver_status=output.get('solver_status','optimal'),planned_flows=compact_json(output['flows']),
            planned_costs=compact_json(output.get('totals',{})),unmet_needs=compact_json(output.get('unmet_needs',{})),
            validation=compact_json(validation),created_at=now(),input_snapshot=compact_json(snapshot),
            plan_output=compact_json(output),state='validated')
        insert_exact(connection,'policy_plans',[row])
        audit(connection,scenario_id,identifier,'create_plan',dict(input_digest=row['input_digest']))
    return dict(plan_id=identifier,scenario_id=scenario_id,scenario_version=scenario['scenario_version'],input_digest=row['input_digest'],plan=output,validation=validation,state='validated')


@boundary
def approve_simulated_plan(plan_id,event_id,*,confirmed=False,db=DEFAULT_DB):
    require(confirmed is True and bool(event_id),'explicit simulated plan approval required')
    from services.trade_optimizer import validate_policy_plan
    from services.government_balance import load_snapshot
    with closing(connect(db)) as connection,transaction(connection):
        row,output,snapshot=current_plan(connection,plan_id)
        old=connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?',('APPROVE:'+event_id,)).fetchone()
        payload=dict(plan_id=plan_id)
        if old:
            require(json.loads(old['details'])==payload,'approval ID conflicts')
            return dict(plan_id=plan_id,state=row['state'])
        require(row['state']=='validated','plan is not awaiting approval')
        require(digest(load_snapshot(row['scenario_id'],db=db))==row['input_digest'],'inventory changed since proposal; create fresh plan')
        require(validate_policy_plan(snapshot,output)['valid'],'plan independent validation failed')
        active=connection.execute("SELECT plan_id FROM policy_plans WHERE scenario_id=? AND state='approved_simulated'",(row['scenario_id'],)).fetchone()
        require(active is None,'another approved plan reserves this scenario')
        connection.execute("UPDATE policy_plans SET state='approved_simulated' WHERE plan_id=?",(plan_id,))
        audit(connection,row['scenario_id'],plan_id,'approve_simulated_plan',payload,'APPROVE:'+event_id)
        return dict(plan_id=plan_id,state='approved_simulated')


def sum_quantity(connection,scenario_id,event_type,*,plan_id=None,offer_id=None,parent_event_id=None):
    query='SELECT quantity_t FROM trade_events WHERE scenario_id=? AND event_type=?'
    args=[scenario_id,event_type]
    for name,value in [('plan_id',plan_id),('offer_id',offer_id),('parent_event_id',parent_event_id)]:
        if value is not None:
            query+=' AND '+name+'=?'
            args.append(value)
    return sum((Decimal(str(row[0])) for row in connection.execute(query,args)),Decimal(0))


@boundary
def record_trade_event(plan_id,offer_id,event_type,quantity_t,event_id,*,confirmed=False,parent_event_id=None,db=DEFAULT_DB):
    require(confirmed is True and bool(event_id),'explicit simulated trade confirmation required')
    require(event_type in {'export_executed','contribution_collected','import_ordered','import_paid','import_arrived'},'unknown trade transition')
    quantity=number(quantity_t,'tonnes',positive=True)
    payload=dict(plan_id=plan_id,offer_id=offer_id,event_type=event_type,quantity_t=decimal_text(quantity),parent_event_id=parent_event_id)
    fingerprint=digest(payload)
    with closing(connect(db)) as connection,transaction(connection):
        plan=plan_row(connection,plan_id)
        sid=plan['scenario_id']
        old=connection.execute('SELECT * FROM trade_events WHERE scenario_id=? AND event_id=?',(sid,event_id)).fetchone()
        if old:
            require(old['payload_digest']==fingerprint,'event ID conflicts with original terms')
            return dict(old)
        plan,output,snapshot=current_plan(connection,plan_id)
        require(plan['state']=='approved_simulated','plan needs current explicit approval')
        scenario=snapshot['scenario']
        offer=next((item for item in snapshot['offers'] if item['offer_id']==offer_id),None)
        require(offer is not None,'offer is outside this plan')
        flow=next((item for item in output['flows'] if item['offer_id']==offer_id),None)
        require(flow is not None,'offer was not selected')
        direction=offer['direction']
        require((direction=='export')==(event_type in {'export_executed','contribution_collected'}),'event direction differs')
        if event_type in {'export_executed','import_ordered'}:
            require(sum_quantity(connection,sid,event_type,plan_id=plan_id,offer_id=offer_id)+quantity<=number(flow['quantity_t'])+Decimal('0.000000001'),'execution exceeds approved remaining quantity')
            require(sum_quantity(connection,sid,event_type,offer_id=offer_id)+quantity<=number(offer.get('annual_capacity_t',offer['capacity_t']))+Decimal('0.000000001'),'annual counterparty capacity exhausted')
        parent=None
        previous={'contribution_collected':'export_executed','import_paid':'import_ordered','import_arrived':'import_paid'}.get(event_type)
        if previous:
            require(bool(parent_event_id),'parent execution/payment event required')
            parent=connection.execute('SELECT * FROM trade_events WHERE scenario_id=? AND event_id=?',(sid,parent_event_id)).fetchone()
            require(parent and parent['plan_id']==plan_id and parent['offer_id']==offer_id and parent['event_type']==previous,'invalid parent trade event')
            require(sum_quantity(connection,sid,event_type,parent_event_id=parent_event_id)+quantity<=Decimal(str(parent['quantity_t'])),'settlement/arrival exceeds parent quantity')
        procurement=number(offer['procurement_pkr_per_t'])
        expense=number(offer['other_cost_pkr_per_t'])
        quote=number(offer['quote_pkr_per_t'],positive=True)
        profit=quantity*(quote-procurement-expense) if direction=='export' else Decimal(0)
        levy=max(Decimal(0),profit)*rate(scenario['contribution_rate'])
        invoice=money_minor_units(quantity*(quote+expense)) if direction=='import' else 0
        fx=money_minor_units(quantity*number(offer['foreign_payable_usd_per_t'])) if direction=='import' else 0
        if event_type=='export_executed':
            from services.government_balance import load_snapshot,aggregate_crop_balance
            live=next(item for item in aggregate_crop_balance(load_snapshot(sid,db=db)) if item['crop_id']==offer['crop_id'])
            require(quantity<=number(live['safe_export_t'])+Decimal('0.000000001'),'actual protected agricultural stock exhausted')
        row=dict(scenario_id=sid,event_id=event_id,plan_id=plan_id,offer_id=offer_id,idempotency_key=event_id,
            direction=direction,event_type=event_type,quantity_t=float(quantity),farmer_procurement_minor=money_minor_units(quantity*procurement) if direction=='export' else 0,
            other_expenses_minor=money_minor_units(quantity*expense),gross_export_minor=money_minor_units(quantity*quote) if direction=='export' else 0,
            commercial_profit_minor=int(profit.quantize(Decimal('0.01'))*100),contribution_minor=money_minor_units(levy),
            import_invoice_minor=invoice,status='settled' if event_type in {'contribution_collected','import_paid'} else 'recorded',
            occurred_at=now(),confirmation_id=event_id,parent_event_id=parent_event_id,payload_digest=fingerprint,fx_minor_usd=fx)
        if event_type=='export_executed':
            row['commercial_profit_minor']=row['gross_export_minor']-row['farmer_procurement_minor']-row['other_expenses_minor']
            row['contribution_minor']=money_minor_units(max(Decimal(0),Decimal(row['commercial_profit_minor'])/100)*rate(scenario['contribution_rate']))
            used=connection.execute("SELECT coalesce(sum(farmer_procurement_minor+other_expenses_minor),0) FROM trade_events WHERE scenario_id=? AND event_type='export_executed'",(sid,)).fetchone()[0]
            budget=connection.execute('SELECT working_capital_minor FROM scenarios WHERE scenario_id=?',(sid,)).fetchone()[0]
            require(used+row['farmer_procurement_minor']+row['other_expenses_minor']<=budget,'export working capital exhausted')
        if parent:
            # Allocate the parent's rounded cents cumulatively, preserving exact totals
            # across arbitrarily many partial settlements and the final remainder.
            cumulative=sum_quantity(connection,sid,event_type,parent_event_id=parent_event_id)+quantity
            columns=('farmer_procurement_minor','other_expenses_minor','gross_export_minor',
                'commercial_profit_minor','contribution_minor','import_invoice_minor','fx_minor_usd')
            for column in columns:
                prior=connection.execute('SELECT coalesce(sum('+column+'),0) FROM trade_events WHERE scenario_id=? AND parent_event_id=? AND event_type=?',
                    (sid,parent_event_id,event_type)).fetchone()[0]
                target=int((Decimal(parent[column])*cumulative/Decimal(str(parent['quantity_t']))).quantize(Decimal('1')))
                row[column]=target-prior
        if event_type=='import_paid':
            paid=connection.execute("SELECT coalesce(sum(import_invoice_minor),0),coalesce(sum(fx_minor_usd),0) FROM trade_events WHERE scenario_id=? AND event_type='import_paid'",(sid,)).fetchone()
            current=connection.execute('SELECT import_budget_minor,fx_budget_minor_usd FROM scenarios WHERE scenario_id=?',(sid,)).fetchone()
            require(paid[0]+row['import_invoice_minor']<=current[0] and paid[1]+row['fx_minor_usd']<=current[1],'independent import financing or FX exhausted')
        insert_exact(connection,'trade_events',[row])
        if event_type=='contribution_collected':
            collected_total=connection.execute("SELECT coalesce(sum(contribution_minor),0) FROM trade_events WHERE scenario_id=? AND event_type='contribution_collected'",(sid,)).fetchone()[0]
            received_total=connection.execute("SELECT coalesce(sum(amount_minor),0) FROM fund_ledger WHERE scenario_id=? AND entry_type='receipt'",(sid,)).fetchone()[0]
            allocation=money_minor_units(Decimal(collected_total)/100*rate(scenario['allocation_rate']))-received_total
            require(allocation>=0,'fund receipt allocation does not reconcile')
            if allocation:
                insert_exact(connection,'fund_ledger',[dict(scenario_id=sid,entry_id='FUND:'+event_id,plan_id=plan_id,
                    trade_event_id=event_id,entry_type='receipt',amount_minor=allocation,currency='PKR',idempotency_key='FUND:'+event_id,
                    reverses_entry_id=None,receipt_event_type='contribution_collected',occurred_at=now())])
        audit(connection,sid,event_id,'record_trade_event',payload)
        return row


@boundary
def cancel_plan(plan_id,event_id,*,confirmed=False,db=DEFAULT_DB):
    require(confirmed is True and bool(event_id),'explicit cancellation required')
    with closing(connect(db)) as connection,transaction(connection):
        plan=plan_row(connection,plan_id)
        payload=dict(plan_id=plan_id,event_id=event_id)
        old=connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?',('CANCEL:'+event_id,)).fetchone()
        if old:
            require(json.loads(old['details'])==payload,'cancellation ID conflicts')
            return dict(plan_id=plan_id,state='canceled',history_preserved=True)
        require(plan['state']!='canceled','plan is already canceled under another confirmation')
        # Payments and arrivals stay settleable only while the approved plan is active.
        pending=connection.execute("SELECT event_type,sum(quantity_t) FROM trade_events WHERE plan_id=? GROUP BY event_type",(plan_id,)).fetchall()
        amounts={row[0]:Decimal(str(row[1])) for row in pending}
        require(amounts.get('import_ordered',Decimal(0))==amounts.get('import_arrived',Decimal(0)),'complete outstanding import arrivals before closing plan')
        require(amounts.get('export_executed',Decimal(0))==amounts.get('contribution_collected',Decimal(0)),'settle executed exports before closing plan')
        connection.execute("UPDATE policy_plans SET state='canceled' WHERE plan_id=?",(plan_id,))
        audit(connection,plan['scenario_id'],plan_id,'cancel_plan',payload,'CANCEL:'+event_id)
        return dict(plan_id=plan_id,state='canceled',history_preserved=True)
