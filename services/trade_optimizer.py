"""Sequential constrained HiGHS planning and independent physical/fiscal validation."""

from copy import deepcopy
from decimal import Decimal
from time import perf_counter
from uuid import uuid4
import json
import math

import numpy as np
from scipy.optimize import linprog

from core.units import number,rate
from services.government_balance import aggregate_crop_balance,normalized_offers,snapshot_digest

TOLERANCE=Decimal('0.000001')


def _settings(snapshot):
    value=snapshot['scenario']['policy_settings']
    return json.loads(value) if isinstance(value,str) else value


def optimize_trade_plan(snapshot):
    start=perf_counter()
    immutable=deepcopy(snapshot)
    scenario=immutable['scenario']
    balances=aggregate_crop_balance(immutable)
    if not balances:
        return dict(scenario_id=scenario['scenario_id'],scenario_version=scenario['scenario_version'],
                    input_digest=snapshot_digest(immutable),snapshot=immutable,flows=[],unmet_needs=[],totals={},
                    solver_status='blocked',validation={'valid':False,'errors':['No annual registered production available']})
    offers,excluded=normalized_offers(immutable)
    crops=[row['crop_id'] for row in balances]
    n,k=len(offers),len(crops)
    size=n+2*k
    a,b=[],[]
    bounds=[(0,float(offer['effective_capacity_t'])) for offer in offers]+[(0,None)]*(2*k)
    def constraint(coefficients,limit):
        scale=max(1,max((abs(value) for value in coefficients),default=1),abs(limit)/1000000)
        a.append([value/scale for value in coefficients]);b.append(limit/scale)
    for i,row in enumerate(balances):
        net=[(1 if offer['direction']=='export' else -1) if offer['crop_id']==row['crop_id'] else 0 for offer in offers]
        domestic=[*net,*([0]*(2*k))]
        domestic[n+i]=-1
        constraint(domestic,float(Decimal(row['supply_t'])-Decimal(row['domestic_requirement_t'])))
        protected=[*net,*([0]*(2*k))]
        protected[n+i]=-1;protected[n+k+i]=-1
        constraint(protected,float(Decimal(row['supply_t'])-Decimal(row['protected_requirement_t'])))
        for direction,cap in [('export',row['safe_export_t']),('import',row['import_need_t'])]:
            coefficients=[1 if offer['crop_id']==row['crop_id'] and offer['direction']==direction else 0 for offer in offers]+[0]*(2*k)
            constraint(coefficients,float(cap))
    for field,direction,coefficient in (
        ('import_budget_minor','import',lambda offer:Decimal(offer['landed_pkr_per_t'])),
        ('fx_budget_minor_usd','import',lambda offer:Decimal(offer['foreign_payable_usd_per_t'])),
        ('working_capital_minor','export',lambda offer:Decimal(offer['procurement_pkr_per_t'])+Decimal(offer['other_cost_pkr_per_t']))):
        coefficients=[float(coefficient(offer)) if offer['direction']==direction else 0 for offer in offers]+[0]*(2*k)
        constraint(coefficients,float(number(scenario[field])/100))
    settings=_settings(immutable)
    for group in settings.get('shared_caps',[]):
        ids=set(group['offer_ids'])
        constraint([1 if offer['offer_id'] in ids else 0 for offer in offers]+[0]*(2*k),float(number(group['capacity_t'])))
    domestic=[0]*n+[1]*k+[0]*k
    reserves=[0]*(n+k)+[1]*k
    trade=[-float(offer['margin_pkr_per_t']) if offer['direction']=='export' else float(offer['landed_pkr_per_t']) for offer in offers]+[0]*(2*k)
    optima=[]
    solution=None
    for objective in (domestic,reserves,trade):
        answer=linprog(objective,A_ub=a or None,b_ub=b or None,bounds=bounds,method='highs',options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        if not answer.success:
            return dict(scenario_id=scenario['scenario_id'],scenario_version=scenario['scenario_version'],
                        input_digest=snapshot_digest(immutable),snapshot=immutable,flows=[],solver_status='blocked',
                        errors=[answer.message],validation={'valid':False,'errors':[answer.message]})
        solution=answer.x
        optimum=float(np.dot(objective,solution));optima.append(optimum)
        if objective is not trade:
            constraint(objective,optimum+1e-9)
    flows=[dict(offer_id=offer['offer_id'],crop_id=offer['crop_id'],direction=offer['direction'],
                quantity_t=str(Decimal(str(max(0,float(solution[i])))).quantize(TOLERANCE)))
           for i,offer in enumerate(offers) if solution[i]>1e-8]
    plan=dict(plan_id='PLAN_'+uuid4().hex,scenario_id=scenario['scenario_id'],scenario_version=scenario['scenario_version'],
              input_digest=snapshot_digest(immutable),snapshot=immutable,flows=flows,solver_status='optimal',
              excluded_offers=excluded,objective_order=['domestic_unmet','reserve_unmet','farmer_floor_hard_constraint','net_trade_cost'],
              objective_values=optima,solver='scipy.optimize.linprog/HiGHS',
              seconds=round(perf_counter()-start,6),unit='t',data_class='SIMULATED')
    validation=validate_policy_plan(immutable,plan)
    plan['validation']=validation
    plan['unmet_needs']=validation['recomputed']['unmet_needs']
    plan['totals']=validation['recomputed']['totals']
    if not validation['valid']:
        plan['solver_status']='blocked'
    elif any(Decimal(row['protected_unmet_t'])>TOLERANCE for row in plan['unmet_needs']):
        plan['solver_status']='feasible_partial'
    plan['baselines']={'no_intervention':{'unmet_needs':[{key:row[key] for key in ('crop_id','domestic_unmet_t','reserve_unmet_t')} for row in balances]},
                       'feasible_trade_without_cross_subsidy':{'flows':deepcopy(flows),'subsidy_pkr': '0',
                           'method':'Same validated feasible trade, public cross-subsidy disabled', 'unmet_needs':deepcopy(plan['unmet_needs'])}}
    return plan


def validate_policy_plan(snapshot,plan):
    errors=[]
    unmet=[]
    totals={name:Decimal(0) for name in ('import_invoice_pkr','import_fx_usd','export_working_capital_pkr',
        'gross_export_pkr','farmer_procurement_pkr','export_expenses_pkr','commercial_profit_pkr','projected_contribution_pkr','projected_fund_pkr')}
    try:
        scenario=snapshot['scenario']
        if plan.get('solver_status')=='blocked':errors.append('blocked solver plan cannot be approved')
        if plan['input_digest']!=snapshot_digest(snapshot) or plan['scenario_id']!=scenario['scenario_id'] or plan['scenario_version']!=scenario['scenario_version']:
            errors.append('input snapshot or scenario version differs')
        # Recompute from raw annual fields, rather than reusing solver balances.
        annual={row['crop_id']:row for row in snapshot['balances']}
        imported={crop:Decimal(0) for crop in annual};exported=dict(imported)
        raw_offers={row['offer_id']:row for row in snapshot['offers']}
        allowed,_=normalized_offers(snapshot)
        allowed_ids={row['offer_id'] for row in allowed}
        by_offer={}
        for flow in plan['flows']:
            key=flow['offer_id'];q=number(flow['quantity_t'],'trade tonnes')
            if key in by_offer:
                errors.append('duplicate flow offer')
            by_offer[key]=q
            offer=raw_offers[key]
            if key not in allowed_ids or offer['crop_id']!=flow['crop_id'] or offer['direction']!=flow['direction']:
                errors.append('ineligible or incompatible offer')
            terms=offer['commercial_terms']
            if isinstance(terms,str):terms=json.loads(terms)
            cap=min([number(offer['capacity_t'])]+[number(terms[name]) for name in ('logistics_cap_t','policy_cap_t','participation_cap_t') if name in terms])
            if q>cap+TOLERANCE:errors.append('offer capacity exceeded')
            price=number(offer['quote_pkr_per_t'],positive=True);cost=number(offer['other_cost_pkr_per_t']);procurement=number(offer['procurement_pkr_per_t'])
            if flow['direction']=='import':
                imported[flow['crop_id']]+=q
                totals['import_invoice_pkr']+=q*(price+cost)
                totals['import_fx_usd']+=q*number(offer['foreign_payable_usd_per_t'])
            else:
                exported[flow['crop_id']]+=q
                if procurement<number(offer['farm_floor_pkr_per_t']):errors.append('farmer floor violated')
                profit=q*(price-procurement-cost)
                if profit<0:errors.append('optional loss-making export selected')
                totals['gross_export_pkr']+=q*price
                totals['farmer_procurement_pkr']+=q*procurement
                totals['export_expenses_pkr']+=q*cost
                totals['export_working_capital_pkr']+=q*(procurement+cost)
                totals['commercial_profit_pkr']+=profit
                contribution=max(Decimal(0),profit)*rate(scenario['contribution_rate'])
                totals['projected_contribution_pkr']+=contribution
                totals['projected_fund_pkr']+=contribution*rate(scenario['allocation_rate'])
        for crop,row in annual.items():
            supply=(number(row['opening_stock_t'])+number(row['annual_production_t'])+number(row['arrived_import_t'])
                    -number(row['executed_export_t'])-number(row['separately_accounted_losses_t']))
            domestic=number(row['domestic_requirement_t']);reserve=number(row['protected_reserve_t'])
            safe=max(Decimal(0),supply-domestic-reserve);need=max(Decimal(0),domestic+reserve-supply)
            if exported[crop]>safe+TOLERANCE or imported[crop]>need+TOLERANCE:errors.append('protected form capacity violated')
            if exported[crop]>0 and imported[crop]>0:errors.append('same-form import/export roundtrip')
            post=supply+imported[crop]-exported[crop]
            unmet.append(dict(crop_id=crop,post_trade_supply_t=str(post),protected_unmet_t=str(max(Decimal(0),domestic+reserve-post)),
                              domestic_unmet_t=str(max(Decimal(0),domestic-post)),
                              reserve_unmet_t=str(max(Decimal(0),reserve-max(Decimal(0),post-domestic)))))
        for total,budget in [('import_invoice_pkr','import_budget_minor'),('import_fx_usd','fx_budget_minor_usd'),('export_working_capital_pkr','working_capital_minor')]:
            if totals[total] > number(scenario[budget])/100+Decimal('0.01'):errors.append(total+' exceeds separate budget')
        for group in _settings(snapshot).get('shared_caps',[]):
            if sum((by_offer.get(key,Decimal(0)) for key in group['offer_ids']),Decimal(0))>number(group['capacity_t'])+TOLERANCE:
                errors.append('shared offer cap exceeded')
        if 'totals' in plan:
            for name,value in totals.items():
                if name not in plan['totals'] or abs(Decimal(plan['totals'][name])-value)>Decimal('0.01'):
                    errors.append('reported '+name+' differs')
        if 'unmet_needs' in plan:
            if plan['unmet_needs']!=unmet:errors.append('reported unmet quantities differ')
    except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
        errors.append(str(exc))
    return dict(valid=not errors,errors=errors,recomputed={'totals':{name:str(value) for name,value in totals.items()},'unmet_needs':unmet},
                tolerance_t=str(TOLERANCE),monetary_tolerance_pkr='0.01')
