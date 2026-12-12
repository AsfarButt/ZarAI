"""Bounded release rehearsal: actual UI, restart health, independent oracles and local tools."""
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter,sleep
from urllib.request import urlopen
from streamlit.testing.v1 import AppTest
from scripts.evaluate_release import farmer_cases,policy_cases
from scripts.qa_e2e import run as e2e


def run():
    output=Path('reports/step06');output.mkdir(parents=True,exist_ok=True)
    started=perf_counter();health=[]
    with (output/'server.log').open('w',encoding='utf-8') as log:
        for _ in range(2):
            process=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.headless=true',
                '--server.address=127.0.0.1','--server.port=18506','--browser.gatherUsageStats=false'],
                stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                for attempt in range(20):
                    try:
                        with urlopen('http://127.0.0.1:18506/_stcore/health',timeout=1) as reply:
                            health.append(reply.status);break
                    except OSError:sleep(.2)
                else:raise RuntimeError('Temporary server failed startup')
            finally:process.terminate();process.wait(timeout=10)
    app=AppTest.from_file('app.py',default_timeout=20).run();assert not app.exception
    next(x for x in app.selectbox if 'existing fictional lot' in x.label).set_value('LOT_000001').run()
    next(x for x in app.checkbox if 'Confirm matching grade' in x.label).check().run();assert not app.exception
    farmer_ui_valid=any(row['agent']=='farmer' for row in app.session_state['_master'].trace)
    next(x for x in app.radio if 'Portal' in x.label).set_value('حکومتی منصوبہ بندی · Government').run()
    next(x for x in app.button if x.label=='Create revised scenario').click().run()
    next(x for x in app.button if x.label=='Solve and independently validate trade plan').click().run()
    assert not app.exception
    plan=app.session_state['policy_plan'];assert plan['validation']['valid']
    farmer=farmer_cases();policy=policy_cases()
    e2e(output/'e2e')
    report=dict(rehearsal_mode='Automated actual AppTest UI + full socket-blocked domain lifecycle; no narrated/video rehearsal claim',
        elapsed_seconds=perf_counter()-started,server_start_restart_health=health,farmer_ui_actual_tool=farmer_ui_valid,
        government_ui_plan_id=plan['plan_id'],government_ui_valid=plan['validation']['valid'],
        farmer_tasks_correct=sum(row['correct'] for row in farmer),farmer_tasks_total=len(farmer),
        policy_valid=sum(row['independent_valid'] for row in policy),policy_total=len(policy),
        farmer=farmer,policy=policy,human_120_second_rehearsal=False,video_recorded=False,
        physical_wifi_disabled=False,actual_microphone_denial=False)
    assert farmer_ui_valid and report['farmer_tasks_correct']==5 and report['policy_valid']==12
    (output/'rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('elapsed_seconds','server_start_restart_health','farmer_tasks_correct','policy_valid')}))


if __name__=='__main__':run()
