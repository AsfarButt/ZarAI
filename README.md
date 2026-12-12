# ZarAI

**Fair value for farmers. Intelligent trade for Pakistan.**

ZarAI is an agricultural intelligence prototype that connects independent crop valuation, transparent harvest records and food-security policy simulation in one platform.

Built for **AI for the Next Billion — Venturethon, GIKI, 2026**.

## The story behind ZarAI

Imagine a smallholder farmer in Punjab who cultivates wheat on three acres of land. After harvesting 120 maunds, he receives an offer of PKR 3,100 per maund from a local buyer. Without an accessible way to compare market prices, transport costs and commissions, he has little information with which to negotiate.

ZarAI helps him evaluate the offer. It compares the amount he would actually receive from the local buyer against the net proceeds of a feasible alternative market sale. It explains the difference in simple language, provides a negotiation reference and lets him record his confirmed harvest and sale.

Now consider the broader agricultural system. Policymakers must protect domestic food supplies while deciding which commodities could be exported, which shortages require imports and how limited public funds could support affordability. ZarAI provides a separate, connected policy simulator to explore these decisions using transparent agricultural balances, trade constraints and a proposed stabilization fund.

The idea is simple: **help farmers make informed decisions at the individual level, and help planners examine better agricultural decisions at the system level.**

The example above is fictional. ZarAI is a research and hackathon prototype, not an official government service or a platform for executing real financial transactions.

## What ZarAI contains

ZarAI brings together three complementary capabilities through two connected portals.

| Component | Purpose |
| --- | --- |
| **Farmer Intelligence** | Compare crop-sale offers, estimate yield, assess selling expenses and provide an evidence-based negotiation reference. |
| **CropTrace** | Register crops, confirm harvest quantities, review records and track simulated sales through an auditable stock ledger. |
| **AgriBalance** | Model agricultural supply and demand, identify safe trade opportunities, validate policy plans and simulate subsidy allocation and distribution. |

### Farmer portal

Designed around smallholder farmers and accessible, beginner-friendly interactions.

- Register a crop with its district, cultivated area, season and commodity form.
- Estimate expected harvest using relevant yield references and update the record with the actual harvest.
- Review crop records and explicitly simulated approval decisions.
- Compare buyer offers with dated market references, including transport, commission and other selling costs.
- Generate a defensible price reference for negotiation without assuming every intermediary offer is unfair.
- Record confirmed partial or complete sales and track remaining stock.
- Use contextual help and manual input. Urdu speech assistance is part of the accessibility design; see the current limitations below.

### Government policy simulator

Designed as a transparent decision-support sandbox rather than a live government platform.

- Explore annual agricultural supply, demand, reserves, surpluses and deficits.
- Distinguish registered crop records, official statistical references and simulated national scenarios.
- Evaluate international trade options under food-security, procurement, supplier-capacity and financing constraints.
- Model a public contribution from profitable exports and an agricultural stabilization fund.
- Allocate eligible collected funds toward subsidized imports, subject to available stock and budget.
- Track simulated arrivals, commitments and distributions through an auditable ledger.
- Review independently validated plans, assumptions and policy limitations.

### Supported crop catalogue

Wheat, rice, maize, cotton, sugarcane, potatoes, onions, tomatoes and pulses. Commodity forms are distinguished where relevant, and historical price or yield coverage may vary by crop, district and period.

## How it works

```mermaid
flowchart TD
    A[Farmer portal] --> B[Crop registration and harvest confirmation]
    B --> C[Verification and market intelligence]
    C --> D[Net-value comparison and confirmed sale]
    B --> E[(Shared agricultural registry and ledger)]
    D --> E
    E --> F[Government policy simulator]
    F --> G[Supply, demand and protected reserves]
    G --> H[Constrained trade planning]
    H --> I[Independent validation]
    I --> J[Simulated settlement and stabilization fund]
    J --> K[Eligible subsidy allocation and distribution]
```

The shared registry connects the two portals without treating a small demonstration cohort as a complete national census. Domestic sales transfer ownership rather than creating or removing national production. Planned trade is separated from confirmed simulated settlement and arrivals.

### Intelligence and decision-making

ZarAI's architecture assigns five bounded logical responsibilities to a coordinated decision workflow:

| Agent | Responsibility |
| --- | --- |
| Farmer Agent | Crop valuation, missing-input clarification and negotiation support. |
| Verification Agent | Unit normalization, consistency checks and review flags. |
| Market Agent | Historical market references, forecast evaluation and freshness checks. |
| Trade Agent | Crop balances and constrained trade planning. |
| Stabilization Agent | Fund accounting, subsidy allocation and distribution monitoring. |

