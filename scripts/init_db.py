"""Initialize the versioned shared SQLite database and replay trusted inputs."""

import argparse
from contextlib import closing
from pathlib import Path

from core.data_files import ROOT
from storage.database import DEFAULT_DB, connect, import_references, initialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--data-root', type=Path, default=ROOT / 'data')
    parser.add_argument('--reference-only', action='store_true')
    args = parser.parse_args()
    version = initialize(args.db)
    with closing(connect(args.db)) as connection:
        counts = import_references(connection, args.data_root)
        print(f'SQLite schema {version}: {args.db.resolve()}')
        print('Reference and audit input records:', counts)
        if not args.reference_only:
            from storage.demo_seed import import_demo

            print('Fictional input records:', import_demo(connection, args.data_root))


if __name__ == '__main__':
    main()
