"""Confirmed fictional crop registration and conserved domestic stock."""

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from functools import wraps
from html import escape
from core.branding import PRODUCT_NAME, SIMULATION_NOTICE
from uuid import uuid4

from core.catalog import load_forms
from core.contracts import DataClass, Provenance, ScenarioVersion, Status, ToolResult
from core.units import decimal_text, iso_date, money_minor_units, number
from storage.database import DEFAULT_DB, compact_json, connect, insert_exact, transaction

CERTIFICATE_LABEL = 'SIMULATED POLICY — DATA CONSISTENCY CHECKED — NOT AN OFFICIAL CERTIFICATE'
SOURCE = 'STEP01_SIMULATION_V1'


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def digest(value):
    return hashlib.sha256(compact_json(value).encode('utf-8')).hexdigest()


def boundary(function):
    @wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (ValueError, KeyError, sqlite3.IntegrityError) as exc:
            return ToolResult(Status.BLOCKED, 'step02-v1', errors=(str(exc),))
    return call


def result(data, scenario=None, warnings=()):
    source_id = data.get('source_id', SOURCE)
    classification = DataClass(data.get('data_class', 'SIMULATED'))
    source = Provenance(source_id, classification,
                        data.get('reference_year', data.get('as_of', data.get('period', now()[:10]))),
                        data.get('scope', data.get('scenario_id', 'fictional_cohort')),
                        data.get('unit', 'kg'), input_ids=(data['reference_id'],) if data.get('reference_id') else ())
    return ToolResult(Status.OK, 'step02-v1', data=data, warnings=tuple(warnings),
                      sources=(source,),
                      assumptions=('Fictional registration and simulated policy only',),
                      scenario_version=ScenarioVersion(scenario['scenario_id'], scenario['scenario_version']) if scenario else None)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_:.-]{1,120}', value), 'invalid anonymous identifier')
    return value


def scenario_row(connection, scenario_id):
    row = connection.execute('SELECT * FROM scenarios WHERE scenario_id=?', (scenario_id,)).fetchone()
    require(row is not None and row['data_class'] == 'SIMULATED', 'existing fictional scenario required')
    require(row['supply_basis'] == 'registered_cohort', 'farmer writes require a registered cohort')
    return row


def lot_row(connection, scenario_id, lot_id, version=None):
    row = connection.execute('SELECT * FROM crop_lots WHERE scenario_id=? AND lot_id=?', (scenario_id, lot_id)).fetchone()
    require(row is not None, 'lot not found in this scenario')
    if version is not None:
        require(row['lot_version'] == version, 'stale lot version, reload and confirm again')
    return row


def audit(connection, scenario_id, entity_id, transition, payload, role='assisted_user', event_id=None):
    insert_exact(connection, 'audit_events', [dict(
        audit_event_id=event_id or 'S02_AUDIT_' + uuid4().hex, scenario_id=scenario_id, source_id=SOURCE,
        entity_type='crop_lot', entity_id=entity_id, transition=transition, tool=transition,
        tool_version='step02-v1', actor_role=role, occurred_at=now(), validation_outcome='accepted',
        details=compact_json(payload),
    )])


def review_event(connection, lot, outcome, reason, flags=(), role='validator'):
    insert_exact(connection, 'verification_events', [dict(
        scenario_id=lot['scenario_id'], event_id='S02_REVIEW_' + uuid4().hex, lot_id=lot['lot_id'],
        flags=compact_json(list(flags)), outcome=outcome, reason=reason, actor_role=role, occurred_at=now(),
    )])


def movement(connection, lot, event_id, kind, amount, from_holder, to_holder, reversal=None):
    insert_exact(connection, 'inventory_movements', [dict(
        scenario_id=lot['scenario_id'], movement_id=event_id, lot_id=lot['lot_id'], movement_type=kind,
        quantity_kg=float(amount), from_holder=from_holder, to_holder=to_holder, status='confirmed',
        occurred_at=now(), idempotency_key=event_id, reverses_movement_id=reversal,
    )])


