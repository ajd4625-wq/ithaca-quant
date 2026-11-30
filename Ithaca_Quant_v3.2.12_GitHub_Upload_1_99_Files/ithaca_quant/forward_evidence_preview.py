"""Read-only, resource-bounded REAL forward evidence; never trains models in a web request.

Nothing in this module runs a walk-forward replay or fetches market data.
Backtests require the separate offline research runner. Only FIRST-RECORDED,
resolved and timestamp-eligible predictions are included in evidence summaries.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd

MAX_PREVIEW_RECORDS = 1200
MAX_PREVIEW_TICKERS = 120

@dataclass
class ForwardEvidencePreview:
    observations: int
    signal_dates: int
    tickers: int
    model_mae: float
    zero_baseline_mae: float
    direction_hit: float
    by_ticker: pd.DataFrame
    recent: pd.DataFrame


def summarize_forward_evidence(records: pd.DataFrame, *, horizon: int,
                               tickers=(), max_records: int = MAX_PREVIEW_RECORDS):
    """Summarize only admissible, matured, first-recorded outcomes.

    'records' may already be limited by the storage backend. This function
    applies another independent limit and requires the exact requested horizon.
    The result is descriptive, not an independent-window performance claim.
    """
    if not 1 <= int(horizon) <= 260 or not 1 <= int(max_records) <= MAX_PREVIEW_RECORDS:
        raise ValueError('Invalid evidence preview limits')
    columns = {'ticker','asof','horizon','forecast','observed','evidence_status'}
    if not columns.issubset(records.columns):
        raise ValueError('Forward ledger is missing required columns')
    allowed = {str(t).strip().upper() for t in tickers if str(t).strip()}
    data = records.loc[
        pd.to_numeric(records['horizon'],errors='coerce').eq(int(horizon)) &
        records['evidence_status'].eq('timestamp_eligible') &
        records['observed'].notna()
    ].copy()
    data['ticker'] = data['ticker'].astype(str).str.upper()
    if allowed:
        data = data.loc[data['ticker'].isin(allowed)].copy()
    data['forecast'] = pd.to_numeric(data['forecast'],errors='coerce')
    data['observed'] = pd.to_numeric(data['observed'],errors='coerce')
    data['asof'] = pd.to_datetime(data['asof'],errors='coerce')
    data = data.loc[np.isfinite(data['forecast']) & np.isfinite(data['observed']) & data['asof'].notna()]
    data = data.sort_values(['asof','ticker'],ascending=[False,True]).drop_duplicates(['asof','ticker'])
    data = data.head(max_records).copy()
    if data.empty:
        return ForwardEvidencePreview(0,0,0,np.nan,np.nan,np.nan,
                                      pd.DataFrame(), pd.DataFrame())
    data['absolute_error'] = (data['observed']-data['forecast']).abs()
    data['zero_baseline_error'] = data['observed'].abs()
    data['direction_correct'] = (data['observed'].gt(0)==data['forecast'].gt(0)).astype(float)
    group = data.groupby('ticker',sort=True)
    per_stock = group.agg(outcomes=('ticker','size'),forecast_mae=('absolute_error','mean'),
        zero_baseline_mae=('zero_baseline_error','mean'),relative_direction_hit=('direction_correct','mean'),
        latest_signal=('asof','max')).reset_index()
    return ForwardEvidencePreview(len(data),data['asof'].nunique(),data['ticker'].nunique(),
        float(data['absolute_error'].mean()),float(data['zero_baseline_error'].mean()),
        float(data['direction_correct'].mean()),per_stock,
        data[['asof','ticker','forecast','observed','absolute_error']].head(20).reset_index(drop=True))
