# Two-archive upload procedure — v3.2.13

Both archives contain under 100 files. Extract both into the SAME GitHub repository root, retaining folder paths. Do not upload the ZIPs as opaque files expecting GitHub to unpack them. Commit the changes and restart the Streamlit Cloud deployment using `streamlit_app.py` as the entrypoint. Verify v3.2.13 appears. No manual GitHub Actions scan is required; use the website button. See `WEBSITE_SCAN_SETUP_v3.2.13.md`.

Five obsolete v2.7–v3.1 release-note Markdown documents have been excluded from the ZIPs solely to meet the user's 99-file-per-upload limit. Current application code, model source, tests, workflows, and configuration remain present.
