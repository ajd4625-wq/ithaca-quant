# DEPLOY v3.2.13

**Use both v3.2.13 ZIP uploads, in the same repository.** The website still starts market research automatically without GitHub Actions. The update targets the 600-stock memory failure, adds worker memory/elapsed diagnostics, and does NOT reduce the statistical workload or guarantee a one-minute all-listings scan.

See `WEBSITE_SCAN_SETUP_v3.2.13.md` and `RELEASE_NOTES_v3.2.13.md` for exact setup, limitations and test results.

---

# Deploy v3.2.11 first — Cloud-safe universe scan

**This release supersedes v3.2.9 and v3.2.10 for automatic-universe scans.**
Uploading both ZIPs changes how the Full NYSE/Nasdaq scan works: clicking the
button no longer downloads thousands of tickers or trains models within Streamlit.
Instead, GitHub Actions does the same full screening, feature building, and
three-model forecast work offline; the website displays only a complete result.

1. Extract both GitHub ZIPs and upload their CONTENTS, not the ZIP files, to the SAME repository root. Preserve `.github/workflows`, `scripts`, `ithaca_quant`, and `snapshots` folders.
2. In the GitHub repository navigate to **Settings → Actions → General → Workflow permissions** and grant **Read and write permissions** to workflows so a completed snapshot can be committed.
3. Open **Actions → Ithaca Quant - Full universe scan (Cloud-safe) → Run workflow**. Choose the same listing count, deep shortlist, history years, forecast horizon, boom percentage, and fast-mode setting as the app sidebar.
4. The workflow runs the original models off-server and, only after success, commits `snapshots/universe_snapshot_v1.json.gz`. If it fails, inspect its job logs and do not assume new results exist.
5. Let Streamlit redeploy from the new commit and reload **🌐 Full-market dashboard**. Settings must match the snapshot, or the app will refuse to display it rather than mislabel a different model.
6. The **⚡ Instant stock explorer** and **💼 My portfolio** work without the full-universe job. Manual live universes over 40 symbols are blocked on the shared website rather than silently truncated.

**Important:** This is a safer operating architecture, not a prediction accuracy improvement. Yahoo's universe is still biased toward current listings, stock quotes may be delayed, GitHub Actions may time out, and live Streamlit Cloud deployment is not yet verified.

---

# v3.2.9 GitHub deployment: deep per-stock research

Upload the extracted contents of **both** GitHub ZIP packages into the **same repository root** (not the ZIPs). Verify that `app.py`, `streamlit_app.py`, `ithaca_quant/deep_stock_research.py`, `scripts/deep_universe_job.py`, and `.github/workflows/ithaca-deep-universe.yml` appear in their proper folders. Redeploy `streamlit_app.py` and confirm it displays v3.2.9.

For marketwide modeling, do NOT run full model training inside the Streamlit process. Run **Actions → Ithaca Quant - Deep stock universe (offloaded)** on 25–100 current tickers per job, using successive offsets, and retrieve each job's CSV artifact. On a properly provisioned machine the local `--all-listed --count 0` run can process the entire current exchange universe with resumable checkpoints. Yahoo rate limits may make some stocks unavailable. Upload finished CSVs in Accuracy Lab; don't treat partial batches as certified winners.

No licensed private data or credentials should be committed to public GitHub. No brokerage orders are placed. See CHANGELOG.md for the label and evidence limitations.

# v3.2.8 — Stop hosted historical-evidence crashes

1. Extract **both** v3.2.8 ZIP archives. Upload their **contents**, not ZIPs, to the **same repository root**, replacing earlier v3.2.7 files. Preserve `.github/workflows/` and `ithaca_quant/` folders.
2. Commit to the deployed branch and reboot the Streamlit app. Confirm it displays **v3.2.8**. Keep `streamlit_app.py` as the entrypoint.
3. Click **Show matured recorded forecast evidence (safe)** in the Leaderboard or Walk-forward Tests tab. This reads only historical predictions saved earlier; it never fits or replays models in Streamlit Cloud.
4. For a real historical replay, open your GitHub repository → **Actions → Ithaca Quant - Historical validation (offloaded)** → **Run workflow**, choose 5–25 tickers, and then download the `ithaca-historical-validation` artifact when the run completes. It runs on GitHub's worker rather than the Streamlit server.
5. If the app still crashes, open **Streamlit Cloud → Manage app → Logs**. Copy the final exception or worker-exit line (remove credentials), including 30 lines before it. The screenshot alone cannot diagnose all possible cloud restarts.

