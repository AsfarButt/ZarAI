"""Minimal AgriBalance policy interface over the shared government services."""

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contextlib import closing
from uuid import uuid4
from decimal import Decimal
import json
import streamlit as st

from storage.database import DEFAULT_DB, connect, initialize
from services.government_balance import load_snapshot, aggregate_crop_balance
from services.trade_execution import create_plan, approve_simulated_plan, record_trade_event, get_fund_balance, cancel_plan
from services.distribution import (confirm_subsidy_allocation, record_distribution,
                                    cancel_allocation, reconcile_distribution)
from services.policy_scenarios import fork_policy_scenario
from services.policy_reports import export_policy_report
from services.valuation import input_digest
from core.branding import PRODUCT_NAME
from ui.theme import apply_theme, help_text, field_help
from agents.government import TradeAgent, StabilizationAgent
from services.croptrace import aggregate_inventory

if not st.session_state.get('_zarai_unified'):
    st.set_page_config(page_title=PRODUCT_NAME+' AgriBalance',layout='wide')
    apply_theme()
st.title(PRODUCT_NAME+' · AgriBalance · فرضی حکومتی منصوبہ بندی')
st.warning('SIMULATED POLICY · Fictional trade, receipts and distribution')
initialize()
if '_government_trade_agent' not in st.session_state:
    st.session_state._government_trade_agent=TradeAgent()
    st.session_state._government_stabilization_agent=StabilizationAgent()
trade_agent=st.session_state._government_trade_agent
stabilization_agent=st.session_state._government_stabilization_agent
master=st.session_state.get('_master')


def show(result):
    if result.status == 'ok':
        st.success('Completed in simulation')
        return result.data
    st.warning(' · '.join(result.errors or result.warnings or (str(result.status),)))
    return None


with closing(connect(readonly=True)) as connection:
    scenarios = [row[0] for row in connection.execute("SELECT scenario_id FROM scenarios WHERE data_class='SIMULATED' AND supply_basis='national_simulation'")]
    cohorts = [row[0] for row in connection.execute("SELECT scenario_id FROM scenarios WHERE supply_basis='registered_cohort'")]
with st.expander('Shared farmer registry · رجسٹرڈ فصل اور موجودہ ذخیرہ'):
    if cohorts:
        cohort=st.selectbox('Registered cohort (not national production)',cohorts,key='government_cohort', help=help_text('Registered cohort (not national production)'))
        inventory=aggregate_inventory(cohort)
        if inventory.data:
            st.caption('Shared database · Registered cohort only · domestic sales transfer ownership, not production')
            st.dataframe(inventory.data['rows'])
            st.json({key:value for key,value in inventory.data.items() if key!='rows'})
    else:
        st.info('No registered cohort is available.')
desired = st.session_state.get('desired_scenario','P01')
scenario = st.selectbox('Scenario',scenarios,index=scenarios.index(desired) if desired in scenarios else 0, help=help_text('Scenario'))
if st.session_state.get('_government_current_scenario')!=scenario:
    for key in list(st.session_state):
        if key in {'policy_plan','policy_plan_scenario'} or key.startswith(('approve_','trade_','alloc_','delivery_','close_')):
            st.session_state.pop(key,None)
    st.session_state._government_current_scenario=scenario
snapshot = load_snapshot(scenario)
if master:
    master.begin({'portal':'government','scenario_id':scenario,'scenario_version':snapshot['scenario']['scenario_version']})
st.caption('Annual basis · ' + snapshot['scenario']['supply_basis'] + ' · ' + snapshot['scenario']['period_start'] + ' to ' + snapshot['scenario']['period_end'])
st.caption('Scenario '+scenario+' · version '+str(snapshot['scenario']['scenario_version'])+' · '+snapshot['scenario']['coverage'])
st.caption('No verified official national annual balance is supplied. National scenarios below are fictional; the registry above is a separate cohort view.')
st.dataframe(aggregate_crop_balance(snapshot))

