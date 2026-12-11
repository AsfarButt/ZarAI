"""Annual form-specific supply and live registered-cohort snapshot adapter."""

from contextlib import closing
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json

from core.catalog import load_forms
from core.units import number, rate, iso_date, money_minor_units
from storage.database import DEFAULT_DB, connect, compact_json


def snapshot_digest(snapshot):
    return hashlib.sha256(compact_json(snapshot).encode('utf-8')).hexdigest()


def load_snapshot(scenario_id, db=DEFAULT_DB):
    with closing(connect(db, readonly=True)) as connection:
        row = connection.execute('SELECT * FROM scenarios WHERE scenario_id=?', (scenario_id,)).fetchone()
        if row is None:
            raise ValueError('scenario not found')
        scenario = dict(row)
        scenario['policy_settings'] = json.loads(scenario['policy_settings'])
        balances = [dict(row) for row in connection.execute('SELECT * FROM annual_balances WHERE scenario_id=? ORDER BY crop_id', (scenario_id,))]
        offers = [dict(row) for row in connection.execute('SELECT * FROM trade_offers WHERE scenario_id=? ORDER BY offer_id', (scenario_id,))]
        events = connection.execute('''SELECT e.event_type,e.quantity_t,e.import_invoice_minor,e.farmer_procurement_minor,e.offer_id,
            e.other_expenses_minor,o.crop_id,o.foreign_payable_usd_per_t FROM trade_events e
            JOIN trade_offers o ON e.scenario_id=o.scenario_id AND e.offer_id=o.offer_id
            WHERE e.scenario_id=?''',(scenario_id,)).fetchall()
        by_form = {row['crop_id']:row for row in balances}
        resource_totals={key:scenario[key] for key in ('import_budget_minor','fx_budget_minor_usd','working_capital_minor')}
        used={key:0 for key in resource_totals}
        capacity_used={}
        for event in events:
            target=by_form.get(event['crop_id'])
            if event['event_type']=='export_executed':
                if target is None:raise ValueError('executed trade requires an annual balance row')
                target['executed_export_t']=str(number(target['executed_export_t'])+number(event['quantity_t']))
                used['working_capital_minor']+=event['farmer_procurement_minor']+event['other_expenses_minor']
            elif event['event_type']=='import_arrived':
                if target is None:raise ValueError('arrived trade requires an annual balance row')
                target['arrived_import_t']=str(number(target['arrived_import_t'])+number(event['quantity_t']))
            elif event['event_type']=='import_paid':
                used['import_budget_minor']+=event['import_invoice_minor']
                used['fx_budget_minor_usd']+=money_minor_units(number(event['quantity_t'])*number(event['foreign_payable_usd_per_t']))
            if event['event_type'] in {'export_executed','import_ordered'}:
                key=event['offer_id'];capacity_used[key]=capacity_used.get(key,Decimal(0))+number(event['quantity_t'])
        for key in used:
            if used[key]>resource_totals[key]:raise ValueError('realized trade exceeds original resource budget')
            scenario[key]=resource_totals[key]-used[key]
        for offer in offers:
            offer['annual_capacity_t']=offer['capacity_t']
            offer['capacity_t']=str(max(Decimal(0),number(offer['capacity_t'])-capacity_used.get(offer['offer_id'],Decimal(0))))
        for group in scenario['policy_settings'].get('shared_caps',[]):
            group['annual_capacity_t']=group['capacity_t']
            group['capacity_t']=str(max(Decimal(0),number(group['capacity_t'])-sum((capacity_used.get(key,Decimal(0)) for key in group['offer_ids']),Decimal(0))))
    registry = None
    warnings=[]
    if scenario['supply_basis'] == 'registered_cohort':
        from services.croptrace import aggregate_inventory

        aggregate = aggregate_inventory(scenario_id, db=db)
        if aggregate.status != 'ok':
            raise ValueError('registered-cohort aggregate unavailable')
        registry = aggregate.data
        confirmed = {row['crop_id']: row for row in registry['rows']}
        missing=set(confirmed)-{row['crop_id'] for row in balances}
        for crop in sorted(missing):
            balance={field:scenario[field] for field in ('scenario_id','period_start','period_end','supply_basis','source_id','data_class')}
            balance.update(crop_id=crop,unit='t/year',source_inputs='[]',opening_stock_t='0',
                           annual_production_t=confirmed[crop]['confirmed_t'],arrived_import_t='0',
                           executed_export_t='0',separately_accounted_losses_t='0',
                           domestic_requirement_t='0',protected_reserve_t='0')
            balances.append(balance)
        if missing:
            warnings.append('Cohort forms without annual policy rows show confirmed production only; demand and reserve default to zero, not a national surplus estimate.')
        for balance in balances:
            balance['annual_production_t'] = confirmed.get(balance['crop_id'], {}).get('confirmed_t', '0')
    snapshot = dict(scenario=scenario, balances=balances, offers=offers, registry=registry)
    snapshot['resource_totals_minor']=resource_totals
    if warnings:snapshot['warnings']=warnings
    aggregate_crop_balance(snapshot)
    return snapshot