def holder_stock(connection, scenario_id, lot_id, holder):
    balance = Decimal(0)
    for row in connection.execute(
        "SELECT * FROM inventory_movements WHERE scenario_id=? AND lot_id=? AND status='confirmed'",
        (scenario_id, lot_id),
    ):
        quantity = Decimal(str(row['quantity_kg']))
        if row['to_holder'] == holder:
            balance += quantity
        if row['from_holder'] == holder:
            balance -= quantity
    return balance


def receipt(connection, sale):
    lot = lot_row(connection, sale['scenario_id'], sale['lot_id'])
    reversed_row = connection.execute(
        'SELECT movement_id FROM inventory_movements WHERE scenario_id=? AND reverses_movement_id=?',
        (sale['scenario_id'], sale['movement_id']),
    ).fetchone()
    return dict(sale_id=sale['sale_id'], lot_id=sale['lot_id'], sold_kg=str(sale['accepted_kg']),
                price_pkr_per_kg=sale['agreed_price_pkr_per_kg'],
                gross_minor_pkr=money_minor_units(Decimal(str(sale['accepted_kg'])) * Decimal(sale['agreed_price_pkr_per_kg'])),
                remaining_kg=decimal_text(holder_stock(connection, sale['scenario_id'], sale['lot_id'], 'farmer:' + lot['farmer_id'])),
                movement_id=sale['movement_id'], lot_version=lot['lot_version'],
                status='simulated_reversed' if reversed_row else 'simulated_recorded',
                confirmed_at=sale['confirmed_at'], terms=json.loads(sale['agreed_terms']),
                source_id=SOURCE, data_class='SIMULATED', unit='kg', scenario_id=sale['scenario_id'])


def lookup_estimate(connection, crop_id, district_id, season, area, as_of):
    as_of = iso_date(as_of)
    rows = connection.execute(
        'SELECT * FROM yield_references WHERE crop_id=? AND district_id=? ORDER BY period DESC',
        (crop_id, district_id),
    ).fetchall()
    for row in rows:
        # Annual source publication date is unknown. Use completed annual periods
        # and preserve that availability uncertainty in the result.
        period_end = int(row['period'][:4]) + 1
        if (period_end, 6, 30) > (as_of.year, as_of.month, as_of.day):
            continue
        if row['season'] not in {'UNSPECIFIED', season}:
            continue
        base = number(row['yield_kg_per_acre'])
        return dict(estimate_kg=decimal_text(area * base), reference_yield_kg_per_acre=decimal_text(base),
                    reference_id=row['reference_id'], reference_year=row['period'], scope=row['scope'],
                    source_id=row['source_id'], data_class='ESTIMATED', unit='kg', basis='district_lookup',
                    range=None, warnings=['Fiscal-year aggregate. Seasonal precision and publication timestamp unavailable.'])
    return None


@boundary
def estimate_crop_yield(crop_id, district_id, season, acres, as_of, *, db=DEFAULT_DB):
    area = number(acres, 'acres', positive=True)
    require(crop_id in load_forms(), 'unknown commodity form')
    with closing(connect(db, readonly=True)) as connection:
        estimate = lookup_estimate(connection, crop_id, district_id, season, area, as_of)
    if estimate is None:
        return ToolResult(Status.UNSUPPORTED, 'step02-v1', warnings=('No compatible district reference. Confirm actual harvest.',))
    return result(estimate, warnings=estimate['warnings'])


def check_flags(connection, lot, tolerance=(Decimal('0.4'), Decimal('2.0'))):
    flags = []
    if lot['actual_kg'] is not None and lot['estimated_kg']:
        ratio = Decimal(str(lot['actual_kg'])) / Decimal(str(lot['estimated_kg']))
        if ratio < tolerance[0] or ratio > tolerance[1]:
            flags.append('yield_outside_assumed_screening_ratio_0.4_to_2.0')
    if not lot['reference_id']:
        flags.append('reference_unavailable')
    similar = connection.execute(
        '''SELECT lot_id FROM crop_lots WHERE scenario_id=? AND lot_id<>? AND farmer_id=?
           AND crop_id=? AND district_id=? AND period=? AND acres=?''',
        (lot['scenario_id'], lot['lot_id'], lot['farmer_id'], lot['crop_id'], lot['district_id'], lot['period'], lot['acres']),
    ).fetchall()
    if similar:
        flags.append('similar_registration_requires_review')
    return flags


