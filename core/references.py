"""Canonical observation identities, validation, and duplicate handling."""

import hashlib
import json
from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass

from core.units import decimal_text, iso_date, number, price_pkr_per_kg

PRICE_FIELDS = (
    'price_id', 'crop_id', 'market_id', 'market_name', 'observation_date',
    'period_start', 'period_end', 'frequency', 'grade', 'quote_type',
    'price_pkr_per_kg', 'original_value', 'original_unit', 'currency',
    'source_id', 'source_row', 'reported_commodity', 'data_class',
    'scope', 'unit', 'derivation', 'quality_flag',
)
YIELD_FIELDS = (
    'reference_id', 'crop_id', 'district_id', 'district_name', 'period', 'season',
    'period_basis', 'area_acres', 'production_kg', 'yield_kg_per_acre',
    'original_area', 'original_area_unit', 'original_production', 'original_production_unit',
    'original_yield', 'original_yield_unit', 'reported_commodity', 'source_id', 'source_row',
    'data_class', 'scope', 'unit', 'derivation', 'quality_flag',
)
AUDIT_FIELDS = ('source_id', 'source_row', 'outcome', 'reason', 'details')


def record_id(prefix, *key):
    serialized = json.dumps(key, ensure_ascii=False, separators=(',', ':'))
    return prefix + hashlib.sha256(serialized.encode('utf-8')).hexdigest()[:24]


def audit(source_id, line, outcome, reason, **details):
    return dict(source_id=source_id, source_row=line, outcome=outcome, reason=reason,
                details=json.dumps(details, sort_keys=True, ensure_ascii=False))


@dataclass(frozen=True)
class PriceInput:
    source_id: str
    source_row: str
    crop_id: str
    market_id: str
    market_name: str
    date: str
    grade: str
    quote_type: str
    frequency: str
    value: str
    unit: str
    reported_commodity: str
    data_class: str = 'REAL'


def normalize_price(row, forms):
    if row.crop_id not in forms:
        raise ValueError('unknown or incompatible commodity form')
    if row.data_class != 'REAL':
        raise ValueError('only observed or published references belong in real price history')
    if not all((row.source_id, row.source_row, row.market_id, row.market_name,
                row.reported_commodity, row.grade)):
        raise ValueError('missing provenance, market or grade basis')
    if row.quote_type not in {'retail_observed', 'wholesale_published_average', 'wholesale_fqp'}:
        raise ValueError('unrecognized price basis')
    observation = iso_date(row.date)
    period_start = period_end = observation
    if row.frequency == 'monthly':
        period_start = observation.replace(day=1)
        period_end = observation.replace(day=monthrange(observation.year, observation.month)[1])
    elif row.frequency != 'daily':
        raise ValueError('unrecognized price frequency')
    price = price_pkr_per_kg(row.value, row.unit)
    key = (row.source_id, row.crop_id, row.market_id, period_end.isoformat(), row.grade,
           row.quote_type, row.frequency)
    return dict(zip(PRICE_FIELDS, (
        record_id('PRICE_', *key), row.crop_id, row.market_id, row.market_name, row.date,
        period_start.isoformat(), period_end.isoformat(), row.frequency, row.grade,
        row.quote_type, decimal_text(price), row.value, row.unit, 'PKR', row.source_id,
        row.source_row, row.reported_commodity, row.data_class, f'market:{row.market_id}',
        'PKR/kg', 'unit_conversion_only', 'unknown_grade' if row.grade == 'UNKNOWN' else '',
    ), strict=True))


def resolve_price_duplicates(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['price_id']].append(row)
    accepted = []
    rejected = []
    for key, group in sorted(groups.items()):
        first = group[0]
        signatures = {
            (item['observation_date'], item['reported_commodity'], item['original_unit'],
             number(item['original_value']), item['price_pkr_per_kg'])
            for item in group
        }
        if len(signatures) > 1:
            rejected.extend(audit(item['source_id'], item['source_row'], 'quarantined',
                                  'conflicting_price_duplicate', price_id=key,
                                  original_value=item['original_value'], original_unit=item['original_unit'])
                            for item in group)
            continue
        accepted.append(first)
        rejected.extend(audit(item['source_id'], item['source_row'], 'deduplicated',
                              'exact_price_duplicate', price_id=key, kept=first['source_row'])
                        for item in group[1:])
    return accepted, rejected
