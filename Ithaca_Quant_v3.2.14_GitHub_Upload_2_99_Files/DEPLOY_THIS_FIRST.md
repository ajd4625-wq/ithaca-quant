# Deploy v3.2.14

Extract **both** `v3.2.14` GitHub upload ZIP files and upload the contents to the SAME repository root (not the ZIP files themselves). Keep `ithaca_quant/`, `scripts/`, `tests/`, `.github/` and `streamlit_app.py` paths intact. Commit and redeploy your existing Streamlit app. No GitHub Actions action is needed for website scans.

Choose **ALL available** to screen all supported current listings. The *Stocks to model deeply* slider controls how many shortlisted stocks enter the memory-heavy 3-agent evaluation; 600 is not proven to fit your free host. The screenshot's previous memory budget was 780 MB. If the worker again exceeds this budget, the full 600-stock results cannot be published on that host; use a smaller explicitly-labeled deep shortlist or a larger compute environment. Do not weaken the memory guard or treat an incomplete snapshot as complete.

See `RELEASE_NOTES_v3.2.14.md` for changes and verification. The website still starts and reports scan progress automatically.
