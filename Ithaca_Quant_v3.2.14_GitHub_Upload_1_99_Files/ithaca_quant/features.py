"""Point-in-time technical indicators and future labels.

All predictors use prices observed at/before the signal date. Targets use
forward data solely for supervised training and historical evaluation.
"""
import numpy as np
import pandas as pd

from .config import BENCHMARK

FUNDAMENTAL_FEATURES = ["sec_revenue_yoy", "sec_net_margin", "sec_filing_age", "sec_available", "sec_eps_yoy", "sec_revenue_accel"]
REGIME_FEATURES = ["market_regime_trend", "market_regime_stress"]
NEWS_FEATURES = ["news_sentiment_7d", "news_count_7d", "news_available",
                 "news_earnings_7d", "news_guidance_7d", "news_analysts_7d",
                 "news_regulatory_7d", "news_macro_7d"]

# v2.1 candidate evidence group. These are point-in-time price/liquidity and
# same-day cross-sectional features. They enter the forecast ONLY if they
# improve a chronological, embargoed holdout (see model.choose_evidence_features).
EXTENDED_FEATURES = [
    "mom_1", "mom_252_skip", "high_252_gap", "low_252_gap", "range_252", "has_252_range",
    "rel_5", "mom_5_accel", "rel_5_accel", "beta_60", "idio_vol_60",
    "max_ret_20", "skew_60", "log_dollar_vol_20",
    "cs_rank_mom_20", "cs_rank_mom_60", "cs_rank_vol_20", "cs_rank_rel_60",
    "cs_rank_drawdown_60", "cs_rank_volume_ratio",
]
# Neutral values used when a long look-back is not yet available.
_EXTENDED_NEUTRAL = {"mom_1": 0.0, "mom_252_skip": 0.0, "high_252_gap": 0.0, "low_252_gap": 0.0, "range_252": 0.5, "has_252_range": 0.0,
                     "rel_5": 0.0, "mom_5_accel": 0.0, "rel_5_accel": 0.0, "beta_60": 1.0,
                     "idio_vol_60": 0.0, "max_ret_20": 0.0, "skew_60": 0.0,
                     "log_dollar_vol_20": 0.0}

FEATURES = [
    "mom_5", "mom_20", "mom_60", "rel_20", "rel_60", "vol_20", "vol_60",
    "ma_gap_20", "ma_gap_60", "drawdown_60", "volume_ratio",
    "market_mom_20", "market_vol_20",
]


