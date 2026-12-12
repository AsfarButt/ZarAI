"""ZarAI single application; both portal views share the existing backend."""
from pathlib import Path
import runpy
import streamlit as st
from core.branding import PRODUCT_NAME,SIMULATION_NOTICE
from agents.orchestrator import MasterOrchestrator

st.set_page_config(page_title=PRODUCT_NAME,layout='wide')
st.session_state._zarai_unified=True
if '_master' not in st.session_state:st.session_state._master=MasterOrchestrator()
st.sidebar.title(PRODUCT_NAME)
language=st.sidebar.radio('زبان · Language',['اردو','English'],key='zarai_language')
portal=st.sidebar.radio('راستہ · Portal',['کسان · Farmer','حکومتی منصوبہ بندی · Government'],key='zarai_portal')
st.session_state._master.begin({'portal':portal})
st.sidebar.caption('Fair value for farmers. Intelligent trade for Pakistan.')
st.sidebar.caption('Local shared backend · simulated actions only')
st.markdown('<style>button{min-height:44px} [lang="ur"]{direction:rtl;text-align:right}</style>',unsafe_allow_html=True)
st.caption(SIMULATION_NOTICE)
st.info('معلومات کی تصدیق کریں۔ آواز ناکام ہو تو دستی اندراج کریں۔ · Confirm values; use manual entry when speech fails. Monthly forecast coverage is limited; no verified daily seven-day forecast.')
runpy.run_path(str(Path(__file__).parent/'portals'/('farmer.py' if 'Farmer' in portal else 'government.py')),run_name='__zarai_view__')
with st.expander('اصل ٹول شواہد · Actual orchestration evidence'):
    st.caption('Five logical agents; bounded state-based tools, no autonomous language-model claims.')
    st.write({'state':st.session_state._master.state,'logical_agents':list(st.session_state._master.agents)})
    st.json(st.session_state._master.trace)