**Limitations:** If the forecast ledger has no eligible matured records, the safe button will show no results; this is correct. Public Yahoo ticker runs remain survivor-biased. Full production startup and live hosting are not verified by offline code tests.

---

# v3.2.7 — Fix historical-validation button crashes

1. Download both v3.2.7 GitHub upload ZIPs and extract them.
2. Upload BOTH sets of extracted files to the SAME repository root, preserving
   `ithaca_quant/`, `scripts/`, `tests/`, and `.github/workflows/`.
3. Make sure `requirements.txt` is replaced (now Streamlit >= 1.55).
4. Commit, redeploy / reboot Streamlit Cloud, and verify app shows v3.2.7.
5. Open **Full-market dashboard → Ranked leaderboard** and click
   **Run bounded historical preview**. It will sample at most 12 stocks and
   2 windows to avoid a resource-intensive whole-market replay.
6. For a complete/full history backtest on your local machine or dedicated
   worker, see `RELEASE_NOTES_v3.2.7.md`. Do not commit private datasets.

**Important:** This limits the known unsafe workload; it does not prove that
all Streamlit Cloud crashes are fixed. If the website still dies, view Streamlit
Cloud **Manage app → Logs**, copy the final exception/termination messages
without secrets, and inspect memory/resource limits and the deployment commit.

---

# v3.2.6 — SEC delisting events

Combine both extracted GitHub parts into one repository. The new SEC event register is a **separate offline audit tool**; it does not automatically alter stock returns. Read `DELISTED_STOCK_HISTORY_v3.2.6.md`. Do not commit bulk SEC downloads, private Yahoo archives, or API secrets.

# v3.2.5 free-history upgrade

Upload **both extracted GitHub ZIP parts into the same repository root**. The free Yahoo historical source remains active without any extra keys. To add free public EDGAR filing-vintage factors to the ranking engine, set a genuine `SEC_CONTACT_EMAIL` in Streamlit Secrets and restart the app. The optional offline Yahoo+SEC cache script is `scripts/acquire_free_history.py`; configure `ITHACA_FREE_HISTORY_DIR` only if a persistent, private directory holding its generated `manifest.json` and CSVs exists on the deployed host. Never publish retrieved data to a public repo. This does not repair missing delisted-stock universe records. Details: `FREE_HISTORICAL_DATA_v3.2.5.md`.

---

# Deploy Ithaca Quant v3.2.2 — two-part GitHub update

1. Extract **both** `Part_1_App` and `Part_2_Support` ZIP files locally.
2. Upload their *contents* (not the ZIP files) to the **same GitHub repository root**, preserving `.github/workflows/`, `ithaca_quant/`, `scripts/` and `tests/`.
3. Overwrite existing files on your deployed branch. The Streamlit entry point is still `streamlit_app.py`.
4. Restart Streamlit and verify the displayed version is **v3.2.2**. Select the three-model tournament (default), or the alternate enhanced laboratory, never both.
5. Run `python scripts/preflight.py` and `python -m pytest -q`; the new `ithaca-ci.yml` workflow also executes these checks on GitHub pushes/PRs.
6. The first fresh Yahoo refresh may download full history instead of incrementally updating legacy v3.2.1 cached prices because historical trading-close metadata was previously absent. Keep a portfolio database backup.

**No credentials bundled.** New price-source safeguards do not provide licensed institutional historical membership, true market-data availability, or proof of higher live prediction accuracy.

---

# Immediate fix for the v3.2.1 model-selection error

If a stock chart says `Choose either enhanced laboratory promotion or the three-model tournament`, the deployed v3.2 code is passing two mutually exclusive promotion options at once. **This is a code-configuration error, not a Yahoo data failure.**

**Temporary workaround on the older v3.2 app:** Scroll down the Research settings sidebar, uncheck `Validate alternative forecasting models for individual-stock research`, and click `Retry daily data and ML forecast`.

