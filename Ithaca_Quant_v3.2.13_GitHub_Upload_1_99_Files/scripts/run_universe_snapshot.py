"""Manual GitHub Actions / CLI full-universe model job. Never imported by Streamlit.

Example:
python scripts/run_universe_snapshot.py --scan-size 1500 --shortlist 200 --years 5 --horizon 20 --boom-pct 20 --fast
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ithaca_quant.universe import fetch_current_universe, pick_scan_symbols, screen_candidates
from ithaca_quant.data import download_market_data
from ithaca_quant.incremental import completed_daily_only
from ithaca_quant.features import build_panel
from ithaca_quant.model import forecast_asof
from ithaca_quant.universe_snapshot import scan_config, write_snapshot, DEFAULT_PATH


def build_snapshot(*, scan_size='1500', shortlist=200, years=5, horizon=20,
                   boom_pct=20, fast=True, output=DEFAULT_PATH,
                   directory=None, scan_data=None, deep_data=None,
                   progress=None, use_incremental_cache=False, preview_path=None):
    """Runs the production model unmodified; dependencies injectable for offline tests."""
    from ithaca_quant.news_archive import recorded_headlines_many
    from ithaca_quant.free_history import (load_free_bundle, extend_with_free_history,
                                            fetch_free_sec_histories)
    from ithaca_quant.production_history import (configured_archive_path,
                                                 load_private_production_archive,
                                                 production_panel_from_archive)

    if progress is not None:
        progress('directory', 0, 1, 'Reading all eligible NYSE and Nasdaq listings')
    directory = directory if directory is not None else fetch_current_universe()
    symbols = pick_scan_symbols(directory.listings,
                                None if str(scan_size) == 'ALL available' else int(scan_size))
    if not symbols:
        raise ValueError('No eligible exchange listings')
    def report_screen(i, n, loaded):
        if progress is not None:
            progress('screening', i, n, f'Yahoo screening batches {i}/{n}; {loaded} observed symbols')
    def report_deep(i, n, loaded):
        if progress is not None:
            progress('deep_prices', i, n, f'Five-year model history batches {i}/{n}; {loaded} observed symbols')
    if scan_data is None:
        if use_incremental_cache:
            # On repeat visits, fetch only recent overlapping bars and verify
            # historical adjustments; first visit retains the full 1y download.
            from ithaca_quant.incremental import refresh_market
            scan_data, scan_status, _, warnings = refresh_market(
                symbols, years=1, kind='universe_screen', min_history=140,
                batch_size=120, min_interval=20*60, on_progress=report_screen)
            if scan_status == 'stale':
                raise ValueError('The screen cache is stale and Yahoo refresh failed; no new forecast published')
        else:
            scan_data = download_market_data(symbols, years=1, min_history=140,
                                             batch_size=75, on_progress=report_screen if progress else None)
    if progress is not None:
        progress('screening', 1, 1, 'Computing exact screens across the full observed universe')
    scan_data = completed_daily_only(scan_data)
    all_screened = screen_candidates(scan_data.close, scan_data.volume, limit=None,
                                     raw_close=scan_data.raw_close)
    selected = screen_candidates(scan_data.close, scan_data.volume, limit=shortlist,
                                 raw_close=scan_data.raw_close, precomputed=all_screened)
    if len(selected) < 5:
        raise ValueError('Too few qualifying stocks; no snapshot published')
    # Save screen-only findings as a quick, clearly preliminary view. These
    # contain NO forecasts or entry/exit labels and cannot masquerade as models.
    if preview_path is not None:
        import json as _json
        from pathlib import Path as _Path
        import os as _os
        path_preview = _Path(preview_path)
        path_preview.parent.mkdir(parents=True, exist_ok=True)
        temp_preview = path_preview.with_suffix('.tmp')
        temp_preview.write_text(_json.dumps({
            'screened_listings': len(symbols),
            'retrieved': len(scan_data.close.columns)-1,
            'selected': selected[['ticker', 'price', 'avg_dollar_volume']].head(25).to_dict(orient='records'),
        }, allow_nan=False, default=str), encoding='utf-8')
        _os.replace(temp_preview, path_preview)
    downloaded_count = len(scan_data.close.columns)-1
    excluded_count = len(scan_data.excluded)
    if use_incremental_cache and deep_data is None:
        # The 1y all-listings matrix is no longer used after calculating the
        # exact shortlist; release it before allocating 5y model features.
        import gc as _gc
        del scan_data
        _gc.collect()
    tickers = selected['ticker'].tolist()
    if deep_data is None:
        if use_incremental_cache:
            from ithaca_quant.incremental import refresh_market
            market, deep_status, _, deep_warnings = refresh_market(
                tickers, years=years, kind='universe_deep', min_history=160,
                batch_size=120, min_interval=20*60, on_progress=report_deep)
            if deep_status == 'stale':
                raise ValueError('Deep-history cache refresh failed; no new forecast published')
        else:
            market = download_market_data(tickers, years=years, min_history=160,
                                          batch_size=75, on_progress=report_deep if progress else None)
    else:
        market = deep_data
    if progress is not None:
        progress('features', 1, 1, f'Building exact feature panel for {len(tickers)} selected symbols')
    market = completed_daily_only(market)
    if len(market.close.columns) < 6:
        raise ValueError('Fewer than five modelable stocks; no snapshot published')
    # Same historical optional input rules as app.py (first 12 SEC histories).
    news = recorded_headlines_many(tickers)
    fundamentals = {}
    free_folder = str(os.environ.get('ITHACA_FREE_HISTORY_DIR', '') or '').strip()
    if free_folder:
        bundle = load_free_bundle(free_folder)
        market = extend_with_free_history(market, bundle)
        fundamentals.update(bundle.fundamentals)
    contact = str(os.environ.get('SEC_CONTACT_EMAIL', '') or '').strip()
    if contact:
        missing = [ticker for ticker in tickers[:12] if ticker not in fundamentals]
        if missing:
            dated, status = fetch_free_sec_histories(missing, contact)
            fundamentals.update(dated)
    panel = build_panel(market.close, market.volume, horizon,
                        fundamentals=fundamentals or None, news=news or None,
                        raw_close=market.raw_close,
                        low_memory=bool(use_incremental_cache))
    if use_incremental_cache:
        # Large float buffers freed by pandas remain mapped in the allocator.
        # Return those unused pages before the expensive independent model fits.
        from ithaca_quant.website_scan import release_unused_memory
        release_unused_memory()
    if panel.empty:
        raise ValueError('No point-in-time model features survived validation')
    asof = panel.date.max()
    ranking_panel = panel
    archive = configured_archive_path(horizon=horizon)
    production_diagnostics = None
    if archive is not None:
        if not archive.is_file():
            raise ValueError('Configured private archive is absent; refusing a silent fallback')
        bundle = load_private_production_archive(archive)
        prod = production_panel_from_archive(
            panel, archive=bundle, horizon=horizon, asof=asof)
        ranking_panel, production_diagnostics = prod.panel, prod.diagnostics
    if progress is not None:
        progress('modeling', 0, 1, 'Training original three-model tournament; no sampling shortcuts beyond original settings')
    rank = forecast_asof(ranking_panel, asof, fast=fast,
                         boom_return=boom_pct / 100, enhanced=False,
                         competitive_agents=True)
    rank['training_data_mode'] = (production_diagnostics['production_training_mode']
                                  if production_diagnostics is not None
                                  else 'YAHOO_SURVIVOR_UNIVERSE_UNVERIFIED')
    rank['training_archive_sha256'] = (production_diagnostics['historical_sha256']
                                      if production_diagnostics is not None else '')
    # Never publish a partial model list or an empty result.
    if rank.empty:
        raise ValueError('No ranked tickers after the forecast tournament')
    if progress is not None:
        progress('publishing', 0, 1, 'Validating and atomically publishing complete results')
    path = write_snapshot(output, config=scan_config(scan_size, shortlist, years, horizon,
                                                      boom_pct, fast), market=market,
                          selected=selected, all_screened=all_screened, rank=rank,
                          listings=directory.listings, scanned=len(symbols),
                          downloaded=downloaded_count,
                          excluded=excluded_count,
                          pipeline_note='Same production build_panel and forecast_asof; '
                                        'offloaded from Streamlit. Current listings only; '
                                        'delisted stocks are not fully covered.')
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scan-size', default='1500', choices=['500', '1500', '3000', 'ALL available'])
    parser.add_argument('--shortlist', type=int, default=200, choices=[50, 100, 200, 300, 400, 600])
    parser.add_argument('--years', type=int, default=5, choices=[3, 4, 5, 6, 7, 8])
    parser.add_argument('--horizon', type=int, default=20, choices=[10, 20, 40])
    parser.add_argument('--boom-pct', type=int, default=20, choices=[10, 15, 20, 30])
    parser.add_argument('--fast', action='store_true', default=False)
    parser.add_argument('--output', type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()
    path = build_snapshot(scan_size=args.scan_size, shortlist=args.shortlist,
                          years=args.years, horizon=args.horizon,
                          boom_pct=args.boom_pct, fast=args.fast, output=args.output)
    print('Published complete universe snapshot:', path)


if __name__ == '__main__':
    main()
