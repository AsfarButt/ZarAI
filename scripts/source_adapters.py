"""Adapters for the inspected, pinned Step 01 source files."""

import re
from collections import Counter
from datetime import date
from itertools import count

from core.data_files import read_csv
from core.references import PriceInput, YIELD_FIELDS, audit, normalize_price, record_id
from core.units import acres, decimal_text, mass_kg, number, yield_kg_per_acre

PBS_CROP_FORMS = {
    'Wheat': 'WHEAT_GRAIN',
    'Maize': 'MAIZE_DRY_GRAIN',
    'Sugarcane': 'SUGARCANE_CANE',
    'Potato': 'POTATO_FRESH',
    'Onion': 'ONION_FRESH',
    'Tomato': 'TOMATO_FRESH',
    'Gram': 'PULSES_CHICKPEA',
    'Masoor': 'PULSES_LENTIL',
    'Mong': 'PULSES_MUNG',
    'Mash': 'PULSES_MASH',
}
WFP_CROP_FORMS = {
    'Wheat': 'WHEAT_GRAIN',
    'Rice (basmati, broken)': 'RICE_MILLED_BASMATI_BROKEN',
    'Rice (coarse)': 'RICE_MILLED_COARSE',
    'Sugar': 'SUGARCANE_REFINED_SUGAR',
    'Beans(mash)': 'PULSES_MASH',
    'Lentils (masur)': 'PULSES_LENTIL',
    'Lentils (moong)': 'PULSES_MUNG',
    'Lentils (gram)': 'PULSES_CHICKPEA',
}
PBS_WHOLESALE_ITEMS = {
    '0111201': ('WHEAT_GRAIN', 'average_quality', '100 kg'),
    '0112201': ('MAIZE_DRY_GRAIN', 'average_quality', '40 kg'),
    '0113201': ('RICE_MILLED_BASMATI_SUPER', 'super_quality', '50 kg'),
    '0113202': ('RICE_MILLED_BASMATI_BROKEN', 'average_quality', '50 kg'),
    '0113203': ('RICE_MILLED_IRRI', 'irri_9_punjab', '50 kg'),
}
PBS_PUNJAB_CITIES = {
    'LAH': 'Lahore', 'FAS': 'Faisalabad', 'RAW': 'Rawalpindi', 'MUL': 'Multan',
    'GUJ': 'Gujranwala', 'SAH': 'Sahiwal', 'SAR': 'Sargodha', 'SKT': 'Sialkot',
    'BPR': 'Bahawalpur', 'KSR': 'Kasur', 'DGH': 'Dera Ghazi Khan',
}


def parse_fiscal_year(value):
    if not re.fullmatch(r'\d{4}-\d{2}', value) or (int(value[:4]) + 1) % 100 != int(value[-2:]):
        raise ValueError('invalid fiscal year')
    return int(value[:4])


def pbs_district_yields(path, source_id):
    import pyarrow.parquet as parquet

    table = parquet.read_table(path)
    expected = {'district_code', 'district', 'province', 'crop_id', 'crop', 'fy',
                'area_000ha', 'production_000t', 'yield_t_per_ha'}
    if set(table.column_names) != expected:
        raise ValueError('PBS district schema differs from pinned adapter')
    rows, rejected, excluded = [], [], Counter()
    identities = set()
    line_numbers = count(1)
    for batch in table.to_batches(max_chunksize=4096):
        for item in batch.to_pylist():
            line = str(next(line_numbers))
            if item['province'] != 'PUNJAB':
                excluded['outside_punjab'] += 1
                continue
            period = item['fy']
            if parse_fiscal_year(period) < 2015:
                excluded['outside_selected_period'] += 1
                continue
            crop = PBS_CROP_FORMS.get(item['crop'])
            if not crop:
                excluded[f'unmapped_crop:{item["crop"]}'] += 1
                continue
            try:
                code = item['district_code']
                if not re.fullmatch(r'\d{3}', code):
                    raise ValueError('invalid PBS district code')
                district = f'PK_PB_PBS_{code}'
                raw_area = number(item['area_000ha'], 'reported area', positive=True)
                raw_production = number(item['production_000t'], 'reported production')
                area = acres(raw_area, '1000 ha')
                production = mass_kg(raw_production, '1000 t')
                derived = yield_kg_per_acre(production, area)
                derived_id = record_id('YIELD_', source_id, crop, district, period)
                if derived_id in identities:
                    raise RuntimeError(f'non-unique PBS yield row requires source review: {derived_id}')
                identities.add(derived_id)
                reported_yield = item['yield_t_per_ha']
                rows.append(dict(zip(YIELD_FIELDS, (
                    derived_id, crop, district, item['district'], period, 'UNSPECIFIED',
                    'PBS_fiscal_year', decimal_text(area), decimal_text(production), decimal_text(derived),
                    decimal_text(raw_area), '1000 ha', decimal_text(raw_production), '1000 t',
                    '' if reported_yield is None else str(reported_yield), 't/ha', item['crop'],
                    source_id, line, 'REAL', f'district:{district}', 'kg/acre',
                    'production_kg / area_acres from published district aggregates', '',
                ), strict=True)))
            except (TypeError, ValueError) as exc:
                rejected.append(audit(source_id, line, 'quarantined', str(exc), crop=item['crop'],
                                      district=item['district'], period=period))
    stats = dict(raw_rows=table.num_rows, inspected_schema='|'.join(table.column_names),
                 excluded_counts=dict(excluded))
    return rows, rejected, stats


