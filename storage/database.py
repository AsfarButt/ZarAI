"""Versioned SQLite initialization and immutable reference import."""

import json
import sqlite3
from contextlib import closing, contextmanager
from itertools import chain
from pathlib import Path

from core.data_files import ROOT, read_csv
from core.references import record_id

DEFAULT_DB = ROOT / 'data/local/fasalhaq.sqlite3'
SCHEMA_VERSION = 3
MIGRATIONS = {
    1: Path(__file__).with_name('migrations') / '001_initial.sql',
    2: Path(__file__).with_name('migrations') / '002_farmer.sql',
    3: Path(__file__).with_name('migrations') / '003_policy.sql',
}
TABLE_KEYS = {
    'sources': ('source_id',), 'crops': ('crop_id',), 'yield_references': ('reference_id',),
    'market_prices': ('price_id',), 'scenarios': ('scenario_id',),
    'farmers_demo': ('scenario_id', 'farmer_id'), 'crop_lots': ('scenario_id', 'lot_id'),
    'verification_events': ('scenario_id', 'event_id'), 'valuations': ('scenario_id', 'valuation_id'),
    'inventory_movements': ('scenario_id', 'movement_id'), 'sales': ('scenario_id', 'sale_id'),
    'annual_balances': ('scenario_id', 'crop_id'), 'trade_offers': ('scenario_id', 'offer_id'),
    'policy_plans': ('scenario_id', 'plan_id'), 'trade_events': ('scenario_id', 'event_id'),
    'fund_ledger': ('scenario_id', 'entry_id'), 'distribution_events': ('scenario_id', 'allocation_id'),
    'model_registry': ('model_id',), 'audit_events': ('audit_event_id',),
}


