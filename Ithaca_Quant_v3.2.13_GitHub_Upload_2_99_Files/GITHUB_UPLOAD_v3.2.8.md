# Ithaca Quant v3.2.8 — Two GitHub uploads

Upload **the extracted files** of both ZIPs to the **same repository root**, preserving all relative paths and replacing older files.

Both ZIPs contain fewer than 100 files. The packs are a partition of one application; do **not** upload one ZIP without the other.

1. Deploy `streamlit_app.py` (unchanged entrypoint), the root `app.py` and the matching `ithaca_quant` folder.
2. Check the Cloud app reports **v3.2.8** after reboot.
3. Open the leaderboard and click **Show matured recorded forecast evidence (safe)**. It must not run model training. If the historical forecast ledger has no mature eligible outcomes, no historical stats will be shown.
4. Full historical replay: GitHub → **Actions → Ithaca Quant - Historical validation (offloaded)** → Run workflow. Download the artifacts after the job completes.

**Never commit** private licensed archives, credentials, database URLs, or SEC secrets to your repository. Historical Yahoo ticker samples have survivorship bias, and chart evidence does not prove investment performance.

If Cloud still shows **Oh no**: Manage app → Logs, collect last traceback/worker termination and RAM/CPU messages. A bare screenshot gives no stack trace.
