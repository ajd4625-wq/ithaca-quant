# Ithaca Quant v3.2.8.2 — Click-to-inspect leaderboard & Early Entry checklist

**Base:** v3.2.8.1 rollback (the heavy v3.2.9–v3.2.14 universe changes remain excluded).

## Visible changes
- The **Ranked leaderboard** table accepts a single row click. The selected ticker opens a detail panel **under the leaderboard in the same tab**; sorting, filters, and the current rankings remain available.
- Detail tabs show company information, adjusted-price chart, the exact published entry/exit labels and explanations, three precomputed Ridge/Gradient Boosting/Random Forest forecasts, model-audit status, 52-week context, and already-checked headlines with their source links.
- An Early Entry checklist reports the **actual** 20-session predicate used by `ithaca_quant.signals.plan_signals`: model outlook, history availability, 52-week location, 5/20-day momentum, 5-day acceleration, SPY-relative momentum, moving-average gap, volume ratio, volatility, and no exit trigger. Each condition shows its observed input and PASS/FAIL/NO DATA state.
- News/acquisition and published-decision checks are **separate**; only the already-reviewed leaderboard can provide an authoritative GREEN entry. No extra positive signal is invented by the checklist.
- Clicking a stock or opening a detail tab never calls Yahoo again or retrains the models; the existing leaderboard results and cached news are reused. Individual instant stock research also includes the explanation.

## Does not change
- Forecasting model code, three-model tournament/selection, screen thresholds, underlying signal generation, data downloading, and the original v3.2.8 universe workflow are unchanged.
- The 600-stock Streamlit Cloud memory problem has **not** been addressed. The default rollback still has historical resource limits.
- Last daily adjusted close and relative vs. SPY forecasts are not live tradable quotes or guaranteed performance.

## Installation
Extract all three ZIP files into the **same repository root**, preserving their `ithaca_quant/`, `tests/`, and `.github/` folder paths. They have non-overlapping contents. Commit and redeploy. To prevent leftover files introduced by later experimental versions, start from a clean v3.2.8.1 repo or restore the original commit before the upload. Check that the displayed version is 3.2.8.2.

## Testing
See `TEST_RESULTS_v3.2.8.2.md`. Live Streamlit Cloud UI stability and provider performance have **not** been verified in this environment; automated tests focus on exact predicate parity, row selection mapping, unchanged forecasting modules, and previous functionality.
