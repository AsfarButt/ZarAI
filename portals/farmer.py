"""Minimal local Urdu farmer workflow using shared services."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contextlib import closing
from dataclasses import asdict, replace
from datetime import date
from uuid import uuid4
import streamlit as st

from agents.farmer import FarmerAgent
from agents.orchestrator import MasterOrchestrator
from core.branding import PRODUCT_NAME
from ui.theme import apply_theme, help_text, field_help
from core.catalog import load_forms
from core.contracts import FarmerDraft
from services.farmer_input import validate_farmer_input
from core.voice import VoiceSession, confirmation_urdu, generate_urdu_report, synthesize_urdu, transcribe_urdu
from services.croptrace import (register_lot, review_lot, get_lot, certificate,
                                aggregate_inventory, correct_harvest)
from services.farmer_reports import printable_report, save_valuation
from services.valuation import Offer, input_digest
from storage.database import DEFAULT_DB, connect, initialize, reset_simulated_scenario
from models.market import DEFAULT_SERIES, forecast_market_price, get_market_prices

if not st.session_state.get('_zarai_unified'):
    st.set_page_config(page_title=PRODUCT_NAME, layout='centered')
    apply_theme()
st.title(PRODUCT_NAME + ' · کسان کی رہنمائی')
st.caption('فرضی کسان اور منظوری · Simulated farmer records and officer approval')
st.info('آواز درست نہ ہو تو نیچے انتخاب اور عددی خانے استعمال کریں · Voice recognition remains limited. All tasks work through manual controls; confirm every number. No visitor recording is saved.')
st.caption('Dated model coverage is limited; no supported seven-day forecast is currently claimed.')
initialize()
if '_master' not in st.session_state:
    st.session_state._master = MasterOrchestrator()
if 'agent' not in st.session_state:
    st.session_state.agent = FarmerAgent()
    st.session_state.voice = VoiceSession()
    st.session_state.lot = 'LOT_' + uuid4().hex[:12]
    st.session_state.farmer = 'FARM_' + uuid4().hex[:12]


def show(result):
    if result.status == 'ok':
        st.success('مکمل · Completed')
        return result.data
    st.warning(' · '.join(result.errors or result.warnings or ('مزید معلومات دیں · More information required',)))
    return None


with closing(connect(readonly=True)) as connection:
    scenarios = [row[0] for row in connection.execute("SELECT scenario_id FROM scenarios WHERE data_class='SIMULATED' AND supply_basis='registered_cohort'")]
    districts = {row[0]: row[1] for row in connection.execute('SELECT DISTINCT district_id,district_name FROM yield_references')}
scenario = st.selectbox('فرضی منظر · Scenario', scenarios, index=scenarios.index('FARM_COHORT_V1'), help=help_text('فرضی منظر · Scenario'))
if st.session_state.get('farmer_active_scenario') != scenario:
    st.session_state.farmer_active_scenario = scenario
    st.session_state.agent = FarmerAgent()
    st.session_state.voice = VoiceSession()
    st.session_state.lot = 'LOT_' + uuid4().hex[:12]
    st.session_state.farmer = 'FARM_' + uuid4().hex[:12]
    st.session_state.pop('pending_voice', None)
    st.session_state.pop('last_sale_receipt', None)
with closing(connect(readonly=True)) as connection:
    owned_lots = [dict(row) for row in connection.execute(
        'SELECT lot_id,farmer_id FROM crop_lots WHERE scenario_id=? ORDER BY lot_id', (scenario,))]
selected_lot = st.selectbox('نیا اندراج یا موجودہ فصل · New registration or existing fictional lot',
    ['New registration'] + [row['lot_id'] for row in owned_lots], key='farmer_lot_' + scenario, help=help_text('نیا اندراج یا موجودہ فصل · New registration or existing fictional lot'))
selection_token = scenario + ':' + selected_lot
if st.session_state.get('farmer_selection_token') != selection_token:
    st.session_state.farmer_selection_token = selection_token
    st.session_state.agent = FarmerAgent()
    st.session_state.voice = VoiceSession()
    st.session_state.pop('pending_voice', None)
    st.session_state.pop('last_sale_receipt', None)
    if selected_lot == 'New registration':
        st.session_state.lot = 'LOT_' + uuid4().hex[:12]
        st.session_state.farmer = 'FARM_' + uuid4().hex[:12]
if selected_lot != 'New registration':
    if selected_lot != st.session_state.lot:
        st.session_state.agent = FarmerAgent()
        st.session_state.pop('last_sale_receipt', None)
    st.session_state.lot = selected_lot
    st.session_state.farmer = next(row['farmer_id'] for row in owned_lots if row['lot_id'] == selected_lot)
if st.button('نیا محفوظ منظر · New isolated scenario'):
    identifier = 'FARM_RUN_' + uuid4().hex[:10]
    with closing(connect()) as connection:
        reset_simulated_scenario(connection, 'FARM_COHORT_V1', identifier, date.today().isoformat() + 'T00:00:00Z')
    st.info('Select ' + identifier)

with st.expander('تاریخی منڈی نرخ اور پیش گوئی · Dated references and forecast'):
    st.caption('تاریخ اور قیمت کی بنیاد دیکھیں · Check date and retail or wholesale basis')
    reference_date = st.date_input('حوالے کی تاریخ · Reference as of', date(2024, 7, 31), help=help_text('حوالے کی تاریخ · Reference as of'))
    if st.button('گندم منڈی حوالہ · Wheat wholesale reference'):
        show_result = get_market_prices('WHEAT_GRAIN', 'PK_PB_PBS_CITY_LAH', reference_date.isoformat(),
                                        'average_quality', 'wholesale_published_average')
        if show_result.data:
            st.json(show_result.data)
        show(show_result)
    forecast_origin = st.date_input('ماہانہ خوردہ پیش گوئی کی تاریخ · Monthly retail forecast origin', date(2026, 10, 31), help=help_text('ماہانہ خوردہ پیش گوئی کی تاریخ · Monthly retail forecast origin'))
    if st.button('ماہانہ خوردہ پیش گوئی · Monthly retail forecast'):
        predicted = forecast_market_price(DEFAULT_SERIES, forecast_origin.isoformat())
        if predicted.data:
            st.json(predicted.data)
        show(predicted)

with st.expander('آواز یا معاون اندراج · Voice or assisted entry'):
    provider=st.selectbox('Speech provider',['Groq hosted Urdu','Local offline'])
    hosted_consent=st.checkbox('Only fictional, consented team audio; send this recording to Groq. No visitor audio.') if provider.startswith('Groq') else False
    st.caption('Hosted speech requires server-side GROQ_API_KEY and network access. Manual/local fallback remains available.')
    slot = st.selectbox('سوال · Field', ['crop', 'district', 'area', 'harvest', 'price', 'cost'], help=help_text('سوال · Field'))
    recording = st.audio_input('بولیں · Speak', key='recording_' + str(st.session_state.voice.revision))
    transcript = st.text_input('بولے ہوئے الفاظ یا درستگی · Transcript or correction', help=help_text('بولے ہوئے الفاظ یا درستگی · Transcript or correction'))
    if st.button('آواز سمجھیں · Transcribe') and recording:
        result = transcribe_urdu(recording.getvalue(),provider='groq' if provider.startswith('Groq') else 'local',consented=hosted_consent)
        parsed = show(result)
        if parsed:
            st.write(parsed)
            proposed = st.session_state.voice.offer(parsed['transcript'], slot)
            if proposed.data and proposed.data.get('candidate'):
                st.session_state.pending_voice = proposed.data
                st.write(confirmation_urdu(proposed.data['candidate']))
            else:
                show(proposed)
    if st.button('معلومات پڑھیں · Parse entry'):
        proposed = st.session_state.voice.offer(transcript, slot)
        if proposed.data and proposed.data.get('candidate'):
            st.write(confirmation_urdu(proposed.data['candidate']))
            st.session_state.pending_voice = proposed.data
        else:
            show(proposed)
    if 'pending_voice' in st.session_state:
        pending = st.session_state.pending_voice
        st.json(pending['candidate'])
        if st.button('ہاں، یہی معلومات ہیں · Confirm spoken entry'):
            show(st.session_state.voice.confirm(pending['digest'], accepted=True))
            del st.session_state.pending_voice
    if st.button('آواز صاف کریں · Clear voice draft'):
        st.session_state.voice.clear()
        st.session_state.pop('pending_voice', None)
        st.rerun()

st.subheader('فصل کا اندراج · Crop registration')
forms = load_forms()
values = st.session_state.voice.values
crop_default = values.get('crop', {}).get('crop_id', 'WHEAT_GRAIN')
crop = st.selectbox('فصل کی قسم · Commodity form', list(forms),
                    index=list(forms).index(crop_default),
                    format_func=lambda key: forms[key]['label_ur'] + ' · ' + forms[key]['label_en'], help=help_text('فصل کی قسم · Commodity form'))
district_default = values.get('district', {}).get('district_id', 'PK_PB_PBS_034')
district = st.selectbox('ضلع · District', list(districts), index=list(districts).index(district_default),
                        format_func=lambda key: districts[key], help=help_text('ضلع · District'))
field_help('رقبہ ایکڑ · Acres')
area = st.number_input('رقبہ ایکڑ · Acres', min_value=0.01, value=float(values.get('area', {}).get('acres', 3)), help=help_text('رقبہ ایکڑ · Acres'))
season = st.selectbox('موسم · Season', ['RABI', 'KHARIF', 'ANNUAL'], help=help_text('موسم · Season'))
period = st.text_input('فصل کا سال · Crop period', '2025-26', help=help_text('فصل کا سال · Crop period'))
known = st.checkbox('اصل پیداوار معلوم ہے · Actual harvest known', True, help=help_text('اصل پیداوار معلوم ہے · Actual harvest known'))
field_help('اصل پیداوار کلوگرام · Actual kg')
actual = st.number_input('اصل پیداوار کلوگرام · Actual kg', min_value=0.0,
                         value=float(values.get('harvest', {}).get('actual_kg', 4800)), help=help_text('اصل پیداوار کلوگرام · Actual kg'))
registration_digest = input_digest([scenario, crop, district, area, season, period, known, actual])
confirmed = st.checkbox('فصل، ضلع، رقبہ اور پیداوار درست ہیں · Confirm registration values', key='register_' + registration_digest, help=help_text('فصل، ضلع، رقبہ اور پیداوار درست ہیں · Confirm registration values'))
if st.button('رجسٹریشن جمع کریں · Submit registration'):
    draft = FarmerDraft(crop_id=crop, district_id=district, season=season, period=period,
                        acres=area, reported_harvest_kg=actual if known else None)
    validated = validate_farmer_input(draft)
    if validated.status == 'ok':
        show(register_lot(scenario, st.session_state.lot, st.session_state.farmer, crop, district,
                          season, period, str(area), str(actual) if known else None, confirmed=confirmed))
    else:
        show(validated)
lot_result = get_lot(scenario, st.session_state.lot)
if lot_result.status == 'ok':
    lot = lot_result.data
    st.write({'status': lot['status'], 'estimate_kg': lot['estimated_kg'],
              'actual_kg': lot['actual_kg'], 'farm_held_kg': lot['farm_held_kg'], 'flags': lot['flags']})
    with st.expander('فرضی افسر کا جائزہ · Simulated officer review'):
        reason = st.text_input('فیصلے کی وجہ · Review reason', help=help_text('فیصلے کی وجہ · Review reason'))
        resolve = st.checkbox('افسر نے نشاندہی کا جائزہ لیا · Reviewer resolved flags', help=help_text('افسر نے نشاندہی کا جائزہ لیا · Reviewer resolved flags'))
        decision = st.radio('فیصلہ · Decision', ['approve', 'reject'], help=help_text('فیصلہ · Decision'))
        officer_confirmed = st.checkbox('افسر کا واضح فیصلہ · Confirm officer action',
            key='review_' + input_digest([scenario, lot['lot_id'], lot['lot_version'], decision, reason, resolve]), help=help_text('افسر کا واضح فیصلہ · Confirm officer action'))
        if st.button('فیصلہ درج کریں · Record review'):
            show(review_lot(scenario, lot['lot_id'], decision == 'approve', reason, lot['lot_version'],
                            confirmed=officer_confirmed, resolve_flags=resolve))
            st.rerun()
        corrected = st.number_input('درست اصل پیداوار کلوگرام · Corrected actual kg', min_value=0.0, value=float(lot['actual_kg'] or 0), help=help_text('درست اصل پیداوار کلوگرام · Corrected actual kg'))
        correction_confirmed = st.checkbox('درست مقدار کی تصدیق · Confirm corrected harvest values',
            key='correction_'+input_digest([scenario,lot['lot_id'],lot['lot_version'],str(corrected),reason]),
            help=help_text('Confirm corrected harvest values'))
        if st.button('پیداوار کی تصحیح کی تصدیق · Confirm harvest correction'):
            correction_result=correct_harvest(scenario, lot['lot_id'], str(corrected), reason, lot['lot_version'],
                                             confirmed=correction_confirmed)
            show(correction_result)
            if correction_result.status=='ok':
                st.rerun()
    cert = certificate(scenario, lot['lot_id'])
    if cert.status == 'ok':
        st.download_button('رجسٹریشن سند · Certificate', cert.data['html'], 'ZarAI_certificate.html', 'text/html')
    st.subheader('پیشکش کا حساب · Compare offers')
    provisional = lot['actual_kg'] is None
    if provisional:
        st.warning('اندازے پر عارضی حساب · Provisional estimate only. Confirm actual harvest before sale.')
    q = st.number_input('فروخت کے لیے کلوگرام · Comparable kg', min_value=0.0,
                        value=float(lot['estimated_kg'] if provisional else lot['farm_held_kg']), help=help_text('فروخت کے لیے کلوگرام · Comparable kg'))
    field_help('مقامی پیشکش روپے فی من · Local PKR/maund')
    local_price = st.number_input('مقامی پیشکش روپے فی من · Local PKR/maund', min_value=0.01, value=float(values.get('price',{}).get('price_pkr_per_kg','77.5'))*40, help=help_text('مقامی پیشکش روپے فی من · Local PKR/maund'))
    mandi_price = st.number_input('منڈی پیشکش روپے فی من · Mandi PKR/maund', min_value=0.01, value=3700.0, help=help_text('منڈی پیشکش روپے فی من · Mandi PKR/maund'))
    transport = st.number_input('ٹرانسپورٹ روپے · Transport PKR', min_value=0.0, value=float(values.get('cost',{}).get('cost_pkr','12000')), help=help_text('ٹرانسپورٹ روپے · Transport PKR'))
    other = st.number_input('دیگر اخراجات روپے · Other PKR', min_value=0.0, value=3000.0, help=help_text('دیگر اخراجات روپے · Other PKR'))
    commission = st.number_input('کمیشن فیصد · Commission percent', min_value=0.0, max_value=100.0, value=2.0, help=help_text('کمیشن فیصد · Commission percent'))
    accessible = st.checkbox('منڈی تک رسائی اور ٹرانسپورٹ دستیاب · Transport available', True, help=help_text('منڈی تک رسائی اور ٹرانسپورٹ دستیاب · Transport available'))
    quote_confirmed = st.checkbox('ایک جیسا معیار، فوری ادائیگی، اور تمام اخراجات تصدیق شدہ · Confirm matching grade, immediate payment and costs', help=help_text('ایک جیسا معیار، فوری ادائیگی، اور تمام اخراجات تصدیق شدہ · Confirm matching grade, immediate payment and costs'))
    from decimal import Decimal
    common = dict(crop_id=lot['crop_id'], grade='user_confirmed_equal_grade', quantity_kg=str(q),
                  as_of=date.today().isoformat(), source_id='STEP01_SIMULATION_V1', data_class='SIMULATED',
                  transport_pkr='0', other_pkr='0', commission_rate='0', quality_deduction_pkr='0')
    local = Offer('local', price_pkr_per_kg=str(Decimal(str(local_price))/40), basis='fictional_farm_gate', **common)
    mandi = replace(local, offer_id='mandi', price_pkr_per_kg=str(Decimal(str(mandi_price))/40),
                    basis='fictional_wholesale', transport_pkr=str(transport), other_pkr=str(other),
                    commission_rate=str(Decimal(str(commission))/100), transport_available=accessible)
    result = st.session_state._master.dispatch('farmer', 'compare',
        {'offers': [local, mandi], 'as_of': date.today().isoformat(), 'provisional': provisional}, db=DEFAULT_DB) if quote_confirmed else None
    if result and result.status == 'ok':
        st.json(result.data)
        spoken = generate_urdu_report(dict(quantity_kg=result.data['quantity_kg'],
            local_net_pkr=result.data['options'][0]['net_pkr'],
            alternative_net_pkr=result.data['options'][1]['net_pkr'] if accessible else None,
            counteroffer_pkr_per_maund=result.data['counteroffer_pkr_per_maund']), lot['crop_id'])
        st.write(spoken)
        if st.button('نتیجہ سنیں یا دوبارہ سنیں · Play or replay result'):
            try:
                st.audio(synthesize_urdu(spoken), format='audio/wav', autoplay=True)
            except (RuntimeError, ValueError, OSError):
                st.warning('آواز دستیاب نہیں، تحریری نتیجہ پڑھیں · Audio unavailable. Use the displayed result or assisted reading.')
        st.download_button('قیمت کا کارڈ · Valuation card', printable_report('قیمت کا حساب', result.data), 'ZarAI_valuation.html', 'text/html')
        save_confirmed = st.checkbox('حساب محفوظ کرنے کی تصدیق · Confirm saving valuation',
            key='value_' + result.input_version + str(lot['lot_version']), help=help_text('حساب محفوظ کرنے کی تصدیق · Confirm saving valuation'))
        if st.button('حساب محفوظ کریں · Save valuation') and save_confirmed:
            show(save_valuation(scenario, lot['lot_id'], result, result.input_version,
                               expected_lot_version=lot['lot_version']))
        buyer = st.selectbox('تصدیق شدہ خریدار · Accepted buyer', ['local_buyer', 'mandi_buyer'], help=help_text('تصدیق شدہ خریدار · Accepted buyer'))
        sale_price = local.price_pkr_per_kg if buyer == 'local_buyer' else mandi.price_pkr_per_kg
        payload = dict(scenario_id=scenario, lot_id=lot['lot_id'], sale_id='SALE_' + result.input_version[:20],
                       quantity_kg=str(q), price_pkr_per_kg=sale_price, buyer_category=buyer,
                       expected_version=lot['lot_version'], confirmation_id='CONFIRM_' + result.input_version[:20])
        sale_confirmed = st.checkbox('مقدار، قیمت اور خریدار کی تصدیق · Confirm sale terms', key='sale_' + input_digest(payload), help=help_text('مقدار، قیمت اور خریدار کی تصدیق · Confirm sale terms'))
        if st.button('فرضی فروخت درج کریں · Record simulated sale') and sale_confirmed:
            receipt = show(st.session_state._master.dispatch('farmer', 'record_sale', payload,
                confirmed_digest=input_digest(payload), db=DEFAULT_DB))
            if receipt:
                st.session_state.last_sale_receipt = receipt
                st.json(receipt)
    elif result:
        show(result)
    with st.expander('ریکارڈ اور ٹول معلومات · Record and tool details'):
        st.json(aggregate_inventory(scenario).data)
        st.json(st.session_state._master.trace[-12:])
if st.session_state.get('last_sale_receipt'):
    st.download_button('محفوظ رسید · Download last sale receipt',
        printable_report('فرضی فروخت کی رسید', st.session_state.last_sale_receipt), 'ZarAI_receipt.html', 'text/html')
