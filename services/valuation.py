"""Comparable net proceeds with exact arithmetic and independent validation."""

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
import hashlib
import json

from core.catalog import load_forms
from core.contracts import Status, ToolResult
from core.units import number, rate


@dataclass(frozen=True)
class Offer:
    offer_id: str
    crop_id: str
    grade: str
    quantity_kg: str
    price_pkr_per_kg: str
    as_of: str
    basis: str
    source_id: str
    data_class: str
    transport_pkr: str | None
    other_pkr: str | None
    commission_rate: str | None
    quality_deduction_pkr: str | None
    loading_pkr: str | None = '0'
    storage_pkr: str | None = '0'
    financing_pkr: str | None = '0'
    transport_available: bool = True
    payment_delay_days: int = 0
    accessible: bool = True


def input_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def compare_sale_options(offers, as_of, *, maximum_payment_delay_days=0, provisional=False):
    raw = {'offers': [asdict(item) for item in offers], 'as_of': as_of,
           'maximum_payment_delay_days': maximum_payment_delay_days, 'provisional': provisional}
    version = input_digest(raw)
    try:
        today = date.fromisoformat(as_of)
        if not offers:
            raise ValueError('at least one confirmed quote is required')
        if len({offer.offer_id for offer in offers}) != len(offers):
            raise ValueError('offer IDs must be unique')
        local = offers[0]
        if local.crop_id not in load_forms() or not local.grade or local.grade == 'UNKNOWN':
            raise ValueError('confirm commodity form and grade')
        quantity = number(local.quantity_kg, 'comparable kg', positive=True)
        results = []
        for offer in offers:
            rejected = []
            if offer.crop_id != local.crop_id or offer.grade != local.grade:
                rejected.append('commodity form or grade differs')
            if number(offer.quantity_kg, positive=True) != quantity:
                rejected.append('accepted quantity differs')
            if date.fromisoformat(offer.as_of) != today:
                rejected.append('confirm a current dated quote')
            if offer.basis not in {'farm_gate_offer', 'wholesale_offer', 'fictional_farm_gate', 'fictional_wholesale'}:
                rejected.append('quote basis is unsuitable for an actionable sale')
            if not offer.transport_available or not offer.accessible:
                rejected.append('transport or market access unavailable')
            if not isinstance(offer.payment_delay_days, int) or offer.payment_delay_days < 0:
                raise ValueError('payment delay must be nonnegative whole days')
            if offer.payment_delay_days > maximum_payment_delay_days:
                rejected.append('payment timing is infeasible')
            if offer.data_class not in {'REAL', 'SIMULATED', 'USER_REPORTED', 'ESTIMATED'} or not offer.source_id:
                raise ValueError('quote provenance is required')
            costs = (offer.transport_pkr, offer.other_pkr, offer.commission_rate,
                     offer.quality_deduction_pkr, offer.loading_pkr, offer.storage_pkr, offer.financing_pkr)
            if any(value is None for value in costs):
                return ToolResult(Status.NEEDS_INPUT, version, errors=('Confirm every applicable cost, including explicit zero.',))
            price = number(offer.price_pkr_per_kg, 'price', positive=True)
            commission_rate = rate(offer.commission_rate)
            deduction = number(offer.quality_deduction_pkr)
            gross = quantity * price
            if deduction > gross:
                raise ValueError('quality deduction exceeds gross')
            payable = gross - deduction
            commission = payable * commission_rate
            fixed = sum(number(value) for value in (offer.transport_pkr, offer.other_pkr,
                        offer.loading_pkr, offer.storage_pkr, offer.financing_pkr))
            net = payable - commission - fixed
            results.append(dict(offer_id=offer.offer_id, feasible=not rejected, reasons=rejected,
                                gross_pkr=str(gross), quality_deduction_pkr=str(deduction),
                                commission_base='gross_after_quality_deduction', commission_pkr=str(commission),
                                fixed_costs_pkr=str(fixed), selling_expenses_pkr=str(deduction + commission + fixed),
                                net_pkr=str(net), equivalent_pkr_per_kg=str(net / quantity),
                                equivalent_pkr_per_maund=str(net / quantity * 40)))
        feasible = [item for item in results if item['feasible']]
        if not results[0]['feasible']:
            return ToolResult(Status.NEEDS_INPUT, version, errors=('Current buyer quote needs clarification.',), data=results)
        best = max(feasible, key=lambda item: Decimal(item['net_pkr']))
        alternatives = [item for item in feasible if item['offer_id'] != local.offer_id]
        strongest_alternative = max(alternatives, key=lambda item: Decimal(item['net_pkr'])) if alternatives else None
        advantage = (Decimal(strongest_alternative['net_pkr']) - Decimal(results[0]['net_pkr'])
                     if strongest_alternative else Decimal(0))
        action = 'compare_alternative' if advantage > 0 else 'local_competitive'
        if not alternatives:
            action = 'no_feasible_alternative'
        counter = None
        if advantage > 0 and rate(local.commission_rate) < 1:
            fixed = Decimal(results[0]['fixed_costs_pkr'])
            counter = ((Decimal(best['net_pkr']) + fixed) / (quantity * (1-rate(local.commission_rate)))
                       + number(local.quality_deduction_pkr) / quantity) * 40
        data = dict(inputs=raw, options=results, best_offer_id=best['offer_id'], action=action,
                    additional_pkr=str(advantage), counteroffer_pkr_per_maund=str(counter) if counter is not None else None,
                    quantity_kg=str(quantity), crop_id=local.crop_id, as_of=as_of,
                    provisional=provisional, source_ids=sorted({offer.source_id for offer in offers}),
                    data_class='ESTIMATED', assumptions=['Equal accepted quantity and confirmed grade. Costs are caller supplied.'],
                    simulation=any(offer.data_class == 'SIMULATED' for offer in offers))
        validate_valuation(data)
        return ToolResult(Status.OK, version, data=data,
                          warnings=('Conditional modeled proceeds; quotes require buyer acceptance.',))
    except (ValueError, ArithmeticError, TypeError) as exc:
        return ToolResult(Status.NEEDS_INPUT, version, errors=(str(exc),))


