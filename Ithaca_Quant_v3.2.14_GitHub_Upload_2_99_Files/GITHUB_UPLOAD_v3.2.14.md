# v3.2.14 GitHub upload instructions

1. Extract Upload 1 and Upload 2. Each contains fewer than 100 files.
2. Upload the extracted contents (not opaque ZIPs) to the **same** GitHub repository root, preserving folder names and replacing older files.
3. Commit and redeploy Streamlit using `streamlit_app.py`.
4. Confirm the banner says `v3.2.14`.
5. On the website, choose Yahoo Finance, automatic NYSE + Nasdaq, **ALL available**, then click the scan button. No GitHub Actions setup is required.
6. A 600-stock deep tournament is not verified to run on shared Streamlit memory. If the job reaches the memory guard, do not mistake the prior stage's success for completed market rankings.
