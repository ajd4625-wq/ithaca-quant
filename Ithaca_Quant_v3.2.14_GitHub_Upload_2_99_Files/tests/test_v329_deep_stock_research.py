"""Offline per-stock research: source integrity, purged splits and no false claims."""
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from ithaca_quant.data import demo_market_data
from ithaca_quant.features import build_panel
from ithaca_quant.deep_stock_research import DepthConfig, evaluate_stock, finalize_universe


def _panel(sessions=1200):
    demo = demo_market_data(['AAA','BBB','CCC'],sessions=sessions)
    return build_panel(demo.close,demo.volume,horizon=20)


def test_stock_deep_models_independent_and_audited():
    panel = _panel()
    asof = panel.date.max()
    result = evaluate_stock(panel.loc[panel.ticker=='AAA'],asof,DepthConfig(min_independent_windows=5))
    assert result['ticker']=='AAA'
    assert result['status']=='AUDITED_RESEARCH_ONLY'
    assert result['train_sessions']>=300
    assert result['selection_windows']>=5
    assert result['audit_windows']>=5
    assert 'cs_rank_' not in result['model_features']
    assert np.isfinite(result['baseline_forecast_excess'])
    assert result['forecast_excess']==result['baseline_forecast_excess']


def test_incomplete_history_abstains_and_does_not_claim_edge():
    panel = _panel(550)
    result=evaluate_stock(panel.loc[panel.ticker=='AAA'],panel.date.max())
    assert result['status'].startswith('INSUFFICIENT')
    assert np.isnan(result['forecast_excess'])


def test_no_model_fits_on_unmatured_labels_and_future_tampering():
    panel = _panel()
    asof = panel.date.max()
    f=panel.loc[panel.ticker=='AAA'].copy()
    expected=evaluate_stock(f,asof,DepthConfig(min_independent_windows=5))
    # Labels still unresolved at the as-of date are not eligible evidence.
    f.loc[f.label_end.isna(), 'target']=999.0
    actual=evaluate_stock(f,asof,DepthConfig(min_independent_windows=5))
    assert actual['forecast_excess']==pytest.approx(expected['forecast_excess'])
    assert actual['audit_mae']==pytest.approx(expected['audit_mae'])


def test_global_fdr_never_promotes_partial_batch():
    rows=pd.DataFrame([dict(ticker='A', status='AUDITED_RESEARCH_ONLY',
        preliminary_pass=True,audit_p_value=.0001,forecast_excess=.01,challenger_forecast_excess=.5),
       dict(ticker='B',status='INSUFFICIENT_HISTORY',preliminary_pass=False,
        audit_p_value=np.nan,forecast_excess=np.nan,challenger_forecast_excess=np.nan)])
    partial=finalize_universe(rows,full_coverage=False)
    assert not partial.global_audit_qualified.any()
    assert partial.iloc[0].forecast_excess==.01
    full=finalize_universe(rows,full_coverage=True)
    assert bool(full.iloc[0].global_audit_qualified)
    assert full.iloc[0].forecast_excess==.5


def test_duplicate_date_rejected():
    panel=_panel(550)
    one=panel.loc[panel.ticker=='AAA'].copy()
    one=pd.concat([one,one.tail(1)])
    with pytest.raises(ValueError,match='Duplicate'):
        evaluate_stock(one,one.date.max())


def test_no_heavy_models_called_from_streamlit():
    root=Path(__file__).resolve().parents[1]
    source=(root/'app.py').read_text()
    assert 'deep_stock_research' not in source
    assert 'from ithaca_quant.deep_stock_research import' not in source
    yml=(root/'.github/workflows/ithaca-deep-universe.yml').read_text()
    assert 'workflow_dispatch:' in yml
    assert 'scripts/deep_universe_job.py' in yml
    assert 'actions/upload-artifact@v4' in yml