def aggregate_crop_balance(snapshot):
    scenario = snapshot['scenario']
    start, end = iso_date(scenario['period_start']), iso_date(scenario['period_end'])
    expected_end = date(start.year + 1, start.month, 1) - timedelta(days=1)
    if start.day != 1 or end != expected_end:
        raise ValueError('scenario must span a consistent twelve-month annual period')
    if scenario['supply_basis'] not in {'registered_cohort','official_reference','national_simulation'}:
        raise ValueError('unknown annual supply basis')
    if scenario['supply_basis'] == 'official_reference' and scenario['data_class'] != 'REAL':
        raise ValueError('official-reference basis requires an actual real reference source')
    if scenario['supply_basis'] == 'national_simulation' and scenario['data_class'] != 'SIMULATED':
        raise ValueError('national simulation must carry simulated provenance')
    for field in ('contribution_rate','allocation_rate'):
        rate(scenario[field])
    for field in ('import_budget_minor','fx_budget_minor_usd','working_capital_minor','opening_fund_minor'):
        value=number(scenario[field], field)
        if value != value.to_integral_value():
            raise ValueError('financial budgets must use integer minor units')
    if scenario.get('fx_pkr_per_usd') is not None:
        number(scenario['fx_pkr_per_usd'], 'FX', positive=True)
    forms, seen, output = load_forms(), set(), []
    if not snapshot['balances'] and scenario['supply_basis']!='registered_cohort':
        raise ValueError('annual crop balances required')
    for raw in snapshot['balances']:
        crop = raw['crop_id']
        if crop not in forms or crop in seen:
            raise ValueError('unknown or duplicate commodity form')
        seen.add(crop)
        if any(raw[field] != scenario[field] for field in ('scenario_id','period_start','period_end','supply_basis')):
            raise ValueError('annual balance mixes scenario, period or supply basis')
        if raw['unit'] != 't/year' or raw['data_class'] != scenario['data_class']:
            raise ValueError('annual unit or provenance mismatch')
        values = {key: number(raw[key], key) for key in (
            'opening_stock_t','annual_production_t','arrived_import_t','executed_export_t',
            'separately_accounted_losses_t','domestic_requirement_t','protected_reserve_t')}
        supply = (values['opening_stock_t'] + values['annual_production_t'] + values['arrived_import_t']
                  - values['executed_export_t'] - values['separately_accounted_losses_t'])
        if supply < 0:
            raise ValueError('annual physical supply is negative')
        required = values['domestic_requirement_t'] + values['protected_reserve_t']
        output.append(dict(crop_id=crop, supply_t=str(supply), protected_requirement_t=str(required),
                           balance_t=str(supply-required), safe_export_t=str(max(Decimal(0), supply-required)),
                           import_need_t=str(max(Decimal(0),required-supply)),
                           domestic_requirement_t=str(values['domestic_requirement_t']),
                           protected_reserve_t=str(values['protected_reserve_t']),
                           domestic_unmet_t=str(max(Decimal(0),values['domestic_requirement_t']-supply)),
                           reserve_unmet_t=str(max(Decimal(0), required-max(supply,values['domestic_requirement_t']))),
                           source_id=raw['source_id'], data_class=raw['data_class'], unit='t/year',
                           supply_basis=scenario['supply_basis'], period_start=str(start),period_end=str(end),
                           coverage=scenario['coverage']))
    return output


