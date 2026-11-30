# Website-only NYSE/Nasdaq scanning — v3.2.12

1. Extract both ZIP files into the SAME GitHub repository, maintaining the folder structure. Upload/commit the files; keep `streamlit_app.py` as the Streamlit Cloud entrypoint.
2. Redeploy. Open the **Full-market dashboard** and select `Yahoo Finance` → `Automatic NYSE + Nasdaq universe` → `ALL available`. You may set `Stocks to model deeply` to 600 if your Cloud resources support it.
3. The website starts the full universe scan automatically. Clicking **Full NYSE + Nasdaq scan** explicitly starts a new one. You do not need to visit GitHub Actions.
4. The site updates the live progress display every five seconds while the browser page is open. After the market screen completes, price-only candidate previews can appear. These are **not** model-backed entry/exit decisions.
5. Once the full three-model forecast completes and the snapshot validates, the page automatically loads the ranked leaderboard. Later refreshes reuse historical caches and retrieve overlapping newer price bars.
6. The first full scan of thousands of Yahoo tickers and 600 deep models can take more than one minute and may be too large for Streamlit's free resource limits. A saved fresh complete scan loads immediately. The website never claims a partial scan represents all available tickers.
7. If a worker fails, the website reports an error. It retries automatically at most twice with a cooldown; click the scan button to retry manually after checking Yahoo availability. For debugging use Streamlit **Manage app → Logs**; the local worker log lives in the `ITHACA_WEBSITE_SCAN_DIR` directory or the system temporary folder.

**Accuracy:** unchanged models, features, and validation gates. No prices are fabricated. We did not and cannot certify identical live provider data during separate runs. The user can compare full results across versions on identical fixed datasets.
