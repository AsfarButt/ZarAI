"""Isolated ZarAI integration oracle and newly branded report/trace artifacts."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from tests.test_step04_integration import IntegratedAcceptance
from services.croptrace import certificate
from services.farmer_reports import printable_report


def run():
    output=Path('reports/step04');output.mkdir(parents=True,exist_ok=True)
    fixture=IntegratedAcceptance();fixture.setUp()
    try:
        fixture.register()
        valuation=fixture.call('farmer','compare',dict(offers=fixture.offers(),as_of='2026-12-12'))
        trace=list(fixture.master.trace)
        receipt=fixture.call('farmer','record_sale',dict(scenario_id='S04',lot_id='LOT_S04',sale_id='SALE_REPORT',quantity_kg=1200,
            price_pkr_per_kg='77.5',buyer_category='local_buyer',expected_version=2,confirmation_id='CONFIRM_REPORT'),True)
        fixture.test_AT04_19_20_21_22_23_government_through_coordinator()
        report=fixture.call('stabilization','report',dict(scenario_id='P01'))
        cert=certificate('S04','LOT_S04',db=fixture.db).data
        artifacts={'zarai_certificate.html':cert['html'],'zarai_valuation.html':printable_report('Valuation',valuation),
            'zarai_receipt.html':printable_report('Simulated sale receipt',receipt),
            'zarai_policy.html':report['html'],'zarai_policy.csv':report['csv']}
        for filename,content in artifacts.items():
            assert 'ZarAI' in content
            (output/filename).write_text(content,encoding='utf-8')
        evidence=dict(valuation=valuation,receipt=receipt,policy_fiscal_summary=report['report']['fiscal_summary'],
                      final_fund=report['report']['fund'],trace=trace+fixture.master.trace,offline_local_services=True)
        (output/'integrated_smoke.json').write_text(json.dumps(evidence,default=str,indent=2),encoding='utf-8')
        print(json.dumps({'farmer_local_pkr':valuation['options'][0]['net_pkr'],'mandi_net_pkr':valuation['options'][1]['net_pkr'],
            'paid_subsidy_minor':report['report']['fund']['paid_minor'],'reports':len(artifacts),'status':'passed'}))
    finally:fixture.doCleanups()


if __name__=='__main__':run()
