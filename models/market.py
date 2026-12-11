"""Comparable market references and calendar-aligned monthly retail forecasts."""

import hashlib
import io
import json
import math
import os
import tempfile
from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from core.contracts import DataClass, Provenance, SourceId, Status, ToolResult
from core.data_files import ROOT, read_json, sha256_file, write_json
from core.units import iso_date
from storage.database import DEFAULT_DB, compact_json, connect, transaction

VERSION = 'step02-market-v1'
DEFAULT_SERIES = 'SERIES_3b4c5892c69e85b968b429ab'
ARTIFACT_ROOT = ROOT / 'data/local/models'
FEATURES = ('origin_price', 'lag_1', 'lag_7', 'lag_30', 'past_mean_7', 'past_mean_30',
            'past_std_30', 'origin_month', 'target_month', 'origin_year')
SERIES_COLUMNS = ('source_id', 'crop_id', 'market_id', 'grade', 'quote_type', 'frequency')


def monthly_index(day):
    return day.year * 12 + day.month - 1


def month_end(index):
    year, month0 = divmod(index, 12)
    return date(year, month0 + 1, monthrange(year, month0 + 1)[1])


def get_series(series_id):
    plan = read_json(ROOT / 'data/manifests/split_plan.json')
    return next((row for row in plan['series'] if row['series_id'] == series_id), None)


def series_rows(connection, series):
    conditions = ' AND '.join(f'{name} = ?' for name in SERIES_COLUMNS)
    rows = connection.execute(f'SELECT * FROM market_prices WHERE {conditions} ORDER BY period_end',
                              tuple(series[name] for name in SERIES_COLUMNS)).fetchall()
    if any(row['data_class'] != 'REAL' for row in rows):
        raise ValueError('forecasting accepts real observations only')
    return [dict(row) for row in rows]


def provenance(series, period, input_ids=()):
    return Provenance(SourceId(series['source_id']), DataClass.REAL, period,
                      f"market:{series['market_id']}:{series['quote_type']}", 'PKR/kg',
                      'source observations for estimated forecast', tuple(input_ids))


def features_at(values, origin):
    required = {origin, origin - 1, origin - 7, origin - 30}
    required.update(range(origin - 30, origin))
    if not required <= values.keys():
        return None
    earlier7 = [values[index] for index in range(origin - 7, origin)]
    earlier30 = [values[index] for index in range(origin - 30, origin)]
    return [values[origin], values[origin - 1], values[origin - 7], values[origin - 30],
            float(np.mean(earlier7)), float(np.mean(earlier30)), float(np.std(earlier30)),
            month_end(origin).month, month_end(origin + 1).month, month_end(origin).year]


def examples(rows):
    values = {monthly_index(iso_date(row['period_end'])): float(row['price_pkr_per_kg']) for row in rows}
    if len(values) != len(rows):
        raise ValueError('unresolved duplicate monthly observation')
    output = []
    for row in rows:
        target = monthly_index(iso_date(row['period_end']))
        origin = target - 1
        features = features_at(values, origin)
        if features is None or target - 12 not in values:
            continue
        output.append(dict(target_date=row['period_end'], origin_date=month_end(origin).isoformat(),
                           observed=values[target], features=features, naive=values[origin],
                           seasonal_naive=values[target - 12], observation_id=row['price_id']))
    return output


def score(actual, predicted):
    return dict(mae=float(mean_absolute_error(actual, predicted)),
                rmse=float(math.sqrt(mean_squared_error(actual, predicted))))


def fitted_model():
    return GradientBoostingRegressor(n_estimators=100, learning_rate=0.05, max_depth=3, random_state=42)