These agents are logical software responsibilities, not five independently hosted large language models. Numerical decisions are produced by explicit calculations and optimization tools, rather than unverified language-model arithmetic. Consequential simulated operations require confirmation.

The forecasting approach is evaluated against a simple persistence baseline. In the reported evaluation, the monthly trained model underperformed persistence, so the better-performing baseline was retained. Monthly estimates must not be presented as validated daily forecasts or live market prices.

## Technology stack

The implementation uses a lightweight Python-based architecture. The repository's dependency manifest and actual source code are authoritative for installed versions and enabled integrations.

| Layer | Technology |
| --- | --- |
| Application | Python 3 |
| Interface and visualization | Streamlit, Plotly |
| Data processing | Pandas, NumPy |
| Storage | SQLite |
| Machine learning | scikit-learn and persistence baseline |
| Optimization | SciPy / HiGHS |
| Voice | Multilingual Whisper-based speech recognition; optional hosted Groq integration if configured; Urdu TTS where available |
| Agent coordination | Python services, typed tools and bounded workflows |
| Validation | Automated regression tests and independent numerical checks |

## Getting started

### Requirements

- A computer with Python 3 and pip installed. Use the Python version specified by the repository's dependency or environment configuration; This checkout was tested with Python 3.12.10.
- Git, if cloning the project instead of downloading a ZIP.
- A modern web browser.
- The project's dependency manifest, required reference datasets, demo fixtures and any model assets used by the selected features.
- Optional: a microphone for speech features and an internet connection plus a Groq API key for hosted transcription, if that adapter is present.

The core manual workflow is intended to run locally. Hosted transcription, initial dependency installation and uncached downloads require internet access. No GPU or paid API is intended to be necessary for the manual demonstration; actual requirements depend on installed model assets.

### 1. Obtain the project

Download this repository using **Code → Download ZIP** on GitHub and extract it, or use Git with the HTTPS clone URL shown by GitHub:

```bash
git clone https://github.com/AsfarButt/ZarAI.git
cd ZarAI
```

If the project is already on your computer, open that folder instead.

### 2. Create a virtual environment and install dependencies

**Windows — PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

These commands use the virtual environment directly, so PowerShell activation is not required.

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

Run from the repository root. If the repository declares another installation method, follow its actual dependency configuration. If local data or model files are not included, use the repository's documented retrieval and initialization procedures before launching.

### Initialize local data and optional audio

Downloaded data, SQLite databases and model binaries are intentionally excluded from Git. Rebuild local references and the seeded demo before the first launch:

```powershell
.\.venv\Scripts\python.exe -m scripts.fetch_sources
.\.venv\Scripts\python.exe -m scripts.normalize_references
.\.venv\Scripts\python.exe -m scripts.generate_simulation
.\.venv\Scripts\python.exe -m scripts.init_db
```

