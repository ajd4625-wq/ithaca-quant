# Ithaca Quant v3.2.10 — Same-signal universe performance patch

This release **only eliminates redundant work** during full-market screening and ranking. The feature formulas, stock eligibility checks, model hyperparameters, training data, forecasts, probability calibration, and published entry/exit policy are unchanged.

## Changes

1. **One screen calculation, two views.** The full-market candidate table is calculated once. The shortlist reuses its calculated indicators and restores original input order to preserve the same tie policy.
2. **Batch news archive reads.** Rather than opening one local or remote database query per ticker, the universe workflow loads archived headlines with bounded batches (400 securities per SQL request). Original first-seen timestamps and per-ticker records are preserved. This is particularly beneficial with a remote SQL database, but improvement depends on database latency and record volume.
3. **Indexed tournament evaluation.** Each historical selection and audit window is grouped by ticker once. Historical evidence, model fitting, significance thresholds, and winner decisions are unchanged.
4. **Shared SPY rolling statistics.** Daily benchmark returns and 60-session benchmark variance are calculated once, not once for each security.

## Verification

- Exact pre/post output comparison on a 600-stock synthetic screener, 60-stock feature panel, and 14-stock full model tournament: all results matched exactly in the tested environment.
- Offline regressions include parity checks for the screen, benchmark features, and timestamped archived news.
- No claim is made that Yahoo Finance calls or first-run model fitting are faster by a specific amount; these depend heavily on external provider and machine speed. Full-universe market-data downloads remain subject to Yahoo throttling.
- No live Streamlit Cloud verification or proof of greater predictive accuracy.

## Deployment

Extract both GitHub ZIP packages into one repository root; all source folders and workflows are preserved. Run the existing deployment preflight and Streamlit entry point `streamlit_app.py`. Do not upload ZIPs directly as files expecting GitHub to extract them.

## Completed offline verification

- 64 focused/release checks passed; 58 pipeline/data checks passed; 72 additional completed compatibility checks passed (**194 passing completed tests**).
- Five historic leaderboard-label tests failed, with **exactly the same five failures reproduced on the untouched v3.2.9 source**. This performance patch does not alter that module.
- A larger legacy test command timed out before completion and is **not counted as a pass**.
- ZIP integrity, exact reconstruction, and deployment preflight were checked for this release.
