# Post-competition configuration and publication

The competition recovery snapshots remain unchanged at `zarai-rc-step05`
and `zarai-rc-step06`. The changes below were explicitly authorized after
the competition cutoff; they are not represented as event-window work.

The ignored local `.env` is loaded server-side with python-dotenv1.2.4.
An existing process environment takes precedence. The file is untracked and
is not part of the GitHub upload. A fresh clone can copy
`config/environment.example` to `.env` and enter its own credentials locally.
Never paste keys into source,frontend fields,Git,logs or reports.

Groq uses `whisper-large-v3`,Urdu,temperature0 and a six-second timeout.
The API client now identifies itself as ZarAI. Actual diagnosis found an
HTTP403/Cloudflare1010 response to the default urllib client; adding the
explicit client header resolved it. Hosted inference was subsequently
performed,not mocked. The same ten short fictional eSpeak probes produced
10/10 successful API responses but only **2/10 exact extracted fields**.
Three additional unseen synthetic probes produced3/3 API responses and0/3
exact fields. Raw audio is not stored. Actual transcripts/results are in
`reports/postcompetition_groq_voice.json`.

This is not reliable human speech validation. Several actual transcripts
misheard numbers/units; the conservative parser asked for clarification.
No fuzzy mapping of incorrect words to benchmark answers was introduced.
Confirmed manual entry remains the recommended demonstration path. Existing
Urdu TTS and local ASR remain available. Visitor audio must not be sent to
Groq; only explicitly consented fictional team recordings are permitted.

The first post-configuration regression run failed one local ASR test with
`mkl_malloc: failed to allocate memory`. Several duplicate ZarAI server
processes were running. After stopping duplicate project servers, the same
local test passed and the complete suite passed **113/113 methods**.
The initial failure log remains preserved; no assertion was weakened.

Current checks also cover the five valuation fixtures and all twelve policy
plans. Monthly persistence remains selected; no model or accounting contract
was changed. `.env`,database files,downloaded model weights and recordings
remain local. Publication audit scans intended files and reachable history
for known credential patterns and prohibited artifact types without printing
matched values. This targeted scan is not a universal security certification.

Publication preparation preserved the existing GitHub README and merged its
original commit with the full implementation history. The current README
contains verified setup instructions; the previous local technical README is
retained in `docs/developer_setup.md`. A fresh-checkout startup guard now shows
setup instructions when local scenarios have not yet been initialized. Its
additional regression brings the final publication suite to **114/114 passed**;
see `reports/publication_regression.log`.
