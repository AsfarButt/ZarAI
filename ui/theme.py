"""Local restrained theme and a native, non-scripted contextual-help equivalent.

The disclosure is anchored above its label, rather than cursor-following.
Native summary supports Enter/Space and touch. Escape dismissal and exact
pointer positioning are deliberately not claimed; no executable JS is injected.
"""
from html import escape
import hashlib
import streamlit as st

TOKENS=dict(background='#F6F7F4',surface='#FFFFFF',text='#172B24',secondary='#52635B',
            primary='#245344',border='#D7DFD9',help='#A64949',help_active='#B93C3C')

HELP_COPY={
    'acre':('Land planted with this crop, measured in acres.','اس فصل کا زیر کاشت رقبہ ایکڑ میں لکھیں۔'),
    'area':('Land planted with this crop, measured in acres.','اس فصل کا زیر کاشت رقبہ ایکڑ میں لکھیں۔'),
    'actual':('Crop quantity you actually harvested, separate from the estimate.','اندازے کے بجائے واقعی حاصل ہونے والی فصل کی مقدار بتائیں۔'),
    'offer':('Price the buyer pays per selected crop unit; compare matching quality.','خریدار کی منتخب اکائی کی قیمت؛ یکساں معیار کا موازنہ کریں۔'),
    'price':('Enter the price for the stated unit, not the whole harvest.','دی گئی اکائی کی قیمت لکھیں، پوری فصل کی نہیں۔'),
    'pkr/maund':('One maund means exactly 40 kg in this simulator.','اس سیمولیشن میں ایک من چالیس کلوگرام ہے۔'),
    'transport':('Total cost to move this quantity to the selected market.','اس مقدار کو منتخب منڈی تک پہنچانے کا کل خرچ۔'),
    'commission':('Percentage of gross market proceeds paid to the intermediary.','منڈی کی مجموعی فروخت میں سے آڑھتی کا مقررہ حصہ۔'),
    'reserve':('Stock protected for domestic needs before surplus can be exported.','برآمد سے پہلے ملکی ضروریات کے لیے محفوظ ذخیرہ۔'),
    'financ':('Funding for the full landed import invoice, separate from subsidies.','سبسڈی سے الگ درآمد کی مکمل لاگت کے لیے دستیاب رقم۔'),
    'contribution':('Hypothetical public share of positive export profit, not gross receipts.','مثبت برآمدی منافع میں حکومت کا فرضی حصہ، مجموعی آمدنی نہیں۔'),
    'allocation rate':('Share of collected public receipts assigned to the stabilization fund.','وصول شدہ عوامی آمدنی میں سے فنڈ کے لیے مقررہ حصہ۔'),
    'fund':('Collected cash minus unpaid commitments; projected profit cannot be spent.','وصول شدہ رقم میں سے غیر ادا شدہ وعدے نکال کر باقی رقم۔'),
    'arrival':('Only imported stock already received in this simulation is eligible.','صرف اس سیمولیشن میں پہنچا ہوا درآمدی ذخیرہ اہل ہے۔'),
    'subsidy':('Support per eligible kilogram, limited by policy, arrived stock and collected funds.','فی اہل کلو امداد؛ پالیسی، پہنچے ذخیرے اور وصول شدہ فنڈ تک محدود۔'),
    'scenario':('Choose an isolated fictional run; historical source data stays unchanged.','ایک الگ فرضی منظر منتخب کریں؛ اصل تاریخی معلومات تبدیل نہیں ہوتیں۔'),
    'district':('Broad district selects the available crop-yield reference, not a personal address.','ضلع فصل کی دستیاب پیداوار کا حوالہ منتخب کرتا ہے، ذاتی پتہ نہیں۔'),
    'crop':('Choose the exact commodity form; paddy and milled rice are different.','فصل کی درست شکل منتخب کریں؛ دھان اور چاول مختلف ہیں۔'),
    'commodity':('Choose the exact commodity form; paddy and milled rice are different.','فصل کی درست شکل منتخب کریں؛ دھان اور چاول مختلف ہیں۔'),
    'season':('Season of this crop cycle; use the matching historical yield basis.','فصل کا موسم؛ اسی موسم کی تاریخی پیداوار کا حوالہ استعمال کریں۔'),
    'period':('Crop year is written as YYYY-YY, for example 2025-26.','فصل کا سال اس طرح لکھیں: 2025-26۔'),
    'cost':('Enter this expense separately; do not count the same charge twice.','یہ خرچ الگ درج کریں؛ ایک ہی خرچ دو بار شمار نہ کریں۔'),
    'other':('Other nonoverlapping selling expenses, excluding already entered transport and commission.','دیگر فروخت کے اخراجات، پہلے درج کرائے اور کمیشن سے الگ۔'),
    'loss':('Separately recorded physical crop loss; never deduct the same loss twice.','الگ درج شدہ فصل کا نقصان؛ ایک ہی نقصان دو بار نہ نکالیں۔'),
    'demand':('Annual domestic need for this commodity form and scenario period.','اس فصل کی شکل اور منظر کے سال کی ملکی ضرورت۔'),
    'requirement':('Annual domestic need for this commodity form and scenario period.','اس فصل کی شکل اور منظر کے سال کی ملکی ضرورت۔'),
    'capacity':('Maximum quantity allowed by this fictional offer or route.','اس فرضی پیشکش یا راستے کی زیادہ سے زیادہ مقدار۔'),
    'tonne':('Government trade quantities use metric tonnes; one tonne is 1,000 kg.','حکومتی تجارت میٹرک ٹن میں ہے؛ ایک ٹن ہزار کلوگرام ہے۔'),
    'kg':('Enter crop mass in kilograms; estimates never create confirmed saleable stock.','مقدار کلوگرام میں لکھیں؛ اندازہ تصدیق شدہ فروخت کا ذخیرہ نہیں۔'),
    'confirm':('Confirm the displayed current values; edits require a new confirmation.','موجودہ دکھائی گئی معلومات کی تصدیق کریں؛ تبدیلی کے بعد دوبارہ تصدیق کریں۔'),
    'rate':('Use the displayed rate unit and keep the hypothetical policy assumption explicit.','دکھائی گئی شرح کی اکائی استعمال کریں؛ یہ پالیسی فرضی ہے۔'),
    'event':('Use a stable unique event ID; identical replays do not repeat the transaction.','منفرد واقعہ نمبر استعمال کریں؛ یکساں تکرار لین دین دوبارہ نہیں کرتی۔'),
    'id':('This is an anonymous fictional record identifier, never a personal identity number.','یہ گمنام فرضی ریکارڈ نمبر ہے، ذاتی شناختی نمبر نہیں۔'),
}


