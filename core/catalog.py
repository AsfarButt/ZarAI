"""Read stable commodity forms and resolve spelling without cross-form conversion."""

import csv
import unicodedata
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / 'data' / 'config' / 'crop_forms.csv'


def load_forms(path=CATALOG):
    with path.open(encoding='utf-8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    forms = {row['crop_id']: row for row in rows}
    if len(forms) != len(rows) or not all(forms):
        raise ValueError('crop form IDs must be nonempty and unique')
    return forms


def alias_key(label):
    normalized = unicodedata.normalize('NFKC', label).casefold()
    return ' '.join(normalized.split())


def resolve_form(label, forms):
    key = alias_key(label)
    matches = []
    for crop_id, row in forms.items():
        names = [crop_id, row['label_en'], row['label_ur'], *row['aliases'].split('|')]
        if any(key == alias_key(name) for name in names if name):
            matches.append(crop_id)
    if len(matches) != 1:
        raise ValueError('commodity form is unknown or ambiguous')
    return matches[0]


def require_same_form(left, right, forms):
    if left != right or left not in forms:
        raise ValueError('commodity forms differ or are unknown')
