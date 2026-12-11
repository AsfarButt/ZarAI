# Step 01 data

## Sources and transformations

| Source | Local input | Approved use in this foundation |
|---|---|---|
| Pakistan Bureau of Statistics via Hiba Sameen / Data Darbar | `raw/pbs_crops_district_fy.parquet` | Attributed district crop area and production. Adapted kg/acre values carry the original aggregate units and reporting period. |
| Pakistan Bureau of Statistics, September 2024 Monthly Bulletin of Statistics | `raw/pbs_mbs_sep2024.pdf`, PDF page 73, table 7.8 | Dated intercity wholesale references with published commodity specification, reported grade and unit. |
| World Food Programme via Humanitarian Data Exchange | `raw/wfp_food_prices_pak.csv` | Actual monthly retail observations, CC BY 3.0 IGO, with the source market and observation date preserved. |
| Punjab CRS district wheat PDF | `raw/punjab_wheat_2022_25.pdf` | Source inspection only. Explicit redistribution terms were unverified. |
| AMIS historical export via MuhammadAliEjaz1 | `raw/amis_mandi_prices_raw.csv` | Source inspection only. The original AMIS site reserves rights, and the downloaded CSV has no explicit unit header. |

The [source manifest](manifests/sources.csv) has stable IDs, exact locations,
terms, checksums, schema inspection, accepted counts and exclusions. The
[source configuration](config/sources.json) is the pinned acquisition input.
The [raw source notes](raw/README.md) document attribution and snapshot handling.

- [PBS reporting and reuse policy](https://www.pbs.gov.pk/data-dissemination/)
- [Data Darbar release and source credit](https://darbar.adaad.org/datasets/crops-district-fy/)
- [PBS monthly wholesale bulletin](https://www.pbs.gov.pk/wp-content/uploads/2020/07/MBS_Sep_2024.pdf)
- [WFP source and IGO license metadata](https://data.humdata.org/api/3/action/package_show?id=wfp-food-prices-for-pakistan)
- [AMIS source portal](http://www.amis.pk/)

### Canonical observations

- `processed/crop_catalog.csv` lists nine categories and 22 configured forms.
  Alias matching asks for the form when a label resolves to multiple forms.
- `processed/yield_references.csv` contains 2,783 real PBS district references.
  The selection uses Punjab FY2015–16 through FY2024–25 and documented source
  mappings. `Mong` maps to dry mung bean. The generic Rice and Cotton records
  were excluded because the safe form or original production unit could not
  be confirmed. The lowercase source `potato` series has a different PBS crop
  ID and remains outside the mapped `Potato` series. The PBS data supplies annual
  reporting periods. Season remains `UNSPECIFIED` in those reference records.
- `processed/market_prices.csv` contains 2,854 real observations. 2,758 WFP
  actual observations are retail. The 96 PBS observations are published
  wholesale averages for June 2024, July 2024 and July 2023. A reported date
  and the calendar period boundaries are distinct fields. For the PBS monthly
  stamps the first day identifies the period. WFP's supplied observation date
  remains intact.
- `manifests/normalization_audit.csv` records quarantines, deduplications,
  and material price-jump flags. Exact duplicates keep the first raw locator.
  Conflicting observations quarantine the entire key. Adjacent price jumps
  over 3× in either direction stay in the observed dataset with a flag.
  Source selection exclusions are counted in the manifest.

Canonical area uses 2.47105 acres/ha. Farm mass uses kg and a 40 kg trading
maund. Observed price is expressed in PKR/kg after the declared source-unit
conversion. The pipeline rejects zero-area yield denominators and ambiguous
quantities. Unknown grade prevents grade-specific comparison. Public market
IDs remain source-scoped and are distinct from PBS district codes.

## Forecast inputs

[Coverage](manifests/coverage.csv) and the [split plan](manifests/split_plan.json)
identify 48 observed series and eight monthly retail screening candidates. The
shared cutoff applies within a source, price basis and frequency. Holdout
targets follow training and validation. Lag features use exact calendar
offsets 1, 7 and 30 before the forecast origin, with no future fill. The horizon
is one calendar month for the observed monthly candidates. Daily screening
defines a seven-day horizon for a future permitted daily series.

Retail series describe retail markets, with unknown grade as appropriate.
The wholesale bulletin has insufficient chronology for forecast screening.
The farmer fallback is a dated, matched reference or a user-confirmed quote.
Dataset publication timestamps are unavailable. Use actual historical
availability before claiming a real-time forecast backtest.

## Fictional and intentionally invalid inputs

NumPy `Generator(PCG64(42))` generates the 200 default fictional farm records
using [simulation.json](config/simulation.json). The bounded single-agent
target keeps the generated cohort practical to inspect and seed. The step
covered all nine farm categories, including better, worse, equal and unavailable
alternative comparisons for every category. All quotes, selling costs and
farmer facts are scenario assumptions.

The generator draws integer hundredths over 1–5 acres and uses a 0.70–1.30
fictional actual-yield multiplier. It samples the latest matching available
district/form aggregate from an earlier fiscal year. The estimate then carries
`ESTIMATED` provenance and cites that specific reference. Where no match exists,
the assumption is `SIMULATED`. No paddy or seed-cotton yield was inferred from
a different form. The simulated price spread is capped at half the modeled
net wholesale price. All rates, cost ranges, rounding, and sale proportions
are assumptions. The outputs describe the configured fictional cohort.

The `FARM_COHORT_V1` annual snapshot sums the confirmed fictional harvest by
form. Demand and reserve are explicit cohort assumptions. Domestic sales
transfer ownership without reducing production. The national-style `P01`–
`P12` fixtures use independent hypothetical inputs from
[policy_cases.json](config/policy_cases.json), with separate import financing,
FX, collected receipts and arrivals. The fixture event sequence is curated
input for later assessment. The shared SQLite seed loads the policy
scenarios, annual balances and offers, and leaves the curated realization
examples in the JSON fixture.

[Worked examples](fixtures/worked_examples.json) contain independent expected
amounts from the roadmap. [Invalid cases](fixtures/invalid_farm_cases.json)
are isolated mutations used only by tests. All trade and fiscal outcomes
are hypothetical.

Rebuild with `python -m scripts.generate_simulation` after normalizing the
pinned inputs. The generated bundle records the NumPy version and the config
and normalized yield SHA-256 hashes. See the [root README](../README.md) for
the complete commands.
