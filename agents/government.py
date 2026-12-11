"""Bounded government tools with explicit confirmation for every simulated write."""

from services.valuation import input_digest
from decimal import Decimal
from core.contracts import Status, ToolResult


class TradeAgent:
    def __init__(self):
        self.trace = []

    def propose(self, scenario_id, *, db):
        from services.government_balance import load_snapshot,aggregate_crop_balance,normalized_offers
        from services.trade_execution import create_plan
        try:
            snapshot=load_snapshot(scenario_id,db=db)
            offers,excluded=normalized_offers(snapshot)
            self.trace.append({'tool':'observe_policy_inputs','scenario_id':scenario_id,
                'scenario_version':snapshot['scenario']['scenario_version'],'balances':aggregate_crop_balance(snapshot),
                'eligible_offer_ids':[row['offer_id'] for row in offers],'excluded':excluded})
        except (ValueError,KeyError) as exc:
            result=ToolResult(Status.NEEDS_INPUT,'step03-v1',errors=(str(exc),))
            self.trace.append({'tool':'observe_policy_inputs','status':'needs_input','errors':list(result.errors)})
            self.trace=self.trace[-12:]
            return result
        result = create_plan(scenario_id, db=db)
        self.trace.append({'tool':'create_plan','scenario_id':scenario_id,'status':str(result.status),'data':result.data,
                           'errors':list(result.errors)})
        self.trace = self.trace[-12:]
        return result

    def execute(self, plan_id, offer_id, event_type, quantity_t, event_id, *, confirmed=False, parent_event_id=None, db):
        from services.trade_execution import record_trade_event
        result=record_trade_event(plan_id,offer_id,event_type,quantity_t,event_id,
                                  confirmed=confirmed,parent_event_id=parent_event_id,db=db)
        self.trace.append({'tool':'record_trade_event','plan_id':plan_id,'event_type':event_type,
                           'status':str(result.status),'errors':list(result.errors)})
        self.trace=self.trace[-12:]
        return result

    def approve(self, plan_id, event_id, *, confirmed=False, db):
        from services.trade_execution import approve_simulated_plan
        result = approve_simulated_plan(plan_id,event_id,confirmed=confirmed,db=db)
        self.trace.append({'tool':'approve_simulated_plan','status':str(result.status),'errors':list(result.errors)})
        self.trace = self.trace[-12:]
        return result


class StabilizationAgent:
    def __init__(self):
        self.trace = []

    def observe(self, scenario_id, *, db):
        from services.trade_execution import get_fund_balance
        from services.distribution import reconcile_distribution
        fund = get_fund_balance(scenario_id,db=db)
        stock = reconcile_distribution(scenario_id,db=db)
        self.trace = [{'tool':'get_fund_balance','status':str(fund.status),'data':fund.data},
                      {'tool':'reconcile_distribution','status':str(stock.status),'data':stock.data}]
        return {'fund':fund,'distribution':stock}

    def confirm_allocation(self, payload, confirmed_digest, *, db):
        from services.distribution import confirm_subsidy_allocation
        if input_digest(payload) != confirmed_digest:
            return ToolResult(Status.BLOCKED,'step03-v1',errors=('Allocation changed. Confirm the new quantities and rate.',))
        result = confirm_subsidy_allocation(**payload,confirmed=True,db=db)
        self.trace.append({'tool':'confirm_subsidy_allocation','status':str(result.status),'data':result.data})
        self.trace = self.trace[-12:]
        return result

    def propose(self, scenario_id, eligible_lots, *, db):
        from services.subsidy import allocate_subsidy
        observed=self.observe(scenario_id,db=db)
        fund,stock=observed['fund'],observed['distribution']
        if fund.status!=Status.OK or stock.status!=Status.OK:
            return ToolResult(Status.BLOCKED,'step03-v1',errors=tuple(fund.errors)+tuple(stock.errors))
        arrivals={row['arrival_event_id']:row for row in stock.data['arrivals']}
        try:
            for lot in eligible_lots:
                from core.units import number
                arrival=arrivals.get(lot['lot_id'])
                if arrival is None or number(lot['quantity_kg'])>number(arrival['unallocated_kg']):
                    raise ValueError('Proposal must name arrived, unallocated lot mass')
            proposal=allocate_subsidy(eligible_lots,str(Decimal(fund.data['available_minor'])/100))
            self.trace.append({'tool':'allocate_subsidy','status':'ok','data':proposal})
            return ToolResult(Status.OK,'step03-v1',data=proposal)
        except (ValueError,KeyError) as exc:
            return ToolResult(Status.NEEDS_INPUT,'step03-v1',errors=(str(exc),))
