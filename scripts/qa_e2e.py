"""Actual local-network-denied service journey, fresh SQLite and report evidence."""
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import json
import socket
from tests.test_step04_integration import IntegratedAcceptance
from services.croptrace import certificate,aggregate_inventory
from services.farmer_reports import printable_report
from storage.database import connect,initialize


def run(output=Path('reports/e2e_evidence')):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    case=IntegratedAcceptance();case.setUp()
    try:
        with patch.object(socket.socket,'connect',side_effect=RuntimeError('Network denied in QA')):
            case.register()
            valuation=case.call('farmer','compare',dict(offers=case.offers(),as_of='2026-12-12'))
            receipt=case.call('farmer','record_sale',dict(scenario_id='S04',lot_id='LOT_S04',sale_id='SALE_Q05',quantity_kg=1200,
                price_pkr_per_kg='77.5',buyer_category='local_buyer',expected_version=2,confirmation_id='CONFIRM_Q05'),True)
            inventory=aggregate_inventory('S04',db=case.db).data
            cert=certificate('S04','LOT_S04',db=case.db).data
            farmer_trace=list(case.master.trace)
            initialize(case.db)
            assert aggregate_inventory('S04',db=case.db).data==inventory
            case.test_AT04_19_20_21_22_23_government_through_coordinator()
            policy=case.call('stabilization','report',dict(scenario_id='P01'))
            case.test_AT04_02_11_market_coverage_and_B04_brand()
        files={'zarai_certificate.html':cert['html'],'zarai_valuation.html':printable_report('Valuation',valuation),
            'zarai_receipt.html':printable_report('Simulated sale',receipt),'zarai_policy.html':policy['html'],'zarai_policy.csv':policy['csv']}
        for name,content in files.items():
            assert 'ZarAI' in content
            (output/name).write_text(content,encoding='utf-8')
        evidence=dict(status='PASS',network_guard='socket.socket.connect denied during all service actions',
            physical_wifi_disabled=False,browser_offline_tested=False,sqlite_reinitialize_persisted=True,
            valuation=valuation,receipt=receipt,inventory=inventory,policy_summary=policy['report']['fiscal_summary'],
            final_fund=policy['report']['fund'],trace=farmer_trace+case.master.trace)
        (output/'e2e_results.json').write_text(json.dumps(evidence,indent=2,default=str),encoding='utf-8')
        print(json.dumps({'status':'PASS','network_denied':True,'farmer_remaining_kg':inventory['rows'][0]['farm_held_kg'],
            'subsidy_paid_minor':policy['report']['fund']['paid_minor']}))
    finally:case.doCleanups()


if __name__=='__main__':run()