def wfp_retail_prices(path, source_id, forms):
    rows, rejected, excluded = [], [], Counter()
    schema = ()
    for line, item in enumerate(read_csv(path), start=2):
        schema = tuple(item)
        if item['admin1'] != 'PUNJAB':
            excluded['outside_punjab'] += 1
            continue
        form = WFP_CROP_FORMS.get(item['commodity'])
        if not form:
            excluded[f'unmapped_commodity:{item["commodity"]}'] += 1
            continue
        try:
            if (item['priceflag'], item['pricetype'], item['currency'], item['unit']) != ('actual', 'Retail', 'PKR', 'KG'):
                raise ValueError('price is outside the approved observed retail PKR/kg basis')
            market_id = item['market_id']
            if not market_id.isdigit():
                raise ValueError('invalid WFP market ID')
            normalized = normalize_price(PriceInput(
                source_id, str(line), form, f'PK_PB_WFP_{market_id}', item['market'], item['date'],
                'UNKNOWN', 'retail_observed', 'monthly', item['price'], 'PKR/kg', item['commodity'],
            ), forms)
            rows.append(normalized)
        except ValueError as exc:
            rejected.append(audit(source_id, str(line), 'quarantined', str(exc),
                                  market=item['market'], commodity=item['commodity'], date=item['date']))
    stats = dict(raw_rows=len(rows) + len(rejected) + sum(excluded.values()),
                 inspected_schema='|'.join(schema), excluded_counts=dict(excluded))
    return rows, rejected, stats


def pbs_wholesale_prices(path, source_id, forms):
    from pypdf import PdfReader

    page = PdfReader(path).pages[72].extract_text(extraction_mode='layout')
    if '7.8 Intercity Wholesale Prices' not in page or 'Prices (Rs.)' not in page:
        raise ValueError('PBS table or currency does not match the pinned extraction')
    if not re.search(r'Jul, 2024\s+Jun\., 2024\s+Jul, 2023', page):
        raise ValueError('PBS date columns do not match the pinned extraction')
    periods = (date(2024, 7, 1), date(2024, 6, 1), date(2023, 7, 1))
    rows, rejected, excluded = [], [], Counter()
    item_spec = None
    seen_codes = set()
    for line_number, line in enumerate(page.splitlines(), start=1):
        fields = re.split(r'\s{2,}', line.strip())
        if re.fullmatch(r'\d{3}\.', fields[0]):
            item_spec = None
        item_header = re.fullmatch(r'(\d{7})\.', fields[0])
        if item_header:
            code = item_header.group(1)
            item_spec = PBS_WHOLESALE_ITEMS.get(code)
            if item_spec:
                seen_codes.add(code)
                reported, reported_unit = fields[1:3]
                if item_spec[2] != reported_unit:
                    raise ValueError(f'PBS unit changed for {code}')
                fields = fields[3:]
        if not item_spec or not re.fullmatch(r'[A-Z]{3}', fields[0]):
            continue
        city = fields[0]
        if city not in PBS_PUNJAB_CITIES:
            excluded['outside_selected_punjab_cities'] += 3
            continue
        if len(fields) != 6:
            raise ValueError(f'PBS page 73 line {line_number}: unexpected city price layout {fields!r}')
        crop, grade, unit = item_spec
        for index, (period, value) in enumerate(zip(periods, fields[1:4], strict=True), start=1):
            locator = f'p73:l{line_number}:col{index}:item{code}'
            try:
                rows.append(normalize_price(PriceInput(
                    source_id, locator, crop, f'PK_PB_PBS_CITY_{city}', PBS_PUNJAB_CITIES[city],
                    period.isoformat(), grade, 'wholesale_published_average', 'monthly',
                    value, f'PKR/{unit}', reported,
                ), forms))
            except ValueError as exc:
                rejected.append(audit(source_id, locator, 'quarantined', str(exc), reported_value=value))
    if seen_codes != PBS_WHOLESALE_ITEMS.keys():
        raise ValueError('PBS table lost one or more pinned item codes')
    stats = dict(raw_rows=len(rows) + len(rejected) + sum(excluded.values()),
                 inspected_schema='item/specification|unit|city|3 month prices|2 change columns',
                 excluded_counts=dict(excluded))
    return rows, rejected, stats
