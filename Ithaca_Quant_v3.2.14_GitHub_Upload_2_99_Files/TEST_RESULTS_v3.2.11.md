# Ithaca Quant v3.2.11 Verification

- **361/361 collected tests passed** in five independent, non-overlapping regression groups. Group sizes: 63, 79, 100, 72, and 47. One harmless warning in the third group.
- Historical leaderboard fixtures explicitly set the reference date; live stale-forecast checks remain on by default.
- New snapshot tests verify numerical forecast/signals round trips, typed dates, atomic publication, rejection of malformed and wrong-configuration snapshots, and source inspection ensuring no automatic-universe download or model training occurs in Streamlit.
- `python scripts/preflight.py` verified required package layout, syntax, and release labels.
- The single combined 361-test invocation could not complete reliably in this execution environment; five disjoint runs completed and passed. Do not describe this as a single uninterrupted green run.
- GitHub Actions on a real repository and end-to-end live Yahoo/SEC access were **not** tested. No claim is made that Streamlit Cloud cannot fail for any other reason.
- Training mathematics, forecasting hyperparameters, feature definitions, and entry/exit criteria were not modified; training runs on a separate GitHub Actions worker.

- Additional end-to-end synthetic-data smoke: eight stocks were screened, the real production models were trained, a 94-column forecast output was written, and the snapshot loader recovered the complete result. This checks code functionality only, not live-data forecast skill.
