# Technical setup and historical implementation evidence

The project overview is in the root README. The following technical instructions and phase evidence are preserved from the local implementation. Current hosted speech results are documented in postcompetition_configuration.md.

# ZarAI

ZarAI connects accessible farmer sale decisions and a government policy
simulator through one local backend. This is the approved public product
name; existing technical identifiers and historical reports remain unchanged.

Launch the unified two-portal application:

```powershell
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m streamlit run app.py
```

All transactions are fictional demonstrations. Documents are not official
government certificates. Microphone denial and imperfect Urdu recognition
have manual/assisted controls; daily wholesale forecasts remain unsupported.

Step 02 adds the working farmer services and local screen. Launch the
existing database through the following commands from the project root.

```powershell
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.train_market
.\.venv\Scripts\python -m scripts.farmer_smoke
.\.venv\Scripts\python -m streamlit run portals/farmer.py
```

The tested larger multilingual ASR cache can be acquired with
`.\.venv\Scripts\python -m core.voice --fetch-base`. Its pinned files are
validated before use. The smaller Tiny cache remains a fallback.

The isolated smoke runner performs fictional registration, explicit
review, valuation, partial sale, replay and reversal. The screen writes only
confirmed simulated events to the shared local SQLite database. Use its
new isolated scenario action for a fresh fictional run. Install
`requirements-voice.txt` for speech dependencies and run the existing
`scripts.smoke_environment --fetch-model` command to populate the pinned
local ASR cache.

The Step 02 model is trained on real monthly retail observations.
Persistence won validation and supplies the supported forecast. Daily
wholesale forecasting remains uncovered. Voice recognition on the measured
synthetic samples requires assisted correction. Human speech quality and
playback intelligibility remain unverified.

- [Step 02 handoff](../docs/step02_handoff.md)
- [Step 02 acceptance results](../reports/step02_test_results.md)
- [Observed model evaluation](../reports/step02_model_readme.md)

Step 01 provides a reproducible local data and SQLite foundation for the
Farmer Intelligence, CropTrace and AgriBalance workflows. The observed data
covers Punjab district yields, dated PBS wholesale prices and WFP monthly
retail prices. Demo farmer, sale and policy records are fictional.

## Build the foundation on Windows

Run these commands from `A:\Hackathon` or the root of a clean checkout. The
verified environment is Python 3.12.10 with SQLite 3.49.1. The fetch command
uses public source files and verifies their pinned checksums. Subsequent
pipeline steps work from local files.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m scripts.fetch_sources
.\.venv\Scripts\python -m scripts.normalize_references
.\.venv\Scripts\python -m scripts.generate_simulation
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.smoke_environment
.\.venv\Scripts\python -m unittest discover -s tests -v
```

`scripts.init_db` defaults to `data/local/fasalhaq.sqlite3`. Replay verifies
identical inputs without duplicating rows. Pass `--db <path>` to build an
isolated copy or `--reference-only` to omit the fictional seed state. Pipeline
source and output flags are shown by `python -m scripts.<name> --help`.

## Offline speech dependency smoke

The optional dependency file installs the local Urdu synthesis and speech
recognition packages. The first model download is public, pinned and optional.
The smoke command uses a temporary synthesized Urdu sentence. The checked-in
environment evidence records the complete observed outcome.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-voice.txt
.\.venv\Scripts\python -m scripts.smoke_environment --fetch-model
```

## Handoff

- [Step 01 evidence and results](../reports/step01_test_results.md)
- [Step 02 handoff](../docs/step01_handoff.md)
- [SQLite and tool contracts](../docs/storage_contracts.md)
- [Data sources and simulation assumptions](../data/README.md)
- [Step 03 government implementation handoff](../docs/step03_handoff.md)
- [Step 03 acceptance results](../reports/step03/test_results.md)
- [ZarAI frozen QA candidate and limitations](../docs/step05_handoff.md)
- [Step 05 QA, PRD and UX acceptance ledger](../reports/step05_test_results.md)

## Government simulator

Run these commands from the existing repository after foundation setup:

```powershell
.\.venv\Scripts\python -m scripts.init_db
.\.venv\Scripts\python -m scripts.government_smoke
.\.venv\Scripts\python -m scripts.evaluate_government
.\.venv\Scripts\python -m streamlit run portals/government.py
```

The smoke runner uses a separate local database, creates a fresh fictional
scenario on each run and writes CSV/printable HTML under `reports/step03`.
The portal uses the shared database and requires confirmation for simulated
approval, settlement, arrival, reservation and delivery. All government trade,
FX, budgets and policy outcomes are fictional. Only collected receipts and
arrived imports support actual simulated subsidy commitments.

The available forecast series are monthly retail observations. The PBS
wholesale history is available as a dated reference. Step 02 registers the
evaluated Lahore wheat model and records the selected persistence baseline.

## Software credits

Optional hosted Urdu transcription uses [Groq speech-to-text](https://console.groq.com/docs/speech-to-text)
with server-side `GROQ_API_KEY`, `whisper-large-v3` (or explicitly configured
`GROQ_WHISPER_MODEL=whisper-large-v3-turbo`). It requires network access and
explicit consent for fictional team audio. Do not upload visitor recordings.
Missing credentials/service errors retain local/manual fallback. Hosted
accuracy is unverified until actual API benchmarking; see
[bounded update evidence](../reports/groq_voice_update.md).

The foundation uses Python and SQLite, NumPy and Pandas for data preparation,
PyArrow for Parquet, and pypdf for the published table. The dependency checks
cover scikit-learn, SciPy/HiGHS, Streamlit and Plotly. Versions are pinned in
[requirements.txt](../requirements.txt).

The optional audio smoke uses the MIT-licensed Faster-Whisper runtime and
CTranslate2 conversion of OpenAI's Whisper Tiny model, plus PyAV for audio
decoding. Local synthesis uses eSpeak NG via espeakng-loader. eSpeak NG is
distributed separately by its upstream projects under GPL-3.0-or-later.
No optional runtime or model binaries are included in Git.

- [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)
- [Pinned model publisher and license](https://huggingface.co/Systran/faster-whisper-tiny)
- [eSpeak NG](https://github.com/espeak-ng/espeak-ng)
- [espeakng-loader](https://pypi.org/project/espeakng-loader/)