def train_market_model(db=DEFAULT_DB, series_id=DEFAULT_SERIES, output=ROOT / 'reports/step02_model_metrics.json'):
    start = perf_counter()
    series = get_series(series_id)
    if series is None or series['status'] != 'forecast_candidate' or series['frequency'] != 'monthly':
        raise ValueError('training requires an eligible declared monthly series')
    with closing(connect(db, readonly=True)) as connection:
        rows = series_rows(connection, series)
    samples = examples(rows)
    train_end, validation_end = series['split_cutoffs']
    splits = {'train': [x for x in samples if x['target_date'] <= train_end],
              'validation': [x for x in samples if train_end < x['target_date'] <= validation_end],
              'test': [x for x in samples if x['target_date'] > validation_end]}
    if min(len(values) for values in splits.values()) < 12:
        raise ValueError('insufficient exact calendar examples for train/validation/test')
    training = splits['train']
    candidate = fitted_model().fit([row['features'] for row in training], [row['observed'] for row in training])
    validation = splits['validation']
    validation_predictions = candidate.predict([row['features'] for row in validation])
    validation_scores = {
        'gradient_boosting': score([row['observed'] for row in validation], validation_predictions),
        'last_known_price': score([row['observed'] for row in validation], [row['naive'] for row in validation]),
        'seasonal_naive': score([row['observed'] for row in validation], [row['seasonal_naive'] for row in validation]),
    }
    selected = min(validation_scores, key=lambda name: validation_scores[name]['mae'])
    # Selection is frozen before opening test labels to evaluation. This candidate
    # keeps training-only parameters throughout the rolling-origin test.
    testing = splits['test']
    predicted = candidate.predict([row['features'] for row in testing])
    tests = {
        'gradient_boosting': score([row['observed'] for row in testing], predicted),
        'last_known_price': score([row['observed'] for row in testing], [row['naive'] for row in testing]),
        'seasonal_naive': score([row['observed'] for row in testing], [row['seasonal_naive'] for row in testing]),
    }
    serial = compact_json(rows).encode('utf-8')
    data_hash = hashlib.sha256(serial).hexdigest()
    model_id = f'MARKET_{series_id}_{data_hash[:12]}_V1'
    ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)
    artifact = ARTIFACT_ROOT / f'{model_id}.joblib'
    payload = io.BytesIO()
    joblib.dump(candidate, payload)
    artifact_bytes = payload.getvalue()
    artifact_hash = hashlib.sha256(artifact_bytes).hexdigest()
    counts = {name: dict(count=len(part), start=part[0]['target_date'], end=part[-1]['target_date'],
                         first_origin=part[0]['origin_date'], last_origin=part[-1]['origin_date'])
              for name, part in splits.items()}
    report = dict(
        model_id=model_id, version=VERSION, algorithm='GradientBoostingRegressor', sklearn_version=sklearn.__version__,
        parameters=candidate.get_params(), features=list(FEATURES), source_id=series['source_id'],
        series_id=series_id, crop_id=series['crop_id'], market_id=series['market_id'], grade=series['grade'],
        quote_type=series['quote_type'], data_class='REAL', result_data_class='ESTIMATED',
        horizon=1, period_unit='calendar_months', unit='PKR/kg',
        observed_rows=len(rows), row_start=rows[0]['period_end'], row_end=rows[-1]['period_end'],
        data_sha256=data_hash, reference_file_sha256=sha256_file(ROOT / 'data/processed/market_prices.csv'),
        split_plan_sha256=sha256_file(ROOT / 'data/manifests/split_plan.json'),
        splits=counts, validation=validation_scores, test=tests, selected=selected,
        test_skill_pct_vs_persistence=(100 * (tests['last_known_price']['mae'] - tests[selected]['mae'])
                                      / tests['last_known_price']['mae']) if tests['last_known_price']['mae'] else None,
        artifact_path=artifact.relative_to(ROOT).as_posix(), artifact_sha256=artifact_hash,
        training_seconds=round(perf_counter() - start, 6),
        interval=None, interval_reason='No calibrated uncertainty interval is claimed.',
        limitations=['Monthly retail observation basis with unknown grade.',
                     'Publication timestamps are unavailable; historical observed availability is an assumption.',
                     'Rolling origins may use observations from earlier validation/test months as available history.',
                     'The candidate is fitted only on training targets. Test is untouched for selection.',
                     'Wholesale forecasts and seven-day forecasts remain unsupported.'],
        predictions=[dict(target_date=row['target_date'], origin_date=row['origin_date'], observed=row['observed'],
                          gradient_boosting=float(value), last_known_price=row['naive'],
                          seasonal_naive=row['seasonal_naive']) for row, value in zip(testing, predicted, strict=True)],
    )
    created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    registry = dict(model_id=model_id, algorithm='GradientBoostingRegressor', model_version=VERSION,
                    source_id=series['source_id'], training_data_version=data_hash,
                    features=compact_json(list(FEATURES)), split_dates=compact_json(counts),
                    metrics=compact_json({'validation': validation_scores, 'test': tests, 'selected': selected}),
                    coverage=compact_json({key: report[key] for key in ('series_id', 'crop_id', 'market_id', 'grade',
                                                                     'quote_type', 'horizon', 'period_unit')}),
                    artifact_path=report['artifact_path'], artifact_sha256=artifact_hash, created_at=created)
    with closing(connect(db)) as connection, transaction(connection):
        existing = connection.execute('SELECT artifact_sha256 FROM model_registry WHERE model_id=?', (model_id,)).fetchone()
        if existing:
            if existing['artifact_sha256'] != artifact_hash:
                raise ValueError('training replay changed an existing model artifact')
        else:
            columns = ','.join(registry)
            connection.execute(f'INSERT INTO model_registry ({columns}) VALUES ({",".join("?" for _ in registry)})',
                                tuple(registry.values()))
        # Publish verified bytes only after checking an existing registry edition.
        # A failed replacement rolls back a newly inserted model registration.
        with tempfile.NamedTemporaryFile(dir=ARTIFACT_ROOT, delete=False) as pending:
            temporary = Path(pending.name)
            try:
                pending.write(artifact_bytes)
                pending.close()
                os.replace(temporary, artifact)
            finally:
                pending.close()
                temporary.unlink(missing_ok=True)
    write_json(output, report)
    return report