**Permanent fix:** Extract both GitHub ZIP parts, merge their *contents* into the same GitHub repository root, preserving `ithaca_quant/`, `scripts/`, `tests/`, and `.github/`. Do NOT upload the ZIP files as single objects; GitHub does not automatically unpack them. Commit replacements to the deployment branch. Streamlit main file is `streamlit_app.py`. Version should report `v3.2.1` and the sidebar should default to **Three-model tournament**. For the optional enhanced lab, enable `Use enhanced research lab INSTEAD of three-model tournament` (this changes the selected forecaster rather than running both).

**Verification:** `python scripts/preflight.py` and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_v321_forecasting_mode.py`. For a complete audit, run the full test suite (the large model competition tests are compute-heavy).

**Security:** Do not commit API keys, `.streamlit/secrets.toml`, account credentials, or database connection strings. The fix does not change any saved holding or create orders.

See `RELEASE_NOTES_v3.2.1.md` for details.

---

# Deploy Ithaca Quant v3.2 — Portfolio intelligence upgrade

Install the **complete** v3.2 archive at the repository root, preserving `streamlit_app.py`, `app.py`, `ithaca_quant/`, `.github/`, `scripts/` and `requirements.txt`. Do not combine older versions or commit credentials. Back up your portfolio database before replacing the existing app.

1. `pip install -r requirements.txt`
2. `python scripts/preflight.py`
3. `python -m pytest -q tests/test_v32_analyst_portfolio.py`
4. Start/deploy with `streamlit_app.py` and open **My portfolio**. Use Yahoo Finance best-effort analyst data by default. For an authorized Finnhub API account, add `FINNHUB_API_KEY` to Streamlit Secrets or the server environment; never write it to CSV, GitHub or visible app source.
5. Click **Refresh analyst opinions and risk research** after recording your virtual holdings. The panel runs only on demand and never transmits orders.

Cloud deployment, provider entitlements and live broker data have **not** been tested here. Past v3.1 point-in-time archive imports still require independently sourced historical data. See `RELEASE_NOTES_v3.2.md` and `ANALYST_PORTFOLIO_GUIDE_v3.2.md`.

---

## Archived deployment notes from previous releases

## New in v3.1: historical data integrity

Ithaca now supports point-in-time historical market archive ZIPs with stable security identities, exact raw and adjusted closes, dated membership snapshots, documented delisting payoffs, and SEC filing-vintage data. **No complete authenticated stock database is bundled.** See `HISTORICAL_DATA_GUIDE_v3.1.md` and `RELEASE_NOTES_v3.1.md`.

## v3.0.0 deployment — current release

Use the complete v3.0 archive, preserving the root `streamlit_app.py`. Run `python scripts/preflight.py`. Configure an externally maintained archived historical security master and terminal delisting payoffs if you need point-in-time audited backtests. See RELEASE_NOTES_v3.0.md for implementation and limitations.

# Deploy v2.9 (current release): accuracy-first model arena

**Use this section rather than the archived v2.5–v2.8 deployment notes below.** Unzip the complete archive directly into the root of the deployed GitHub repository (the folder containing `app.py`, `streamlit_app.py`, `requirements.txt`, `scripts/`, `ithaca_quant/` and `.github/`). Commit the entire application together; do not overwrite only the wrapper or dashboard file. The scheduled workflows now **require** this repository-root layout, instead of guessing from obsolete version strings. For a different repository layout, adapt the workflow paths yourself.

Install dependencies with `pip install -r requirements.txt`; run `python scripts/preflight.py` and `python -m pytest -q`. Deploy with `streamlit_app.py` as the Streamlit Community Cloud entrypoint. Back up the durable database before deploying: existing prediction tables undergo an `evidence_status` column migration. No actual trades are executed.

**Optional live evidence and weekly reports:** Supply the **same** persistent `ITHACA_DATABASE_URL` to Streamlit Secrets and GitHub Actions Secrets. Configure `ITHACA_REFRESH_TICKERS` (≥5 ticker symbols) in GitHub Actions. The scheduled daily forward-ledger worker runs **5:20 PM New York time Monday–Friday**, after the 5 PM completed-bar cutoff. The weekly reconciliation runs **5:45 PM New York time Friday**, processing every tracked ticker in batches. Friday reporting is saved to the persistent database, and optionally sent via configured SMTP secrets. Schedules can be delayed, and holidays/provider outages can prevent timely evidence. Without a durable database, no automatic true forward history will accumulate.

Real historical survivorship-free testing requires independently obtained archived dated membership, delisted stock price histories and actual returns. Without those, the backtest explicitly remains **unverified**. Per-stock model wins have only synthetic behavior-test evidence, **not** established live-market superiority.

---

## Archived deployment instructions from earlier releases (not current)

## v2.9 upgrade

Upload the **entire** v2.9 directory, including `ithaca_quant/model_tournament.py`, `ithaca_quant/point_in_time.py`, the updated dashboard, ledger and SQL migration code, and the tests. Deploying only `app.py` creates an inconsistent version. No additional ML packages are required for the three independently trained prediction models. Existing SQLite and PostgreSQL forecast tables are migrated automatically to add `evidence_status`; please back up persistent data before deployment. The new model arena performs additional fits, so allow more CPU resources than v2.8. You can reproduce earlier model output by invoking `forecast_asof(..., competitive_agents=False)` in a research script; the dashboard and scheduled daily logger enable the accuracy-gated contest by default.

# Deploy Ithaca Quant v2.5.5

**Keep your existing, working Streamlit Cloud main-file path.** Replace all the files in the GitHub directory holding your current `streamlit_app.py`, including the complete `ithaca_quant/` package. Do **not** create another wrapper folder or modify the deployment path unless you moved your repo files yourself. Commit on `main` and refresh the site. App code and package both report v2.5.5.

The new model and news/52-week code lives in `ithaca_quant/features.py`, `signals.py`, `leaderboard_review.py`, `trend_intelligence.py`, and `universe.py`, not the startup wrapper alone.

**Test offline:** `python scripts/preflight.py` then `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`.

Optional Google account login, SQL persistence, and screenshot OCR still require the setup described in `SETUP_SIGN_IN_AND_PHOTOS.md` and `packages.txt`.

**SEC Form 4 tab:** Add an administrator contact as `SEC_CONTACT_EMAIL` to Streamlit Secrets if not already configured. Form 4 uses the same SEC contact configuration as official quarterly financial filings. The tab fetches public filings only when you click its Check button; it will never fetch undisclosed trading information.


### Weekly Friday 4 PM report (v2.6)

Place `.github/workflows/ithaca-weekly-report.yml` in your **repository root**. This is especially important if the Streamlit app is inside a nested `Ithaca_Quant_...` folder. Use the SAME `ITHACA_DATABASE_URL` in GitHub Actions Secrets and Streamlit Secrets. Configure the SMTP secrets for automatic emails; without them reports are saved but not mailed. The workflow's working directory must point to your actual repo application directory. Default in this ZIP: repository root. If you keep your nested deployment, update GitHub Actions `pip install -r ...` and Python script paths to include that folder.

The two new workflows detect the v2.6 app folder automatically, including subfolder deployments. Install **both** `ithaca-daily-forecasts.yml` and `ithaca-weekly-report.yml` at the root `.github/workflows/` directory. To log new predictions while the browser is closed, set `ITHACA_REFRESH_TICKERS` (at least five ticker symbols) in GitHub Actions Secrets. Scheduled jobs require the database secret in both Streamlit Secrets and GitHub Actions Secrets; an installed workflow is not the same as an active notification subscription.


### v2.7.0 added Research Audit

Replace `app.py`, `streamlit_app.py`, and the entire `ithaca_quant` package
**together** in the same directory as your currently working Streamlit entrypoint.
Do not create another nested folder. Set the GitHub workflow files at the repo root
and use the v2.7 versions (they locate v2.7's package rather than the old v2.6).
New audit functions require no new API credentials or pip packages.
The Research Audit uses the *already computed* Walk-forward results, so run that first.

### v2.8.0 Model Zoo update

**Do not change the currently working Streamlit entrypoint path.** Replace the complete current application files, including both `app.py` and the inner `ithaca_quant` Python package. The root `streamlit_app.py` is unchanged in location. Both `app.py` and the inner package must report **2.8.0**; uploading a new `app.py` without its package will cause another mismatch.

Full-Market Dashboard → Accuracy Lab → Model Zoo for the stock-ranking research challenge. Per-stock Enhanced model comparison includes extra robust/nonlinear candidate families; the main model is retained if challengers fail its independent selection tests. **No extra installation** is required for the built-in models. For optional accelerated models, install from `requirements-optional-ml.txt` only if your hosting memory and operating environment support them.

Run `python scripts/preflight.py` and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` locally. Do not confuse tests of code execution with market forecasting accuracy.