def build_panel(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 20,
                fundamentals: dict | None = None, news: dict | None = None,
                earnings: dict | None = None, insider: dict | None = None,
                raw_close: pd.DataFrame | None = None, *,
                low_memory: bool = False) -> pd.DataFrame:
    if BENCHMARK not in close.columns:
        raise ValueError("SPY benchmark missing.")
    if horizon < 1:
        raise ValueError("Forecast horizon must be positive.")
    benchmark = close[BENCHMARK]
    bm5 = benchmark.pct_change(5, fill_method=None)
    bm5_prev = benchmark.shift(5) / benchmark.shift(10) - 1
    bm20 = benchmark.pct_change(20, fill_method=None)
    bm60 = benchmark.pct_change(60, fill_method=None)
    bmvol = benchmark.pct_change(fill_method=None).rolling(20).std() * np.sqrt(252)
    bmforward = benchmark.shift(-horizon) / benchmark - 1
    ending = pd.Series(close.index, index=close.index).shift(-horizon)
    # The SPY return/variance series is identical for every security. Previously
    # it was recalculated once PER stock (hundreds of repeated rolling passes).
    rb = benchmark.pct_change(fill_method=None)
    var60 = rb.rolling(60, min_periods=40).var()
    # The website's large scans use column buffers so a 600-stock panel does
    # not reside TWICE in memory (600 frames + the concatenated DataFrame).
    # Same float64 values, ticker ordering, feature formulas and filtering.
    frames = [] if not low_memory else None
    buffers = None
    stock_symbols = close.columns.drop(BENCHMARK)
    rows_per_symbol = len(close.index)
    total_rows = rows_per_symbol * len(stock_symbols)
    for symbol_position, symbol in enumerate(stock_symbols):
        p = close[symbol]
        # Archive mode supplies contemporaneous, unadjusted trading prices.
        # Use these ONLY for dollar liquidity and penny-stock eligibility;
        # adjusted closes remain necessary for corporate-action total returns.
        real_px = (raw_close[symbol].reindex(p.index)
                   if raw_close is not None and symbol in raw_close else p)
        r = p.pct_change(fill_method=None)
        v = volume[symbol] if symbol in volume else pd.Series(np.nan, index=p.index)
        top60 = p.rolling(60).max()
        features = pd.DataFrame({
            "date": close.index,
            "ticker": symbol,
            "close": p,
            "raw_close": real_px,
            "mom_5": p.pct_change(5, fill_method=None),
            "mom_20": p.pct_change(20, fill_method=None),
            "mom_60": p.pct_change(60, fill_method=None),
            "rel_20": p.pct_change(20, fill_method=None) - bm20,
            "rel_60": p.pct_change(60, fill_method=None) - bm60,
            "vol_20": r.rolling(20).std() * np.sqrt(252),
            "vol_60": r.rolling(60).std() * np.sqrt(252),
            "ma_gap_20": p / p.rolling(20).mean() - 1,
            "ma_gap_60": p / p.rolling(60).mean() - 1,
            "drawdown_60": p / top60 - 1,
            "volume_ratio": v / v.rolling(20).mean().replace(0, np.nan) - 1,
            "market_mom_20": bm20,
            "market_vol_20": bmvol,
            "market_regime_trend": pd.Series(np.where(bm20 > .04, 1.0,
                                                        np.where(bm20 < -.04, -1.0, 0.0)), index=bm20.index),
            "market_regime_stress": (bmvol >= .30).astype(float),
            "forward_return": p.shift(-horizon) / p - 1,
            "benchmark_forward": bmforward,
            "label_end": ending,
        }, index=close.index)
        features["target"] = features["forward_return"] - features["benchmark_forward"]
        # --- v2.1 extended point-in-time features (use data at/before the row date) ---
        cov60 = r.rolling(60, min_periods=40).cov(rb)
        beta60 = (cov60 / var60.replace(0, np.nan)).clip(-3, 5)
        total_var = r.rolling(60, min_periods=40).var()
        resid_var = (total_var - beta60.pow(2) * var60).clip(lower=0)
        recent5 = p.pct_change(5, fill_method=None)
        previous5 = p.shift(5) / p.shift(10) - 1
        low52 = p.rolling(252, min_periods=200).min()
        high52 = p.rolling(252, min_periods=200).max()
        features["rel_5"] = recent5 - bm5
        features["mom_5_accel"] = recent5 - previous5
        features["rel_5_accel"] = (recent5 - bm5) - (previous5 - bm5_prev)
        features["low_252_gap"] = p / low52 - 1
        features["has_252_range"] = high52.notna().astype(float)
        features["range_252"] = ((p - low52) / (high52 - low52).replace(0, np.nan)).clip(0, 1)
        features["mom_1"] = r
        features["mom_252_skip"] = p.shift(21) / p.shift(252) - 1
        features["high_252_gap"] = p / p.rolling(252, min_periods=120).max() - 1
        features["beta_60"] = beta60
        features["idio_vol_60"] = np.sqrt(resid_var) * np.sqrt(252)
        features["max_ret_20"] = r.rolling(20, min_periods=15).max()
        features["skew_60"] = r.rolling(60, min_periods=40).skew().clip(-5, 5)
        dollar = (real_px * v).rolling(20, min_periods=15).mean()
        features["log_dollar_vol_20"] = np.log1p(dollar.where(dollar > 0))
        if fundamentals is not None:
            from .fundamentals import filing_features
            snapshot = fundamentals.get(symbol)
            extras = filing_features(snapshot if snapshot is not None else pd.DataFrame(), close.index)
            for column in FUNDAMENTAL_FEATURES:
                features[column] = extras[column].to_numpy(dtype=float)
        if news is not None:
            from .news_archive import archived_features
            sample = news.get(symbol)
            extras = archived_features(symbol, close.index, headlines=sample)
            for column in NEWS_FEATURES:
                features[column] = extras[column].to_numpy(dtype=float)
        if earnings is not None:
            from .earnings_expectations import expectations_features, EARNINGS_FEATURES
            extras = expectations_features(symbol, earnings.get(symbol), close.index)
            for column in EARNINGS_FEATURES:
                features[column] = extras[column].to_numpy(dtype=float)
        if insider is not None:
            from .insider_archive import archived_form4_features, INSIDER_FEATURES
            extras=archived_form4_features(insider.get(symbol),close.index)
            for column in INSIDER_FEATURES:
                features[column]=extras[column].to_numpy(dtype=float)
        if low_memory:
            if buffers is None:
                buffers = {col: np.empty(total_rows, dtype=features[col].dtype)
                           for col in features.columns}
            left = symbol_position * rows_per_symbol
            right = left + rows_per_symbol
            for col, values in buffers.items():
                values[left:right] = features[col].to_numpy(copy=False)
        else:
            frames.append(features)
    if low_memory:
        if buffers is None:
            return pd.DataFrame()
        panel = pd.DataFrame(buffers, copy=False)
        del buffers
    else:
        panel = pd.concat(frames, ignore_index=True)
    # Same-day cross-sectional ranks (only information available on that date).
    by_date = panel.groupby("date")
    breadth = by_date["ticker"].transform("size")
    for source, name in (("mom_20", "cs_rank_mom_20"), ("mom_60", "cs_rank_mom_60"),
                         ("vol_20", "cs_rank_vol_20"), ("rel_60", "cs_rank_rel_60"),
                         ("drawdown_60", "cs_rank_drawdown_60"),
                         ("volume_ratio", "cs_rank_volume_ratio")):
        ranked = by_date[source].rank(pct=True)
        # Ranks are meaningless for a tiny same-day universe.
        panel[name] = ranked.where(breadth >= 5).fillna(0.5)
    for name, neutral in _EXTENDED_NEUTRAL.items():
        panel[name] = panel[name].replace([np.inf, -np.inf], np.nan).fillna(neutral)
    # A missing future label is intentional: latest dates must remain rankable.
    valid = panel[FEATURES].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    if low_memory:
        # The final validity mask must still copy kept rows. Give the Linux
        # allocator a chance to release the earlier rolling/ranking scratch
        # buffers BEFORE allocating that copy (no numerical transformations).
        import gc as _gc
        import sys as _sys
        _gc.collect()
        if _sys.platform == 'linux':
            try:
                import ctypes as _ctypes
                _ctypes.CDLL('libc.so.6').malloc_trim(0)
            except (OSError, AttributeError):
                pass
    # Assign a RangeIndex in place. reset_index(drop=True) needlessly copies
    # every float column again during memory-intensive universe scans.
    panel = panel.loc[valid & (panel["close"] > 0)]
    panel.index = pd.RangeIndex(len(panel))
    return panel