with st.expander('Revise fictional inputs into a new isolated scenario'):
    field_help('Independent import financing PKR')
    budget = st.number_input('Independent import financing PKR',min_value=0,value=int(snapshot['scenario']['import_budget_minor'])//100, help=help_text('Independent import financing PKR'))
    fx_budget = st.number_input('Separate FX budget USD',min_value=0,value=int(snapshot['scenario']['fx_budget_minor_usd'])//100, help=help_text('Separate FX budget USD'))
    fx=st.number_input('Fictional FX PKR per USD',min_value=0.01,value=float(snapshot['scenario']['fx_pkr_per_usd']), help=help_text('Fictional FX PKR per USD'))
    field_help('Hypothetical contribution rate')
    contribution = st.number_input('Hypothetical contribution rate',min_value=0.0,max_value=1.0,value=float(snapshot['scenario']['contribution_rate']), help=help_text('Hypothetical contribution rate'))
    allocation = st.number_input('Public receipt allocation rate',min_value=0.0,max_value=1.0,value=float(snapshot['scenario']['allocation_rate']), help=help_text('Public receipt allocation rate'))
    crop = st.selectbox('Commodity form to revise',[row['crop_id'] for row in snapshot['balances']], help=help_text('Commodity form to revise'))
    current = next(row for row in snapshot['balances'] if row['crop_id']==crop)
    production=st.number_input('Annual fictional production tonnes',min_value=0.0,value=float(current['annual_production_t']), help=help_text('Annual fictional production tonnes'))
    demand = st.number_input('Annual domestic requirement tonnes',min_value=0.0,value=float(current['domestic_requirement_t']), help=help_text('Annual domestic requirement tonnes'))
    field_help('Protected reserve tonnes')
    reserve = st.number_input('Protected reserve tonnes',min_value=0.0,value=float(current['protected_reserve_t']), help=help_text('Protected reserve tonnes'))
    loss = st.number_input('Separately accounted harvest loss tonnes',min_value=0.0,value=float(current['separately_accounted_losses_t']), help=help_text('Separately accounted harvest loss tonnes'))
    offers = snapshot['offers']
    offer_id = st.selectbox('Offer to revise',[row['offer_id'] for row in offers], help=help_text('Offer to revise'))
    offer = next(row for row in offers if row['offer_id']==offer_id)
    quote = st.number_input('Quote PKR per tonne',min_value=0.01,value=float(offer['quote_pkr_per_t']), help=help_text('Quote PKR per tonne'))
    foreign=st.number_input('Foreign payable USD per tonne',min_value=0.0,value=float(offer['foreign_payable_usd_per_t']), help=help_text('Foreign payable USD per tonne'))
    st.caption('Import quote must equal foreign USD quote × declared FX. Inconsistent offers are excluded by validation.')
    expense = st.number_input('Other nonoverlapping costs PKR per tonne',min_value=0.0,value=float(offer['other_cost_pkr_per_t']), help=help_text('Other nonoverlapping costs PKR per tonne'))
    cap = st.number_input('Offer capacity tonnes',min_value=0.0,value=float(offer['capacity_t']), help=help_text('Offer capacity tonnes'))
    floor = st.number_input('Procurement floor PKR per tonne',min_value=0.0,value=float(offer['farm_floor_pkr_per_t']), help=help_text('Procurement floor PKR per tonne'))
    allowed = st.checkbox('Offer available',bool(offer['is_available']), help=help_text('Offer available'))
    if st.button('Create revised scenario'):
        try:
            new_id=fork_policy_scenario(scenario,scenario_changes={'import_budget_minor':budget*100,
                'fx_budget_minor_usd':fx_budget*100,'fx_pkr_per_usd':str(fx),'contribution_rate':str(contribution),'allocation_rate':str(allocation)},
                balance_changes={crop:{'annual_production_t':production,'domestic_requirement_t':demand,'protected_reserve_t':reserve,'separately_accounted_losses_t':loss}},
                offer_changes={offer_id:{'quote_pkr_per_t':str(quote),'other_cost_pkr_per_t':str(expense),
                    'foreign_payable_usd_per_t':str(foreign),'capacity_t':cap,'farm_floor_pkr_per_t':str(floor),'is_available':int(allowed)}})
            st.session_state.desired_scenario=new_id
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

if st.button('Solve and independently validate trade plan'):
    result=master.dispatch('trade','propose',{'scenario_id':scenario},db=DEFAULT_DB) if master else trade_agent.propose(scenario,db=DEFAULT_DB)
    data=show(result)
    if data:
        st.session_state.policy_plan=data
        st.session_state.policy_plan_scenario=scenario
with closing(connect(readonly=True)) as connection:
    saved_plans=[dict(row) for row in connection.execute('SELECT * FROM policy_plans WHERE scenario_id=? ORDER BY created_at DESC',(scenario,))]
if saved_plans:
    with st.expander('Restore persisted plan after restart'):
        selected=st.selectbox('Saved plan',[row['plan_id'] for row in saved_plans], help=help_text('Saved plan'))
        if st.button('Load saved plan'):
            saved=next(row for row in saved_plans if row['plan_id']==selected)
            st.session_state.policy_plan={'plan_id':selected,'scenario_id':scenario,'state':saved['state'],
                'plan':json.loads(saved['plan_output']),'validation':json.loads(saved['validation'])}
            st.session_state.policy_plan_scenario=scenario
            st.rerun()
if st.session_state.get('policy_plan_scenario')==scenario:
    data=st.session_state.policy_plan
    st.json(data)
    plan_id=data['plan_id']
    approved=st.checkbox('Confirm simulated plan approval',key='approve_'+plan_id, help=help_text('Confirm simulated plan approval'))
    if st.button('Approve simulated plan'):
        args={'plan_id':plan_id,'event_id':'APPROVE_'+plan_id}
        show(master.dispatch('trade','approve',args,confirmed_digest=input_digest(args) if approved else None,db=DEFAULT_DB)
             if master else trade_agent.approve(plan_id,args['event_id'],confirmed=approved,db=DEFAULT_DB))
    with st.expander('Record each confirmed trade transition'):
        chosen_offer=st.selectbox('Approved offer',[row['offer_id'] for row in snapshot['offers']], help=help_text('Approved offer'))
        event_type=st.selectbox('Transition',['export_executed','contribution_collected','import_ordered','import_paid','import_arrived'], help=help_text('Transition'))
        tonnes=st.number_input('Actual transition tonnes',min_value=0.0,value=0.0, help=help_text('Actual transition tonnes'))
        parent=st.text_input('Parent event ID for collection, payment or arrival', help=help_text('Parent event ID for collection, payment or arrival'))
        event_id=st.text_input('Unique trade event ID','EVENT_'+uuid4().hex[:10],key='trade_event_id', help=help_text('Unique trade event ID'))
        confirmed=st.checkbox('Confirm this simulated transition',key='trade_'+input_digest([plan_id,chosen_offer,event_type,tonnes,parent,event_id]), help=help_text('Confirm this simulated transition'))
        if st.button('Record transition'):
            args=dict(plan_id=plan_id,offer_id=chosen_offer,event_type=event_type,quantity_t=str(tonnes),
                event_id=event_id,parent_event_id=parent or None)
            show(master.dispatch('trade','event',args,confirmed_digest=input_digest(args) if confirmed else None,db=DEFAULT_DB)
                 if master else trade_agent.execute(**args,confirmed=confirmed,db=DEFAULT_DB))
    close_confirmed=st.checkbox('Confirm closure of settled plan',key='close_'+plan_id, help=help_text('Confirm closure of settled plan'))
    if st.button('Close settled plan and release unused trade authority'):
        show(cancel_plan(plan_id,'CLOSE_'+plan_id,confirmed=close_confirmed))

st.subheader('Collected cash and import distribution')
observation={'fund':master.dispatch('stabilization','fund',{'scenario_id':scenario},db=DEFAULT_DB),
    'distribution':master.dispatch('stabilization','reconcile',{'scenario_id':scenario},db=DEFAULT_DB)} if master else stabilization_agent.observe(scenario,db=DEFAULT_DB)
fund=observation['fund']
if fund.data:
    st.json(fund.data)
stock=observation['distribution']
if stock.data:
    st.json(stock.data)
with closing(connect(readonly=True)) as connection:
    arrivals=[dict(row) for row in connection.execute("SELECT * FROM trade_events WHERE scenario_id=? AND event_type='import_arrived'",(scenario,))]
if arrivals:
    with st.expander('Reserve arrived mass and collected funds'):
        arrival_id=st.selectbox('Confirmed arrival',[row['event_id'] for row in arrivals], help=help_text('Confirmed arrival'))
        arrival=next(row for row in arrivals if row['event_id']==arrival_id)
        allocation_id=st.text_input('Unique allocation ID','ALLOC_'+uuid4().hex[:10],key='allocation_id', help=help_text('Unique allocation ID'))
        kg=st.number_input('Allocate arrived kg',min_value=0.0,value=0.0, help=help_text('Allocate arrived kg'))
        support=st.number_input('Subsidy PKR per kg',min_value=0.0,value=4.8, help=help_text('Subsidy PKR per kg'))
        channel=st.text_input('Fictional channel','cooperative_demo', help=help_text('Fictional channel'))
        district=st.text_input('Broad distribution district','DEMO_PUNJAB', help=help_text('Broad distribution district'))
        confirmed=st.checkbox('Confirm stock and budget reservation',key='alloc_'+input_digest([allocation_id,arrival_id,kg,support,channel,district]), help=help_text('Confirm stock and budget reservation'))
        if st.button('Reserve subsidy'):
            payload=dict(scenario_id=scenario,plan_id=arrival['plan_id'],arrival_event_id=arrival_id,
                allocation_id=allocation_id,quantity_kg=str(kg),subsidy_pkr_per_kg=str(support),channel=channel,district_id=district)
            show(master.dispatch('stabilization','allocate',payload,confirmed_digest=input_digest(payload) if confirmed else None,db=DEFAULT_DB)
                 if master else stabilization_agent.confirm_allocation(payload,input_digest(payload) if confirmed else None,db=DEFAULT_DB))
with st.expander('Partial delivery and cancellation'):
    identifier=st.text_input('Existing allocation ID', help=help_text('Existing allocation ID'))
    delivery_id=st.text_input('Unique delivery or cancellation ID','DELIVERY_'+uuid4().hex[:10],key='delivery_id', help=help_text('Unique delivery or cancellation ID'))
    delivery_kg=st.number_input('Delivered kg',min_value=0.0,value=0.0, help=help_text('Delivered kg'))
    confirmed=st.checkbox('Confirm delivery or release',key='delivery_'+input_digest([scenario,identifier,delivery_id,delivery_kg]), help=help_text('Confirm delivery or release'))
    if st.button('Deliver and pay proportional subsidy'):
        args=dict(scenario_id=scenario,allocation_id=identifier,event_id=delivery_id,quantity_kg=str(delivery_kg))
        show(master.dispatch('stabilization','deliver',args,confirmed_digest=input_digest(args) if confirmed else None,db=DEFAULT_DB)
             if master else record_distribution(**args,confirmed=confirmed))
    if st.button('Cancel undelivered reservation'):
        args=dict(scenario_id=scenario,allocation_id=identifier,event_id=delivery_id)
        show(master.dispatch('stabilization','cancel',args,confirmed_digest=input_digest(args) if confirmed else None,db=DEFAULT_DB)
             if master else cancel_allocation(**args,confirmed=confirmed))
if st.button('Build reconciled local policy report'):
    report=show(master.dispatch('stabilization','report',{'scenario_id':scenario},db=DEFAULT_DB) if master else export_policy_report(scenario))
    if report:
        st.download_button('Download CSV',report['csv'],'ZarAI_policy.csv','text/csv')
        st.download_button('Print HTML',report['html'],'ZarAI_policy.html','text/html')
with st.expander('Actual tool evidence · bounded state-based agents'):
    st.json({'trade':trade_agent.trace,'stabilization':stabilization_agent.trace})
