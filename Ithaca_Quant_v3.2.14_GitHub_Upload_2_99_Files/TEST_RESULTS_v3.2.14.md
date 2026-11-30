# v3.2.14 — Verified results

## Tests completed
- `pytest` focused Cloud/web scan, historical tournament, accuracy and deployment groups: **73 passed**.
- `pytest` forecasting, archive, SEC/history, portfolio, signal-consistency groups: **81 passed**.
- Total completed unique tests: **154 passed, 0 failed** across these groups. There are **378 collected tests** in the repository. The full combined test suite was **not** completed during this update.
- `python scripts/preflight.py`: PASS (source layout, release labels, syntax). `compileall`: PASS.

## Reference-model equivalence
- The v3.2.13 tournament reference was run against 8 synthetic stocks with 1190 business sessions and a 20-session horizon.
- v3.2.14 produced the same ticker order, champion selection, audit qualifications, and agent predictions within floating-point roundoff (~1e-17 absolute differences). The regression test stores the incumbent's reference outputs.
- Six-year maturity masks were verified to select exactly the same rows as the original `training_snapshot` function.
- This verifies synthetic calculation equivalence. It is NOT an independent test of real-market accuracy.

## Memory and live performance
- Screenshot at 19:44 on November 29 reported **Worker RSS 1413 MB > 780 MB safety budget during modeling** under v3.2.13.
- v3.2.14 eliminates a near-full redundant history slice and prevents full audit data and trained selection models from residing simultaneously during the next fit. This is an engineering reduction in retained allocations, not a measured 600-stock RSS number.
- A larger synthetic model benchmark exceeded its execution limit and did not produce usable peak-memory or timing measurements.
- **No successful live 600-stock Cloud scan or sub-one-minute benchmark was verified.** A 780 MB memory budget may remain inadequate for the unchanged full three-agent tournament. Do not mark the system fully stable on that instance without a successful live scan.
