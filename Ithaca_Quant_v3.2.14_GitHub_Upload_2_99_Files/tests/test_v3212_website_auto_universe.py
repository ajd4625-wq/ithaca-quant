"""Website-controlled full universe with exact forecasting and no GitHub action."""
from pathlib import Path
import json
import os
import time
from types import SimpleNamespace

import pandas as pd
import pytest

from ithaca_quant.website_scan import (
    scan_paths, start_or_resume, job_state, read_status, write_status,
    SCAN_TTL_SECONDS,
)
from ithaca_quant.universe_snapshot import scan_config, read_snapshot

ROOT = Path(__file__).resolve().parents[1]
CFG = scan_config('ALL available', 600, 5, 20, 20, True)


def test_config_specific_job_files_are_isolated(tmp_path):
    a = scan_paths(CFG, root=tmp_path)
    b = scan_paths({**CFG, 'horizon': 10}, root=tmp_path)
    assert a['folder'] != b['folder']
    assert a['snapshot'] != b['snapshot']


def test_status_is_atomic_and_corrupt_status_is_treated_as_idle(tmp_path):
    status = tmp_path / 'status.json'
    assert read_status(status)['stage'] == 'idle'
    write_status(status, {'stage': 'screening', 'finished': 2, 'total': 10})
    assert read_status(status)['finished'] == 2
    status.write_text('{')
    assert read_status(status)['stage'] == 'idle'


def test_button_launches_only_one_website_worker_no_github_actions(tmp_path, monkeypatch):
    import ithaca_quant.website_scan as m
    calls = []
    class StubPopen:
        def __init__(self, args, **kwargs):
            calls.append((args, kwargs))
            self.pid = 198765
    monkeypatch.setattr(m.subprocess, 'Popen', StubPopen)
    monkeypatch.setattr(m, 'pid_alive', lambda pid: pid == 198765)
    monkeypatch.setattr(m, 'worker_rss_mb', lambda pid: None)
    before = start_or_resume(CFG, root=tmp_path, now=1000)
    later = start_or_resume(CFG, root=tmp_path, now=1005)
    assert before['stage'] == later['stage'] == 'starting'
    assert len(calls) == 1
    assert calls[0][0][1].endswith('run_website_universe.py')
    assert '--preview' in calls[0][0]
    assert calls[0][1]['start_new_session'] is True


def test_fresh_snapshot_is_immediate_cache_hit_and_expired_is_restarted(tmp_path, monkeypatch):
    import ithaca_quant.website_scan as m
    paths = scan_paths(CFG, root=tmp_path)
    paths['folder'].mkdir(parents=True)
    paths['snapshot'].write_bytes(b'fixture')
    os.utime(paths['snapshot'], (5000, 5000))
    write_status(paths['status'], {'stage': 'done', 'updated_epoch': 5000})
    calls=[]
    class StubPopen:
        def __init__(self, *args, **kwargs):
            calls.append(args)
            self.pid=198765
    monkeypatch.setattr(m.subprocess, 'Popen', StubPopen)
    monkeypatch.setattr(m, 'pid_alive', lambda pid: pid == 198765)
    monkeypatch.setattr(m, 'worker_rss_mb', lambda pid: None)
    cached=start_or_resume(CFG, root=tmp_path, now=5000+60)
    assert cached['stage']=='done' and not calls
    started=start_or_resume(CFG, root=tmp_path, now=5000+SCAN_TTL_SECONDS+1)
    assert started['stage']=='starting' and len(calls)==1


def test_failed_worker_has_two_automatic_retries_max(tmp_path, monkeypatch):
    import ithaca_quant.website_scan as m
    paths = scan_paths(CFG, root=tmp_path)
    paths['folder'].mkdir(parents=True)
    write_status(paths['status'], {'stage':'error', 'attempts':3, 'updated_epoch':1000})
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('Not permitted to retry forever'))
    response = start_or_resume(CFG, root=tmp_path, now=9999)
    assert response['stage'] == 'error'


