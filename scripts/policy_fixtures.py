"""Build curated hypothetical policy fixtures without selecting trade quantities."""

from decimal import Decimal, ROUND_DOWN

from core.units import decimal_text, money_minor_units, number, rate

MAIZE = 'MAIZE_DRY_GRAIN'
RICE = 'RICE_MILLED'


def annual_row(scenario, crop, production, demand, reserve, *, separate_losses=0, inputs=()):
    return dict(
        scenario_id=scenario['scenario_id'], crop_id=crop,
        period_start=scenario['period_start'], period_end=scenario['period_end'],
        supply_basis=scenario['supply_basis'], opening_stock_t=0, annual_production_t=production,
        arrived_import_t=0, executed_export_t=0, separately_accounted_losses_t=separate_losses,
        domestic_requirement_t=demand, protected_reserve_t=reserve, source_id=scenario['source_id'],
        data_class='SIMULATED', source_inputs=list(inputs), unit='t/year',
    )


def policy_offer(case_id, case, crop, direction, supplier_pkr_t, period, source_id):
    exporting = direction == 'export'
    return dict(
        scenario_id=case_id, offer_id=f'{case_id}_{direction.upper()}', crop_id=crop,
        partner_label='Fictional foreign buyer' if exporting else 'Fictional foreign supplier',
        direction=direction,
        quote_pkr_per_t=str(case['export_quote_pkr_t']) if exporting else decimal_text(supplier_pkr_t),
        procurement_pkr_per_t=str(case['export_procurement_pkr_t']) if exporting else '0',
        other_cost_pkr_per_t=str(case['export_cost_pkr_t'] if exporting else case['import_non_fx_cost_pkr_t']),
        foreign_payable_usd_per_t='0' if exporting else str(case['import_supplier_usd_t']),
        capacity_t=case['export_offer_capacity_t' if exporting else 'import_offer_capacity_t'],
        farm_floor_pkr_per_t=str(case['farmer_floor_pkr_t']) if exporting else '0',
        grade='fictional_contract_grade', quote_basis='fictional_export_sale' if exporting else 'fictional_supplier_quote',
        commercial_terms={'currency': 'PKR' if exporting else 'USD', 'price_is_binding': False,
                          'other_costs_include_foreign_quote': False, 'hypothetical': True},
        is_available=1, as_of=period, source_id=source_id, data_class='SIMULATED',
    )


def realized_fixture(case, scenario, landed_per_t, export_offer, import_offer):
    export_t = number(case['run_export_t'], 'export tonnes')
    ordered_t = number(case['run_order_t'], 'ordered tonnes')
    arrived_t = number(case['run_arrived_t'], 'arrived tonnes')
    delivered_kg = number(case['run_delivered_t'], 'delivered tonnes') * 1000
    arrived_kg = arrived_t * 1000
    export_quote = number(export_offer['quote_pkr_per_t'], positive=True)
    procurement = number(export_offer['procurement_pkr_per_t'])
    export_cost = number(export_offer['other_cost_pkr_per_t'])
    gross = export_t * export_quote
    profit = gross - export_t * (procurement + export_cost)
    contribution = max(Decimal(0), profit) * rate(case['contribution_rate'])
    collection_status = case['contribution_collection']
    if collection_status not in {'collected', 'pending'}:
        raise ValueError('unsupported fictional collection status')
    collected = contribution if collection_status == 'collected' else Decimal(0)
    allocated = money_minor_units(collected * rate(case['allocation_rate']))
    spendable = scenario['opening_fund_minor'] + allocated
    support = Decimal(0)
    if arrived_kg:
        support = min(number(case['support_cap_pkr_kg']), landed_per_t / 1000,
                      Decimal(spendable) / 100 / arrived_kg)
        support = support.quantize(Decimal('0.000001'), rounding=ROUND_DOWN)
    committed = money_minor_units(support * arrived_kg)
    paid = money_minor_units(support * delivered_kg)
    funds_remaining = spendable - paid
    outstanding = committed - paid
    shipment_cost = ordered_t * landed_per_t
    fx_cost = ordered_t * number(import_offer['foreign_payable_usd_per_t'])
    maize_balance = (number(case['maize_production_t']) - number(case['maize_separate_losses_t'])
                     - number(case['maize_domestic_t']) - number(case['maize_reserve_t']))
    rice_balance = number(case['rice_production_t']) - number(case['rice_domestic_t']) - number(case['rice_reserve_t'])
    post_trade = {MAIZE: maize_balance - export_t, RICE: rice_balance + arrived_t}
    return dict(
        data_class='SIMULATED', scope=scenario['scenario_id'],
        exported_t=decimal_text(export_t), import_ordered_t=decimal_text(ordered_t),
        import_arrived_t=decimal_text(arrived_t), delivered_kg=decimal_text(delivered_kg),
        export_gross_minor=money_minor_units(gross), farmer_procurement_minor=money_minor_units(export_t * procurement),
        export_expenses_minor=money_minor_units(export_t * export_cost), commercial_profit_pkr=decimal_text(profit),
        projected_contribution_minor=money_minor_units(contribution),
        collected_contribution_minor=money_minor_units(collected),
        uncollected_contribution_minor=money_minor_units(contribution) - money_minor_units(collected),
        retained_exporter_profit_pkr=decimal_text(profit - contribution), allocated_fund_receipt_minor=allocated,
        unallocated_collected_minor=money_minor_units(collected) - allocated,
        order_financed_minor=money_minor_units(shipment_cost), order_fx_minor_usd=money_minor_units(fx_cost),
        landed_pkr_per_kg=decimal_text(landed_per_t / 1000), subsidy_pkr_per_kg=decimal_text(support),
        effective_landed_pkr_per_kg=decimal_text(landed_per_t / 1000 - support),
        committed_minor=committed, paid_minor=paid, outstanding_minor=outstanding,
        cash_minor=funds_remaining, available_to_commit_minor=funds_remaining - outstanding,
        collection_status=collection_status,
        pretrade_balance_t_by_form={MAIZE: decimal_text(maize_balance), RICE: decimal_text(rice_balance)},
        remaining_protected_shortfall_t_by_form={
            crop: decimal_text(max(Decimal(0), -balance)) for crop, balance in post_trade.items()
        },
    )


