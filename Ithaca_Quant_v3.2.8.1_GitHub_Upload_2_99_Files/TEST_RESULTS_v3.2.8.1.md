# Ithaca Quant v3.2.8.1 — Completed Verification

## Final results

**347 / 347 collected automated tests passed**, executed in three completed, independently collected groups:

- Group A: 107 passed (`v3281_groupA_final.log`), covering the app, core signals, chart formats, portfolio, deployment, baseline models, and general utilities.
- Group B: 105 passed (`v3281_groupB_final.log`), covering published signal consistency, individual 3-AI forecasts, early-entry screening, event/news caution, version/import checks, and regression tests.
- Group C/D: 135 passed (`v3281_groupCD_final.log`), covering historical archives, point-in-time validation, alternative models, SEC, and data integrity. One non-failing warning occurred in this group.

Separate `python -m compileall` also passed. Exact Python source path and two-package ZIP reconstruction verified in release packaging.

## Real three-AI standalone smoke test

On the **synthetic** five-year NVDA fixture, the original audited tournament raised `Insufficient mature observations for independent model training` because its single-stock historical selection blocks are underpowered. The v3.2.8.1 wrapper kept the original ensemble's forecast unchanged and produced three research-only outputs: Ridge, Gradient Boosting and Random Forest, without promoting any challenger. The isolated local run completed in approximately 1.5 seconds. This is a functionality check, not market accuracy or performance evidence.

## What was / was not changed

- Full-universe scanner, training, feature engineering, base `forecast_asof`, and core tournament source bytes match v3.2.8.
- A separate safe three-model single-ticker research wrapper was added; if original tournament has adequate evidence, its output is returned unchanged. If the original tournament fails specifically for insufficient matured observations, the baseline production forecast remains unchanged and three independently fitted alternatives are displayed **for research only**.
- Ranked Leaderboard signals are published and Search Stock reuses the exact same labels, colors, explanation, forecast and dated news review, **only** when input mode, session date, horizon, risk setting, boom threshold and price basis match.
- Standalone/unmatched search shows yellow unconfirmed primary badges rather than falsely claiming identical leaderboard decisions. A potential early 20-session pattern can be displayed with a *preliminary* disclaimer.

## Known limitations

These tests ran offline, not on the actual Streamlit Cloud instance. Old v3.2.8 full-universe scans can still exhaust memory. The historical dataset is not a verified complete delisted-stock universe. No live superiority or predictive accuracy gain was demonstrated by this UI/signal-consistency patch. Local published signal snapshots can be lost on host restarts unless a supported durable SQL store is configured.
