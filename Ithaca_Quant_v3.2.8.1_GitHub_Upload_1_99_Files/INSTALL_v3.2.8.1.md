# Deploy v3.2.8.1 — stability branch

This release starts from the original v3.2.8 code and only adds shared entry/exit signals, 3-AI visibility, and 20-session early-entry clarity.

1. Extract both ZIP packages. Their file paths are relative to the same repository root.
2. Back up your current GitHub repository or use Git history. Restore the original v3.2.8 repository contents if you are currently on a v3.2.9–v3.2.14 release. Upload the contents of both new ZIPs at repository ROOT, keeping directories (`ithaca_quant/`, `tests/`, `.github/`) intact. Do **not** upload the ZIP files themselves as GitHub source files.
3. Remove files that exist only in later v3.2.9–v3.2.14 releases if you have not reverted the repository; a fresh branch from v3.2.8 is safest.
4. In Streamlit Cloud set the main file to `streamlit_app.py`; redeploy and confirm header `v3.2.8.1`.
5. Search Stock works immediately on one ticker and SPY. It always requests Ridge, Gradient Boosting, and Random Forest predictions; if the historical tournament is underpowered, the existing ensemble remains the primary forecast and the three challenger outputs are clearly research-only. An "Insufficient evidence" field means a model did not produce a trustworthy forecast; it is not a fabricated 0% estimate.
6. To synchronize a modeled stock with the Ranked Leaderboard, complete a v3.2.8 universe scan and open the **Ranked leaderboard** tab to publish its news-reviewed signals. Then search the same ticker using the same data source, horizon, fast-mode, boom threshold and risk setting. The daily close and session date must match. The entry/exit cards will report "Synced with Ranked Leaderboard".
7. If there is no matching published result, Search Stock will show preliminary early-turn research separately while its official-looking entry/exit cards remain yellow/unconfirmed; this is intentional to prevent contradictory green/red signals.

**Existing limitation**: the original v3.2.8 full-universe scan can still exceed Streamlit Cloud's memory on large 600-stock workloads. This patch does not attempt to change the scan algorithm or guarantee it is crash-free. Use smaller modeled shortlists if needed; this does not change coverage of the initial listing screen. Local cached published signals may disappear when Streamlit Cloud restarts; use a supported persistent SQL backend for durability.

## Verified tests

- Four completed pytest groups: 107 + 105 + 69 + 66 = **347/347 tests passed**.
- Full Python compileall succeeded.
- Trading models, rankings, market scanner, training, and data modules were not modified from v3.2.8.
- Live Streamlit Cloud stability and real-world forecasting quality have not been independently verified.
