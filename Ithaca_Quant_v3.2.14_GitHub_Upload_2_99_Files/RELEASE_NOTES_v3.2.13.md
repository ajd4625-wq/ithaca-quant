# v3.2.13 — memory-safe feature construction and truthful scan failures (2026-11-29)

This is a stability and memory-engineering release, **not** a guaranteed one-minute all-exchange scan. It addresses the 600-stock failure after v3.2.12 reported “Building exact feature panel” even after the worker stopped. No model family, training hyperparameter, horizon, screen gate, price-source rule, or entry/exit threshold was relaxed.

## Implemented

- Website worker now constructs the full 600-ticker historical feature panel with column buffers instead of retaining hundreds of per-ticker frames and then copying the concatenated result. All original `float64` features, cross-sectional rank definitions, and date/ticker row order are preserved. This applies to the website worker, not a shortened statistical shortcut.
- The returned feature panel no longer performs an unnecessary full copy when resetting its index. On Linux, unused allocator pages are released before subsequent model fitting.
- The incumbent model's 120,000-row random training sample is drawn by the **same seeded positional selection** before copying selected rows, rather than making and immediately discarding a copy of the entire eligible training history. Model dates, row order, and random seed remain unchanged.
- The isolated website worker also watches total container RAM pressure and exits before a likely operating-system OOM event can terminate the entire website. It now reports the actual memory error, elapsed time, and recent worker memory use, rather than showing the last progress message as though it were the failure reason.
- The current one-button website scan, auto-polling, two-retry maximum, Yahoo cache safeguards, no-GitHub-Actions operation, and all available directory coverage are unchanged.

## Measured locally on the same synthetic 600-stock / 1,250-session feature panel

| Metric | v3.2.12 | v3.2.13 |
|---|---:|---:|
| Feature-panel rows | 714,000 | 714,000 |
| Peak process RSS | 1,537.5 MiB | 685.2 MiB |
| Feature-panel wall time | 7.34 s | about 7.0 s |

The memory reduction is about 55%. This test uses **synthetic prices**, without Yahoo network delays, SEC processing, the whole exchange directory, or a full three-agent 600-stock modeling run.

The exact feature-value regression tests passed. A separate 40-stock forecast comparison against the v3.2.12 source produced at most ~1e-17 floating-point differences in forecast components. No forecast thresholds, rank decisions, or model selection logic was intentionally changed. This is NOT independent evidence of live forecasting accuracy.

## Important limits

- A local three-agent test involving 300 stocks and over 1,100 sessions exceeded a two-minute execution window. Thus **all-listed + 600 deep models under one minute is not verified and cannot honestly be promised on Streamlit Community Cloud**.
- Even after reducing memory, the tournament stage may consume more RAM than the server provides. The website now has a clearer safe-failure path, not an unconditional guarantee of a successful 600-stock scan on free hosting.
- The first Yahoo download depends on network throughput and rate limits. Cached repeat scans can be faster, but local Streamlit cache storage may disappear during a Cloud restart.
- A complete live NYSE/Nasdaq scan on the user's Streamlit Cloud deployment has NOT been verified. Its worker logs remain the source of truth if a scan fails again.

## Verification

376 collected automated tests passed across completed test groups. Syntax checks passed. Files are packaged into two archives under 100 files each and file paths are verified.
