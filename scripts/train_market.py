"""Train and evaluate a real observed market series using the Step 01 split."""

import argparse
from pathlib import Path

from core.data_files import ROOT
from models.market import DEFAULT_SERIES, train_market_model
from storage.database import DEFAULT_DB


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--series-id', default=DEFAULT_SERIES)
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/step02_model_metrics.json')
    args = parser.parse_args()
    report = train_market_model(args.db, args.series_id, args.output)
    print('Model', report['model_id'], 'selected', report['selected'])
    print('Validation', report['validation'])
    print('Test', report['test'])
    print('Splits', report['splits'])


if __name__ == '__main__':
    main()