@boundary
def register_lot(scenario_id, lot_id, farmer_id, crop_id, district_id, season, period, acreage,
                 actual_kg=None, *, confirmed=False, as_of=None, db=DEFAULT_DB, estimated_kg=None):
    require(confirmed is True, 'confirm material registration values before submission')
    for value in (scenario_id, lot_id, farmer_id, district_id):
        identifier(value)
    require(farmer_id.startswith('FARM_'), 'anonymous FARM_ identifier required')
    require(crop_id in load_forms(), 'unknown commodity form')
    require(bool(season) and re.fullmatch(r'\d{4}-\d{2}', period), 'season and fiscal period required')
    area = number(acreage, 'acres', positive=True)
    actual = None if actual_kg is None else number(actual_kg, 'actual kg')
    as_of = as_of or now()[:10]
    payload = dict(crop_id=crop_id, farmer_id=farmer_id, district_id=district_id, season=season,
                   period=period, acres=decimal_text(area), actual_kg=None if actual is None else decimal_text(actual))
    payload_digest = digest(payload)
    with closing(connect(db)) as connection, transaction(connection):
        scenario = scenario_row(connection, scenario_id)
        prior = connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?',
                                   (f'REGISTER:{scenario_id}:{lot_id}',)).fetchone()
        if prior:
            require(json.loads(prior['details'])['payload_digest'] == payload_digest, 'lot ID conflicts with an earlier registration')
            return result(dict(lot_row(connection, scenario_id, lot_id)), scenario)
        require(connection.execute('SELECT 1 FROM yield_references WHERE district_id=?', (district_id,)).fetchone()
                is not None, 'unknown district ID')
        estimate = lookup_estimate(connection, crop_id, district_id, season, area, as_of)
        require(estimated_kg is None, 'explicit estimate override is unsupported; use sourced lookup')
        estimate_value = number(estimate['estimate_kg']) if estimate else Decimal(0)
        farmer = connection.execute('SELECT * FROM farmers_demo WHERE scenario_id=? AND farmer_id=?',
                                    (scenario_id, farmer_id)).fetchone()
        if farmer:
            require(farmer['district_id'] == district_id, 'farmer district conflicts with existing anonymous record')
        else:
            insert_exact(connection, 'farmers_demo', [dict(scenario_id=scenario_id, farmer_id=farmer_id,
                         district_id=district_id, assisted_mode=1, created_at=now())])
        stamp = now()
        lot = dict(scenario_id=scenario_id, lot_id=lot_id, farmer_id=farmer_id, crop_id=crop_id,
                   district_id=district_id, season=season, period=period, acres=float(area),
                   estimated_kg=float(estimate_value), actual_kg=None if actual is None else float(actual),
                   source_id=SOURCE, data_class='SIMULATED', reference_id=estimate['reference_id'] if estimate else None,
                   registration_key=f'{farmer_id}:{lot_id}', status='pending_review', created_at=stamp,
                   updated_at=stamp, lot_version=1)
        insert_exact(connection, 'crop_lots', [lot])
        flags = check_flags(connection, lot)
        review_event(connection, lot, 'flagged' if flags else 'pending_review',
                     'Submitted confirmed fictional declaration for simulated review', flags)
        if actual:
            movement(connection, lot, f'HARVEST:{lot_id}', 'harvest', actual, None, 'farmer:' + farmer_id)
        audit(connection, scenario_id, lot_id, 'register_lot', dict(payload_digest=payload_digest, flags=flags),
              event_id=f'REGISTER:{scenario_id}:{lot_id}')
        data = dict(lot, flags=flags, review_state='review_required' if flags else 'pending_officer_approval')
        return result(data, scenario, warnings=('Yield screening limits are configurable engineering assumptions.',))


