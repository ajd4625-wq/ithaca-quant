# Three GitHub uploads — v3.2.8.2

All three ZIPs belong to **the same GitHub repository**. Extract each ZIP, upload its contents (not the ZIP itself), preserve the folder paths, and commit. Do not create three separate repositories. Start from the v3.2.8.1 rollback baseline to avoid leftover v3.2.9+ experimental code.

- **Upload 1:** Application, Streamlit entrypoint, core `ithaca_quant/` package, requirements.
- **Upload 2:** All tests, CLI tools, and GitHub configuration.
- **Upload 3:** Guides, legacy documentation, release notes, and test reports.

Click any row in **Full-market dashboard → Ranked leaderboard** to open an in-place company research panel. Expand **Why Early Entry?** to see technical checks. Chart/data from the existing market snapshot are reused; clicking doesn't launch another scan.

This does not solve the legacy large-universe Streamlit Cloud memory limit. See `INSTALL_v3.2.8.2.md` for safe installation.
