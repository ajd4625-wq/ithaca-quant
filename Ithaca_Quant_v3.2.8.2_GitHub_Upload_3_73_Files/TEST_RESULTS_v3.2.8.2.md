# v3.2.8.2 Test Results — December 2, 2026

### Completed test groups
- Version/deployment consistency, single-stock, and new detail tests: **47 passed**.
- Leaderboard, Early Entry, historical-signal review, and crash-safety group: **64 passed**.
- Core models, validation, historical-data integrity group: **51 passed**, one unrelated optional LightGBM/scikit-learn feature-name warning.
- Chart, holdings, provider, news, SEC, portfolio, and other legacy compatibility group: **208 passed**.
- Final focused check after publication-guard adjustment: **23 passed** (repeat verification).

Pytest discovered **356 unique tests**. All 43 test files were included in the completed groups; 14 tests appeared in more than one group. No completed group had failures. Tests ran locally against synthetic fixtures and source-level app checks.

### New exact-parity checks
- 300 randomized stocks: the explainable Early Entry checklist agrees with `signals.plan_signals` on whether the technical setup qualifies.
- Missing values are UNAVAILABLE rather than PASS; 10-session horizons fail the 20-session gate.
- Unreviewed or acquisition-cautioned inputs cannot be promoted to confirmed Early Entry status.
- The clicked dataframe row maps to the ticker actually displayed after sorting.
- Row detail reuses existing market prices, leaderboard review, and three-AI forecasts instead of retraining models.
- The seven core model/feature/screen modules are byte-identical to v3.2.8.1.

### What was *not* tested
- Interactive click-to-inspect behavior in a live Streamlit Cloud instance (Streamlit itself is not installed in this test runtime).
- Live Yahoo, SEC, exchange-directory performance, or completeness of delisted records.
- Large-universe memory stability; the original v3.2.8.1 scan architecture remains unchanged.

**Interpretation:** These tests support code consistency, not a guarantee of stable hosted performance, improved live forecasting accuracy, or real-world trading results.
