"""Create fresh fictional policy revisions while preserving historical scenarios."""

from contextlib import closing
from uuid import uuid4
from core.units import number, rate, decimal_text
from services.croptrace import now
from storage.database import DEFAULT_DB, compact_json, connect, insert_exact, transaction


def fork_policy_scenario(source_id, new_id=None, *, scenario_changes=None, balance_changes=None,
                         offer_changes=None, db=DEFAULT_DB):
    scenario_changes = scenario_changes or {}
    balance_changes = balance_changes or {}
    offer_changes = offer_changes or {}
    allowed_scenario = {'fx_pkr_per_usd','fx_basis','opening_fund_minor','import_budget_minor',
                        'fx_budget_minor_usd','working_capital_minor','contribution_rate','allocation_rate','policy_settings'}
    allowed_balance = {'annual_production_t','domestic_requirement_t','protected_reserve_t','separately_accounted_losses_t'}
    allowed_offer = {'quote_pkr_per_t','procurement_pkr_per_t','other_cost_pkr_per_t','foreign_payable_usd_per_t',
                     'capacity_t','farm_floor_pkr_per_t','is_available','commercial_terms'}
    if not scenario_changes.keys() <= allowed_scenario:
        raise ValueError('Unknown scenario setting')
    if any(not change.keys() <= allowed_balance for change in balance_changes.values()):
        raise ValueError('Unknown annual balance setting')
    if any(not change.keys() <= allowed_offer for change in offer_changes.values()):
        raise ValueError('Unknown trade offer setting')
    new_id = new_id or 'POLICY_' + uuid4().hex[:12]
    with closing(connect(db)) as connection, transaction(connection):
        old = connection.execute('SELECT * FROM scenarios WHERE scenario_id=?',(source_id,)).fetchone()
        if old is None or old['data_class'] != 'SIMULATED':
            raise ValueError('Choose an existing fictional scenario')
        if old['supply_basis'] != 'national_simulation':
            raise ValueError('Policy edits require a fictional annual snapshot')
        scenario = dict(old, scenario_id=new_id, parent_scenario_id=source_id,
                        scenario_version=old['scenario_version']+1, created_at=now(), **scenario_changes)
        for key in ('contribution_rate','allocation_rate'):
            scenario[key] = decimal_text(rate(scenario[key]))
        scenario['fx_pkr_per_usd'] = decimal_text(number(scenario['fx_pkr_per_usd'],positive=True))
        balances = [dict(row, scenario_id=new_id) for row in connection.execute('SELECT * FROM annual_balances WHERE scenario_id=?',(source_id,))]
        offers = [dict(row, scenario_id=new_id) for row in connection.execute('SELECT * FROM trade_offers WHERE scenario_id=?',(source_id,))]
        if not balance_changes.keys() <= {row['crop_id'] for row in balances} or not offer_changes.keys() <= {row['offer_id'] for row in offers}:
            raise ValueError('Setting refers to a different scenario form or offer')
        for row in balances:
            row.update(balance_changes.get(row['crop_id'],{}))
        for row in offers:
            row.update(offer_changes.get(row['offer_id'],{}))
            for key in ('quote_pkr_per_t','procurement_pkr_per_t','other_cost_pkr_per_t','foreign_payable_usd_per_t','farm_floor_pkr_per_t'):
                row[key] = decimal_text(number(row[key],positive=key=='quote_pkr_per_t'))
        insert_exact(connection,'scenarios',[scenario])
        insert_exact(connection,'annual_balances',balances)
        insert_exact(connection,'trade_offers',offers)
        insert_exact(connection,'audit_events',[dict(audit_event_id='AUDIT_'+uuid4().hex,scenario_id=new_id,
            source_id=old['source_id'],entity_type='scenario',entity_id=new_id,transition='fork_policy_scenario',
            tool='fork_policy_scenario',tool_version='step03-v1',actor_role='simulated_policy_operator',
            occurred_at=now(),validation_outcome='created',details=compact_json({'parent':source_id,
            'scenario_changes':scenario_changes,'balance_changes':balance_changes,'offer_changes':offer_changes}))])
    return new_id
