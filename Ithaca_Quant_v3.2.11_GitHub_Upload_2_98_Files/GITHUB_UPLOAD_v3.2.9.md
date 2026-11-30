# Ithaca Quant v3.2.9 — two GitHub uploads

Each ZIP contains fewer than 100 files. **Extract both** and upload their contents to the SAME repository root, preserving nested `ithaca_quant/`, `scripts/`, `tests/` and `.github/workflows/` directories. Do not upload ZIPs without extracting them; GitHub does not automatically unpack project ZIPs.

Upload 1 first, then Upload 2. Existing source files with the same relative name should be replaced together. Commit both and set the Streamlit entrypoint to `streamlit_app.py` as in earlier versions. Check the app title shows v3.2.9.

The archive intentionally omits some superseded previous-version GitHub packaging manifests and upload guides. It includes the active app, source modules, tests, requirements, workflows, and current release instructions. Never commit API keys, local database caches, historical vendor records lacking redistribution rights, or downloaded user portfolio data.

**For matching entry/exit signs:** open the full-market dashboard, let the ranked leaderboard publish its news-reviewed signals, then use Instant Stock Explorer or Stock Search with the same research settings. SQL-backed persistence is recommended for Streamlit Cloud. With no matching verified publication, search displays *unconfirmed* instead of a different official sign.
