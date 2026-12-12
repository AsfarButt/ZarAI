"""Execute acceptance methods, map evidence to the32 assigned cases, evaluate12 real solves."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import statistics
import unittest
from core.data_files import ROOT
from services.government_balance import load_snapshot
from services.trade_optimizer import optimize_trade_plan


class EvidenceResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.outcomes={}
    def addSuccess(self,test):
        super().addSuccess(test);self.outcomes[test.id()]='PASS'
    def addFailure(self,test,err):
        super().addFailure(test,err);self.outcomes[test.id()]='FAIL'
    def addError(self,test,err):
        super().addError(test,err);self.outcomes[test.id()]='FAIL'


def main():
    output=ROOT/'reports/step03';output.mkdir(parents=True,exist_ok=True)
    modules=['tests.test_step03_'+name for name in ['solver','execution','distribution','integration']]
    suite=unittest.defaultTestLoader.loadTestsFromNames(modules)
    with (output/'acceptance_tests.txt').open('w',encoding='utf-8') as log:
        result=unittest.TextTestRunner(stream=log,verbosity=2,resultclass=EvidenceResult).run(suite)
    # Explicit links avoid inventing32 one-to-one unittest methods; several cases need multiple methods.
    names={
      1:['test_G03_01_registry'],2:['test_G03_02_correction'],3:['test_G03_03_04'],4:['test_G03_03_04'],
      5:['test_G03_05'],6:['test_G03_06'],7:['test_G03_07'],8:['test_G03_08'],9:['test_G03_09'],
      10:['test_G03_10'],11:['test_G03_11'],12:['test_G03_12'],13:['test_G03_13'],14:['test_G03_14','test_stale_inputs'],
      15:['test_G03_15'],16:['test_canonical_profit'],17:['test_partial_collection'],18:['test_zero_contribution'],
      19:['test_canonical_profit','test_g03_19_20'],20:['test_g03_19_20'],21:['test_g03_21','test_order_payment'],
      22:['test_g03_22'],23:['test_g03_23'],24:['test_g03_24','test_g03_19_20'],25:['test_g03_25_27'],
      26:['test_g03_26'],27:['test_g03_25_27'],28:['test_g03_28','test_concurrent_replay'],29:['test_G03_29'],
      30:['test_G03_30','test_g03_30'],31:['test_G03_31'],32:['test_G03_32','test_realized_snapshot']}
    acceptance=[]
    for number,prefixes in names.items():
        evidence=[];missing=[]
        for prefix in prefixes:
            found=[test for test in result.outcomes if test.rsplit('.',1)[-1].startswith(prefix)]
            if not found:missing.append(prefix)
            evidence.extend(found)
        status='NOT_RUN' if missing else ('PASS' if all(result.outcomes[test]=='PASS' for test in evidence) else 'FAIL')
        acceptance.append(dict(id=f'G03-{number:02}',status=status,evidence=evidence,missing=missing))
    solves=[]
    for index in range(1,13):
        sid=f'P{index:02}';plan=optimize_trade_plan(load_snapshot(sid))
        solves.append({key:plan[key] for key in ['scenario_id','solver_status','seconds','flows','unmet_needs','totals','baselines','validation']})
    report=dict(tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        acceptance=acceptance,actual_test_outcomes=result.outcomes,scenario_solves=solves,
        median_solver_seconds=statistics.median(row['seconds'] for row in solves),
        limitations=['Fictional national snapshots and trade terms; no actual external trades or consumer impact.',
          'State-based tool agents; no new LLM or government forecasting accuracy claim.'])
    (output/'evaluation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    lines=['# Step 03 actual acceptance evidence','',
        f'Executed {result.testsRun} test methods: {result.testsRun-len(result.failures)-len(result.errors)} passed, {len(result.failures)} failed, {len(result.errors)} errors.',
        'Acceptance cases may link to several independently executed methods. Simulation fixture results are not real-world outcomes.','',
        '| Acceptance case | Status | Executed evidence methods |','|---|---|---|']
    for row in acceptance:
        lines.append('| '+row['id']+' | '+row['status']+' | '+'; '.join(test.rsplit('.',1)[-1] for test in row['evidence'])+' |')
    lines+=['','## Actual policy solves','',
        '| Scenario | Status | Export t | Import t | Protected unmet t | Solver seconds |',
        '|---|---|---:|---:|---:|---:|']
    from decimal import Decimal
    for row in solves:
        quantities={direction:sum(Decimal(flow['quantity_t']) for flow in row['flows'] if flow['direction']==direction) for direction in ('export','import')}
        unmet=sum(Decimal(item['protected_unmet_t']) for item in row['unmet_needs'])
        lines.append(f"| {row['scenario_id']} | {row['solver_status']} | {quantities['export']} | {quantities['import']} | {unmet} | {row['seconds']} |")
    lines+=['',f"Observed median solver time: {report['median_solver_seconds']:.6f} seconds. This is local fixture timing, not a production SLA.",
        '','Identical-input no-intervention and feasible-trade-without-subsidy baselines, raw totals and independent validations are in evaluation.json.',
        '','Earlier repaired failures: old positional SQL fixture after schema migration; missing cohort adapter; runner approval-ID collision on repeated runs; UTF-16 test-log scan. Final logs supersede those failures, without claiming they never occurred.']
    (output/'test_results.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'acceptance_passed':sum(row['status']=='PASS' for row in acceptance),'median_solver_seconds':report['median_solver_seconds']}))
    return 0 if result.wasSuccessful() and all(row['status']=='PASS' for row in acceptance) else 1


if __name__=='__main__':sys.exit(main())
