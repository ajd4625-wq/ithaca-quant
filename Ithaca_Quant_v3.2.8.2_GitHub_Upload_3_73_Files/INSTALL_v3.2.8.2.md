# Install Ithaca Quant v3.2.8.2

1. Restore your GitHub repository to the clean v3.2.8.1 baseline (or make a new branch), to avoid keeping v3.2.9+ experimental marketwide code.
2. Download/extract **all three** v3.2.8.2 ZIPs.
3. Upload their **contents**, not the ZIPs themselves, to the **same** GitHub repository, preserving folders. Replace older versions of files.
4. Commit and redeploy the Streamlit application. Confirm **v3.2.8.2** appears.
5. In **Full-market dashboard → Ranked leaderboard**, select any visible stock row. Its detailed research opens below the table. You can return to rankings without leaving the page; click **Close this stock detail** to hide the panel.
6. In **Instant stock explorer**, open **Why Early Entry?** for the twelve exact technical tests and separate news/leaderboard confirmations. If news or data is missing it is marked unverified.

**Reminder:** Opening the detail panel does **not** start new market training. The baseline full-universe scan may still require significant memory on Streamlit Cloud. A complete real-world scan and live Cloud UI behavior are not guaranteed by the automated tests.
