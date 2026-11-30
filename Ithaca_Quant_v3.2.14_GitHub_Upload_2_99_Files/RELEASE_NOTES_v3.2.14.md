# Ithaca Quant v3.2.14 — Model-stage memory cleanup

## Trigger and verified scope
A real Streamlit screenshot reported **Worker RSS 1413 MB exceeded its 780 MB safety budget during modeling**, after v3.2.13 completed feature building. That is a model-training memory failure. The 780 MB worker budget is intentionally below the host's available memory to protect the website process.

## Code changes
`ithaca_quant/model_tournament.py` now:

1. Applies the identical six-year mature-label predicate as `training_snapshot` through a mask, rather than duplicating the complete historical panel.
2. Builds the same selection, audit-training, and audit-observation rows using the identical predicates and row order.
3. Runs input-availability checks, then disposes audit frames while fitting the selection models, preventing selection and audit data copies from overlapping unnecessarily.
4. Releases trained selection models and their copied frames **before** reloading and fitting the audited models.
5. Releases completed audit model objects before the final challenger refit.
6. Best-effort Python garbage collection and `malloc_trim` on Linux between phases. Memory release affects freed allocations only.

**Unchanged:** 3 independent challenger models, incumbent ensemble, random states, inputs, horizon, selection/audit windows, FDR gates, feature families, stock coverage, default Yahoo data, website-controlled scanning, and entry/exit rules. Historical cross-sectional models remain globally pooled, not independently trained for all 600 stocks in this website scan.

## Verification and remaining limitations
- The new model tournament passed focused regression tests and matched an incumbent-version synthetic golden fixture within floating-point precision. This is numerical output equivalence, **not** a live forecasting accuracy study.
- The full 600-stock live Yahoo scan was **not** completed or benchmarked on Streamlit Cloud. Its prior 1413 MB worker peak is observed; the new peak on that instance is **unknown**.
- A larger modeling benchmark exceeded execution limits. The release **cannot** claim to solve all 600-stock memory failures or finish within one minute. Full-universe screening and full 600-stock deep-model fitting have separate costs.
- Reusing Yahoo history still depends on hosting persistence, Yahoo response rates, market-data availability, and shared-server memory. Do not increase the worker memory guard merely to bypass it.

## Immediate safe workaround
Keep **Listings to scan: ALL available** for full exchange screening. Reduce only **Stocks to model deeply** (e.g. 50 or 100) if you need the website to finish on current hosting. This leaves the screening universe unchanged but explicitly reduces how many securities receive independent deep-model evaluation. For a full 600-stock fit, more RAM/compute or an external compute service may be necessary, and its output must be validated before publication.
