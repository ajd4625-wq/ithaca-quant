# v3.2.13 reproducible test report

- `python -m pytest --collect-only -q`: **376 tests collected**.
- The full collected suite passed in separate completed groups, totaling **376 unique tests** (the largest all-at-once legacy groups were not required). Completed commands and counts: [48 (overlaps other groups), 70, 68, 80, 134]; the union is all 376 tests. A single uninterrupted combined run was not completed.
- Full-size synthetic memory fixture: v3.2.12 1,537.5 MiB peak RSS vs v3.2.13 685.2 MiB peak RSS, both 600 ticker / 1,250 sessions and 714,000 feature rows. The difference is about 55.4%.
- `test_v3213_memory_safe_scans.py`: checks bit-for-bit identical feature DataFrames in normal and sparse/missing-history inputs; same 120k-row sample positions and order; worker death error reporting; memory monitoring and worker-mode routing.
- Production 40-stock, 900-session synthetic comparison: baseline version v3.2.12 and changed version v3.2.13 return the same ticker set and forecast components within floating-point roundoff (max observed absolute error around 1e-17). Three-model selection/entry rules unchanged.
- `python -m compileall -q`: clean.
- **Limit:** Full 300-stock synthetic three-model job did not complete within a 120-second benchmarking window. No real Yahoo 600-stock Cloud scan was measured, so a one-minute claim is unsupported.
- **Limit:** Live provider reliability, Streamlit Cloud server memory, and actual predictive accuracy are not established by this test report.
