# Ithaca Quant v3.2.8.1 — Shared Signals and Three-AI Stock Search

Base: original v3.2.8. The full-universe retrieval, feature generation, model tournament, AI selection, training settings, and validation code are **unchanged**. This is NOT an upgrade to the heavier v3.2.9+ universe worker.

## Changes implemented

- Search Stock reads the exact published Ranked Leaderboard review (entry/exit labels, reason, colors, news downgrades) only if ticker, completed session, price basis, research mode, sidebar model horizon, fast-mode, boom threshold, and portfolio risk settings match. Incompatible or missing results do NOT display conflicting green/red badges.
- Ranked Leaderboard publishes the reviewed results after its news/catalyst screen, using the existing SQLite or configured SQL snapshot store. Only completed, reviewed records are published.
- Search Stock invokes Ridge, Gradient Boosting, and Random Forest for standalone analysis (regardless of chart window); matching published leaderboard forecasts are reused instead of retraining. When the original tournament rejects a *single ticker* for insufficient embargoed training blocks, its original ensemble forecast is kept and the three challengers are fitted on matured historical observations solely for diagnostic display. Such research-only estimates are never promoted to the forecast or represented as audited improvements. All unavailable estimates remain unavailable, not 0% or fabricated.
- Signals use the sidebar horizon (10, 20, or 40 sessions) regardless of whether the historical chart is 1D, 5D, 1M, 6M, YTD or 5Y. The chart never uses a model horizon that doesn't match its labeled endpoint; 1D still uses the separately labeled intraday heuristic.
- Search Stock explicitly shows an EARLY ENTRY WATCH only for a qualifying 20-session early-turn signal that is green and verified in the published leaderboard. Standalone preliminary early-turn patterns are flagged as unconfirmed; news, exits, and chase guards can veto the entry.
- Ranked dashboard's separate stock-search tab also reads the published reviewed decision.
- Snapshot-read errors do not crash the standalone stock search: it falls back to three-AI research with unconfirmed entry/exit badges.

## What this does NOT do

This patch does not speed up or guarantee completion of full-market scans on memory-constrained Streamlit Cloud. The restored v3.2.8 scan still has the same resource profile. The sidebar "Stocks to model deeply" limit remains unchanged. Publishing requires visiting the Ranked Leaderboard with a completed scan and compatible source/settings. Local snapshots may disappear on a Cloud reboot unless durable SQL is configured.

The three AI models and early-entry indicators are exploratory research, not verified trading advice. Shared signals prove same display provenance, not accuracy.