def normalized_offers(snapshot):
    balances = {row['crop_id']:row for row in aggregate_crop_balance(snapshot)}
    scenario = snapshot['scenario']
    accepted, excluded, seen = [], [], set()
    settings = scenario.get('policy_settings', {})
    if isinstance(settings,str):
        settings=json.loads(settings)
    for raw in snapshot['offers']:
        offer=deepcopy(raw)
        key=offer['offer_id']
        try:
            if key in seen or sum(other.get('offer_id')==key for other in snapshot['offers'])>1:
                raise ValueError('duplicate offer ID')
            seen.add(key)
            if offer['scenario_id'] != scenario['scenario_id'] or offer['crop_id'] not in balances:
                raise ValueError('offer scenario or commodity form mismatch')
            if offer['direction'] not in {'import','export'}:
                raise ValueError('unknown direction')
            if not offer['grade'] or offer['grade']=='UNKNOWN' or not offer['quote_basis']:
                raise ValueError('confirm grade and quote basis')
            if not offer['source_id'] or offer['data_class'] not in {'REAL','SIMULATED','ESTIMATED'}:
                raise ValueError('offer provenance unavailable')
            iso_date(offer['as_of'])
            if not scenario['period_start'] <= offer['as_of'] <= scenario['period_end']:
                raise ValueError('offer date outside scenario period')
            terms=offer['commercial_terms']
            if isinstance(terms,str):
                terms=json.loads(terms)
            if not offer['is_available'] or terms.get('restricted',False) or terms.get('allowed') is False:
                raise ValueError('offer unavailable or restricted')
            values={field:number(offer[field],field) for field in ('quote_pkr_per_t','procurement_pkr_per_t',
                'other_cost_pkr_per_t','foreign_payable_usd_per_t','capacity_t','farm_floor_pkr_per_t')}
            if values['quote_pkr_per_t'] <= 0:
                raise ValueError('positive quote required')
            cap=values['capacity_t']
            for field in ('logistics_cap_t','policy_cap_t','participation_cap_t'):
                if field in terms:
                    cap=min(cap,number(terms[field],field))
            expected_grade=settings.get('required_grades',{}).get(offer['crop_id'])
            if expected_grade and offer['grade'] != expected_grade:
                raise ValueError('offer grade incompatible with scenario')
            if terms.get('other_costs_include_foreign_quote',False):
                raise ValueError('foreign quote is double-counted in other costs')
            if offer['direction']=='export':
                if values['procurement_pkr_per_t'] < values['farm_floor_pkr_per_t']:
                    raise ValueError('procurement is below configured farmer floor')
                if values['quote_pkr_per_t'] <= values['procurement_pkr_per_t'] + values['other_cost_pkr_per_t']:
                    raise ValueError('optional export has nonpositive commercial margin')
                if Decimal(balances[offer['crop_id']]['safe_export_t'])<=0:
                    raise ValueError('no protected safe surplus')
            else:
                if scenario.get('fx_pkr_per_usd') is None or not scenario.get('fx_basis'):
                    raise ValueError('explicit FX and basis required')
                fx=number(scenario['fx_pkr_per_usd'],'FX',positive=True)
                if abs(values['quote_pkr_per_t']-values['foreign_payable_usd_per_t']*fx)>Decimal('0.01'):
                    raise ValueError('foreign quote and explicit FX do not reconcile with PKR quote')
                if Decimal(balances[offer['crop_id']]['import_need_t'])<=0:
                    raise ValueError('no protected import deficit')
            offer.update(landed_pkr_per_t=str(values['quote_pkr_per_t']+values['other_cost_pkr_per_t']),
                         margin_pkr_per_t=str(values['quote_pkr_per_t']-values['procurement_pkr_per_t']-values['other_cost_pkr_per_t']),
                         effective_capacity_t=str(cap),commercial_terms=terms)
            accepted.append(offer)
        except (ValueError,KeyError,TypeError) as exc:
            excluded.append(dict(offer_id=key,reason=str(exc)))
    return accepted,excluded