@boundary
def get_lot(scenario_id, lot_id, *, db=DEFAULT_DB):
    with closing(connect(db, readonly=True)) as connection:
        scenario = scenario_row(connection, scenario_id)
        lot = lot_row(connection, scenario_id, lot_id)
        data = dict(lot, farm_held_kg=decimal_text(holder_stock(connection, scenario_id, lot_id, 'farmer:' + lot['farmer_id'])),
                    flags=check_flags(connection, lot))
        return result(data, scenario)


@boundary
def check_crop_registration(scenario_id, lot_id, *, db=DEFAULT_DB):
    checked = get_lot(scenario_id, lot_id, db=db)
    if checked.status != Status.OK:
        return checked
    data = dict(checked.data, review_state='review_required' if checked.data['flags'] else 'pending_officer_approval')
    return ToolResult(Status.OK, checked.input_version, data=data, scenario_version=checked.scenario_version)


@boundary
def review_lot(scenario_id, lot_id, approved, reason, expected_version, *, confirmed=False,
               resolve_flags=False, actor_role='simulated_officer', db=DEFAULT_DB):
    require(confirmed is True and actor_role == 'simulated_officer', 'explicit simulated officer confirmation required')
    require(isinstance(approved, bool) and bool(reason.strip()), 'review outcome and documented reason required')
    with closing(connect(db)) as connection, transaction(connection):
        scenario = scenario_row(connection, scenario_id)
        lot = lot_row(connection, scenario_id, lot_id, expected_version)
        require(lot['status'] == 'pending_review', 'lot must be pending review')
        flags = check_flags(connection, lot)
        require(not approved or not flags or resolve_flags is True, 'resolve review flags explicitly before approval')
        outcome = 'simulated_approved' if approved else 'simulated_rejected'
        connection.execute('UPDATE crop_lots SET status=?,lot_version=lot_version+1,updated_at=? WHERE scenario_id=? AND lot_id=?',
                           (outcome, now(), scenario_id, lot_id))
        review_event(connection, lot, outcome, reason, flags, actor_role)
        audit(connection, scenario_id, lot_id, 'review_lot', dict(outcome=outcome, reason=reason, flags=flags), actor_role)
        return result(dict(lot_row(connection, scenario_id, lot_id)), scenario)


@boundary
def correct_harvest(scenario_id, lot_id, actual_kg, reason, expected_version, *, confirmed=False, db=DEFAULT_DB):
    require(confirmed is True and bool(reason.strip()), 'explicit correction confirmation and reason required')
    actual = number(actual_kg, 'actual kg')
    with closing(connect(db)) as connection, transaction(connection):
        scenario = scenario_row(connection, scenario_id)
        lot = lot_row(connection, scenario_id, lot_id, expected_version)
        holder = 'farmer:' + lot['farmer_id']
        old = Decimal(0) if lot['actual_kg'] is None else Decimal(str(lot['actual_kg']))
        held = holder_stock(connection, scenario_id, lot_id, holder)
        delta = actual - old
        require(held + delta >= 0, 'corrected harvest is below stock already transferred')
        if delta:
            movement(connection, lot, 'ADJUST:' + uuid4().hex, 'adjustment', abs(delta),
                     None if delta > 0 else holder, holder if delta > 0 else None)
        connection.execute('''UPDATE crop_lots SET actual_kg=?,status='pending_review',
                              lot_version=lot_version+1,updated_at=? WHERE scenario_id=? AND lot_id=?''',
                           (float(actual), now(), scenario_id, lot_id))
        review_event(connection, lot, 'corrected', reason, role='assisted_user')
        audit(connection, scenario_id, lot_id, 'correct_harvest', dict(previous_kg=str(old), corrected_kg=str(actual), delta_kg=str(delta), reason=reason))
        return result(dict(lot_row(connection, scenario_id, lot_id)), scenario)


