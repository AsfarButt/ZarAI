# Observed monthly retail model evaluation

Run `python -m scripts.train_market` from the repository root after Step 01
initialization. The model consumes `SERIES_3b4c5892c69e85b968b429ab`, observed
WFP wheat grain prices in Lahore, market `PK_PB_WFP_291`, unknown grade,
monthly retail quote basis. The source remains `WFP_PAK_FOOD_2026_12`.

The real-data candidate is scikit-learn GradientBoostingRegressor, seed 42,
100 estimators, learning rate 0.05 and maximum depth 3. It uses exact monthly
calendar lags and earlier rolling windows. It trains on 136 usable targets
from August 2008 through November 2019. Validation has 41 targets from
December 2019 through April 2023. Test has 42 targets from May 2023 through
October 2026. The selected operating algorithm was fixed using validation
MAE before test evaluation.

| Algorithm | Validation MAE | Validation RMSE | Test MAE | Test RMSE |
|---|---:|---:|---:|---:|
| Gradient Boosting candidate | 30.3111 | 37.2175 | 65.1310 | 68.4855 |
| Last known price | 4.1034 | 5.9178 | 5.1760 | 7.4068 |
| Seasonal naive | 17.1785 | 23.0306 | 33.1229 | 35.7315 |

All errors are PKR/kg on matched targets. Last known price won validation
and supplies operational estimates. The candidate remains trained and
registered with its SHA-256, feature order, split dates, source data digest,
and coverage. The candidate has no demonstrated advantage over persistence.
No uncertainty interval was evaluated.

The observed source covers monthly retail prices. Supported inference uses
a one-calendar-month horizon. `forecast_market_price` refuses a daily
seven-day horizon, unregistered series, pre-training origin, stale source
month, missing features, or a mismatched artifact hash. The 2026-10-31 origin
produces the 2026-11-30 persistence estimate PKR 130/kg. An as-of request in
December 2026 requires a newer observation. Historical publication timestamps
are unavailable, so historical availability is an explicit assumption.

`get_market_prices` retrieves a matching source basis, grade, form and market
whose period ends on or before the requested as-of date. It preserves the
source unit, original price, provenance and stale status. It returns a typed
needs-input result where no comparable observation exists.

The observed smoke evidence is in `step02_model_smoke.json`. It includes
future-target mutation, past-only feature checks, dated reference conversion,
stale and unsupported forecasts, and an isolated registry hash tampering test.
These checks were executed against the actual imported source database.

Step 04 can import `models.market.forecast_market_price` and
`models.market.get_market_prices`. Both return the shared `ToolResult`
envelope with structured dictionaries, sources, warnings and input version.
Local candidate artifacts are under `data/local/models` and excluded from Git.
Retrain using the pinned sources to regenerate and register them in another
checkout.