def help_text(label):
    """Return curated guidance for the existing label; never request model output."""
    english=label.lower().split('·')[-1].strip()
    if 'transition' in english:
        return 'Actual quantity for this confirmed simulated trade event, measured in metric tonnes.\n\nاس تصدیق شدہ فرضی تجارتی واقعے کی اصل مقدار میٹرک ٹن میں لکھیں۔'
    if 'offer to revise' in english or 'approved offer' in english:
        return 'Select the existing fictional offer whose trade terms or execution you want to inspect.\n\nوہ موجودہ فرضی پیشکش منتخب کریں جس کی شرائط یا عمل دیکھنا چاہتے ہیں۔'
    if 'fx' in english:
        return 'Foreign currency rate or budget for this fictional scenario, separate from local subsidy cash.\n\nاس فرضی منظر کی غیر ملکی کرنسی کی شرح یا بجٹ، مقامی سبسڈی فنڈ سے الگ۔'
    if 'voice' in english or 'transcript' in english:
        return 'Review and correct spoken words before confirming numbers; manual entry remains available.\n\nاعداد کی تصدیق سے پہلے بولے ہوئے الفاظ درست کریں؛ دستی اندراج بھی دستیاب ہے۔'
    if 'date' in english or 'as of' in english:
        return 'Date for this reference or forecast origin; cached information is not a live market quote.\n\nحوالے یا پیش گوئی کی تاریخ؛ محفوظ معلومات منڈی کا براہ راست نرخ نہیں۔'
    for term,(en,ur) in HELP_COPY.items():
        if term in english:
            return f'{en}\n\n{ur}'
    return 'Use the displayed unit and confirm the current fictional scenario values.\n\nدکھائی گئی اکائی استعمال کریں اور موجودہ فرضی منظر کی معلومات کی تصدیق کریں۔'