For hosted/local audio decoding and Urdu TTS, also install the optional voice dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
```

The manual workflow does not require a Groq key or downloaded Whisper weights. Optional local Whisper acquisition and evaluated monthly model rebuilding are documented in [technical setup](docs/developer_setup.md). Initial installation/source acquisition needs internet access; cached manual/solver workflows are local. Source licenses and attribution are recorded in `data/manifests/sources.csv`.

### 3. Configure optional voice credentials

Manual operation does not depend on hosted speech recognition. Copy `config/environment.example` to `.env` in the project root, then enter your own key locally. The server loads this ignored file with python-dotenv; explicit process environment variables take precedence:

```dotenv
GROQ_API_KEY=
GROQ_WHISPER_MODEL=whisper-large-v3
GROQ_SPEECH_LANGUAGE=ur
```

Create your own key at [Groq Console](https://console.groq.com/keys). Use the exact configuration names supported by the actual adapter. Never commit `.env`, credentials or private recordings. Restart the server after changing credentials. Hosted uploads require explicit consent and are restricted to fictional team recordings; do not upload visitor audio.

Hosted Groq transcription is implemented and has returned actual API results. On ten short fictional synthetic eSpeak probes it extracted only 2/10 fields correctly (local ASR: 0/10); three unseen synthetic probes matched 0/3. Reliable human Urdu recognition has not been established. Use confirmed manual input for the demo. See [actual post-competition configuration and evidence](docs/postcompetition_configuration.md).

### 4. Start the application

The Streamlit entry point is `app.py`. From the repository root:

**Windows — PowerShell**

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**macOS / Linux**

```bash
.venv/bin/python -m streamlit run app.py
```

Open **http://localhost:8501** in your browser, or the local URL printed by Streamlit. Press `Ctrl+C` in the terminal to stop the server.

**Setup verification:** `app.py` is the tested entrypoint. Run from the repository root. Install dependencies and initialize the local data before first launch as shown below. Do not delete an existing database to fix a startup error. See [technical setup and source credits](docs/developer_setup.md) and the [demo runbook](docs/demo_runbook.md).

## Try the demonstration

Use fictional identities and an isolated seeded demonstration scenario. The following values are reproducible reference examples, not live commodity prices or actual government transactions.

### Example 1 — A fairer crop-sale decision

In the farmer portal, enter or select the following fictional wheat harvest and sale options. Confirm the harvest and compare the offers.

| Input | Value |
| --- | ---: |
| Cultivated area | 3 acres |
| Actual harvest | 120 maunds (4,800 kg) |
| Local buyer offer | PKR 3,100/maund |
| Alternative mandi price | PKR 3,700/maund |
| Alternative transport | PKR 12,000 |
| Alternative commission | 2% of gross sale value |
| Other alternative selling expenses | PKR 3,000 |

Expected independent calculation, assuming no additional local-sale costs and both offers are feasible:

| Result | PKR |
| --- | ---: |
| Local net proceeds | 372,000 |
| Alternative gross proceeds | 444,000 |
| Alternative commission | 8,880 |
| Alternative net proceeds | 420,120 |
| Potential improvement | **48,120 (12.94%)** |
| Equivalent alternative net price per maund | 3,501 |

ZarAI should also recommend a local offer when it produces better net proceeds, and should refuse to invent an actionable alternative when comparable prices or necessary conditions are missing. Recording a fictional 1,200 kg domestic sale leaves 3,600 kg with the farmer and 1,200 kg with the buyer; the total registered cohort remains 4,800 kg.

### Example 2 — Protect food supply and explore affordability

In the government simulator, load or recreate the fictional maize/rice policy scenario. Run the trade planner and inspect its validation results.

| Maize balance | Tonnes |
| --- | ---: |
| Available supply | 100,000 |
| Domestic requirement | 80,000 |
| Protected reserve | 10,000 |
| Maximum exportable surplus before other constraints | 10,000 |

Suppose the full permitted export is simulated at PKR 85,000 per tonne, with procurement of PKR 60,000 and selling expenses of PKR 10,000 per tonne.

| Simulated result | PKR |
| --- | ---: |
| Gross export revenue | 850,000,000 |
| Commercial profit after costs | 150,000,000 |
| Public contribution at 20% of profit | 30,000,000 |
| Stabilization fund allocation at 80% of collected contribution | 24,000,000 |

A separate rice-import scenario has a shortage of 5,000 tonnes and a landed price of PKR 120/kg. It requires **PKR 600 million in independent import financing**. Once the simulated funds are collected and the eligible stock has arrived, PKR 24 million could subsidize 5 million kg by PKR 4.80/kg, reducing the modeled effective landed cost to PKR 115.20/kg.

The contribution and allocation rates are hypothetical policy settings. Planned export receipts are not spendable cash, and the modeled effective cost is not a guarantee of retail price reductions. No actual import, export, tax collection or distribution takes place.

## Testing and release status

The team reported the following results after Step 06 stabilization. They describe the tested development snapshot, not a guarantee for every future commit.

| Evaluation | Reported result |
| --- | --- |
| Automated regression tests | **109 passed** |
| Farmer valuation reference cases | **5/5 correct** |
| Government policy scenarios | **12/12 independently valid** |
| Step 06 stabilization checks | 16 passed, 1 failed, 3 not run |
| Raw speech field extraction | 0/10; manual confirmation fallback retained |
| Release verdict | **DEGRADED GO** |

The Step 05 recovery point is commit `8edf8ab`, tagged `zarai-rc-step05`. Step 06 reportedly preserved that tag and fixed harvest-correction confirmation and disappearing rejection warnings. The exact Step 06 commit and any subsequent hosted speech update must be identified from the repository's actual Git history and reports.

If pytest is installed and used by the repository, run the regression suite from the root:

```bash
python -m pytest -q
```

Use the virtual environment's interpreter (or activate it first). Consult the repository's test configuration and handoff for the exact command and any fixture prerequisites. Report actual results for the checked-out commit, not the historical test count alone.

## Data, provenance and transparency

ZarAI distinguishes the following classes of information:

| Classification | Meaning |
| --- | --- |
| REAL | Historical or official reference data with a traceable source. |
| ESTIMATED | A derived quantity or assumption, not a directly observed fact. |
| SIMULATED | Fictional demonstration records, trade offers, policy assumptions and transactions. |
| USER_REPORTED | Values entered or confirmed by a user, without independent physical verification. |

Historical reference data is dated and may not represent current market conditions. A simulated government approval does not certify an actual crop, and national scenarios are not inferred automatically from a limited registry.

Reference resources identified during project planning include:

- [Pakistan National Agriculture Statistics Portal](https://na.data.gov.pk/Crops/Home) — crop statistics and yield references.
- [Punjab Agriculture Market Information Service](https://www.amis.pk/) — wholesale market-price references.
- [Pakistan Bureau of Statistics](https://www.pbs.gov.pk/) — agricultural statistics and context.
- [FAOSTAT](https://www.fao.org/faostat/) and [World Bank Commodity Markets](https://www.worldbank.org/en/research/commodity-markets) — potential international commodity references.

These are reference leads, not a claim that every source was successfully ingested. Consult the actual dataset manifest and model/evaluation reports for utilized sources, versions, periods, licenses and coverage. Restricted datasets and model weights should be retrieved according to their respective terms rather than redistributed without permission.

## Known limitations and responsible use

- Reliable automatic Urdu field extraction remains unproven. Actual hosted API calls work, but synthetic field extraction was only 2/10. Use the confirmed manual workflow; human speech accuracy is unverified.
- The trained monthly forecast did not beat persistence in the reported evaluation. Forecast coverage and freshness are limited.
- Exact cursor-following contextual help, some device accessibility checks and the narrated 120-second rehearsal remained incomplete at the reported stabilization checkpoint.
- Farmer identities, government approvals, foreign trade, public contributions and distribution are fictional or simulated in this prototype.
- Results depend on crop form, location, price comparability, farmer-reported quantities and the selected policy assumptions.
- This project does not establish government endorsement, real-world income improvements or nationwide food-price reductions.

Keep private credentials, personal information and raw private voice recordings out of the public repository. Use consented fictional test inputs for demonstrations. If hosted speech processing is enabled, explain the external data transfer and retain a local/manual alternative.

## Project resources and credits

Built for the [AI for the Next Billion hackathon](https://ai-for-the-next-billion.devpost.com/). The [organizer resource page](https://ai-for-the-next-billion.devpost.com/resources) identifies AI, voice and local development tooling.

Core technical references: [Streamlit](https://streamlit.io/), [scikit-learn](https://scikit-learn.org/), [SciPy optimization](https://docs.scipy.org/doc/scipy/reference/optimize.html), [Whisper](https://github.com/openai/whisper), [Meta MMS](https://huggingface.co/facebook/mms-1b-all) and [Groq speech-to-text documentation](https://console.groq.com/docs/speech-to-text). The actual source tree and credits manifest determine which libraries and models are used in the release.

No license is asserted by this README. Use the repository's LICENSE file, if present, and respect all third-party data and model licenses.

---

**ZarAI** — empowering informed agricultural decisions, from the farm to the policy table.

## Current post-competition publication check

- **114 regression methods passed**, including the five valuation cases, twelve independently validated policy scenarios and a fresh-checkout startup guard.
- Hosted Groq API configuration/loading and actual transcription were tested; speech accuracy remains limited as stated above.
- Multiple duplicate app servers caused an initial local-ASR memory-allocation failure. Consolidating the servers resolved it; the initial failure log is retained.
- Competition recovery snapshots remain unchanged at `zarai-rc-step05` and `zarai-rc-step06`. Subsequent credential loading, hosted verification and publication commits are explicitly post-competition work.
- `.env`, credentials, databases, recordings and downloaded model binaries are excluded. Each fresh clone must configure its own local environment/assets.

Run checks from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m scripts.audit_publication
```

See [the actual regression log](reports/publication_regression.log), [speech benchmark](reports/postcompetition_groq_voice.json), [QA acceptance ledger](reports/step05_test_results.md) and [release handoff](docs/step06_handoff.md). A passing automated suite is not a claim of complete voice, mobile or accessibility acceptance.
