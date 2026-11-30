"""Speed-only regressions: equivalence to the original non-batched calculations.

These tests pin observable model inputs, candidates and recorded headline rows.
They intentionally do not shorten training, change filters, or change AI scores.
"""
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd

from ithaca_quant.data import demo_market_data
from ithaca_quant.features import build_panel
from ithaca_quant.news_archive import archive_headlines, recorded_headlines, recorded_headlines_many
from ithaca_quant.universe import screen_candidates


def test_precomputed_screen_returns_exact_original_shortlists():
    market = demo_market_data([f"S{i:03d}" for i in range(120)], sessions=320)
    # Missing trading activity must stay unrankable; don't repair it here.
    market.volume.loc[market.volume.index[-1], "S004"] = np.nan
    market.close.loc[market.close.index[-1], "S003"] = np.nan
    prices = market.close.copy()
    quotes = market.close.copy()
    all_ranked = screen_candidates(prices, market.volume, limit=None, raw_close=quotes)
    for limit in (10, 25, 60, 120):
        baseline = screen_candidates(prices, market.volume, limit=limit, raw_close=quotes)
        optimized = screen_candidates(prices, market.volume, limit=limit,
                                      raw_close=quotes, precomputed=all_ranked)
        pd.testing.assert_frame_equal(optimized, baseline, check_exact=True)
    assert "S004" not in all_ranked.ticker.values


def test_spy_rolling_reference_unchanged_for_each_ticker():
    data = demo_market_data(["AAA", "BBB", "CCC", "DDD", "EEE"], sessions=340)
    result = build_panel(data.close, data.volume, horizon=20)
    spy = data.close["SPY"]
    market_ret = spy.pct_change(fill_method=None)
    for ticker in ("AAA", "CCC", "EEE"):
        actual = result.loc[result.ticker.eq(ticker)].set_index("date")
        dates = actual.index
        daily = data.close[ticker].pct_change(fill_method=None)
        var60 = market_ret.rolling(60, min_periods=40).var()
        expected_beta = (daily.rolling(60, min_periods=40).cov(market_ret) /
                         var60.replace(0, np.nan)).clip(-3, 5)
        expected_idio = np.sqrt((daily.rolling(60, min_periods=40).var() -
                        expected_beta.pow(2) * var60).clip(lower=0)) * np.sqrt(252)
        np.testing.assert_allclose(actual["beta_60"], expected_beta.reindex(dates), atol=1e-12, rtol=0)
        np.testing.assert_allclose(actual["idio_vol_60"], expected_idio.reindex(dates), atol=1e-12, rtol=0)


def test_bulk_headline_lookup_is_record_for_record_equivalent(tmp_path):
    database = tmp_path / "headlines.sqlite3"
    observed = datetime(2026, 11, 29, tzinfo=timezone.utc)
    for ticker in ("AAPL", "NVDA", "AMD"):
        headlines = [{"title": ticker + " quarterly earnings",
                      "url": "https://example.org/filing",
                      "published_utc": datetime(2026, 11, 28, tzinfo=timezone.utc),
                      "sentiment": 0.6,
                      "relevance": "matched ticker/company"}]
        archive_headlines(ticker, {"headlines": headlines}, path=database, now=observed)
    symbols = ["AAPL", "NVDA", "MISSING", "AMD"]
    batch = recorded_headlines_many(symbols, path=database)
    for symbol in symbols:
        reference = recorded_headlines(symbol, path=database)
        if reference.empty:
            assert symbol not in batch
        else:
            pd.testing.assert_frame_equal(batch[symbol], reference, check_exact=True)