def get_market_prices(crop_id, market_id, as_of, grade, quote_basis, db=DEFAULT_DB, freshness_days=7):
    as_of_date = iso_date(str(as_of))
    if freshness_days < 0:
        raise ValueError('freshness_days must be nonnegative')
    with closing(connect(db, readonly=True)) as connection:
        row = connection.execute('''SELECT * FROM market_prices WHERE crop_id=? AND market_id=? AND grade=?
            AND quote_type=? AND period_end <= ? ORDER BY period_end DESC LIMIT 1''',
            (crop_id, market_id, grade, quote_basis, as_of_date.isoformat())).fetchone()
    if row is None:
        return ToolResult(Status.NEEDS_INPUT, VERSION, errors=('No matching dated quote. Confirm crop form, grade and basis.',))
    quote = dict(row)
    age = (as_of_date - iso_date(quote['period_end'])).days
    quote.update(stale=age > freshness_days, age_days=age, guaranteed_offer=False)
    warnings = ['Historical source reference requires a confirmed executable quote and matching terms.']
    if quote['quote_type'].startswith('retail'):
        warnings.append('Retail reference has a distinct basis from a wholesale or farm-gate offer.')
    if quote['stale']:
        warnings.append('Reference exceeds the configured freshness threshold.')
    return ToolResult(Status.OK, VERSION, data=quote,
                      sources=(provenance(quote, quote['period_end'], (quote['price_id'],)),), warnings=tuple(warnings))


def forecast_market_price(series_id, as_of, horizon=1, period_unit='calendar_months', db=DEFAULT_DB):
    start = perf_counter()
    origin_date = iso_date(str(as_of))
    series = get_series(series_id)
    if series is None or series['frequency'] != 'monthly' or horizon != 1 or period_unit != 'calendar_months':
        return ToolResult(Status.UNSUPPORTED, VERSION, errors=('Only registered one-calendar-month series are supported.',))
    with closing(connect(db, readonly=True)) as connection:
        registry = connection.execute('SELECT * FROM model_registry WHERE model_version=? ORDER BY created_at DESC',
                                      (VERSION,)).fetchall()
        registered = next((dict(row) for row in registry if json.loads(row['coverage'])['series_id'] == series_id), None)
        rows = series_rows(connection, series)
    if registered is None:
        return ToolResult(Status.UNSUPPORTED, VERSION, errors=('No trained model registered for this series.',))
    split = json.loads(registered['split_dates'])
    if origin_date.isoformat() < split['train']['end']:
        return ToolResult(Status.UNSUPPORTED, VERSION, errors=('Requested origin precedes the trained model cutoff.',))
    available = [row for row in rows if row['period_end'] <= origin_date.isoformat()]
    if not available:
        return ToolResult(Status.NEEDS_INPUT, VERSION, errors=('No observations available at the requested origin.',))
    latest = available[-1]
    origin = monthly_index(iso_date(latest['period_end']))
    if monthly_index(origin_date) != origin:
        return ToolResult(Status.NEEDS_INPUT, VERSION, errors=('Current month-end observation unavailable; stale history.',))
    values = {monthly_index(iso_date(row['period_end'])): float(row['price_pkr_per_kg']) for row in available}
    features = features_at(values, origin)
    if features is None:
        return ToolResult(Status.UNSUPPORTED, VERSION, errors=('Required exact earlier calendar lags are missing.',))
    artifact = (ROOT / registered['artifact_path']).resolve()
    if not artifact.is_relative_to(ARTIFACT_ROOT.resolve()) or not artifact.is_file():
        return ToolResult(Status.BLOCKED, VERSION, errors=('Trusted local model artifact unavailable.',))
    if sha256_file(artifact) != registered['artifact_sha256']:
        return ToolResult(Status.BLOCKED, VERSION, errors=('Model artifact checksum mismatch.',))
    metrics = json.loads(registered['metrics'])
    selected = metrics['selected']
    if selected == 'last_known_price':
        prediction = values[origin]
    elif selected == 'seasonal_naive':
        if origin - 11 not in values:
            return ToolResult(Status.UNSUPPORTED, VERSION, errors=('Seasonal lag unavailable.',))
        prediction = values[origin - 11]
    else:
        candidate = joblib.load(artifact)
        prediction = float(candidate.predict([features])[0])
    if not math.isfinite(prediction) or prediction < 0:
        return ToolResult(Status.ERROR, VERSION, errors=('Invalid model prediction.',))
    return ToolResult(Status.OK, VERSION, data=dict(
        series_id=series_id, model_id=registered['model_id'], algorithm=selected, price_pkr_per_kg=str(prediction),
        crop_id=series['crop_id'], market_id=series['market_id'], grade=series['grade'], quote_type=series['quote_type'],
        origin=latest['period_end'], target=month_end(origin + 1).isoformat(), horizon=1, period_unit=period_unit,
        data_class='ESTIMATED', unit='PKR/kg', interval=None, seconds=round(perf_counter() - start, 6)),
        sources=(provenance(series, latest['period_end'], (latest['price_id'],)),),
        warnings=('Estimated monthly retail price, with uncertain future price and publication timing.',))
