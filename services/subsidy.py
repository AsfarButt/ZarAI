"""Exact bounded support proposals with declared priority and proportional rationing."""

from collections import defaultdict
from decimal import Decimal, ROUND_DOWN

from core.units import decimal_text, number, rate


def allocate_subsidy(eligible_lots, available_pkr):
    cash = number(available_pkr, 'available subsidy cash')
    tiers = defaultdict(list)
    rows = []
    ids = set()
    for lot in eligible_lots:
        identifier = lot['lot_id']
        if identifier in ids:
            raise ValueError('duplicate subsidy lot')
        ids.add(identifier)
        quantity = number(lot['quantity_kg'], 'eligible kg')
        for cap in ('distribution_cap_kg', 'policy_cap_kg'):
            if lot.get(cap) is not None:
                quantity = min(quantity, number(lot[cap], cap))
        landed = number(lot['landed_pkr_per_kg'], 'landed cost')
        ceiling = number(lot['ceiling_pkr_per_kg'], 'support ceiling')
        maximum = min(landed, ceiling)
        if lot.get('target_pkr_per_kg') is not None:
            maximum = min(maximum, max(Decimal(0), landed - number(lot['target_pkr_per_kg'])))
        tier = lot.get('priority', 0)
        if not isinstance(tier, int) or tier < 0:
            raise ValueError('priority must be a nonnegative integer')
        row = dict(lot_id=identifier, crop_id=lot['crop_id'], quantity_kg=decimal_text(quantity),
                   landed_pkr_per_kg=decimal_text(landed), cap_pkr_per_kg=decimal_text(maximum),
                   maximum_support_pkr=decimal_text(quantity * maximum), priority=tier)
        rows.append(row)
        tiers[tier].append(row)
    remaining = cash
    for tier in sorted(tiers):
        group = tiers[tier]
        total = sum(Decimal(row['maximum_support_pkr']) for row in group)
        budget = min(remaining, total)
        used = Decimal(0)
        for row in group:
            amount = (budget * Decimal(row['maximum_support_pkr']) / total if total else Decimal(0))
            amount = amount.quantize(Decimal('0.01'), rounding=ROUND_DOWN)
            qty = Decimal(row['quantity_kg'])
            support = amount / qty if qty else None
            row.update(allocated_pkr=decimal_text(amount), subsidy_pkr_per_kg=None if support is None else decimal_text(support),
                       effective_landed_pkr_per_kg=None if support is None else decimal_text(Decimal(row['landed_pkr_per_kg']) - support))
            used += amount
        remaining -= used
    return dict(policy='priority tiers ascending, proportional to useful support within a tier',
                allocations=rows, available_pkr=decimal_text(cash), allocated_pkr=decimal_text(cash-remaining),
                remaining_pkr=decimal_text(remaining), data_class='SIMULATED', proposal_only=True)


def modeled_retail(landed_pkr_per_kg, subsidy_pkr_per_kg, distribution_pkr_per_kg,
                   margin_pkr_per_kg, pass_through):
    landed = number(landed_pkr_per_kg)
    support = number(subsidy_pkr_per_kg)
    if support > landed:
        raise ValueError('support exceeds landed cost')
    baseline = landed + number(distribution_pkr_per_kg) + number(margin_pkr_per_kg)
    reduction = support * rate(pass_through)
    return dict(baseline_pkr_per_kg=decimal_text(baseline), consumer_reduction_pkr_per_kg=decimal_text(reduction),
                modeled_retail_pkr_per_kg=decimal_text(baseline-reduction), data_class='SIMULATED',
                assumption='Declared distribution cost, margin and pass-through; hypothetical retail projection')