STYLE='''<style>
body {font-family:"Segoe UI",Arial,system-ui,sans-serif;line-height:1.6;color:#172B24;}
h1 {font-size:2rem!important;line-height:1.3!important;font-weight:650;letter-spacing:-.025em;}
h2 {font-size:1.5rem!important;line-height:1.4;} h3 {font-size:1.2rem!important;line-height:1.4;}
button,input,select,textarea {font-family:"Segoe UI",Arial,system-ui,sans-serif;font-variant-numeric:tabular-nums;}
button {min-height:44px;} input,select,textarea {border-radius:8px;}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible {outline:3px solid #245344;outline-offset:3px;}
[lang="ur"] {font-family:"Noto Naskh Arabic","Segoe UI",Arial,sans-serif;line-height:1.85;direction:rtl;}
.zarai-help {position:relative;margin:0 0 8px auto;max-width:760px;color:#52635B;}
.zarai-help summary {list-style:none;display:flex;justify-content:flex-end;align-items:flex-start;gap:8px;cursor:pointer;min-height:44px;padding:8px 0;font-size:13px;line-height:1.5;}
.zarai-help summary::-webkit-details-marker {display:none;}
.zarai-help-dot {display:inline-block;flex:0 0 8px;width:8px;height:8px;border-radius:50%;margin-top:4px;background:#A64949;transition:background-color 140ms ease;}
.zarai-help:hover .zarai-help-dot,.zarai-help:focus-within .zarai-help-dot {background:#B93C3C;}
.zarai-help-copy {display:none;position:absolute;bottom:calc(100% + 8px);right:0;z-index:20;width:max-content;max-width:min(290px,calc(100vw - 32px));padding:10px 12px;border-radius:8px;background:#26352F;color:#fff;font-size:13px;line-height:1.55;white-space:normal;box-shadow:0 2px 6px #172b2415;}
.zarai-help-copy:after {content:"";position:absolute;right:12px;top:100%;border:6px solid transparent;border-top-color:#26352F;}
.zarai-help[open] .zarai-help-copy,.zarai-help:hover .zarai-help-copy,.zarai-help:focus-within .zarai-help-copy {display:block;}
.zarai-help-copy p {margin:0;overflow-wrap:normal;}
.zarai-help-copy p[lang="ur"] {margin-top:6px;}
@media(max-width:600px) {h1{font-size:1.7rem!important}.zarai-help-copy{max-width:calc(100vw - 40px)}}
@media(prefers-reduced-motion:reduce) {.zarai-help-dot{transition:none}}
</style>'''


def apply_theme():
    st.markdown(STYLE,unsafe_allow_html=True)


def field_help(label,text=None):
    """Native keyboard/touch disclosure plus anchored hover/focus tooltip.

    It never changes an input key/value or submits a Streamlit action. Input
    labels remain intact. Native summary can be toggled with Enter/Space/tap.
    Exact cursor-relative placement and Escape/outside dismissal are limitations.
    """
    value=text or help_text(label)
    parts=value.split('\n\n',1)
    identifier='zarai-help-'+hashlib.sha256(label.encode()).hexdigest()[:12]
    copy='<p>'+escape(parts[0])+'</p>'
    if len(parts)>1:copy+='<p lang="ur" dir="rtl">'+escape(parts[1])+'</p>'
    st.markdown(f'<details class="zarai-help" name="zarai-context-help"><summary aria-describedby="{identifier}" aria-label="Help: {escape(label)}">'
        f'<span>Help · وضاحت</span><span class="zarai-help-dot" aria-hidden="true"></span></summary>'
        f'<div class="zarai-help-copy" id="{identifier}" role="tooltip">{copy}</div></details>',unsafe_allow_html=True)