def fictional_event_sequence(case_id, timestamp, source_id, values):
    export_t = number(values['exported_t'])
    order_t = number(values['import_ordered_t'])
    arrivals = number(values['import_arrived_t'])
    delivered_kg = number(values['delivered_kg'])
    items = []
    if export_t or order_t:
        items.append(('simulated_approval', 'recorded', {'scope': 'curated fixture inputs'}))
    if export_t:
        items.append(('export_execution', 'recorded', {'tonnes': values['exported_t']}))
        if values['projected_contribution_minor']:
            items.append(('contribution_collection', values['collection_status'],
                          {'projected_minor': values['projected_contribution_minor'],
                           'collected_minor': values['collected_contribution_minor']}))
        if values['allocated_fund_receipt_minor']:
            items.append(('public_allocation_receipt', 'collected', {'amount_minor': values['allocated_fund_receipt_minor']}))
    if order_t:
        items.append(('import_order', 'recorded', {'tonnes': values['import_ordered_t']}))
        items.append(('import_payment', 'paid', {'independent_financing_minor': values['order_financed_minor']}))
    if arrivals:
        items.append(('import_arrival', 'recorded', {'tonnes': values['import_arrived_t']}))
    if values['committed_minor']:
        items.append(('subsidy_commitment', 'active', {'amount_minor': values['committed_minor']}))
    if delivered_kg:
        items.append(('distribution_delivery', 'recorded', {'kg': values['delivered_kg']}))
    if values['paid_minor']:
        items.append(('subsidy_payment', 'paid', {'amount_minor': values['paid_minor']}))
    return [dict(event_id=f'{case_id}_EVENT_{index:02d}', kind=kind, status=status, payload=payload,
                 source_id=source_id, data_class='SIMULATED', scope=case_id, occurred_at=timestamp)
            for index, (kind, status, payload) in enumerate(items, start=1)]


def create_policy_cases(config, source_id):
    cases = []
    for case_id, variation in sorted(config['cases'].items()):
        case = dict(config['baseline'], **variation['changes'])
        start = config['period_start']
        timestamp = config['simulated_timestamp']
        scenario = dict(
            scenario_id=case_id, scenario_version=1, parent_scenario_id=None, label=variation['label'],
            period_start=start, period_end=config['period_end'], supply_basis='national_simulation',
            coverage='Fictional national-style snapshot, maize and milled rice only',
            fx_pkr_per_usd=decimal_text(number(case['fx_pkr_usd'], positive=True)), fx_basis=f'{case_id} hypothetical FX',
            opening_fund_minor=money_minor_units(case['opening_fund_pkr']),
            import_budget_minor=money_minor_units(case['independent_import_financing_pkr']),
            fx_budget_minor_usd=money_minor_units(case['fx_budget_usd']),
            working_capital_minor=money_minor_units(case['export_working_capital_pkr']),
            contribution_rate=decimal_text(rate(case['contribution_rate'])),
            allocation_rate=decimal_text(rate(case['allocation_rate'])),
            policy_settings={'support_cap_pkr_kg': case['support_cap_pkr_kg'], 'hypothetical': True},
            source_id=source_id, data_class='SIMULATED', created_at=timestamp,
        )
        balances = [annual_row(scenario, MAIZE, case['maize_production_t'], case['maize_domestic_t'],
                               case['maize_reserve_t'], separate_losses=case['maize_separate_losses_t']),
                    annual_row(scenario, RICE, case['rice_production_t'], case['rice_domestic_t'],
                               case['rice_reserve_t'])]
        supplier_pkr_t = number(case['import_supplier_usd_t']) * number(case['fx_pkr_usd'], positive=True)
        landed_per_t = supplier_pkr_t + number(case['import_non_fx_cost_pkr_t'])
        export_offer = policy_offer(case_id, case, MAIZE, 'export', supplier_pkr_t, start, source_id)
        import_offer = policy_offer(case_id, case, RICE, 'import', supplier_pkr_t, start, source_id)
        realized = realized_fixture(case, scenario, landed_per_t, export_offer, import_offer)
        events = fictional_event_sequence(case_id, timestamp, source_id, realized)
        cases.append(dict(scenario=scenario, annual_balances=balances, offers=[export_offer, import_offer],
                          curated_realization=realized, illustrative_events=events,
                          comparison_baselines=config['comparison_baselines']))
    return cases
