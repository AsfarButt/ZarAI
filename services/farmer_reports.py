"""Local printable reports and confirmed valuation persistence."""

from contextlib import closing
from datetime import datetime, timezone
from html import escape
from uuid import uuid4

from core.contracts import Status, ToolResult
from core.branding import PRODUCT_NAME, SIMULATION_NOTICE
from services.valuation import validate_valuation
from storage.database import DEFAULT_DB, compact_json, connect, transaction


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def save_valuation(scenario_id, lot_id, result, confirmed_digest, *, expected_lot_version=None, db=DEFAULT_DB):
    if result.status != Status.OK or confirmed_digest != result.input_version:
        return ToolResult(Status.BLOCKED, result.input_version, errors=('Confirm the unchanged valuation inputs.',))
    validate_valuation(result.data)
    with closing(connect(db)) as connection, transaction(connection):
        lot = connection.execute('SELECT * FROM crop_lots WHERE scenario_id=? AND lot_id=?',
                                 (scenario_id, lot_id)).fetchone()
        if not lot or lot['crop_id'] != result.data['crop_id']:
            return ToolResult(Status.BLOCKED, result.input_version, errors=('Valuation lot or form differs.',))
        if expected_lot_version is None or lot['lot_version'] != expected_lot_version:
            return ToolResult(Status.BLOCKED, result.input_version, errors=('Reload the lot and confirm its current version.',))
        if lot['actual_kg'] is None and not result.data['provisional']:
            return ToolResult(Status.BLOCKED, result.input_version, errors=('Actual harvest is unconfirmed.',))
        cap = lot['estimated_kg'] if result.data['provisional'] else lot['actual_kg']
        from decimal import Decimal

        if Decimal(result.data['quantity_kg']) > Decimal(str(cap)):
            return ToolResult(Status.BLOCKED, result.input_version, errors=('Valuation exceeds declared harvest.',))
        version = connection.execute('SELECT scenario_version FROM scenarios WHERE scenario_id=?', (scenario_id,)).fetchone()[0]
        identifier = 'VALUE_' + uuid4().hex
        connection.execute('INSERT INTO valuations VALUES (?,?,?,?,?,?,?,?,?,?,?)', (
            scenario_id, identifier, lot_id, version, None, compact_json(result.data['source_ids']),
            compact_json(result.data['inputs']), compact_json(result.data['options']), compact_json(result.data),
            compact_json({'warnings': list(result.warnings)}), result.data['as_of']))
        connection.execute('INSERT INTO audit_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?)', (
            'AUDIT_' + uuid4().hex, scenario_id, None, 'valuation', identifier, 'confirmed',
            'save_valuation', 'step02-v1', 'fictional_farmer', now(), 'ok',
            compact_json({'input_digest': confirmed_digest, 'lot_id': lot_id})))
    return ToolResult(Status.OK, result.input_version, data={'valuation_id': identifier, **result.data})


def printable_report(title, data):
    import json

    label = 'SIMULATED POLICY — DATA CONSISTENCY CHECKED — NOT AN OFFICIAL CERTIFICATE'
    body = escape(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    return ('<!doctype html><html lang="ur" dir="rtl"><meta charset="utf-8">'
            '<style>body{font:20px sans-serif;max-width:960px;margin:32px auto}pre{white-space:pre-wrap}</style>'
            f'<title>{PRODUCT_NAME} — {escape(title)}</title><h1>{PRODUCT_NAME} — {escape(title)}</h1>'
            f'<p>{escape(SIMULATION_NOTICE)}</p><p>{label}</p><pre>{body}</pre></html>')
