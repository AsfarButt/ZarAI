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

st.set_page_config(page_title='FasalHaq AgriBalance',layout='wide')
st.title('AgriBalance · فرضی حکومتی منصوبہ بندی')
st.warning('SIMULATED POLICY · Fictional trade, receipts and distribution')
initialize()


def show(result):
    if result.status == 'ok':
        st.success('Completed in simulation')
        return result.data
    st.warning(' · '.join(result.errors or result.warnings or (str(result.status),)))
    return None


with closing(connect(readonly=True)) as connection:
    scenarios = [row[0] for row in connection.execute("SELECT scenario_id FROM scenarios WHERE data_class='SIMULATED' AND supply_basis='national_simulation'")]
desired = st.session_state.get('desired_scenario','P01')
scenario = st.selectbox('Scenario',scenarios,index=scenarios.index(desired) if desired in scenarios else 0)
snapshot = load_snapshot(scenario)
st.caption('Annual basis · ' + snapshot['scenario']['supply_basis'] + ' · ' + snapshot['scenario']['period_start'] + ' to ' + snapshot['scenario']['period_end'])
st.dataframe(aggregate_crop_balance(snapshot))

with st.expander('Revise fictional inputs into a new isolated scenario'):
    budget = st.number_input('Independent import financing PKR',min_value=0,value=int(snapshot['scenario']['import_budget_minor'])//100)
    fx_budget = st.number_input('Separate FX budget USD',min_value=0,value=int(snapshot['scenario']['fx_budget_minor_usd'])//100)
    contribution = st.number_input('Hypothetical contribution rate',min_value=0.0,max_value=1.0,value=float(snapshot['scenario']['contribution_rate']))
    allocation = st.number_input('Public receipt allocation rate',min_value=0.0,max_value=1.0,value=float(snapshot['scenario']['allocation_rate']))
    crop = st.selectbox('Commodity form to revise',[row['crop_id'] for row in snapshot['balances']])
    current = next(row for row in snapshot['balances'] if row['crop_id']==crop)
    demand = st.number_input('Annual domestic requirement tonnes',min_value=0.0,value=float(current['domestic_requirement_t']))
    reserve = st.number_input('Protected reserve tonnes',min_value=0.0,value=float(current['protected_reserve_t']))
    loss = st.number_input('Separately accounted harvest loss tonnes',min_value=0.0,value=float(current['separately_accounted_losses_t']))
    offers = snapshot['offers']
    offer_id = st.selectbox('Offer to revise',[row['offer_id'] for row in offers])
    offer = next(row for row in offers if row['offer_id']==offer_id)
    quote = st.number_input('Quote PKR per tonne',min_value=0.01,value=float(offer['quote_pkr_per_t']))
    expense = st.number_input('Other nonoverlapping costs PKR per tonne',min_value=0.0,value=float(offer['other_cost_pkr_per_t']))
    cap = st.number_input('Offer capacity tonnes',min_value=0.0,value=float(offer['capacity_t']))
    floor = st.number_input('Procurement floor PKR per tonne',min_value=0.0,value=float(offer['farm_floor_pkr_per_t']))
    allowed = st.checkbox('Offer available',bool(offer['is_available']))
    if st.button('Create revised scenario'):
        try:
            new_id=fork_policy_scenario(scenario,scenario_changes={'import_budget_minor':budget*100,
                'fx_budget_minor_usd':fx_budget*100,'contribution_rate':str(contribution),'allocation_rate':str(allocation)},
                balance_changes={crop:{'domestic_requirement_t':demand,'protected_reserve_t':reserve,'separately_accounted_losses_t':loss}},
                offer_changes={offer_id:{'quote_pkr_per_t':str(quote),'other_cost_pkr_per_t':str(expense),
                                         'capacity_t':cap,'farm_floor_pkr_per_t':str(floor),'is_available':int(allowed)}})
            st.session_state.desired_scenario=new_id
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

if st.button('Solve and independently validate trade plan'):
    result=create_plan(scenario)
    data=show(result)
    if data:
        st.session_state.policy_plan=data
        st.session_state.policy_plan_scenario=scenario
if st.session_state.get('policy_plan_scenario')==scenario:
    data=st.session_state.policy_plan
    st.json(data)
    plan_id=data['plan_id']
    approved=st.checkbox('Confirm simulated plan approval',key='approve_'+plan_id)
    if st.button('Approve simulated plan'):
        show(approve_simulated_plan(plan_id,'APPROVE_'+plan_id,confirmed=approved))
    with st.expander('Record each confirmed trade transition'):
        chosen_offer=st.selectbox('Approved offer',[row['offer_id'] for row in snapshot['offers']])
        event_type=st.selectbox('Transition',['export_executed','contribution_collected','import_ordered','import_paid','import_arrived'])
        tonnes=st.number_input('Actual transition tonnes',min_value=0.0,value=0.0)
        parent=st.text_input('Parent event ID for collection, payment or arrival')
        event_id=st.text_input('Unique trade event ID','EVENT_'+uuid4().hex[:10],key='trade_event_id')
        confirmed=st.checkbox('Confirm this simulated transition',key='trade_'+input_digest([plan_id,chosen_offer,event_type,tonnes,parent,event_id]))
        if st.button('Record transition'):
            show(record_trade_event(plan_id,chosen_offer,event_type,str(tonnes),event_id,
                                    confirmed=confirmed,parent_event_id=parent or None))
    close_confirmed=st.checkbox('Confirm closure of settled plan',key='close_'+plan_id)
    if st.button('Close settled plan and release unused trade authority'):
        show(cancel_plan(plan_id,'CLOSE_'+plan_id,confirmed=close_confirmed))

st.subheader('Collected cash and import distribution')
fund=get_fund_balance(scenario)
if fund.data:
    st.json(fund.data)
stock=reconcile_distribution(scenario)
if stock.data:
    st.json(stock.data)
with closing(connect(readonly=True)) as connection:
    arrivals=[dict(row) for row in connection.execute("SELECT * FROM trade_events WHERE scenario_id=? AND event_type='import_arrived'",(scenario,))]
if arrivals:
    with st.expander('Reserve arrived mass and collected funds'):
        arrival_id=st.selectbox('Confirmed arrival',[row['event_id'] for row in arrivals])
        arrival=next(row for row in arrivals if row['event_id']==arrival_id)
        allocation_id=st.text_input('Unique allocation ID','ALLOC_'+uuid4().hex[:10],key='allocation_id')
        kg=st.number_input('Allocate arrived kg',min_value=0.0,value=0.0)
        support=st.number_input('Subsidy PKR per kg',min_value=0.0,value=4.8)
        channel=st.text_input('Fictional channel','cooperative_demo')
        district=st.text_input('Broad distribution district','DEMO_PUNJAB')
        confirmed=st.checkbox('Confirm stock and budget reservation',key='alloc_'+input_digest([allocation_id,arrival_id,kg,support,channel,district]))
        if st.button('Reserve subsidy'):
            show(confirm_subsidy_allocation(scenario,arrival['plan_id'],arrival_id,allocation_id,str(kg),str(support),channel,district,confirmed=confirmed))
with st.expander('Partial delivery and cancellation'):
    identifier=st.text_input('Existing allocation ID')
    delivery_id=st.text_input('Unique delivery or cancellation ID','DELIVERY_'+uuid4().hex[:10],key='delivery_id')
    delivery_kg=st.number_input('Delivered kg',min_value=0.0,value=0.0)
    confirmed=st.checkbox('Confirm delivery or release',key='delivery_'+input_digest([scenario,identifier,delivery_id,delivery_kg]))
    if st.button('Deliver and pay proportional subsidy'):
        show(record_distribution(scenario,identifier,delivery_id,str(delivery_kg),confirmed=confirmed))
    if st.button('Cancel undelivered reservation'):
        show(cancel_allocation(scenario,identifier,delivery_id,confirmed=confirmed))
if st.button('Build reconciled local policy report'):
    report=show(export_policy_report(scenario))
    if report:
        st.download_button('Download CSV',report['csv'],'policy.csv','text/csv')
        st.download_button('Print HTML',report['html'],'policy.html','text/html')
