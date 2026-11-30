"""v3.2.11: universe results stay accuracy-identical and Streamlit stays out of training."""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ithaca_quant.data import MarketData, demo_market_data
from ithaca_quant.universe import Universe
from ithaca_quant.universe_snapshot import (
    SnapshotError, scan_config, read_snapshot, write_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]


def fixture_parts():
    data = demo_market_data(['AAPL', 'MSFT', 'NVDA', 'AMD', 'GNRC', 'RKLB'], sessions=310)
    names = ['AAPL', 'MSFT', 'NVDA', 'AMD', 'GNRC', 'RKLB']
    selected = pd.DataFrame({'ticker':names, 'screen_score':range(len(names))})
    listings = pd.DataFrame({'ticker':names, 'data_ticker':names,
                             'name':names, 'exchange':['NASDAQ'] * len(names)})
    rank = pd.DataFrame({
        'ticker': names,
        'date': [data.close.index[-1]] * len(names),
        'close': [float(data.close[s].iloc[-1]) for s in names],
        'forecast_excess': [.032, -.014, .002, .04, .021, -.019],
        'prob_gain': [.52, .48, .51, .55, .52, .44],
        'prob_boom': [.22] * len(names),
        'vol_20': [.4] * len(names),
        'ma_gap_20': [.03] * len(names),
        'ma_gap_60': [.02] * len(names),
        'rel_20': [.03] * len(names),
        'selected_model': ['Baseline'] * len(names),
    })
    return data, selected, listings, rank


def build_fixture(tmp_path):
    data, selected, listings, rank = fixture_parts()
    cfg = scan_config(500, 50, 5, 20, 20, True)
    path = tmp_path / 'universe_snapshot_v1.json.gz'
    write_snapshot(path, config=cfg, market=data, selected=selected,
                   all_screened=selected, rank=rank, listings=listings,
                   scanned=500, downloaded=6, excluded=0)
    return path, cfg, (data, selected, listings, rank)


def test_offloaded_snapshot_roundtrip_preserves_forecasts_signals_prices(tmp_path):
    from ithaca_quant.signals import plan_signals
    path, cfg, (data, selected, listings, rank) = build_fixture(tmp_path)
    loaded = read_snapshot(path, expected_config=cfg)
    assert loaded.asof == rank['date'].max()
    assert loaded.scanned == 500
    assert loaded.rank['ticker'].tolist() == rank['ticker'].tolist()
    for c in ('forecast_excess', 'prob_gain', 'prob_boom', 'close', 'vol_20'):
        np.testing.assert_allclose(loaded.rank[c].values, rank[c].values, atol=1e-13, rtol=0)
    np.testing.assert_allclose(loaded.market.close.values, data.close.values, atol=1e-10, rtol=1e-12)
    old_signals = plan_signals(rank, horizon=20, risk_budget_pct=1.)
    new_signals = plan_signals(loaded.rank, horizon=20, risk_budget_pct=1.)
    pd.testing.assert_frame_equal(old_signals, new_signals, check_exact=False, atol=1e-12, rtol=1e-12)


def test_universe_settings_mismatch_is_an_error_not_silent_stale_model(tmp_path):
    path, cfg, _ = build_fixture(tmp_path)
    for field, value in [('horizon', 10), ('years', 3), ('boom_pct', 30),
                         ('shortlist_count', 100), ('scan_size', '1500'), ('fast_mode', False)]:
        changed = {**cfg, field:value}
        with pytest.raises(SnapshotError, match='settings differ'):
            read_snapshot(path, expected_config=changed)


def test_incomplete_snapshot_does_not_replace_existing_complete_snapshot(tmp_path):
    path, cfg, _ = build_fixture(tmp_path)
    old = path.read_bytes()
    data, selected, listings, rank = fixture_parts()
    with pytest.raises(SnapshotError, match='incomplete'):
        write_snapshot(path, config=cfg, market=data, selected=selected.iloc[:0],
                       all_screened=selected, rank=rank, listings=listings,
                       scanned=500, downloaded=6, excluded=0)
    assert path.read_bytes() == old


def test_corrupt_and_missing_snapshot_fails_safely(tmp_path):
    path = tmp_path / 'missing.gz'
    with pytest.raises(SnapshotError, match='No offloaded'):
        read_snapshot(path)
    path.write_bytes(b'garbage')
    with pytest.raises(SnapshotError, match='corrupt'):
        read_snapshot(path)


def test_cloud_automatic_universe_never_downloads_trains_or_replays_inside_app():
    source = (ROOT / 'app.py').read_text()
    start = source.index('if universe_mode.startswith("Automatic") and mode == "Yahoo Finance":')
    end = source.index('\nelse:\n    if universe_mode.startswith("Automatic") and mode == "Synthetic demo":', start)
    automatic = source[start:end]
    assert '_web_start_or_resume(expected' in automatic
    assert 'cached_completed_universe(' in automatic
    assert '@st.fragment(run_every="5s")' in automatic
    assert 'st.stop()' in automatic
    assert 'GitHub Actions required' in automatic  # Explicitly says NOT required.
    for forbidden in ('download_market_data(', 'refresh_market(', 'forecast_asof(',
                      'cached_panel(', 'cached_ranking(', 'build_panel('):
        assert forbidden not in automatic
    assert (ROOT / 'scripts' / 'run_website_universe.py').is_file()
    assert (ROOT / 'scripts' / 'run_universe_snapshot.py').is_file()


def test_cli_snapshot_uses_original_forecast_function_not_approximation(tmp_path, monkeypatch):
    import scripts.run_universe_snapshot as module
    from ithaca_quant.universe import Universe
    import ithaca_quant.news_archive as news_archive
    from ithaca_quant.features import build_panel
    from ithaca_quant.data import demo_market_data

    market = demo_market_data(['AAPL', 'MSFT', 'NVDA', 'AMD', 'GNRC', 'RKLB'], sessions=600)
    symbols = ['AAPL', 'MSFT', 'NVDA', 'AMD', 'GNRC', 'RKLB']
    listings = pd.DataFrame({'ticker':symbols, 'name':symbols, 'exchange':['NASDAQ']*6,
                             'data_ticker':symbols})
    base = Universe(listings, {})
    # Screening gates require real prices and >=$1m volume. Synthetic fixture has both.
    seen = {}
    def forecast(panel, asof, *, fast, boom_return, enhanced, competitive_agents):
        seen['args'] = (fast, boom_return, enhanced, competitive_agents)
        seen['rows'] = len(panel)
        names = panel.loc[panel.date.eq(asof), 'ticker'].tolist()
        return pd.DataFrame({'ticker':names, 'date':[asof]*len(names),
                             'close':[100.] * len(names), 'forecast_excess':[0.02]*len(names),
                             'prob_gain':[0.5]*len(names), 'prob_boom':[0.15]*len(names),
                             'vol_20':[0.3]*len(names)})
    monkeypatch.setattr(module, 'forecast_asof', forecast)
    monkeypatch.setattr(news_archive, 'recorded_headlines_many', lambda x: {})
    out = tmp_path / 'run.gz'
    module.build_snapshot(scan_size='500', shortlist=50, years=5, horizon=20,
                          boom_pct=20, fast=True, output=out,
                          directory=base, scan_data=market, deep_data=market)
    assert seen['args'] == (True, 0.2, False, True)
    assert seen['rows'] > 1000
    result = read_snapshot(out, expected_config=scan_config('500',50,5,20,20,True))
    assert len(result.rank) >= 5
