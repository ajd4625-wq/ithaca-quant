# Ithaca Quant v3.2.8 — Historical button crash isolation

## Actual change

Previous v3.2.7 reduced the model replay to 12 tickers and 2 windows, but **still ran repeated model training inside Streamlit Cloud**. This was not a robust crash boundary, and the website could still be terminated under constrained memory. The new release **removes all calls to `run_walk_forward` / `cached_backtest` from `app.py`**. Both historical evidence entrypoints are now read-only, isolated Streamlit fragments that query a *maximum of 1,200 already recorded, resolved, timestamp-eligible forecast rows*. Database queries apply the limit before returning records. They never retrain or download historical prices.

The leaderboard shows actual previously logged first-recorded outcomes only. If there are none, it explicitly says insufficient evidence rather than fabricating past predictions. The app does not label these correlated observations as independent evidence of an investment edge.

## Full historical validation still available

Use GitHub → **Actions → Ithaca Quant - Historical validation (offloaded)** → **Run workflow**. Change ticker names, years, or periods, then download `ithaca-historical-validation` artifact. The job invokes `scripts/run_historical_validation.py` on the GitHub runner, not the Streamlit process. A local terminal can also run that script. The default Yahoo ticker list is survivor-biased and cannot certify comprehensive delisting coverage; use a legitimate private historical archive for strict research. Do not commit licensed datasets or secrets.

## Why a live Streamlit crash cannot be fully diagnosed here

The browser's generic `Oh no` page does not reveal the fatal exception or whether the Cloud worker was OOM-killed. This release removes a confirmed heavyweight in-web operation, but complete live deployment verification requires **Manage app → Logs** and monitoring after redeployment. Memory used to produce the normal stock ranking is a separate potential pressure source.

## Migration

Extract both GitHub upload ZIPs and upload **their contents** to the same repository, keeping paths. `streamlit_app.py` remains the deployment entrypoint. Ensure the repository's `.github/workflows/ithaca-historical-validation.yml` is uploaded.
