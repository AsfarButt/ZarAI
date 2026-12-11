# Raw source snapshots

`wfp_food_prices_pak.csv` is the unchanged WFP/HDX snapshot downloaded on
12 December 2026 PKT. World Food Programme supplied the data through the
Humanitarian Data Exchange, licensed under Creative Commons Attribution 3.0
IGO. The CSV contains public market-level observations and market centroids.
The normalization pipeline retains only approved Punjab market observation
fields and omits coordinates. No WFP affiliation or endorsement is implied.

- [WFP dataset metadata](https://data.humdata.org/dataset/wfp-food-prices-for-pakistan)
- [HDX API license metadata](https://data.humdata.org/api/3/action/package_show?id=wfp-food-prices-for-pakistan)
- [CC BY 3.0 IGO legal terms](https://creativecommons.org/licenses/by/3.0/igo/legalcode)

For the pinned PBS district and wholesale bulletin files run
`python -m scripts.fetch_sources` from the project root. The exact URLs,
attribution, original retrieval times and checksums are in `../config/sources.json`.
Those files remain local. The command fails on version drift and preserves
any existing local file. Obtain the recorded snapshot from the technical lead
if its public publisher has replaced the original version.

The AMIS mirror and Punjab CRS PDF were inspected locally for source audit.
Their rights limitations are recorded in the source manifest. Their content is
outside the normalized tables, seed calibration and distributed files.