def validate_valuation(data):
    """Independent expense-line calculation from the unmodified source inputs."""
    raw = data['inputs']['offers']
    if len(raw) != len(data['options']):
        raise ValueError('valuation option count differs')
    recalculated = []
    for offer, calculated in zip(raw, data['options'], strict=True):
        q = Decimal(offer['quantity_kg'])
        gross = q * Decimal(offer['price_pkr_per_kg'])
        deduction = Decimal(offer['quality_deduction_pkr'])
        commission = (gross - deduction) * Decimal(offer['commission_rate'])
        expense = deduction + commission
        for field in ('transport_pkr', 'other_pkr', 'loading_pkr', 'storage_pkr', 'financing_pkr'):
            expense += Decimal(offer[field])
        if (Decimal(calculated['gross_pkr']) != gross or Decimal(calculated['selling_expenses_pkr']) != expense
                or Decimal(calculated['net_pkr']) != gross - expense):
            raise ValueError('independent valuation reconciliation failed')
        eligible = (offer['crop_id'] == raw[0]['crop_id'] and offer['grade'] == raw[0]['grade']
                    and q == Decimal(raw[0]['quantity_kg']) and offer['as_of'] == data['inputs']['as_of']
                    and offer['basis'] in {'farm_gate_offer','wholesale_offer','fictional_farm_gate','fictional_wholesale'}
                    and offer['transport_available'] and offer['accessible']
                    and offer['payment_delay_days'] <= data['inputs']['maximum_payment_delay_days'])
        if calculated['feasible'] != eligible:
            raise ValueError('independent feasibility check failed')
        recalculated.append((offer['offer_id'], gross-expense, eligible))
    valid = [row for row in recalculated if row[2]]
    best = max(valid, key=lambda row: row[1])
    alternatives = [row for row in valid if row[0] != raw[0]['offer_id']]
    difference = max((row[1] for row in alternatives), default=recalculated[0][1]) - recalculated[0][1]
    if data['best_offer_id'] != best[0] or Decimal(data['additional_pkr']) != difference:
        raise ValueError('independent option ranking failed')
    target = data['counteroffer_pkr_per_maund']
    current_rate = Decimal(raw[0]['commission_rate'])
    if difference > 0 and current_rate < 1:
        fixed = sum(Decimal(raw[0][field]) for field in
                    ('transport_pkr','other_pkr','loading_pkr','storage_pkr','financing_pkr'))
        expected = ((best[1]+fixed)/(Decimal(raw[0]['quantity_kg'])*(1-current_rate))
                    + Decimal(raw[0]['quality_deduction_pkr'])/Decimal(raw[0]['quantity_kg']))*40
        if target is None or Decimal(target) != expected:
            raise ValueError('independent counteroffer reconciliation failed')
    elif target is not None:
        raise ValueError('counteroffer requires a superior feasible alternative')
    return True


def generate_counteroffer(result):
    if result.status != Status.OK:
        return result
    return ToolResult(Status.OK, result.input_version, data={
        'action': result.data['action'], 'pkr_per_maund': result.data['counteroffer_pkr_per_maund']})


def assess_buyer_offer(result):
    return generate_counteroffer(result)


def calculate_production_cost(costs):
    if not costs or any(value is None for value in costs.values()):
        return ToolResult(Status.NEEDS_INPUT, 'step02', errors=('Confirm attributable growing costs.',))
    return ToolResult(Status.OK, input_digest(costs), data={'total_pkr': str(sum(number(value) for value in costs.values()))})