def test_finished_snapshot_is_not_replaced_by_incomplete_scan(tmp_path):
    paths=scan_paths(CFG, root=tmp_path)
    paths['folder'].mkdir(parents=True)
    paths['snapshot'].write_bytes(b'previous completed snapshot')
    write_status(paths['status'], {'stage':'error', 'attempts':1, 'updated_epoch':time.time()})
    assert paths['snapshot'].read_bytes()==b'previous completed snapshot'
    assert job_state(CFG, root=tmp_path)['snapshot_available']


def test_worker_hands_original_config_to_original_builder(tmp_path):
    from scripts.run_website_universe import execute
    output=tmp_path/'out.gz'
    status=tmp_path/'status.json'
    preview=tmp_path/'preview.json'
    write_status(status,{'stage':'starting','attempts':1})
    seen={}
    def builder(**kwargs):
        seen.update(kwargs)
        kwargs['progress']('screening', 3, 3, 'all listings attempted')
        output.write_bytes(b'completed')
    assert execute(CFG, output, status, preview_path=preview, builder=builder)==0
    assert seen['scan_size']=='ALL available'
    assert seen['shortlist']==600
    assert seen['years']==5
    assert seen['horizon']==20
    assert seen['fast'] is True
    assert seen['use_incremental_cache'] is True
    assert read_status(status)['stage']=='done'
    assert output.read_bytes()==b'completed'


def test_web_app_routes_website_scan_away_from_streamlit_worker():
    app=(ROOT/'app.py').read_text()
    start=app.index('if universe_mode.startswith("Automatic") and mode == "Yahoo Finance":')
    stop=app.index('\nelse:\n    if universe_mode.startswith("Automatic") and mode == "Synthetic demo":',start)
    web=app[start:stop]
    assert '_web_start_or_resume(expected' in web
    assert 'run_every="5s"' in web
    assert 'GitHub Actions required' in web  # explicit "no GitHub Actions required"
    for dangerous in ('download_market_data(', 'forecast_asof(', 'build_panel(', 'cached_ranking('):
        assert dangerous not in web


def test_complete_production_screen_and_forecast_do_not_change_for_fixture(tmp_path, monkeypatch):
    from scripts import run_universe_snapshot as module
    from ithaca_quant.data import demo_market_data
    from ithaca_quant.universe import Universe
    import ithaca_quant.news_archive as archive
    symbols=['AAPL','MSFT','NVDA','AMD','GNRC','RKLB']
    market=demo_market_data(symbols, sessions=600)
    listings=pd.DataFrame({'ticker':symbols,'data_ticker':symbols,
                           'name':symbols,'exchange':['NASDAQ']*6})
    monkeypatch.setattr(archive,'recorded_headlines_many',lambda _: {})
    def forecast(panel, asof, *, fast, boom_return, enhanced, competitive_agents):
        assert competitive_agents and not enhanced and fast
        assert boom_return==.2
        current=panel.loc[panel.date==asof]
        return pd.DataFrame({'ticker':current.ticker, 'date':asof,
                             'close':100., 'forecast_excess':0.02,
                             'prob_gain':0.5, 'prob_boom':0.1, 'vol_20':0.3}).reset_index(drop=True)
    monkeypatch.setattr(module,'forecast_asof',forecast)
    p1=tmp_path/'old.gz'; p2=tmp_path/'new.gz'
    common={'scan_size':'ALL available','shortlist':600,'years':5,'horizon':20,
            'boom_pct':20,'fast':True,'directory':Universe(listings,{}),
            'scan_data':market,'deep_data':market}
    module.build_snapshot(output=p1,**common)
    progress=[]
    preview=tmp_path/'preview.json'
    module.build_snapshot(output=p2, progress=lambda *x:progress.append(x),
                          use_incremental_cache=True, preview_path=preview, **common)
    original=read_snapshot(p1,expected_config=CFG)
    optimized=read_snapshot(p2,expected_config=CFG)
    pd.testing.assert_frame_equal(original.selected,optimized.selected)
    pd.testing.assert_frame_equal(original.rank,optimized.rank)
    assert progress and progress[-1][0]=='publishing'
    pre=json.loads(preview.read_text())
    assert len(pre['selected'])==len(original.selected)
    assert all('forecast_excess' not in p for p in pre['selected'])