@boundary
def record_sale(scenario_id, lot_id, sale_id, quantity_kg, price_pkr_per_kg, buyer_category,
                expected_version, confirmation_id, *, confirmed=False, terms=None, db=DEFAULT_DB):
    require(confirmed is True, 'explicit sale confirmation required')
    for value in (sale_id, confirmation_id):
        identifier(value)
    quantity = number(quantity_kg, 'accepted kg', positive=True)
    price = number(price_pkr_per_kg, 'agreed unit price', positive=True)
    require(buyer_category in {'local_buyer', 'mandi_buyer', 'cooperative'}, 'unknown anonymous buyer category')
    terms = terms or {'payment': 'immediate', 'simulated': True}
    encoded_terms = compact_json(terms)
    with closing(connect(db)) as connection, transaction(connection):
        scenario = scenario_row(connection, scenario_id)
        old_sale = connection.execute('SELECT * FROM sales WHERE scenario_id=? AND sale_id=?',
                                      (scenario_id, sale_id)).fetchone()
        if old_sale:
            require((old_sale['lot_id'], Decimal(str(old_sale['accepted_kg'])), Decimal(old_sale['agreed_price_pkr_per_kg']),
                     old_sale['buyer_category'], old_sale['confirmation_id'], old_sale['agreed_terms']) ==
                    (lot_id, quantity, price, buyer_category, confirmation_id, encoded_terms), 'sale ID conflicts with previous confirmed terms')
            previous_receipt = connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?',
                (f'POSTSALE:{scenario_id}:{sale_id}',)).fetchone()
            data = json.loads(previous_receipt['details'])['receipt'] if previous_receipt else receipt(connection, old_sale)
            return result(data, scenario)
        lot = lot_row(connection, scenario_id, lot_id, expected_version)
        require(lot['status'] == 'simulated_approved', 'lot requires current simulated officer approval')
        require(lot['actual_kg'] is not None, 'confirmed actual harvest required before sale')
        holder = 'farmer:' + lot['farmer_id']
        available = holder_stock(connection, scenario_id, lot_id, holder)
        require(quantity <= available, 'sale exceeds available farmer-held stock')
        event_id = 'SALE:' + sale_id
        movement(connection, lot, event_id, 'domestic_sale', quantity, holder, f'domestic_buyer:{buyer_category}:{sale_id}')
        sale = dict(scenario_id=scenario_id, sale_id=sale_id, lot_id=lot_id, buyer_category=buyer_category,
                    accepted_kg=float(quantity), agreed_price_pkr_per_kg=decimal_text(price), agreed_terms=encoded_terms,
                    movement_id=event_id, movement_type='domestic_sale', confirmation_id=confirmation_id, confirmed_at=now())
        insert_exact(connection, 'sales', [sale])
        connection.execute('UPDATE crop_lots SET lot_version=lot_version+1,updated_at=? WHERE scenario_id=? AND lot_id=?',
                           (now(), scenario_id, lot_id))
        output = receipt(connection, sale)
        audit(connection, scenario_id, lot_id, 'record_sale', dict(sale=sale, receipt=output),
              event_id=f'POSTSALE:{scenario_id}:{sale_id}')
        return result(output, scenario)


@boundary
def reverse_sale(scenario_id, sale_id, reversal_id, reason, expected_version, *,
                 confirmed=False, db=DEFAULT_DB):
    require(confirmed is True and bool(reason.strip()), 'explicit reversal confirmation and reason required')
    identifier(reversal_id)
    with closing(connect(db)) as connection, transaction(connection):
        scenario = scenario_row(connection, scenario_id)
        sale = connection.execute('SELECT * FROM sales WHERE scenario_id=? AND sale_id=?', (scenario_id, sale_id)).fetchone()
        require(sale is not None, 'sale not found')
        original = connection.execute('SELECT * FROM inventory_movements WHERE scenario_id=? AND movement_id=?',
                                      (scenario_id, sale['movement_id'])).fetchone()
        prior = connection.execute('SELECT * FROM inventory_movements WHERE scenario_id=? AND reverses_movement_id=?',
                                   (scenario_id, original['movement_id'])).fetchone()
        if prior:
            require(prior['movement_id'] == reversal_id, 'sale already reversed with another event ID')
            prior_audit = connection.execute('SELECT details FROM audit_events WHERE audit_event_id=?',
                                            (f'REVERSE:{scenario_id}:{reversal_id}',)).fetchone()
            if prior_audit:
                require(json.loads(prior_audit['details'])['reason'] == reason, 'reversal ID conflicts with original reason')
            return result(receipt(connection, sale), scenario)
        lot = lot_row(connection, scenario_id, sale['lot_id'], expected_version)
        qty = Decimal(str(sale['accepted_kg']))
        require(holder_stock(connection, scenario_id, sale['lot_id'], original['to_holder']) >= qty,
                'downstream stock is unavailable for reversal')
        movement(connection, lot, reversal_id, 'reversal', qty, original['to_holder'], original['from_holder'], original['movement_id'])
        connection.execute('UPDATE crop_lots SET lot_version=lot_version+1,updated_at=? WHERE scenario_id=? AND lot_id=?',
                           (now(), scenario_id, sale['lot_id']))
        audit(connection, scenario_id, sale['lot_id'], 'reverse_sale', dict(sale_id=sale_id, reason=reason, reversal_id=reversal_id),
              event_id=f'REVERSE:{scenario_id}:{reversal_id}')
        return result(receipt(connection, sale), scenario)


