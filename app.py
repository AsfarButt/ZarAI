"""ZarAI single application; both portal views share the existing backend."""
from pathlib import Path
import runpy
import streamlit as st
from core.branding import PRODUCT_NAME,SIMULATION_NOTICE
from agents.orchestrator import MasterOrchestrator
from ui.theme import apply_theme
from contextlib import closing
from storage.database import DEFAULT_DB,connect,initialize

st.set_page_config(page_title=PRODUCT_NAME,layout='wide')
apply_theme()
initialize(DEFAULT_DB)
with closing(connect(DEFAULT_DB,readonly=True)) as connection:
    local_data_ready=bool(connection.execute('SELECT 1 FROM scenarios LIMIT 1').fetchone())
if not local_data_ready:
    st.title(PRODUCT_NAME)
    st.warning('Local reference data and fictional demo scenarios have not been initialized yet.')
    st.write('From the repository root, run the documented setup commands, then refresh this page:')
    st.code('python -m scripts.fetch_sources\npython -m scripts.normalize_references\npython -m scripts.generate_simulation\npython -m scripts.init_db',language='powershell')
    st.caption('Use the project virtual environment. No credentials or personal farm details are needed for manual setup.')
    st.stop()
st.session_state._zarai_unified=True
if '_master' not in st.session_state:st.session_state._master=MasterOrchestrator()
st.sidebar.title(PRODUCT_NAME)
language=st.sidebar.radio('زبان · Language',['اردو','English'],key='zarai_language')
portal=st.sidebar.radio('راستہ · Portal',['کسان · Farmer','حکومتی منصوبہ بندی · Government'],key='zarai_portal')
st.session_state._master.begin({'portal':portal})
st.sidebar.caption('Fair value for farmers. Intelligent trade for Pakistan.')
st.sidebar.caption('Local shared backend · simulated actions only')
st.caption(SIMULATION_NOTICE)
st.info('معلومات کی تصدیق کریں۔ آواز ناکام ہو تو دستی اندراج کریں۔ · Confirm values; use manual entry when speech fails. Monthly forecast coverage is limited; no verified daily seven-day forecast.')
runpy.run_path(str(Path(__file__).parent/'portals'/('farmer.py' if 'Farmer' in portal else 'government.py')),run_name='__zarai_view__')
with st.expander('اصل ٹول شواہد · Actual orchestration evidence'):
    st.caption('Five logical agents; bounded state-based tools, no autonomous language-model claims.')
    st.write({'state':st.session_state._master.state,'logical_agents':list(st.session_state._master.agents)})
    st.json(st.session_state._master.trace)
