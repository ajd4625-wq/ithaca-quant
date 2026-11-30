"""No historical model fitting can run from the Streamlit preview button."""
from pathlib import Path
import sqlite3
import pandas as pd
import pytest
from ithaca_quant.forecast_audit import read_matured_forecasts
from ithaca_quant.forward_evidence_preview import summarize_forward_evidence, MAX_PREVIEW_RECORDS


def _fixture_db(tmp_path):
    path=tmp_path/'ledger.sqlite'
    from ithaca_quant.forecast_audit import _local
    with _local(path) as conn:
        rows=[
          ('AAPL','2026-08-01',20, .09,.08,'Ridge','timestamp_eligible'),
          ('MSFT','2026-08-01',20, -.04,.03,'Random Forest','timestamp_eligible'),
          ('AAPL','2026-09-01',20, .1,None,'Ridge','pending'),
          ('NVDA','2026-08-01',20, .99, .9,'Ridge','late_or_unverifiable'),
          ('AAPL','2026-08-01',5, .05,.02,'Ridge','timestamp_eligible'),
        ]
        conn.executemany('''INSERT INTO predictions
                (ticker,asof,horizon,forecast,observed,model,created_utc,evidence_status)
                VALUES(?,?,?,?,?,?,?,?)''',[(t,dt,h,p,o,m,'2026-08-01T20:30:00Z',st) for t,dt,h,p,o,m,st in rows])
    return path


def test_db_query_is_bounded_and_excludes_pending_backfilled(tmp_path):
    path=_fixture_db(tmp_path)
    data=read_matured_forecasts(horizon=20,limit=1,path=path)
    assert len(data)==1
    assert data.iloc[0].evidence_status=='timestamp_eligible'
    all_=read_matured_forecasts(horizon=20,limit=1200,path=path)
    assert set(all_.ticker)=={'AAPL','MSFT'}


def test_true_forward_preview_does_not_invent_or_pool_horizons(tmp_path):
    data=read_matured_forecasts(horizon=20,path=_fixture_db(tmp_path))
    result=summarize_forward_evidence(data,horizon=20,tickers=['AAPL','MSFT'])
    assert result.observations==2
    assert result.signal_dates==1
    assert result.tickers==2
    assert abs(result.model_mae - (.01+.07)/2)<1e-10
    assert result.by_ticker.outcomes.sum()==2
    missing=summarize_forward_evidence(data,horizon=20,tickers=['NVDA'])
    assert missing.observations==0 and missing.by_ticker.empty


def test_preview_refuses_oversized_limits(tmp_path):
    with pytest.raises(ValueError):read_matured_forecasts(horizon=20,limit=1201,path=tmp_path/'ledger.sqlite')
    with pytest.raises(ValueError):summarize_forward_evidence(pd.DataFrame(),horizon=20,max_records=MAX_PREVIEW_RECORDS+1)


def test_web_app_has_no_backtest_entrypoint():
    source=(Path(__file__).resolve().parents[1]/'app.py').read_text()
    assert 'cached_backtest(' not in source
    assert 'run_walk_forward(' not in source
    assert 'run_validation(' not in source
    assert 'def render_forward_evidence(' in source
    assert '@st.fragment' in source
    assert 'read_matured_forecasts(' in source


def test_workflow_offloads_full_replay():
    yml=(Path(__file__).resolve().parents[1]/'.github/workflows/ithaca-historical-validation.yml').read_text()
    assert 'workflow_dispatch:' in yml
    assert 'scripts/run_historical_validation.py' in yml
    assert 'actions/upload-artifact@v4' in yml


def test_leaderboard_quality_reference_has_defined_no_replay_value():
    source=(Path(__file__).resolve().parents[1]/'app.py').read_text()
    assert 'leaderboard_validation = current_validation()' in source
