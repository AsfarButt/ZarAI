# FasalHaq AI Step 01 handoff

**Gate B verdict · DEGRADED GO.** Step 02 can consume the shared SQLite
database, real reference tables, month-level retail series, and typed
contracts in place. Dated PBS wholesale observations support reference
lookups. A wholesale forecast requires a permitted, comparable historical
series with enough periods. Human speech and microphone capture require
separate validation. Asfar owns the final team release decision.

## Window and repository

The team confirmed the authorized build window was open. The agent's recorded
execution clock began at 03:39:27 PKT on 12 December 2026. The exact official
kickoff is undocumented. The conservative hard cutoff is 06:00 PKT. The
04:24:51 PKT validation checkpoint was 45 minutes 24 seconds after the
recorded start and left 95 minutes 9 seconds to cutoff, including the final
45-minute submission allocation. The handoff is earlier than the 90-minute
maximum to preserve time for the remaining roadmap. [Kickoff evidence](kickoff.md)

The local project is `A:\Hackathon` on `main`. The checkout was initially empty.
The kickoff is commit `9300460`. The first complete foundation is commit
`3e7520f`. The handoff commit can be identified with
`git log -1 --format=%H -- docs/step01_handoff.md`. There is no configured remote.
The schema is v1 and the canonical database is
`A:\Hackathon\data\local\fasalhaq.sqlite3`.

## Execution and release artifacts

| Package | Observed status |
|---|---|
| W01 | Confirmed team authorization, set up Git and the project venv, recorded the clock uncertainty and resources. |
| W02 | Downloaded and audited the permitted PBS and WFP inputs. Inspected the Punjab CRS and AMIS leads. The AMIS export was held out because of rights and unit ambiguity. |
| W03 | Exercised source adapters against actual Parquet, CSV and bulletin pages and checked representative original values. |
| W04 | DEGRADED GO at the readiness checkpoint because the real foundation was feasible and a wholesale forecast candidate remained uncovered. |
| W05 | Produced the catalogue, normalized references, source and coverage manifests, quarantine evidence and chronological split plan. |
| W06 | Initialized and replayed the 19-table SQLite schema with typed service definitions and scenario isolation. |
| W07 | Generated the 200 fictional farm cases and P01–P12 with repeatability evidence and isolated invalid fixtures. |
| W08 | Passed FND-01–FND-18. Dependency failure history and corrective actions are preserved. |
| W09 | Rebuilt from a clean clone, replayed the database, verified Git hygiene, and recorded the frozen inputs and Step 02 limits. |

Paths below are relative to `A:\Hackathon`.

| ID | Status | Path and content |
|---|---|---|
| D01 | DELIVERED | [docs/kickoff.md](kickoff.md) records authorization, clocks, starting state and Gate A. |
| D02 | DELIVERED | [data/manifests/sources.csv](../data/manifests/sources.csv) and [data/config/sources.json](../data/config/sources.json) record actual access, rights, versions, hashes, counts and scope. |
| D03 | DELIVERED | [data/processed/crop_catalog.csv](../data/processed/crop_catalog.csv) contains 22 forms across all nine categories. |
| D04 | DELIVERED | [data/processed/yield_references.csv](../data/processed/yield_references.csv) contains 2,783 real district observations and original units. Unsupported forms are explicit. |
| D05 | DELIVERED | [data/processed/market_prices.csv](../data/processed/market_prices.csv) contains 2,854 real prices, including 96 wholesale reference rows. Wholesale history is limited to three months per available series. |
| D06 | DELIVERED | [data/manifests/coverage.csv](../data/manifests/coverage.csv) and [data/manifests/split_plan.json](../data/manifests/split_plan.json) give actual gaps, dates, split counts and fallback status. |
| D07 | DELIVERED | [data/README.md](../data/README.md), [data/config/simulation.json](../data/config/simulation.json), and [data/config/policy_cases.json](../data/config/policy_cases.json) explain source and generator assumptions. |
| D08 | DELIVERED | [Farm bundle](../data/simulated/farm_scenarios.json), [policy bundle](../data/simulated/annual_policy_cases.json), [worked cases](../data/fixtures/worked_examples.json), and [invalid scenarios](../data/fixtures/invalid_farm_cases.json). |
| D09 | DELIVERED | [Migration](../storage/migrations/001_initial.sql), [database access](../storage/database.py), [CLI](../scripts/init_db.py), [typed boundaries](../core/contracts.py), and [integration notes](storage_contracts.md). |
| D10 | DELIVERED | [reports/step01_test_results.md](../reports/step01_test_results.md) reports all 18 results with recorded observations and reproduction evidence. |
| D11 | DELIVERED | [docs/step01_handoff.md](step01_handoff.md), this release and integration record. |

