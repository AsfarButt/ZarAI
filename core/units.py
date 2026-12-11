"""Strict numerical boundaries shared by ingestion and downstream services."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext

ACRES_PER_HECTARE = Decimal('2.47105')
KG_PER_TONNE = Decimal('1000')
KG_PER_MAUND = Decimal('40')
MONEY_QUANTUM = Decimal('0.01')
TONNE_TOLERANCE = Decimal('0.000001')


def number(value, label='value', *, positive=False):
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f'{label} is not a valid number') from exc
    if not parsed.is_finite() or parsed < 0 or (positive and parsed == 0):
        raise ValueError(f'{label} must be finite and {"positive" if positive else "nonnegative"}')
    if parsed >= Decimal('1e30'):
        raise ValueError(f'{label} exceeds the numeric contract')
    return parsed


def rate(value):
    parsed = number(value, 'rate')
    if parsed > 1:
        raise ValueError('rate must be between zero and one')
    return parsed


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError) as exc:
        raise ValueError('date must be YYYY-MM-DD') from exc
    if parsed.isoformat() != value:
        raise ValueError('date must be YYYY-MM-DD')
    return parsed


def decimal_text(value):
    text = format(value, 'f')
    if value.is_zero():
        return '0'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def scaled(value, unit, scales, label):
    if unit not in scales:
        raise ValueError(f'unknown or unsupported {label} unit {unit!r}')
    with localcontext() as ctx:
        ctx.prec = 34
        return number(value, label) * scales[unit]


def acres(value, unit):
    return scaled(value, unit, {
        'acre': Decimal(1), 'ha': ACRES_PER_HECTARE,
        '1000 ha': ACRES_PER_HECTARE * 1000,
    }, 'area')


def mass_kg(value, unit):
    return scaled(value, unit, {
        'kg': Decimal(1), 't': KG_PER_TONNE,
        '1000 t': KG_PER_TONNE * 1000, 'maund': KG_PER_MAUND,
    }, 'mass')


def price_pkr_per_kg(value, unit):
    divisors = {'PKR/kg': 1, 'PKR/40 kg': 40, 'PKR/50 kg': 50, 'PKR/100 kg': 100, 'PKR/t': 1000}
    if unit not in divisors:
        raise ValueError(f'unknown or unsupported price unit {unit!r}')
    with localcontext() as ctx:
        ctx.prec = 34
        return number(value, 'price', positive=True) / divisors[unit]


def foreign_price_pkr_per_tonne(value, unit, *, fx_pkr_per_usd, fx_basis):
    if unit != 'USD/t' or not fx_basis or not fx_basis.strip():
        raise ValueError('foreign price requires USD/t and a dated or scenario FX basis')
    with localcontext() as ctx:
        ctx.prec = 34
        return number(value, 'foreign price', positive=True) * number(
            fx_pkr_per_usd, 'FX', positive=True,
        )


def yield_kg_per_acre(production_kg, area_acres):
    with localcontext() as ctx:
        ctx.prec = 34
        return number(production_kg, 'production') / number(area_acres, 'area', positive=True)


def money_minor_units(value):
    with localcontext() as ctx:
        ctx.prec = 34
        cents = int(number(value, 'money').quantize(MONEY_QUANTUM, rounding=ROUND_HALF_EVEN) * 100)
    if cents > 2**63 - 1:
        raise ValueError('money exceeds the integer settlement range')
    return cents
