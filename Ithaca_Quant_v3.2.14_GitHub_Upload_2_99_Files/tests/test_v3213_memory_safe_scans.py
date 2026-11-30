"""v3.2.13: memory engineering without changing model values or universe coverage."""
from pathlib import Path
import numpy as np
import pandas as pd

from ithaca_quant.features import build_panel
from ithaca_quant.model import training_snapshot, _sample_mature_training_rows
from ithaca_quant.website_scan import read_status, write_status, scan_config, scan_paths, job_state

ROOT = Path(__file__).resolve().parents[1]


def _market(symbols=18, periods=380, seed=27):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range('2022-01-03', periods=periods)
    labels = ['SPY'] + [f'F{i:04}' for i in range(symbols)]
    price = np.exp(np.cumsum(rng.normal(.0002, .015, size=(periods, len(labels))), axis=0)) * 110
    close = pd.DataFrame(price, index=days, columns=labels)
    volume = pd.DataFrame(rng.uniform(1e5, 3e6, size=price.shape), index=days, columns=labels)
    return close, volume


def test_low_memory_feature_panel_is_bit_identical_to_standard():
    close, volume = _market()
    original = build_panel(close, volume, horizon=20, raw_close=close)
    reduced = build_panel(close, volume, horizon=20, raw_close=close, low_memory=True)
    pd.testing.assert_frame_equal(reduced, original, check_exact=True)


def test_low_memory_preserves_missing_delayed_and_partial_price_rows():
    close, volume = _market(periods=450)
    close.loc[close.index[:170], 'F0001'] = np.nan
    close.loc[close.index[-10:], 'F0002'] = np.nan
    volume.loc[volume.index[-1], 'F0003'] = np.nan
    original = build_panel(close, volume, 20, raw_close=close)
    reduced = build_panel(close, volume, 20, raw_close=close, low_memory=True)
    pd.testing.assert_frame_equal(reduced, original, check_exact=True)


def test_same_training_sample_exact_order_and_values():
    close, vol = _market(symbols=25, periods=450)
    frame = build_panel(close, vol, 20, low_memory=True)
    stamp = frame.date.max()
    original = training_snapshot(frame, stamp).sample(n=800, random_state=42).sort_values('date')
    efficient = _sample_mature_training_rows(frame, stamp, max_rows=800)
    pd.testing.assert_frame_equal(efficient, original, check_exact=True)


def test_small_training_window_does_not_change_rows():
    close, vol = _market(symbols=7, periods=350)
    frame = build_panel(close, vol, 20, low_memory=True)
    asof = frame.date.max()
    pd.testing.assert_frame_equal(_sample_mature_training_rows(frame, asof),
                                  training_snapshot(frame, asof), check_exact=True)


def test_website_pipeline_selects_lossless_mode_and_reports_memory():
    source = (ROOT/'scripts/run_universe_snapshot.py').read_text()
    worker = (ROOT/'scripts/run_website_universe.py').read_text()
    app = (ROOT/'app.py').read_text()
    assert 'low_memory=bool(use_incremental_cache)' in source
    assert 'release_unused_memory()' in source
    assert 'container_pressure > .92' in worker
    assert 'worker_memory_mb' in app
    assert "_job.get('error') or _job.get('message')" in app


def test_worker_death_shows_actual_failure_not_last_progress(tmp_path, monkeypatch):
    from ithaca_quant import website_scan as ws
    config = scan_config('ALL available', 600, 5, 20, 20, True)
    paths = scan_paths(config, root=tmp_path)
    write_status(paths['status'], {'stage': 'features', 'pid': 987654, 'message': 'Building features'})
    monkeypatch.setattr(ws, 'pid_alive', lambda pid: False)
    state = job_state(config, root=tmp_path)
    assert state['stage'] == 'error'
    assert 'features' in state['error']
    assert 'worker.log' in state['error']
