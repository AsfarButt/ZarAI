"""Normalize approved observed references and build the coverage and split artifacts."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from core.catalog import load_forms
from core.data_files import ROOT, read_csv, read_json, sha256_file, write_csv, write_json
from core.references import AUDIT_FIELDS, PRICE_FIELDS, YIELD_FIELDS, audit, resolve_price_duplicates
from core.split_plan import period_index, summarize_series
from core.units import iso_date, number
from scripts.source_adapters import pbs_district_yields, pbs_wholesale_prices, wfp_retail_prices

SOURCE_FIELDS = (
    'source_id', 'publisher', 'url', 'terms_url', 'license_terms', 'version', 'retrieved_at',
    'raw_file', 'sha256', 'data_class', 'status', 'retrieval_status', 'pipeline_role', 'notes',
    'raw_rows', 'accepted_rows', 'quarantined_rows', 'deduplicated_rows', 'excluded_rows',
    'excluded_counts', 'inspected_schema', 'coverage',
)
COVERAGE_FIELDS = (
    'crop_id', 'series_id', 'source_id', 'market_id', 'market_name', 'grade', 'quote_type',
    'frequency', 'count', 'start', 'end', 'missing_periods', 'median_gap_days', 'max_gap_days',
    'original_units', 'unit', 'status', 'scope', 'reasons', 'fallback', 'yield_rows', 'yield_districts',
)


def flag_price_jumps(rows):
    previous = {}
    flags = []
    for row in sorted(rows, key=lambda candidate: candidate['period_end']):
        key = (row['source_id'], row['crop_id'], row['market_id'], row['grade'], row['quote_type'], row['frequency'])
        current = number(row['price_pkr_per_kg'], positive=True)
        index = period_index(iso_date(row['period_end']), row['frequency'])
        last = previous.get(key)
        if last and index == last[0] + 1 and (current > last[1] * 3 or current * 3 < last[1]):
            row['quality_flag'] = '|'.join(filter(None, (row['quality_flag'], 'adjacent_price_jump_gt_3x')))
            flags.append(audit(row['source_id'], row['source_row'], 'flagged', 'adjacent_price_jump_gt_3x',
                               price_id=row['price_id'], prior_price_id=last[2]))
        previous[key] = index, current, row['price_id']
    return flags


def excluded_stats(source, raw_dir):
    if source['source_id'] == 'PUNJAB_CRS_WHEAT_2022_25':
        return dict(raw_rows=129, excluded_counts={'audit_only_geographic_rows_across_three_tables': 129},
                    inspected_schema='district|crop-year|1000 acres|1000 tons|maund/acre',
                    source_scope='43 geographic labels each in area, production and yield tables; 2022-23 to 2024-25')
    if source['source_id'] == 'AMIS_DAILY_MIRROR_2026_07':
        path = raw_dir / source['raw_file']
        # Audit counts were verified on the pinned file at acquisition. A clean build
        # uses the recorded inspection when this excluded snapshot is absent.
        if path.exists() and sha256_file(path) == source['sha256']:
            raw_rows = sum(1 for _ in read_csv(path))
        else:
            raw_rows = 97896
        return dict(raw_rows=raw_rows, inspected_schema='textbox3|Month|Year|Date|CropNameUrdu|textbox2|year|month',
                    excluded_counts={'held_for_rights_and_unit_verification': raw_rows},
                    source_scope='Six labels in 20 Punjab markets, 2023-01-01 to 2026-07-31; 10,378 blank price cells')
    return {}


def stats_to_manifest(source, stats, rows, audit_counts):
    ids = {row['crop_id'] for row in rows}
    scopes = {row['scope'] for row in rows}
    seasons = [row.get('period_end', row.get('period')) for row in rows]
    normalized_scope = dict(crop_ids=sorted(ids), scope_count=len(scopes),
                            start=min(seasons) if seasons else None, end=max(seasons) if seasons else None)
    if stats.get('source_scope'):
        normalized_scope['inspected_scope'] = stats['source_scope']
    reasons = stats.get('excluded_counts', {})
    return dict(source, raw_rows=stats.get('raw_rows', ''), accepted_rows=len(rows),
                quarantined_rows=audit_counts['quarantined'], deduplicated_rows=audit_counts['deduplicated'],
                excluded_rows=sum(reasons.values()), excluded_counts=json.dumps(reasons, sort_keys=True),
                inspected_schema=stats.get('inspected_schema', ''), coverage=json.dumps(normalized_scope, sort_keys=True))


def write_coverage(dest, forms, yields, plan):
    yields_by_form = defaultdict(list)
    for row in yields:
        yields_by_form[row['crop_id']].append(row)
    prices_by_form = defaultdict(list)
    for row in plan['series']:
        prices_by_form[row['crop_id']].append(row)
    catalog, coverage = [], []
    for crop_id, form in forms.items():
        price_series = prices_by_form[crop_id]
        references = yields_by_form[crop_id]
        yield_scope = {row['district_id'] for row in references}
        candidate = any(series['status'] == 'forecast_candidate' for series in price_series)
        catalog.append(dict(
            form, yield_coverage='district_reference' if references else 'unavailable',
            price_coverage='dated_reference' if price_series else 'unavailable',
            forecast_coverage='candidate' if candidate else 'unsupported',
            wholesale_price_coverage='dated_reference' if any(
                row['scope'] == 'wholesale_only' for row in price_series
            ) else 'unavailable',
            source_id='FASALHAQ_CROP_CATALOG_V1', data_class='ESTIMATED',
            scope='configured_commodity_form', unit=form['mass_unit'], version='step01-v1',
        ))
        if not price_series:
            coverage.append(dict(crop_id=crop_id, count=0, status='unavailable',
                                 reasons='no permitted comparable price observations',
                                 fallback='user_confirmed_comparable_quote',
                                 yield_rows=len(references), yield_districts=len(yield_scope)))
        for series in price_series:
            fields = {key: series[key] for key in COVERAGE_FIELDS if key in series}
            fields['original_units'] = '|'.join(series['original_units'])
            fields['reasons'] = '|'.join(series['reasons'])
            coverage.append(dict(fields, yield_rows=len(references), yield_districts=len(yield_scope)))
    write_csv(dest / 'processed/crop_catalog.csv', tuple(catalog[0]), catalog)
    write_csv(dest / 'manifests/coverage.csv', COVERAGE_FIELDS, coverage)


def normalize(raw_dir, dest):
    forms = load_forms()
    sources = read_json(ROOT / 'data/config/sources.json')
    adapters = {
        'PBS_DISTRICT_CROPS_2026_10': lambda path, sid: pbs_district_yields(path, sid),
        'PBS_MBS_2024_09': lambda path, sid: pbs_wholesale_prices(path, sid, forms),
        'WFP_PAK_FOOD_2026_12': lambda path, sid: wfp_retail_prices(path, sid, forms),
    }
    yields, prices, audit_rows = [], [], []
    stats = {}
    for source in sources:
        sid = source['source_id']
        role = source['pipeline_role']
        if role not in {'yield', 'price'}:
            stats[sid] = excluded_stats(source, raw_dir)
            continue
        raw_path = raw_dir / source['raw_file']
        if sha256_file(raw_path) != source['sha256']:
            raise ValueError(f'raw input does not match pinned checksum: {raw_path}')
        entries, problems, stats[sid] = adapters[sid](raw_path, sid)
        if not entries:
            raise ValueError(f'approved input produced no canonical {role} records: {sid}')
        if not all(row['crop_id'] in forms for row in entries):
            raise ValueError(f'unrecognized commodity form in {sid}')
        (yields if role == 'yield' else prices).extend(entries)
        audit_rows.extend(problems)
    prices, duplicates = resolve_price_duplicates(prices)
    audit_rows.extend(duplicates)
    audit_rows.extend(flag_price_jumps(prices))
    plan = summarize_series(prices)
    canonical_by_source = defaultdict(list)
    for row in (*yields, *prices):
        canonical_by_source[row['source_id']].append(row)
    audit_by_source = defaultdict(Counter)
    for row in audit_rows:
        audit_by_source[row['source_id']][row['outcome']] += 1

    manifest = [stats_to_manifest(source, stats[source['source_id']],
                                  canonical_by_source[source['source_id']], audit_by_source[source['source_id']])
                for source in sources]
    write_csv(dest / 'manifests/sources.csv', SOURCE_FIELDS, manifest)
    write_csv(dest / 'manifests/normalization_audit.csv', AUDIT_FIELDS, audit_rows)
    write_json(dest / 'manifests/split_plan.json', plan)
    write_csv(dest / 'processed/yield_references.csv', YIELD_FIELDS, sorted(yields, key=lambda row: row['reference_id']))
    write_csv(dest / 'processed/market_prices.csv', PRICE_FIELDS, sorted(prices, key=lambda row: row['price_id']))
    write_coverage(dest, forms, yields, plan)
    print(f'{len(forms)} forms, {len(yields)} yields, {len(prices)} prices, {len(plan["series"])} price series')
    print('series status:', dict(Counter(row['status'] for row in plan['series'])))
    print('normalization audit:', dict(Counter(row['outcome'] for row in audit_rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, default=ROOT / 'data/raw')
    parser.add_argument('--output-root', type=Path, default=ROOT / 'data')
    args = parser.parse_args()
    normalize(args.raw_dir, args.output_root)


if __name__ == '__main__':
    main()
