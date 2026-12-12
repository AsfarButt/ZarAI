# ZarAI bounded Groq speech update

Entry05:53:30 PKT; maximum three-minute repair budget, cutoff06:00.
Hosted inference is **BLOCKED: GROQ_API_KEY absent from the server environment**.
No key was requested in chat, printed, stored or committed. No actual API
request or hosted inference was performed. Before local score0/10; hosted
after-score NOT_MEASURED, not8/10 or a simulated success. Three unseen
text-only parser probes passed; these are not speech-recognition measurements.

Root cause supported by prior same-input probes: correct-transcript parsing
works; custom and direct audio decode gave the same wrong local recognition.
The observed failure is at the synthetic eSpeak-audio/ASR boundary; exact
acoustic cause remains unconfirmed. Groq effectiveness cannot be inferred
without credentials and actual inference.

Implemented services/groq_speech.py through the existing core.voice interface:
in-memory16kHz mono WAV preprocessing,15second/5MB local limit, multipartPOST
to https://api.groq.com/openai/v1/audio/transcriptions, whisper-large-v3,
languageur,temperature0,6second timeout,noautomaticretry. Alternative
GROQ_WHISPER_MODEL=whisper-large-v3-turbo is allowlisted. Unsupported model,
missing credential,consent refusal,HTTP429/auth,network/timeout and bad audio
return actionable fallback. No provider switch silently sends local audio.

Farmer controls explicitly select hosted/local and require consent for
fictional team audio before upload. Visitor audio must stay local. Actual
transcript and candidate fields remain visible; user confirmation precedes
any existing persistence. Crop,district,acreage,harvest/unit,buyerprice and
transport-cost guided slots use the existing normalizer/parser; confirmed
price/cost now populate the corresponding existing controls. Missing or
ambiguous amounts still request clarification. Local ASR,manual entry and
TTS are retained. No model,forecast,ledger or numericalcontract change.

Tests:missingcredentials/consent perform zero uploads; mocked protocol success
checks model/language/timeout and confirmation;429/network/timeout fail safely;
unseen7acres,۱۵من=600kg,9000PKRtransport parse correctly. These are mocked
transport tests and actual text-parser tests,not Groq inference. Full regression
log:reports/groq_update_regression.log. Original Step05/06 tags preserved.
Verdict remainsDEGRADED GO;hosted speech is unverified and no higher accuracy
is claimed. No personal/raw audio persists.

Configure GROQ_API_KEY securely in the server process,then restart the app.
Do not put credentials in frontend controls,source files,README or Git.
Only a separately authorized,consented team recording benchmark can establish
hosted accuracy/latency. No human/Groq latency or API success is reported here.

Credits and dependency disclosure:Groq hosted Whisper API (network-dependent
exception authorized by user), official https://console.groq.com/docs/speech-to-text .
No additional SDK dependency; Python standard-library HTTPS and existing
PyAV/NumPy preprocessing are used. Existing local Whisper/eSpeak credits remain.
