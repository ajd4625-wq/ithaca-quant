# v3.2.8 Verification — November 24, 2026

## Completed test groups

- Deployment `python scripts/preflight.py` — **PASS**, matching `3.2.8` app/package version and no syntax errors.
- `tests/test_v328_crash_safe_historical_evidence.py`, `test_v321_forecasting_mode.py`, `test_release.py`, `test_import_integrity_v142.py`, `test_v23_rebuild_deployment.py`: **21 passed**.
- `test_v328_crash_safe_historical_evidence.py`, `test_v327_validation_resource_safety.py`, `test_v325_free_history.py`, `test_v326_delisted_sec_registry.py`: **30 passed**.

The completed groups overlap on 6 new tests; **45 distinct tests passed** across these clean runs. An earlier combined compatibility run reported 51 passing tests but failed to finish teardown before timeout. It is **not** counted as a complete run.

## What is specifically verified

1. The web app contains no direct `run_walk_forward`, `cached_backtest`, or `run_validation` calls.
2. The new hosted UI uses a Streamlit fragment and SQL-capped reads of already matured, timestamp-eligible predictions.
3. Invalid query sizes are rejected; late and unresolved predictions are excluded. Empty evidence produces no fabricated metrics.
4. The new GitHub Actions manual workflow invokes the existing offline full-tournament runner and uploads result files.
5. Deployment-source syntax and matching version labels passed preflight.

## Not verified here

- Actual Streamlit Cloud resource use and web deployment behavior, which require the deployed site's logs.
- Availability/reliability of the user's connected Yahoo, SEC or SQL services.
- Completion of GitHub Actions in the user's repository or accurate investment forecasting.
- Absence of any other crash path or runtime error outside the historical-evidence buttons.

The code avoids the known expensive in-web historical replay path; it does **not** establish the root cause of the earlier generic `Oh no` page without server logs.
