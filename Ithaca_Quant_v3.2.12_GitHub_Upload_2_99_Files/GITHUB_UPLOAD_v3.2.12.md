# GitHub upload — v3.2.12

Extract **both** ZIP packages to the same repository root; each contains fewer than 100 files and preserves source paths. Upload and commit both extracted file sets. Keep `streamlit_app.py` as the entry point; `app.py` and `ithaca_quant/` are included.

The website now launches the full-market worker itself, without GitHub Actions setup. You do not need to schedule or manually restart a GitHub Actions workflow. After deployment, choose the full-market dashboard; the scan will start if missing, display progress, and load a validated snapshot when completed. It refreshes after a cooldown while the browser session is open.

**Avoid accidentally mixing releases:** replace files with the new version and remove stale duplicates. Historical release-note markdown files prior to v2.6 are deliberately omitted from these GitHub-upload packages to fit the 99-file limit; application source files and current instructions are preserved.

A cold ALL-available scan has **no guaranteed one-minute deadline**. Yahoo may throttle; a 600-stock 5-year training run may exceed the server's memory limit. See `WEBSITE_SCAN_SETUP_v3.2.12.md` and `TEST_RESULTS_v3.2.12.md`.
