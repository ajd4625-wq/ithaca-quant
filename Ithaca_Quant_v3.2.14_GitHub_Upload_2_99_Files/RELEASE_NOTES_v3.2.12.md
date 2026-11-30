# Ithaca Quant v3.2.12 — Website-managed automatic full-universe scans

**Goal:** Return control of the full NYSE/Nasdaq scan to the website. No GitHub Actions, no manual result publication, and no page refresh required. Continue using the **original** production screening, chronological feature-building, forecasting, three-model stock tournament, validation thresholds, signal labels, and forecast horizon.

## Implemented

1. The `Full NYSE + Nasdaq scan` button now starts the complete scan **from Streamlit**, through a separate local Python research worker. Selecting the automatic full-market dashboard also starts a missing scan automatically.
2. A 5-second Streamlit fragment polls an atomic progress record and automatically loads the finished snapshot. The view remains responsive while the external worker is busy; the main Streamlit process does not train the models.
3. `ALL available` is the default *listing coverage*, and the process attempts every exchange-eligible active ticker returned by the exchange directory. The sidebar's **Stocks to model deeply** control still determines the final deep-model shortlist. This is NOT a full model for every listed security and is NOT a historical delisted universe.
4. The first scan downloads historical data in bounded Yahoo batches of up to 120 symbols (versus 75 previously). Repeated scans use the existing `refresh_market` overlap checks and cached complete history, rather than downloading five years from scratch. The older complete verified snapshot stays visible while a newer one is being produced.
5. Screen-only, preliminary candidate prices are shown before deep training finishes, clearly labeled **NOT AI signals**. The engine never publishes a partial model result as a complete one.
6. A worker-memory safety limit, isolated child-process failure reporting, atomic snapshot publishing, and no more than **two automatic retries** help contain failures to the research worker.
7. Identical input fixtures are used to compare the old and new production forecast paths. No model hyperparameters, historical eligibility requirements, or entry/exit rules have been simplified to meet a speed target.

## One-minute goal: important distinction

**No one-minute completion guarantee can be made for an entirely cold ALL-available universe scan or for 600 five-year models on Streamlit Community Cloud.** Thousands of independent Yahoo downloads, server memory, rate limits, and the original training computations may make the full scan take several minutes, or fail safely if the provider or resources are insufficient. Existing valid cached results should reload immediately, and returning scans can be faster by fetching only recent bars. The website refreshes without manual work while a session is open. No performance claim is made without a live timed production benchmark.

## Data and operational limitations

- Yahoo is an unofficial source and the number of usable histories can be smaller than the number of listings attempted; failures are counted, not hidden.
- Only eligible *current* NYSE/Nasdaq listings are discovered. Complete delisted security histories and settlements remain unavailable.
- State and cached snapshots are local to the running Streamlit instance by default and can disappear when Streamlit Cloud restarts. Set `ITHACA_WEBSITE_SCAN_DIR` to a mounted persistent directory if available. `ITHACA_DATABASE_URL` persists market caches, but does not by itself persist the new snapshot files.
- The user can still choose historical years, forecast horizon, boom threshold, deep-model shortlist, and fast/full mode. A settings change produces a different, explicitly identified scan.
- The worker can hit Yahoo rate limits or the memory budget; those errors are shown instead of faked returns.
- `scripts/run_universe_snapshot.py` remains usable for command-line historical research; GitHub Actions remains optional, **not required**.

## Verification

Run `PYTHONPATH=. python -m pytest -q tests/test_v3212_website_auto_universe.py` for the new job controls, accurate snapshot reuse, and equivalent forecast fixture. Run `PYTHONPATH=. python -m pytest -q tests` for the existing suite. The release should not be called Cloud-verified until a real Streamlit session runs its full scan and is checked in Cloud logs.