def connect(path=DEFAULT_DB, *, readonly=False):
    path = Path(path).resolve()
    if not readonly:
        path.parent.mkdir(parents=True, exist_ok=True)
    target = f'{path.as_uri()}?mode=ro' if readonly else str(path)
    connection = sqlite3.connect(target, uri=readonly, isolation_level=None, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute('PRAGMA foreign_keys = ON')
        connection.execute('PRAGMA recursive_triggers = ON')
        if connection.execute('PRAGMA foreign_keys').fetchone()[0] != 1:
            raise RuntimeError('SQLite foreign keys could not be enabled')
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def transaction(connection):
    connection.execute('BEGIN IMMEDIATE')
    try:
        yield connection
        connection.execute('COMMIT')
    except BaseException:
        if connection.in_transaction:
            connection.execute('ROLLBACK')
        raise


def migration_statements(path):
    pending = ''
    for line in path.read_text(encoding='utf-8').splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            yield pending
            pending = ''
    if any(line.strip() and not line.lstrip().startswith('--') for line in pending.splitlines()):
        raise ValueError(f'incomplete SQLite statement in {path}')


def initialize(path=DEFAULT_DB):
    with closing(connect(path)) as connection, transaction(connection):
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        if version > SCHEMA_VERSION:
            raise ValueError(f'database version {version} is newer than supported {SCHEMA_VERSION}')
        if version == 0 and connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone():
            raise ValueError('unversioned database is nonempty; refusing to migrate unrelated data')
        for target in range(version + 1, SCHEMA_VERSION + 1):
            for statement in migration_statements(MIGRATIONS[target]):
                connection.execute(statement)
            connection.execute(f'PRAGMA user_version = {target}')
    return SCHEMA_VERSION


def compact_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def insert_exact(connection, table, rows):
    """Insert trusted adapter rows or verify an exact replay inside a write transaction."""
    if not connection.in_transaction:
        raise RuntimeError('insert_exact requires a transaction')
    keys = TABLE_KEYS[table]
    stream = iter(rows)
    first = next(stream, None)
    if first is None:
        return 0
    columns = tuple(first)
    known = {row['name'] for row in connection.execute(f'PRAGMA table_info({table})')}
    if not set(columns) <= known or not set(keys) <= set(columns):
        raise ValueError(f'invalid columns for trusted table {table}')
    columns_sql = ', '.join(columns)
    conditions = ' AND '.join(f'{key} = ?' for key in keys)
    placeholders = ', '.join('?' for _ in columns)
    select = f'SELECT {columns_sql} FROM {table} WHERE {conditions}'
    insert = f'INSERT INTO {table} ({columns_sql}) VALUES ({placeholders})'
    count = 0
    for row in chain((first,), stream):
        if set(row) != set(columns):
            raise ValueError(f'inconsistent columns for trusted table {table}')
        primary_key = tuple(row[key] for key in keys)
        current = connection.execute(select, primary_key).fetchone()
        fields = tuple(row[col] for col in columns)
        if current is None:
            connection.execute(insert, fields)
        elif tuple(current) != fields:
            raise ValueError(f'{table} key {primary_key} conflicts with stored version')
        count += 1
    return count


def manifest_rows(path):
    integers = ('raw_rows', 'accepted_rows', 'quarantined_rows', 'deduplicated_rows', 'excluded_rows')
    for row in read_csv(path):
        for name in integers:
            row[name] = None if not row[name] else int(row[name])
        row['retrieved_at'] = row['retrieved_at'] or None
        yield row


def audit_import_rows(path, timestamps):
    for row in read_csv(path):
        sid = row['source_id']
        yield dict(
            audit_event_id=record_id('AUDIT_', sid, row['source_row'], row['outcome'], row['reason']),
            scenario_id=None, source_id=sid, entity_type='source_row', entity_id=row['source_row'],
            transition=row['reason'], tool='normalize_references', tool_version='step01-v1',
            actor_role='foundation_pipeline', occurred_at=timestamps[sid], validation_outcome=row['outcome'],
            details=row['details'],
        )


def import_references(connection, data_root):
    with transaction(connection):
        sources = list(manifest_rows(data_root / 'manifests/sources.csv'))
        paths = {
            'crops': 'processed/crop_catalog.csv', 'yield_references': 'processed/yield_references.csv',
            'market_prices': 'processed/market_prices.csv',
        }
        counts = dict(sources=insert_exact(connection, 'sources', sources))
        for table, relative in paths.items():
            counts[table] = insert_exact(connection, table, read_csv(data_root / relative))
        timestamps = {row['source_id']: row['retrieved_at'] for row in sources}
        counts['audit_events'] = insert_exact(connection, 'audit_events', audit_import_rows(
            data_root / 'manifests/normalization_audit.csv', timestamps,
        ))
        if any(counts[key] == 0 for key in paths):
            raise ValueError('reference import requires nonempty catalogue, yield, and price tables')
    return counts


def reset_simulated_scenario(connection, scenario_id, new_id, created_at):
    """Fork the selected fictional inputs under a fresh ID; preserve the original history."""
    with transaction(connection):
        original = connection.execute('SELECT * FROM scenarios WHERE scenario_id = ?', (scenario_id,)).fetchone()
        if original is None or original['data_class'] != 'SIMULATED':
            raise ValueError('reset requires an existing simulated scenario')
        if new_id == scenario_id or connection.execute(
            'SELECT 1 FROM scenarios WHERE scenario_id = ?', (new_id,)
        ).fetchone():
            raise ValueError('reset target must be a fresh scenario ID')
        replacement = dict(original, scenario_id=new_id, parent_scenario_id=scenario_id,
                           scenario_version=original['scenario_version'] + 1, created_at=created_at)
        copied = () if original['supply_basis'] == 'registered_cohort' else ('annual_balances', 'trade_offers')
        if not copied:
            replacement['coverage'] = 'Empty fictional registry after reset; no harvested lots yet'
        insert_exact(connection, 'scenarios', [replacement])
        for table in copied:
            result = connection.execute(f'SELECT * FROM {table} WHERE scenario_id = ?', (scenario_id,))
            insert_exact(connection, table, (dict(row, scenario_id=new_id) for row in result))
        audit_event = dict(
            audit_event_id=record_id('AUDIT_', 'scenario_reset', scenario_id, new_id),
            scenario_id=new_id, source_id=original['source_id'], entity_type='scenario', entity_id=new_id,
            transition='isolated_reset', tool='reset_simulated_scenario', tool_version='step01-v1',
            actor_role='foundation_operator', occurred_at=created_at, validation_outcome='created',
            details=compact_json({'parent': scenario_id, 'copied': list(copied)}),
        )
        insert_exact(connection, 'audit_events', [audit_event])
    return new_id
