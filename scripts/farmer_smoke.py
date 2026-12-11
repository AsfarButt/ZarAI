"""Execute a fictional farmer workflow in a fresh isolated SQLite database."""

import argparse
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import tempfile

from agents.farmer import FarmerAgent
from core.data_files import ROOT, write_json
from core.voice import generate_urdu_report, synthesize_urdu
from services.croptrace import (aggregate_inventory, certificate, get_lot, register_lot,
                                review_lot, reverse_sale)
from services.farmer_reports import printable_report, save_valuation
from services.valuation import Offer, input_digest
from storage.database import connect, initialize, import_references, reset_simulated_scenario
from storage.demo_seed import import_demo


def checked(result):
    if result.status != 'ok':
        raise RuntimeError(result.errors)
    return result.data


def execute(db):
    initialize(db)
    with closing(connect(db)) as connection:
        import_references(connection, ROOT / 'data')
        import_demo(connection, ROOT / 'data')
        reset_simulated_scenario(connection, 'FARM_COHORT_V1', 'S02_SMOKE', '2026-12-12T00:00:00Z')
    registered = checked(register_lot('S02_SMOKE', 'LOT_SMOKE', 'FARM_SMOKE', 'WHEAT_GRAIN',
                         'PK_PB_PBS_034', 'RABI', '2025-26', '3', '4800', confirmed=True, db=db))
    approved = checked(review_lot('S02_SMOKE', 'LOT_SMOKE', True, 'Explicit fictional reviewer check',
                                 registered['lot_version'], confirmed=True, resolve_flags=True, db=db))
    cert = checked(certificate('S02_SMOKE', 'LOT_SMOKE', db=db))
    common = dict(crop_id='WHEAT_GRAIN', grade='fictional_same_grade', quantity_kg='4800',
                  as_of='2026-12-12', source_id='STEP01_SIMULATION_V1', data_class='SIMULATED',
                  quality_deduction_pkr='0')
    offers = [Offer('local', price_pkr_per_kg='77.5', basis='fictional_farm_gate', transport_pkr='0',
                    other_pkr='0', commission_rate='0', **common),
              Offer('mandi', price_pkr_per_kg='92.5', basis='fictional_wholesale', transport_pkr='12000',
                    other_pkr='3000', commission_rate='0.02', **common)]
    agent = FarmerAgent()
    valuation = agent.compare(offers, '2026-12-12')
    data = checked(valuation)
    assert Decimal(data['options'][1]['net_pkr']) == 420120
    assert Decimal(data['additional_pkr']) == 48120
    persisted = checked(save_valuation('S02_SMOKE', 'LOT_SMOKE', valuation, valuation.input_version,
                                      expected_lot_version=approved['lot_version'], db=db))
    payload = dict(scenario_id='S02_SMOKE', lot_id='LOT_SMOKE', sale_id='SALE_SMOKE',
                   quantity_kg='2000', price_pkr_per_kg='77.5', buyer_category='local_buyer',
                   expected_version=approved['lot_version'], confirmation_id='CONFIRM_SMOKE')
    sale = checked(agent.record_sale(payload, input_digest(payload), db=db))
    checked(agent.record_sale(payload, input_digest(payload), db=db))
    totals = checked(aggregate_inventory('S02_SMOKE', db=db))
    row = totals['rows'][0]
    assert tuple(Decimal(row[name]) for name in ('confirmed_kg','farm_held_kg','market_held_kg')) == (4800,2800,2000)
    reversed_sale = checked(reverse_sale('S02_SMOKE', 'SALE_SMOKE', 'REVERSE_SMOKE',
                           'Fictional cancellation', sale['lot_version'], confirmed=True, db=db))
    text = generate_urdu_report(dict(quantity_kg='4800', local_net_pkr=data['options'][0]['net_pkr'],
               alternative_net_pkr=data['options'][1]['net_pkr'],
               counteroffer_pkr_per_maund=data['counteroffer_pkr_per_maund']), 'WHEAT_GRAIN')
    audio = synthesize_urdu(text)
    return dict(scenario_id='S02_SMOKE', registered=registered, certificate_label=cert['label'],
                valuation=data, valuation_id=persisted['valuation_id'], sale=sale,
                aggregate_after_sale=totals, reversal=reversed_sale, spoken_text=text,
                dynamic_audio_bytes=len(audio), tool_trace=agent.trace,
                printable_report_bytes=len(printable_report('Fictional farmer valuation', data).encode()),
                human_playback_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/step02_smoke.json')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='fasalhaq-step02-') as directory:
        report = execute(Path(directory) / 'farmer.sqlite3')
    write_json(args.output, report)
    print('Fictional registration, approval, valuation, sale, replay and reversal passed.')
    print('Report', args.output, 'dynamic WAV bytes', report['dynamic_audio_bytes'])


if __name__ == '__main__':
    main()