@boundary
def certificate(scenario_id, lot_id, *, db=DEFAULT_DB):
    with closing(connect(db, readonly=True)) as connection:
        scenario = scenario_row(connection, scenario_id)
        lot = lot_row(connection, scenario_id, lot_id)
        require(lot['status'] == 'simulated_approved', 'certificate requires explicit simulated approval')
        reviews = [dict(row) for row in connection.execute(
            'SELECT * FROM verification_events WHERE scenario_id=? AND lot_id=? ORDER BY rowid', (scenario_id, lot_id))]
        data = dict(lot, label=CERTIFICATE_LABEL, reviews=reviews, unit='kg', as_of=now()[:10])
        data['product_name'] = PRODUCT_NAME
        data['html'] = '<article dir="rtl"><h1>' + PRODUCT_NAME + '</h1><p>' + escape(SIMULATION_NOTICE) + '</p><h2>' + escape(CERTIFICATE_LABEL) + '</h2>' + ''.join(
            f'<p>{escape(str(key))} {escape(str(value))}</p>' for key, value in data.items() if key != 'reviews') + '</article>'
        return result(data, scenario)


@boundary
def aggregate_inventory(scenario_id, *, approved_only=False, db=DEFAULT_DB):
    with closing(connect(db, readonly=True)) as connection:
        scenario = scenario_row(connection, scenario_id)
        lots = connection.execute('SELECT * FROM crop_lots WHERE scenario_id=?', (scenario_id,)).fetchall()
        groups = {}
        for lot in lots:
            if approved_only and lot['status'] != 'simulated_approved':
                continue
            row = groups.setdefault(lot['crop_id'], dict(crop_id=lot['crop_id'], confirmed_kg=Decimal(0),
                                    estimated_kg=Decimal(0), farm_held_kg=Decimal(0), market_held_kg=Decimal(0), lots=0))
            actual = Decimal(0) if lot['actual_kg'] is None else Decimal(str(lot['actual_kg']))
            held = holder_stock(connection, scenario_id, lot['lot_id'], 'farmer:' + lot['farmer_id'])
            row['confirmed_kg'] += actual
            row['estimated_kg'] += Decimal(str(lot['estimated_kg']))
            row['farm_held_kg'] += held
            row['market_held_kg'] += actual - held
            row['lots'] += 1
        values = []
        for row in groups.values():
            for key in ('confirmed_kg', 'estimated_kg', 'farm_held_kg', 'market_held_kg'):
                row[key.replace('_kg', '_t')] = decimal_text(row[key] / 1000)
                row[key] = decimal_text(row[key])
            values.append(row)
        return result(dict(scenario_id=scenario_id, supply_basis='registered_cohort',
                           coverage=scenario['coverage'], data_class='SIMULATED', approved_only=approved_only,
                           rows=values), scenario)


registered_production_by_crop = aggregate_inventory
estimated_production_by_crop = aggregate_inventory
farm_held_stock = aggregate_inventory
market_held_stock = aggregate_inventory
