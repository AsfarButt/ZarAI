"""Confirmed arrived-stock reservations and reconciled simulated subsidy payments."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from functools import wraps

from core.contracts import Status, ToolResult
from core.units import decimal_text, money_minor_units, number
from storage.database import DEFAULT_DB, compact_json, connect, insert_exact, transaction


def boundary(function):
    @wraps(function)
    def run(*args, **kwargs):
        try:
            return ToolResult(Status.OK, 'step03-distribution-v1', data=function(*args, **kwargs),
                              assumptions=('Simulated allocations, delivery and public payments.',))
        except (ValueError, KeyError, TypeError, sqlite3.IntegrityError) as exc:
            return ToolResult(Status.BLOCKED, 'step03-distribution-v1', errors=(str(exc),))
    return run


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def digest(payload):
    return hashlib.sha256(compact_json(payload).encode()).hexdigest()


def ledger(connection, scenario_id, plan_id, key, kind, amount):
    if amount:
        insert_exact(connection, 'fund_ledger', [dict(scenario_id=scenario_id, entry_id=key, plan_id=plan_id,
            trade_event_id=None, entry_type=kind, amount_minor=amount, currency='PKR', idempotency_key=key,
            reverses_entry_id=None, receipt_event_type=None, occurred_at=stamp())])


def audit_write(connection, scenario_id, key, operation, payload, receipt):
    from services.trade_execution import audit
    audit(connection, scenario_id, payload.get('allocation_id', key), operation,
          dict(payload_digest=digest(payload), receipt=receipt), event_id=key)


def replay(connection, key, payload):
    record = connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?', (key,)).fetchone()
    if record:
        data = json.loads(record['details'])
        require(data['payload_digest'] == digest(payload), 'event ID conflicts with previously confirmed payload')
        return data['receipt']
    return None


def arrived_available(connection, scenario_id, arrival_id):
    event = connection.execute("SELECT * FROM trade_events WHERE scenario_id=? AND event_id=? AND event_type='import_arrived'",
                               (scenario_id, arrival_id)).fetchone()
    require(event is not None, 'confirmed import arrival is required')
    rows = connection.execute('SELECT planned_kg,released_kg FROM distribution_events WHERE scenario_id=? AND arrived_trade_event_id=?',
                              (scenario_id, arrival_id)).fetchall()
    used = sum(Decimal(str(row['planned_kg']))-Decimal(str(row['released_kg'])) for row in rows)
    arrived = Decimal(str(event['quantity_t'])) * 1000
    require(arrived > 0, 'arrival must contain positive mass')
    return event, arrived, arrived-used


def allocation_row(connection, scenario_id, allocation_id):
    row = connection.execute('SELECT * FROM distribution_events WHERE scenario_id=? AND allocation_id=?',
                             (scenario_id, allocation_id)).fetchone()
    require(row is not None, 'allocation not found in scenario')
    return row


def validate_state(connection, scenario_id):
    """Independent stock and ledger checks gate every subsequent write."""
    from services.trade_execution import fund_snapshot
    fund_snapshot(connection, scenario_id)
    rows=connection.execute('SELECT * FROM distribution_events WHERE scenario_id=?',(scenario_id,)).fetchall()
    for row in rows:
        require(Decimal(str(row['distributed_kg']))+Decimal(str(row['released_kg'])) <= Decimal(str(row['planned_kg'])),
                'distribution quantity reconciliation failed')
        require(row['subsidy_paid_minor']+row['subsidy_released_minor'] <= row['subsidy_committed_minor'],
                'distribution commitment reconciliation failed')
    for column,kind in [('subsidy_committed_minor','commitment'),('subsidy_paid_minor','payment'),('subsidy_released_minor','release')]:
        actual=connection.execute('SELECT coalesce(sum(amount_minor),0) FROM fund_ledger WHERE scenario_id=? AND entry_type=?',(scenario_id,kind)).fetchone()[0]
        require(actual==sum(row[column] for row in rows), 'distribution and fund ledger disagree: '+kind)
    for arrival in connection.execute("SELECT * FROM trade_events WHERE scenario_id=? AND event_type='import_arrived'",(scenario_id,)):
        _,_,available=arrived_available(connection,scenario_id,arrival['event_id'])
        require(available>=0,'arrival is over-allocated')


@boundary
def confirm_subsidy_allocation(scenario_id, plan_id, arrival_event_id, allocation_id, quantity_kg,
                              subsidy_pkr_per_kg, channel, district_id, *, confirmed=False, db=DEFAULT_DB):
    require(confirmed is True, 'explicit allocation confirmation required')
    q = number(quantity_kg, 'allocation kg', positive=True)
    support = number(subsidy_pkr_per_kg, 'subsidy rate', positive=True)
    require(all(isinstance(value,str) and value.strip() for value in (allocation_id,channel,district_id)), 'allocation identity and broad channel/district required')
    payload = dict(scenario_id=scenario_id,plan_id=plan_id,arrival_event_id=arrival_event_id,allocation_id=allocation_id,
                   quantity_kg=decimal_text(q),subsidy_pkr_per_kg=decimal_text(support),channel=channel,district_id=district_id)
    key = f'DIST_ALLOC:{scenario_id}:{allocation_id}'
    from services.trade_execution import fund_snapshot
    with closing(connect(db)) as c, transaction(c):
        old = replay(c,key,payload)
        if old is not None:
            return old
        validate_state(c,scenario_id)
        event, arrived, available = arrived_available(c,scenario_id,arrival_event_id)
        require(event['plan_id']==plan_id, 'arrival and plan differ')
        require(q <= available, 'allocation exceeds arrived unallocated stock')
        landed = Decimal(event['import_invoice_minor']) / 100 / arrived
        require(support <= landed, 'subsidy exceeds landed cost')
        scenario = c.execute('SELECT * FROM scenarios WHERE scenario_id=?',(scenario_id,)).fetchone()
        require(scenario is not None and scenario['data_class']=='SIMULATED', 'fictional scenario required')
        settings = json.loads(scenario['policy_settings'])
        if settings.get('distribution_cap_kg') is not None:
            used=c.execute('SELECT planned_kg,released_kg FROM distribution_events WHERE scenario_id=?',(scenario_id,)).fetchall()
            reserved=sum(Decimal(str(item['planned_kg']))-Decimal(str(item['released_kg'])) for item in used)
            require(q+reserved <= number(settings['distribution_cap_kg']), 'configured scenario distribution cap exceeded')
        ceiling_setting=settings.get('support_cap_pkr_kg', settings.get('subsidy_ceiling_pkr_kg'))
        require(ceiling_setting is not None or settings.get('allow_landed_cost_ceiling') is True,
                'explicit subsidy ceiling policy required')
        ceiling = number(ceiling_setting if ceiling_setting is not None else landed)
        require(support <= ceiling, 'subsidy exceeds configured per-kg ceiling')
        if settings.get('target_effective_pkr_kg') is not None:
            require(support <= max(Decimal(0),landed-number(settings['target_effective_pkr_kg'])), 'subsidy exceeds useful target support')
        amount = money_minor_units(q*support)
        require(amount>0 and amount <= fund_snapshot(c,scenario_id)['available_minor'], 'insufficient collected available subsidy cash')
        row=dict(scenario_id=scenario_id,allocation_id=allocation_id,plan_id=plan_id,arrived_trade_event_id=arrival_event_id,
            arrival_event_type='import_arrived',import_lot_id=arrival_event_id,channel=channel,district_id=district_id,
            planned_kg=float(q),arrived_kg=float(arrived),distributed_kg=0.0,subsidy_committed_minor=amount,
            subsidy_paid_minor=0,status='allocated',idempotency_key=key,occurred_at=stamp(),released_kg=0.0,
            subsidy_released_minor=0,subsidy_rate_pkr_per_kg=decimal_text(support),payload_digest=digest(payload))
        insert_exact(c,'distribution_events',[row])
        ledger(c,scenario_id,plan_id,key,'commitment',amount)
        audit_write(c,scenario_id,key,'confirm_subsidy_allocation',payload,row)
        validate_state(c,scenario_id)
        return row


@boundary
def record_distribution(scenario_id, allocation_id, event_id, quantity_kg, *, confirmed=False, db=DEFAULT_DB):
    require(confirmed is True, 'explicit delivery confirmation required')
    require(isinstance(event_id,str) and bool(event_id.strip()), 'delivery event ID required')
    q = number(quantity_kg,'delivered kg',positive=True)
    payload=dict(scenario_id=scenario_id,allocation_id=allocation_id,event_id=event_id,quantity_kg=decimal_text(q))
    key=f'DIST_DELIVERY:{scenario_id}:{event_id}'
    with closing(connect(db)) as c, transaction(c):
        old = replay(c,key,payload)
        if old is not None:
            return old
        validate_state(c,scenario_id)
        row=allocation_row(c,scenario_id,allocation_id)
        require(row['status'] in {'allocated','partially_delivered'}, 'allocation is not open for delivery')
        delivered=Decimal(str(row['distributed_kg']))+q
        limit=Decimal(str(row['planned_kg']))-Decimal(str(row['released_kg']))
        require(delivered <= limit, 'delivery exceeds outstanding reserved stock')
        cumulative=money_minor_units(delivered*Decimal(row['subsidy_rate_pkr_per_kg']))
        if delivered == limit:
            cumulative=row['subsidy_committed_minor']-row['subsidy_released_minor']
        payment=cumulative-row['subsidy_paid_minor']
        require(payment>=0 and cumulative <= row['subsidy_committed_minor']-row['subsidy_released_minor'], 'payment exceeds subsidy commitment')
        state='paid' if delivered==limit else 'partially_delivered'
        c.execute('UPDATE distribution_events SET distributed_kg=?,subsidy_paid_minor=?,status=? WHERE scenario_id=? AND allocation_id=?',
                  (float(delivered),cumulative,state,scenario_id,allocation_id))
        ledger(c,scenario_id,row['plan_id'],key,'payment',payment)
        receipt=dict(allocation_id=allocation_id,event_id=event_id,delivered_kg=decimal_text(q),
                     cumulative_delivered_kg=decimal_text(delivered),payment_minor=payment,status=state)
        audit_write(c,scenario_id,key,'record_distribution',payload,receipt)
        validate_state(c,scenario_id)
        return receipt


@boundary
def cancel_allocation(scenario_id, allocation_id, event_id, *, confirmed=False, db=DEFAULT_DB):
    require(confirmed is True, 'explicit cancellation confirmation required')
    require(isinstance(event_id,str) and bool(event_id.strip()), 'cancellation event ID required')
    payload=dict(scenario_id=scenario_id,allocation_id=allocation_id,event_id=event_id)
    key=f'DIST_CANCEL:{scenario_id}:{event_id}'
    with closing(connect(db)) as c, transaction(c):
        old=replay(c,key,payload)
        if old is not None:
            return old
        validate_state(c,scenario_id)
        row=allocation_row(c,scenario_id,allocation_id)
        require(row['status'] in {'allocated','partially_delivered'}, 'allocation has no cancellable remainder')
        released=Decimal(str(row['planned_kg']))-Decimal(str(row['distributed_kg']))-Decimal(str(row['released_kg']))
        amount=row['subsidy_committed_minor']-row['subsidy_paid_minor']-row['subsidy_released_minor']
        require(released>0 and amount>=0, 'no outstanding allocation to release')
        c.execute("UPDATE distribution_events SET released_kg=released_kg+?,subsidy_released_minor=subsidy_released_minor+?,status='released' WHERE scenario_id=? AND allocation_id=?",
                  (float(released),amount,scenario_id,allocation_id))
        ledger(c,scenario_id,row['plan_id'],key,'release',amount)
        receipt=dict(allocation_id=allocation_id,released_kg=decimal_text(released),released_minor=amount,status='released')
        audit_write(c,scenario_id,key,'cancel_allocation',payload,receipt)
        validate_state(c,scenario_id)
        return receipt


@boundary
def reconcile_distribution(scenario_id, *, db=DEFAULT_DB):
    from services.trade_execution import fund_snapshot
    with closing(connect(db,readonly=True)) as c:
        validate_state(c,scenario_id)
        lots=[]
        allocations=[]
        for arrival in c.execute("SELECT * FROM trade_events WHERE scenario_id=? AND event_type='import_arrived'",(scenario_id,)):
            rows=c.execute('SELECT * FROM distribution_events WHERE scenario_id=? AND arrived_trade_event_id=?',
                           (scenario_id,arrival['event_id'])).fetchall()
            offer=c.execute('SELECT crop_id,source_id FROM trade_offers WHERE scenario_id=? AND offer_id=?',
                            (scenario_id,arrival['offer_id'])).fetchone()
            for row in rows:
                allocations.append(dict(row)|dict(crop_id=offer['crop_id'],source_id=offer['source_id'],data_class='SIMULATED'))
            arrived=Decimal(str(arrival['quantity_t']))*1000
            delivered=sum((Decimal(str(row['distributed_kg'])) for row in rows),Decimal(0))
            reserved=sum((Decimal(str(row['planned_kg']))-Decimal(str(row['distributed_kg']))-Decimal(str(row['released_kg'])) for row in rows),Decimal(0))
            available=arrived-delivered-reserved
            require(min(arrived,delivered,reserved,available)>=0, 'distribution mass reconciliation failed')
            lots.append(dict(arrival_event_id=arrival['event_id'],crop_id=offer['crop_id'],arrived_kg=decimal_text(arrived),
                delivered_kg=decimal_text(delivered),reserved_undelivered_kg=decimal_text(reserved),
                unallocated_kg=decimal_text(available),physical_remaining_kg=decimal_text(arrived-delivered)))
        fund=fund_snapshot(c,scenario_id)
        require(min(fund['cash_minor'],fund['outstanding_minor'],fund['available_minor'])>=0, 'fund reconciliation failed')
        return dict(scenario_id=scenario_id,arrivals=lots,allocations=allocations,fund=fund,valid=True,data_class='SIMULATED')
