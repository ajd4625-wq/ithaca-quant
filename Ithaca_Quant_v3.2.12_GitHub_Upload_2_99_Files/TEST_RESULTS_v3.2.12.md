# Ithaca Quant v3.2.12 — Verification (Nov 29, 2026)

## Completed tests

- **18 passing**: website worker controls, cache/race handling, two-retry cap, fixed-forecast equivalence, v3.2.11 snapshot integrity, release labels.
- **28 passing**: deployment/import integrity and historical-data compatibility.
- **26 passing**: unchanged universe performance, published-signal consistency, and historical-evidence crash protections.

**Total: 72 completed tests passed across these three distinct commands.** The new source passes Python compilation and `scripts/preflight.py` source-layout/release checks.

## Incomplete broader run

An additional broader accuracy/model regression invocation printed 24 passing-test markers but did not finish within its execution limit. Its results are not included in the completed total; the full test suite is **not certified passing** by this report.

## End-to-end comparisons

A fixed six-symbol synthetic fixture was processed with `scripts/run_universe_snapshot.build_snapshot` before and after the website-worker parameters were added. The selected screen and final model forecast DataFrames compared equal. The original three-model `forecast_asof` call and its training rules were preserved. The new worker accepts the exact `ALL available` configuration without silently reducing the scan.

This fixture proves source compatibility and unchanged calculations for fixed inputs; it **does not** prove equal forward-market accuracy or unchanged Yahoo API responses across live scan runs.

## Not verified here

- No live ALL-available Yahoo download or 600-stock, five-year training job was completed on the user's actual Streamlit Cloud machine.
- No measured 60-second live scan is claimed; cold provider downloads can take longer or be rate-limited.
- No guarantee that Streamlit's free memory tier can successfully train 600 models in one run.
- Local `.tmp` caches are ephemeral when the Cloud instance is replaced.

## How to reproduce

```bash
PYTHONPATH=. python -m pytest -q tests/test_v3212_website_auto_universe.py tests/test_v3211_cloud_safe_universe.py tests/test_release.py
PYTHONPATH=. python -m pytest -q tests/test_v23_rebuild_deployment.py tests/test_import_integrity_v142.py tests/test_v2_research.py tests/test_v31_historical_data_integrity.py
PYTHONPATH=. python -m pytest -q tests/test_v3210_universe_performance.py tests/test_v329_signal_consistency.py tests/test_v327_validation_resource_safety.py tests/test_v328_crash_safe_historical_evidence.py
PYTHONPATH=. python scripts/preflight.py
```
