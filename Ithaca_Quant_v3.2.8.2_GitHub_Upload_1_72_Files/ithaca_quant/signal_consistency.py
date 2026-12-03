"""Single published decision source for the leaderboard and individual search.

The full-market dashboard publishes the *actual displayed* entry/exit labels,
reasons and underlying forecast. The quick explorer reuses that same decision
only for an identical as-of day, forecast horizon, research mode and settings.
A missing/mismatched snapshot is never silently misrepresented as an identical
universe decision. This module does not produce trading recommendations.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import math
from typing import Any

import numpy as np
import pandas as pd

from .market_cache import load_snapshot, save_snapshot

KIND = "canonical_live_research_signals_v1"
MAX_AGE_HOURS = 120  # handles long market weekends; same completed-session date still required
REQUIRED_REVIEW = ("signal_label", "exit_label", "color", "exit_color", "reason", "exit_reason")


def _clean(value: Any):
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else None
    if pd.isna(value):
        return None
    return str(value) if not isinstance(value, str) else value


def _key(mode: str, horizon: int, fast: bool, risk_pct: float,
         boom_return: float = 0.20) -> str:
    return (f"canonical_entry_exit_v1:{mode}:{int(horizon)}:"
            f"{'fast' if fast else 'full'}:{float(risk_pct):.4f}:{float(boom_return):.4f}")


def publish_universe_decisions(reviewed: pd.DataFrame, signals: pd.DataFrame, *,
                               asof, horizon: int, mode: str, fast: bool,
                               risk_pct: float, path=None,
                               boom_return: float = 0.20) -> int:
    """Publish exactly the labels shown in the leaderboard (one database write).

    Data quality is fail-closed: absent reviews, duplicate ticker IDs and empty
    reasons cannot be published as authoritative entry/exit results.
    """
    if reviewed.empty:
        return 0
    if not {"ticker", *REQUIRED_REVIEW}.issubset(reviewed.columns):
        raise ValueError("Missing reviewed-entry or reviewed-exit fields")
    if signals is None or signals.empty or "ticker" not in signals:
        raise ValueError("Missing underlying full-market signal data")
    tickers = reviewed.ticker.astype(str).str.upper()
    if tickers.duplicated().any() or signals.ticker.astype(str).str.upper().duplicated().any():
        raise ValueError("Duplicate securities cannot be published")
    signal_map = {str(r["ticker"]).upper(): r for r in signals.to_dict("records")}
    records = {}
    for row in reviewed.to_dict("records"):
        ticker = str(row["ticker"]).upper()
        sig = signal_map.get(ticker)
        if not sig or any(not str(row.get(field) or "").strip() for field in REQUIRED_REVIEW):
            continue
        records[ticker] = {"rank": _clean(row), "signal": _clean(sig),
                           "review": _clean({k: row[k] for k in row if
                                  k in REQUIRED_REVIEW or k in (
                                      "news_52w_context", "position_52w", "low_52w",
                                      "high_52w", "week_52_status", "acquisition_check",
                                      "entry_priority_score", "exit_level", "exit_distance_pct")})}
    if not records:
        return 0
    asof = pd.Timestamp(asof).date().isoformat()
    # Every saved forecast must be for the same completed daily session.
    records = {ticker: value for ticker, value in records.items()
               if pd.Timestamp(value["rank"].get("date")).date().isoformat() == asof}
    if not records:
        return 0
    save_snapshot(_key(mode, horizon, fast, risk_pct, boom_return), KIND,
                  {"schema": 1, "asof": asof, "horizon": int(horizon),
                   "mode": mode, "fast": bool(fast), "risk_pct": float(risk_pct),
                   "boom_return": float(boom_return),
                   "records": records}, path=path)
    return len(records)


def read_universe_decision(ticker: str, *, asof, horizon: int, mode: str,
                           fast: bool, risk_pct: float, path=None, now=None,
                           expected_close: float | None = None,
                           boom_return: float = 0.20):
    """Return a matching published decision, or None (never a mismatched one)."""
    match = load_snapshot(_key(mode, horizon, fast, risk_pct, boom_return), KIND, path=path)
    if match is None:
        return None
    payload, written = match
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Current time must be timezone-aware")
    age_hours = (now - written).total_seconds() / 3600
    if not (0 <= age_hours <= MAX_AGE_HOURS):
        return None
    expected_day = pd.Timestamp(asof).date().isoformat()
    if (payload.get("schema") != 1 or payload.get("asof") != expected_day or
        payload.get("horizon") != int(horizon) or payload.get("mode") != mode or
        payload.get("fast") != bool(fast) or
        payload.get("risk_pct") != float(risk_pct) or
        payload.get("boom_return") != float(boom_return)):
        return None
    row = payload.get("records", {}).get(str(ticker).strip().upper())
    if not row or not all(row.get("review", {}).get(field) for field in REQUIRED_REVIEW):
        return None
    if expected_close is not None:
        published_close = row.get("rank", {}).get("close")
        try:
            observed, recorded = float(expected_close), float(published_close)
            if (not math.isfinite(observed) or not math.isfinite(recorded) or
                observed <= 0 or recorded <= 0 or
                abs(recorded / observed - 1) > 0.01):
                return None  # split adjustments, inconsistent provider versions
        except (ValueError, TypeError):
            return None
    return {**row, "asof": expected_day, "published_utc": written.isoformat(),
            "source": "published_full_market_leaderboard"}
