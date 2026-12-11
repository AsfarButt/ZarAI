"""Chronological model screening over observed, homogeneous price series."""

from collections import defaultdict
from datetime import date
from statistics import median

from core.references import record_id

LAGS = (1, 7, 30)
FEATURE_MODES = {
    'daily': {'step_unit': 'calendar_days', 'horizon': 7, 'min_observations': 180,
              'min_train_examples': 90, 'min_eval_examples': 14},
    'monthly': {'step_unit': 'calendar_months', 'horizon': 1, 'min_observations': 96,
                'min_train_examples': 48, 'min_eval_examples': 12},
}


def chronological_cutoffs(periods):
    count = len(periods)
    train_count = count * 70 // 100
    validation_count = count * 85 // 100
    if not (0 < train_count < validation_count < count):
        return None
    return periods[train_count - 1], periods[validation_count - 1]


def period_index(value, frequency):
    if frequency == 'daily':
        return value.toordinal()
    return value.year * 12 + value.month - 1


def dates_in_splits(periods, cutoffs):
    if cutoffs is None:
        return dict(train=periods, validation=[], test=[])
    train_end, validation_end = cutoffs
    return dict(train=[value for value in periods if value <= train_end],
                validation=[value for value in periods if train_end < value <= validation_end],
                test=[value for value in periods if value > validation_end])


def feature_counts(all_periods, split, frequency):
    indices = {period_index(day, frequency) for day in all_periods}
    horizon = FEATURE_MODES[frequency]['horizon']
    origins = [period_index(day, frequency) - horizon for day in split]
    available = [origin for origin in origins if origin in indices]
    lag_counts = {str(lag): sum(origin - lag in indices for origin in available) for lag in LAGS}
    examples = sum(all(origin - lag in indices for lag in LAGS) for origin in available)
    season = 12 if frequency == 'monthly' else 365
    seasonal_matched = sum(origin + horizon - season in indices for origin in available)
    return dict(exact_horizon_pairs=len(available), lag_availability=lag_counts,
                all_required_lags=examples, seasonal_naive_pairs=seasonal_matched)


def split_summary(periods, cutoffs, frequency):
    return {
        name: dict(count=len(items), start=items[0].isoformat() if items else None,
                   end=items[-1].isoformat() if items else None,
                   **feature_counts(periods, items, frequency))
        for name, items in dates_in_splits(periods, cutoffs).items()
    }


def screening_reasons(periods, splits, frequency):
    criteria = FEATURE_MODES[frequency]
    reasons = []
    if len(periods) < criteria['min_observations']:
        reasons.append(f'fewer than {criteria["min_observations"]} distinct observed periods')
    if splits['train']['all_required_lags'] < criteria['min_train_examples']:
        reasons.append(f'fewer than {criteria["min_train_examples"]} usable training examples')
    for name in ('validation', 'test'):
        if splits[name]['all_required_lags'] < criteria['min_eval_examples']:
            reasons.append(f'fewer than {criteria["min_eval_examples"]} usable {name} examples')
    return reasons


def summarize_series(rows):
    groups = defaultdict(list)
    for row in rows:
        if row['data_class'] != 'REAL':
            raise ValueError('non-real data is prohibited in the forecast split input')
        key = (row['source_id'], row['crop_id'], row['market_id'], row['grade'],
               row['quote_type'], row['frequency'])
        groups[key].append(row)

    candidates_by_pool = defaultdict(set)
    observed = {}
    for key, records in sorted(groups.items()):
        frequency = key[-1]
        periods = sorted({date.fromisoformat(row['period_end']) for row in records})
        if len(periods) != len(records):
            raise ValueError(f'unresolved duplicate in split input: {key}')
        individual = chronological_cutoffs(periods)
        summary = split_summary(periods, individual, frequency)
        reasons = screening_reasons(periods, summary, frequency)
        pool = (key[0], key[-2], frequency)
        if not reasons:
            candidates_by_pool[pool].update(periods)
        observed[key] = periods, individual, reasons

    common = {pool: chronological_cutoffs(sorted(periods))
              for pool, periods in candidates_by_pool.items()}
    series = []
    for key, (periods, individual, reasons) in observed.items():
        source_id, crop, market, grade, basis, frequency = key
        cutoff = individual if reasons else common[(source_id, basis, frequency)]
        splits = split_summary(periods, cutoff, frequency)
        reasons = screening_reasons(periods, splits, frequency)
        gaps = [(end - start).days for start, end in zip(periods, periods[1:])]
        expected = period_index(periods[-1], frequency) - period_index(periods[0], frequency) + 1
        series.append(dict(
            series_id=record_id('SERIES_', *key), source_id=source_id, crop_id=crop,
            market_id=market, market_name=groups[key][0]['market_name'], grade=grade,
            quote_type=basis, frequency=frequency, count=len(periods),
            start=periods[0].isoformat(), end=periods[-1].isoformat(),
            missing_periods=expected - len(periods), median_gap_days=median(gaps) if gaps else None,
            max_gap_days=max(gaps, default=None),
            original_units=sorted({row['original_unit'] for row in groups[key]}), unit='PKR/kg',
            split_cutoffs=[day.isoformat() for day in cutoff] if cutoff else [], splits=splits,
            status='reference_only' if reasons else 'forecast_candidate', reasons=reasons,
            scope='retail_only' if basis.startswith('retail') else 'wholesale_only',
            fallback='dated_reference_or_user_confirmed_comparable_quote',
        ))

    return dict(
        version='step01-v1', split_proportions=[0.70, 0.15, 0.15], feature_modes=FEATURE_MODES,
        lag_periods=list(LAGS), period_key='period_end', date_stamp='ISO date, calendar aligned',
        pooling='Common cutoffs by source, quote basis and frequency using the union of candidate periods.',
        common_cutoffs={
            '|'.join(pool): [day.isoformat() for day in cuts] for pool, cuts in sorted(common.items())
        },
        leakage_guards=[
            'Split on target date. Choose models and preprocessing only on training/validation.',
            'Features are evaluated at target minus horizon. All listed lags precede the origin.',
            'Historical origin and required calendar lags must exist; no interpolation or zero fill.',
            'Optional rolling features exclude the origin and use only earlier known observations.',
            'Test is held out. In rolling-origin evaluation use only data available as of each origin.',
            'Publication timestamps are unavailable; historical availability requires validation before live use.',
            'Retail and wholesale remain separate; unknown retail grade prevents grade-specific comparisons.',
        ],
        baselines=['last_known_price_at_origin', 'seasonal_naive_on_matched_dates'], series=series,
    )
