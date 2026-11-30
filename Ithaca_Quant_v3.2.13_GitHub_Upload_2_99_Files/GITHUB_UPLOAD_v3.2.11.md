# Ithaca Quant v3.2.11 GitHub upload checklist

The two ZIPs contain **98 files each**. Extract both to the **same repository root** without nesting them in an extra folder. Code, all current 45 regression test modules, and GitHub Actions scripts are included. Historical v1.x and early v2.x release-note copies have been omitted solely for GitHub's upload count constraint; the application does not depend on them.

## Run the new offloaded universe job
1. Ensure Actions are enabled and the **GITHUB_TOKEN** workflow permission is **Read and write**.
2. Run **Ithaca Quant - Full universe scan (Cloud-safe)** from the Actions tab, with the same settings as in the sidebar. No additional personal access token is necessary when Actions has permission to push.
3. The job uses the existing Yahoo/SEC/public data path and original model code. A successful run commits `snapshots/universe_snapshot_v1.json.gz`; the app reads it on deploy.
4. If the job fails due to provider throttling, insufficient resources, missing archives, or GitHub push permissions, no partial snapshot is published. Change nothing about forecast accuracy to force it through; inspect the Actions logs.
5. The original auto-scan and auto-refresh buttons inside the website now show the workflow instructions rather than triggering a resource-intensive computation.

## Tests
Use `python -m pytest -q` (with `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1` in CI) and `python scripts/preflight.py`. See `TEST_RESULTS_v3.2.11.md` for completed checks and explicit deployment limitations.
