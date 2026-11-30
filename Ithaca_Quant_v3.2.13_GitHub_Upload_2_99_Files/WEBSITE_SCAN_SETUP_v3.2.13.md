# Ithaca Quant v3.2.13 — Website scan setup

1. Download **both** v3.2.13 ZIP files and extract/upload their contents to the SAME GitHub repository. Keep the existing folder paths (including `.github/`, `ithaca_quant/`, `scripts/`, and `streamlit_app.py`). Commit the code, and restart Streamlit Cloud. There is no GitHub Actions workflow to run for website scans.
2. Confirm the heading says **v3.2.13**. Choose Yahoo Finance → Automatic NYSE + Nasdaq universe → **ALL available**. Choose your deep-model count (up to 600) and forecasting settings.
3. Click **Full NYSE + Nasdaq scan**. The webpage launches an isolated worker, reads a small progress file automatically, and loads the completed result when ready. You do not need to refresh the browser or manually run GitHub Actions.
4. If the scan fails, read the yellow warning carefully: it now prioritizes an actual error over the previous stage message. The job log is at `ITHACA_WEBSITE_SCAN_DIR/<config-hash>/worker.log` (default system temp, if your host permits access). For Cloud debugging use Streamlit **Manage app → Logs**.
5. The full exchange directory is screened, but **the deep-model slider is still a separate constraint**. A 600-stock five-year tournament remains expensive on free hosting. A first scan may take substantially longer than one minute or fail because of memory limits or Yahoo throttling. No fake or partial finished ranking is substituted.
6. Historical cache and snapshots are local by default: Streamlit Cloud restarts may discard them, requiring a new provider download. If using persistent storage, configure it privately and do not commit keys or licensed datasets.

This release reduces observed memory use by ~55% for a controlled 600-stock historical feature panel and preserves feature values exactly on test fixtures. It does not demonstrate an all-market scan completing in one minute, or guarantee no Cloud memory limitation during model tournament.
