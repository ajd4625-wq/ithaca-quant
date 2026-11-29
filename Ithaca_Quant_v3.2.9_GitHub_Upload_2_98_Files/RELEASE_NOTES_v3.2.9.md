# Ithaca Quant v3.2.9 — Deeper Per-Stock Research and Consistent Entry/Exit Views

## What was implemented

**Independent per-stock research (offline)**
- `ithaca_quant/deep_stock_research.py`: three stock-by-stock models: Ridge, histogram Gradient Boosting, and Random Forest. Each model has stock-specific training with separate nonoverlapping selection and audit windows. Technical, regime, historical SEC, and historical news features are used only when they are actually present and suitable.
- `scripts/deep_universe_job.py`: bounded batches, resume manifest and CSV, ticker-specific data-quality abstentions, source-status fields, and whole-scope false-discovery correction. The script accepts selected tickers, current exchange listings, a user-supplied feature panel, or a separately provided archive. It does not manufacture missing delisted-security histories or final payoffs.
- `.github/workflows/ithaca-deep-universe.yml`: manual batches of up to 100 stocks outside the Streamlit server. Processing thousands of securities requires repeated runs or a larger authorized research computer.
- The per-stock research challenger is **not automatically promoted into the live dashboard**. The existing production tournament remains unchanged until independently validated market evidence supports a switch.

**Unified entry and exit signals across views**
- `ithaca_quant/signal_consistency.py`: the leaderboard publishes the actual post-news reviewed entry/exit labels, colors, and underlying modeled forecast as a single snapshot.
- The instant explorer and the full-dashboard stock search reuse this exact snapshot when ticker, completed-session date, research source, model setting, risk budget, forecast horizon, boom threshold, and adjusted close match.
- Changing the chart range (1D, 5D, 1M, etc.) no longer changes the entry/exit forecast horizon. The sidebar horizon controls it consistently.
- When a matching published full-market decision is unavailable, instant search displays **unconfirmed** yellow badges rather than presenting an unrelated model's green/red signs as if they were the same. Full-dashboard search waits for the published news review instead of inventing competing colored labels.
- The underlying model-only technical entry/exit conditions are labeled *pre-news* to distinguish them from the final reviewed lights.
- Signal snapshots must be fresh, and price-basis mismatches (such as a split adjustment) fail closed. Supports a SQL-backed shared cache when configured; without durable cloud storage, snapshots can disappear after a Streamlit restart.
- Forecast age checks use weekdays rather than plain calendar days, reducing false staleness over weekends.

## What these changes do NOT establish
- No objective evidence that Ithaca beats the proprietary models of other investment firms or the Claude-built counterpart.
- No proof of a live-market improvement, ability to predict all returns accurately, or complete point-in-time delisted-stock coverage.
- No guarantee of full ticker coverage when free providers throttle, historical data is missing, or GitHub Actions resource limits are reached.
- A different market close, research configuration, delayed provider update, or a leaderboard that has not published a snapshot can result in **unconfirmed** labels. The app must never present those as a synchronized signal.
- The update does not execute trades.

## Running per-stock research

```bash
python scripts/deep_universe_job.py --tickers NVDA AAPL MSFT --years 8 --horizon 20 --out deep_results
# Research all currently listed supported names on a suitably sized machine:
python scripts/deep_universe_job.py --all-listed --count 0 --years 8 --horizon 20 --out deep_results
```

A large run may be slow or blocked by provider limits. For GitHub Actions, go to **Actions → Ithaca Quant - Deep stock universe (offloaded)** and trigger bounded batches. Download each run's `deep_results/` artifact.

## Verification
See `TEST_RESULTS_v3.2.9.md`. Offline tests cannot validate Streamlit Cloud health or production market-data APIs.
