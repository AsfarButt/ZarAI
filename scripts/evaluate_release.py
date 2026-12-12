"""Reproduce existing real holdout metrics and measure fictional task/solver correctness.

No retraining, manual-time claim, or publication occurs. All policy fixtures are simulated.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contextlib import closing
from dataclasses import replace
from datetime import datetime,timezone
from decimal import Decimal
import csv
import hashlib
import json
import math
import platform
from time import perf_counter
import tempfile
import joblib

from core.data_files import ROOT,read_json,sha256_file
from services.valuation import Offer,compare_sale_options
from services.government_balance import load_snapshot,snapshot_digest
from services.trade_optimizer import optimize_trade_plan
from models.market import get_series,series_rows,examples,features_at,monthly_index
from storage.database import DEFAULT_DB,connect,compact_json
from tests.test_simulation_storage import seed_db


def metric(actual,predicted):
    if len(actual)!=len(predicted) or not actual:raise ValueError('Matched nonempty samples required')
    errors=[float(y)-float(p) for y,p in zip(actual,predicted,strict=True)]
    return dict(mae=sum(abs(e) for e in errors)/len(errors),rmse=math.sqrt(sum(e*e for e in errors)/len(errors)))


def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def farmer_cases():
    local=Offer('local','WHEAT_GRAIN','confirmed_equal','4800','77.5','2026-12-12','fictional_farm_gate',
        'STEP01_SIMULATION_V1','SIMULATED','0','0','0','0')
    mandi=replace(local,offer_id='mandi',price_pkr_per_kg='92.5',basis='fictional_wholesale',
        transport_pkr='12000',other_pkr='3000',commission_rate='0.02')
    changes=[(local,mandi,372000,420120,'compare_alternative'),
        (replace(local,price_pkr_per_kg='90'),mandi,432000,420120,'local_competitive'),
        (local,replace(mandi,transport_pkr='65000'),372000,367120,'local_competitive'),
        (replace(local,price_pkr_per_kg='87.525'),mandi,420120,420120,'local_competitive'),
        (local,replace(mandi,transport_available=False),372000,420120,'no_feasible_alternative')]
    rows=[]
    for index,(buyer,alternative,expected_local,expected_mandi,expected_action) in enumerate(changes,1):
        started=perf_counter();result=compare_sale_options([buyer,alternative],'2026-12-12');elapsed=perf_counter()-started
        data=result.data or {};options=data.get('options',[])
        correct=(result.status=='ok' and Decimal(options[0]['net_pkr'])==expected_local
            and Decimal(options[1]['net_pkr'])==expected_mandi and data['action']==expected_action)
        if index==1:correct=correct and Decimal(data['additional_pkr'])==48120 and Decimal(data['counteroffer_pkr_per_maund'])==3501
        if index in (4,5):correct=correct and data['counteroffer_pkr_per_maund'] is None
        rows.append(dict(case=f'V{index}',data_class='SIMULATED',input_mode='automated backend structured arguments',
            manual_seconds='NOT_RUN',manual_correct='NOT_RUN',app_compute_seconds=round(elapsed,9),
            app_task_human_seconds='NOT_RUN',correct=correct,expected_local_pkr=expected_local,expected_mandi_pkr=expected_mandi,
            actual_local_pkr=options[0]['net_pkr'] if options else '',actual_mandi_pkr=options[1]['net_pkr'] if options else '',
            expected_action=expected_action,actual_action=data.get('action'),input_digest=result.input_version,
            notes='Compute latency excludes human input and lookup; V5 theoretical mandi amount is explicitly infeasible. No manual time savings measured.'))
    return rows


def model_holdout():
    prior=read_json(ROOT/'reports/step02_model_metrics.json');artifact=ROOT/prior['artifact_path']
    artifact_valid=sha256_file(artifact)==prior['artifact_sha256']
    if not artifact_valid:raise ValueError('Team model checksum changed; refusing deserialization')
    series=get_series(prior['series_id'])
    with closing(connect(DEFAULT_DB,readonly=True)) as connection:observed=series_rows(connection,series)
    data_hash=hashlib.sha256(compact_json(observed).encode()).hexdigest()
    samples=examples(observed);cutoff=prior['splits']['validation']['end']
    testing=[row for row in samples if row['target_date']>cutoff]
    candidate=joblib.load(artifact)  # Only checksum-verified team artifact; no visitor loading.
    started=perf_counter();predicted=candidate.predict([row['features'] for row in testing]);elapsed=perf_counter()-started
    actual=[row['observed'] for row in testing]
    methods={'gradient_boosting':list(predicted),'last_known_price':[row['naive'] for row in testing],
        'seasonal_naive':[row['seasonal_naive'] for row in testing]}
    naive=metric(actual,methods['last_known_price']);rows=[]
    for method,values in methods.items():
        score=metric(actual,values)
        rows.append(dict(model_id=prior['model_id'],method=method,selected=method==prior['selected'],
            source_id=prior['source_id'],crop_id=prior['crop_id'],market_id=prior['market_id'],grade=prior['grade'],
            price_basis=prior['quote_type'],unit=prior['unit'],horizon=prior['horizon'],period_unit=prior['period_unit'],
            test_n=len(testing),test_start=testing[0]['target_date'],test_end=testing[-1]['target_date'],
            train_n=prior['splits']['train']['count'],train_end=prior['splits']['train']['end'],
            validation_n=prior['splits']['validation']['count'],validation_end=cutoff,
            mae=score['mae'],rmse=score['rmse'],skill_pct_vs_last_known=100*(naive['mae']-score['mae'])/naive['mae'],
            metrics_match_prior=all(abs(score[key]-prior['test'][method][key])<1e-9 for key in ('mae','rmse')),
            artifact_sha256=sha256_file(artifact),artifact_hash_verified=artifact_valid,
            data_sha256=data_hash,data_hash_matches_prior=data_hash==prior['data_sha256'],
            prediction_batch_seconds=round(elapsed,9) if method=='gradient_boosting' else '',
            limitations='Monthly retail wheat only; UNKNOWN grade; no evaluated seven-day/wholesale forecast or calibrated intervals; historical publication availability assumed.'))
    # Independent feature causality check: perturb observations strictly after an actual test origin.
    values={monthly_index(__import__('datetime').date.fromisoformat(row['period_end'])):float(row['price_pkr_per_kg']) for row in observed}
    origin=monthly_index(__import__('datetime').date.fromisoformat(testing[0]['origin_date']))
    before=features_at(values,origin);future=dict(values);future.update({key:price+999999 for key,price in values.items() if key>origin})
    causality=(before==features_at(future,origin))
    chronological=(prior['splits']['train']['end']<prior['splits']['validation']['start']
        and prior['splits']['validation']['end']<prior['splits']['test']['start']
        and all(row['origin_date']<row['target_date'] for row in testing))
    return rows,dict(artifact_hash_verified=artifact_valid,data_hash_matches_prior=data_hash==prior['data_sha256'],
        chronological=chronological,future_perturbation_feature_independence=causality,
        selected_from_validation_unchanged=prior['selected'],no_retraining=True,
        split_plan_hash_matches_prior=sha256_file(ROOT/'data/manifests/split_plan.json')==prior['split_plan_sha256'])


def policy_cases():
    rows=[]
    with tempfile.TemporaryDirectory(prefix='zarai-qa-policy-') as directory:
        db=Path(directory)/'isolated.sqlite3';seed_db(db)
        for index in range(1,13):
            sid=f'P{index:02}';snapshot=load_snapshot(sid,db=db);started=perf_counter();plan=optimize_trade_plan(snapshot);elapsed=perf_counter()-started
            exports=sum(Decimal(row['quantity_t']) for row in plan['flows'] if row['direction']=='export')
            imports=sum(Decimal(row['quantity_t']) for row in plan['flows'] if row['direction']=='import')
            unmet=sum(Decimal(row['protected_unmet_t']) for row in plan['unmet_needs'])
            baseline=sum(Decimal(row['domestic_unmet_t'])+Decimal(row['reserve_unmet_t']) for row in plan['baselines']['no_intervention']['unmet_needs'])
            rows.append(dict(scenario_id=sid,input_digest=snapshot_digest(snapshot),data_class='SIMULATED',
                solver=plan['solver'],status=plan['solver_status'],independent_valid=plan['validation']['valid'],
                solve_seconds=round(elapsed,9),export_t=str(exports),import_t=str(imports),
                no_intervention_protected_unmet_t=str(baseline),trade_protected_unmet_t=str(unmet),
                feasible_no_subsidy_protected_unmet_t=str(unmet),
                projected_profit_pkr=plan['totals']['commercial_profit_pkr'],
                projected_public_contribution_pkr=plan['totals']['projected_contribution_pkr'],
                projected_fund_pkr=plan['totals']['projected_fund_pkr'],
                import_financing_pkr=plan['totals']['import_invoice_pkr'],import_fx_usd=plan['totals']['import_fx_usd'],
                actual_collected_cash_pkr='0',actual_arrived_import_kg='0',
                notes='Proposal-only solve: no settlements/arrivals. Existing fixture definitions preserved; P07 actual supplier cap2000t/export cap4000t; explicit3000t variant remains in regression tests.'))
    return rows


def main():
    farmer=farmer_cases();models,audit=model_holdout();policy=policy_cases()
    write_csv(ROOT/'reports/farmer_value_benchmark.csv',farmer)
    write_csv(ROOT/'reports/model_evaluation.csv',models)
    write_csv(ROOT/'reports/policy_evaluation.csv',policy)
    report=dict(at_utc=datetime.now(timezone.utc).isoformat(),python=sys.version,platform=platform.platform(),
        processor=platform.processor(),benchmark_conditions='Existing local venv; backend compute only; no human input, manual timing or network disconnect measurement.',
        farmer_tasks_correct=sum(row['correct'] for row in farmer),farmer_tasks_attempted=len(farmer),
        manual_app_time_savings='NOT_MEASURED',model_audit=audit,model_metrics=models,
        policy_valid=sum(row['independent_valid'] for row in policy),policy_attempted=len(policy),
        metric_fixture=metric([100,110,120],[105,108,115]),
        limitations=['Fictional valuation/policy task correctness is not field impact.',
            'Real-data model evaluation covers one monthly retail wheat series; persistence baseline is selected.',
            'No live seven-day or wholesale model, human timing or actual consumer savings claim.'])
    path=ROOT/'reports/step05_evaluation.json';path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('farmer_tasks_correct','farmer_tasks_attempted','policy_valid','policy_attempted','model_audit')}))
    if not (report['farmer_tasks_correct']==5 and report['policy_valid']==12
            and all(row['metrics_match_prior'] for row in models)
            and all(audit[key] for key in ('artifact_hash_verified','data_hash_matches_prior','chronological','future_perturbation_feature_independence'))):
        raise ValueError('Release evaluation found a correctness or evidence-version mismatch; inspect the saved report')
    return report


if __name__=='__main__':main()
