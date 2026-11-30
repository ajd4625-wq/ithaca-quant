# Ithaca Quant v3.2.11 — Cloud-safe, accuracy-preserving full-universe execution

## Cause
The original automatic-universe UI downloaded thousands of daily stock histories,
constructed a multi-year feature panel for up to 600 selected stocks, and trained
the entire AI tournament inside one Streamlit Cloud process. Any stage could exceed
shared memory or runtime limits. Simply reducing historical replay windows was not
sufficient. The five legacy leaderboard tests also used a fixed November 18 as-of
while the production stale signal safeguard used today's date.

## Changes
- Full automatic scan is moved to GitHub Actions **Ithaca Quant - Full universe scan (Cloud-safe)**.
- The job runs original full data screening, build_panel, and forecast_asof functions,
  then atomically publishes snapshots/universe_snapshot_v1.json.gz only after success.
- Streamlit reads a capped, schema-checked, dated snapshot with the same sidebar
  scan size, shortlist, years, horizon, boom threshold, and fast-model setting.
- An absent or mismatched snapshot shows instructions and does NOT trigger training.
- User-triggered large Research Lab model tests remain offloaded when viewing
  an automatic-universe snapshot. Individual stock/portfolio paths are unaffected.
- New regression tests verify forecast/signal preservation, missing/corrupt/mismatched
  snapshot rejection, and zero in-app universe network/model calls.
- Legacy test dates are injectable without relaxing live stale-forecast detection.

## Setup
1. Upload both ZIPs into the GitHub repository root, keeping subdirectories.
2. Ensure Settings → Actions → General → Workflow permissions permits
   Read and write permissions so the job can commit a completed snapshot.
3. In GitHub Actions select **Ithaca Quant - Full universe scan (Cloud-safe)**.
4. Click **Run workflow** and set the exact same scan size, stocks to model,
   history years, forecast horizon, boom %, and faster-model flag shown in
   the app sidebar.
5. After the job commits snapshots/universe_snapshot_v1.json.gz and Streamlit
   redeploys, reload the full-market dashboard.
6. Failed jobs leave the prior completed snapshot intact. The app refuses an old
   snapshot if its configuration differs; prices can still become stale with time.

## Limits
- No live GitHub Actions run or Streamlit Cloud runtime can be verified offline here.
- GitHub-hosted runners can still time out on very large universes; their failure
  will no longer crash the Streamlit web process.
- Yahoo current-ticker universes exclude some former/delisted securities.
- The application is a research tool, not proven to outperform market benchmarks.
