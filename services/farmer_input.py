"""Validate a typed farmer draft before presenting material-field confirmation."""

from contextlib import closing
from core.catalog import load_forms
from core.contracts import FarmerDraft, Status, ToolResult
from core.units import number
from storage.database import DEFAULT_DB, connect


def validate_farmer_input(draft: FarmerDraft, catalogue_version='step01-v1', *, db=DEFAULT_DB):
    if catalogue_version != 'step01-v1':
        return ToolResult(Status.UNSUPPORTED, catalogue_version, errors=('Unknown catalogue version.',))
    missing = tuple(field for field in ('crop_id','district_id','season','period','acres')
                    if getattr(draft, field) is None)
    if missing:
        return ToolResult(Status.NEEDS_INPUT, catalogue_version, errors=('Confirm required fields: ' + ', '.join(missing),))
    try:
        if draft.crop_id not in load_forms():
            raise ValueError('Confirm a supported commodity form.')
        number(draft.acres, 'acres', positive=True)
        if draft.reported_harvest_kg is not None:
            number(draft.reported_harvest_kg, 'harvest')
        with closing(connect(db, readonly=True)) as connection:
            if not connection.execute('SELECT 1 FROM yield_references WHERE district_id=? LIMIT 1',
                                      (draft.district_id,)).fetchone():
                raise ValueError('Confirm a supported broad district.')
        if draft.ambiguities:
            raise ValueError('Resolve ambiguous material fields before confirmation.')
    except ValueError as exc:
        return ToolResult(Status.NEEDS_INPUT, catalogue_version, errors=(str(exc),))
    return ToolResult(Status.OK, catalogue_version, data=draft,
                      warnings=('Explicit material-field confirmation is required before registration.',))