## Real data inputs for Step 02

- `PBS_DISTRICT_CROPS_2026_10` has 2,783 yield references across 36 Punjab
  districts and ten mapped commodity forms from FY2015–16 to FY2024–25.
  Maize ends in FY2023–24. Preserve source form, original area/production
  units and fiscal reporting scope. Each district uses a `PK_PB_PBS_*` ID.
  Rice and cotton district rows were excluded for unconfirmed physical basis.
  [Publisher and attribution](https://darbar.adaad.org/datasets/crops-district-fy/)
- `PBS_MBS_2024_09` contains 96 dated Punjab wholesale prices across ten
  cities for wheat, dry maize grain, super basmati, broken basmati and
  milled IRRI-9. Use market IDs `PK_PB_PBS_CITY_*` and match grade and basis.
  Prices cover July 2023, June 2024 and July 2024. For example, Lahore average
  wheat in July 2024 was PKR 76.25/kg after unit conversion. Data are dated
  references and may be unsuitable for a current comparison. [PBS bulletin](https://www.pbs.gov.pk/wp-content/uploads/2020/07/MBS_Sep_2024.pdf)
- `WFP_PAK_FOOD_2026_12` contains 2,758 licensed monthly retail observations
  in Lahore and Multan from January 2004 through October 2026. The two market
  IDs are `PK_PB_WFP_291` and `PK_PB_WFP_292`. Retail price series use
  `retail_observed` with unknown grade. [WFP dataset metadata](https://data.humdata.org/api/3/action/package_show?id=wfp-food-prices-for-pakistan)
- The 97,896-row AMIS mirror was inspected and excluded. Its original AMIS
  site states reserved rights and the CSV does not declare its price unit.
  PakDataHub's documented history export requires credentials. A later owner
  can obtain an approved export with documented form, grade, unit, dates and
  usage rights, then test it as a new source version. [AMIS portal](http://www.amis.pk/)

The full real tables are local exports from permitted pinned sources. The
WFP snapshot is stored in Git under its IGO attribution terms. The PBS
local input files and processed real rows rebuild using the source manifest
and CLI. The source checksum, coverage and error audit control drift.

### Monthly candidate series

All the candidate rows below share training cutoff **2019-11-30**.
Validation spans **2019-12-31 to 2023-04-30**. Test spans **2023-05-31 to
2026-10-31**. Each split count is the observed target count, before lag and
exact-horizon filtering. See the [split plan](../data/manifests/split_plan.json)
for usable examples and actual gaps.

| Series ID | Form and market | Train start | Train / validation / test |
|---|---|---|---|
| `SERIES_3b4c5892c69e85b968b429ab` | Wheat grain, Lahore | 2006-01-31 | 167 / 41 / 42 |
| `SERIES_87ac5dc87addfb416c833ac6` | Wheat grain, Multan | 2006-01-31 | 167 / 41 / 42 |
| `SERIES_64de86b6975b797ab1545b1b` | Broken basmati, Lahore | 2004-01-31 | 191 / 41 / 42 |
| `SERIES_79ab82e8a7d019006a7d3f7d` | Broken basmati, Multan | 2004-01-31 | 191 / 41 / 42 |
| `SERIES_0f30fe0ff438f581ff6803e2` | Coarse milled rice, Lahore | 2006-01-31 | 167 / 41 / 40 |
| `SERIES_2bd4e6f9a7081e8fb7a88425` | Coarse milled rice, Multan | 2006-01-31 | 167 / 41 / 42 |
| `SERIES_96e1024aa44666c2c380b5e5` | Refined sugar, Lahore | 2013-01-31 | 79 / 41 / 42 |
| `SERIES_b410c165ecd471c238009290` | Refined sugar, Multan | 2013-01-31 | 79 / 41 / 42 |

Forty other series are reference-only. The PBS wholesale series have three
observed months each. Remaining WFP series fail the minimum observed history
or exact-lag thresholds. Unsupported forms and basis-specific price coverage
are visible in the catalogue. Use a one-calendar-month horizon for these
retail candidates. Preserve the matched last-known and seasonal-naive
baseline plans before any trained model evaluation.

## Fictional data and environment

The same seed 42, configuration hashes, normalized yield snapshot and
NumPy 2.2.6 reproduced both JSON bundles byte for byte. There are 200
fictional farm records, 155 with real district yield calibration and 45
with explicit hypothetical yields. Prices and costs are fictional in all
200. Counts are 54 local better, 54 local worse, 47 ties and 45 with no
comparable alternative. The 41 full and 159 partial sales preserve domestic
stock. Median area is 3.06 acres. Nine invalid cases are isolated from seed
state. P01–P12 supply simulated trade, arrival, fund and distribution
events as fixtures. The seed creates 13 scenarios, 33 annual balances, 24
offers, 200 farmers and lots, 460 reviews, 400 movements and 200 sales.

Windows 11, Python 3.12.10 and SQLite 3.49.1 ran the foundation. NumPy/Pandas,
PyArrow, pypdf, scikit-learn, SciPy/HiGHS, Streamlit and Plotly were verified.
Faster-Whisper 1.1.1 and CTranslate2 4.9.2 ran the pinned multilingual Tiny
model on CPU int8 after pinning PyAV 15.1.0. eSpeak NG generated 1.814 s of
fictional Urdu. Inference produced text with a different transcription.
Windows enumerated a microphone endpoint. App capture permissions, Urdu
intelligibility and numeric recognition still need real testing.
[Environment results](../reports/step01_environment.json)

## Step 02 starting tasks

1. Open the canonical SQLite database through `storage.database.connect`.
   Use `FARM_COHORT_V1` for seeded lot and stock reads. Use a fresh fictional
   scenario ID for interactive tests. The reset contract isolates prior
   runs and immutable references.
2. Build the farmer/CropTrace vertical slice using the crop form IDs, district
   lookup data, confirmation/version boundary and seeded comparison cases.
   Use the [worked case](../data/fixtures/worked_examples.json) as an independent
   arithmetic oracle. Provide a user-confirmed quote path for stale,
   unsupported or noncomparable observations.
3. Evaluate the pinned real wheat or rice monthly retail candidates on their
   declared price basis. Include the matched naive baselines and an untouched
   test split. Keep unsupported wholesale forecasts unavailable until the
   research lead supplies a permitted eligible series. The model registry
   currently has zero rows.
4. Keep manual and assisted entry available. Revalidate local Urdu audio with
   confirmed fictional human utterances and actual capture permissions. The
   optional local model can be opened from
   `data/local/audio_smoke/faster-whisper-tiny` after checksum verification.
5. Run the reproducibility commands from the [root README](../README.md)
   when starting in a new checkout. Preserve the existing worktree database
   for immediate local integration. [Verified reproduction](../reports/step01_reproduction.md)

The Step 02 agent can proceed without rebuilding the foundation. Its open
data and accessibility dependencies are the comparable wholesale history
and validated Urdu capture/recognition paths.
