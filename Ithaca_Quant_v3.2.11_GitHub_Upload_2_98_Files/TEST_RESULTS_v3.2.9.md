# Ithaca Quant v3.2.9 — Verified Test Results

## Automated tests

The repository's **351 collected automated tests** passed when run in four non-overlapping groups of test *files*. The one signal-consistency test file was included in groups 1 and 4; unique pass count excludes that duplicate run:

| Group | Completed tests | Notes |
| --- | ---: | --- |
| Release labels, model routing, leaderboard/news event behavior, existing safety and signal synchronization | 98 | Passed |
| Core app, data, quotes, chart, search, metadata and pipeline | 63 | Passed; scikit-learn parallel warning messages |
| Historical UI format, incremental refreshing, accuracy and holdings | 44 | Passed |
| History/archive/delistings, risk, analyst, model zoo, deep per-stock research, forward evidence, synchronization | 158 | Passed; LightGBM feature-name warning |
| **Distinct collected tests** | **351** | **All represented, with overlap deduplicated** |

`python scripts/preflight.py`: PASS (root files, matching version, Python syntax). This preflight does **not** prove Streamlit Cloud deployment, network connectivity, or vendor entitlements.

## Dedicated v3.2.9 tests

The new shared decision tests check identical entry/exit labels and reasons for the same ticker, day, risk budget, forecast horizon and settings. They also check that old, mismatched, missing, duplicate, and incompatible adjusted-price signals cannot be presented as the same decision. The app review path reads the published leaderboard result and does not retrain solely to assign contradictory badges. Separate per-stock stock-engine tests cover minimum sample lengths, nonoverlapping windows, no future-label leakage, per-stock model input families, and false-discovery gating.

## Synthetic smoke example

An offline **five-stock synthetic fixture** was processed: 5/5 rows completed, 5 audit-only research rows; 0 globally qualified model winners. The run demonstrates software execution but is NOT a real-market accuracy claim.

## Limitations / not validated

- No live Yahoo Finance, SEC EDGAR, or analyst API integration test was completed here.
- No actual live Streamlit Cloud deployment, memory/CPU metric, or real-time quote consistency was verified.
- No comprehensive independently authenticated delisted-stock or institutional price history has been acquired.
- No forward-market benchmark or independent comparison with Claude, Two Sigma, Qlib strategies, QuantConnect strategies, etc. has been performed.
- A current-listed universe with free Yahoo records can be incomplete; individual models abstain on insufficient inputs.
- Local SQLite snapshots may not persist across Streamlit Cloud restarts. Configure durable SQL storage when using cross-session reviewed signals.
- Automated tests and synthetic examples cannot prove positive trading returns.
