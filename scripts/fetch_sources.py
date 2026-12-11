"""Fetch the approved immutable snapshots, without replacing mismatched data."""

import argparse
import os
import tempfile
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen

from core.data_files import ROOT, read_json, sha256_file


def fetch_snapshot(source, raw_dir):
    target = raw_dir / source['raw_file']
    expected = source['sha256']
    if target.exists():
        actual = sha256_file(target)
        if actual != expected:
            raise ValueError(f'{target} does not match the pinned snapshot: {actual}')
        return target
    raw_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=raw_dir, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            with urlopen(source['url'], timeout=45) as response:
                copyfileobj(response, handle)
            handle.close()
            actual = sha256_file(temporary)
            if actual != expected:
                raise ValueError(f'{source["source_id"]} changed: expected {expected}, received {actual}')
            os.replace(temporary, target)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, default=ROOT / 'data/raw')
    args = parser.parse_args()
    for source in read_json(ROOT / 'data/config/sources.json'):
        if source['pipeline_role'] in {'yield', 'price'}:
            path = fetch_snapshot(source, args.raw_dir)
            print(f'{source["source_id"]} {sha256_file(path)} {path}')


if __name__ == '__main__':
    main()
