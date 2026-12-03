"""Exact, non-predictive explanation of the existing 20-session Early Entry screen.

The checklist mirrors ``signals.plan_signals``. It NEVER generates a new
entry/exit label or alters the existing stock forecasts. Missing information is
reported as missing rather than counting as a passed condition.
"""
from __future__ import annotations

import math
from typing import Any, Mapping


def _number(record: Mapping[str, Any] | None, key: str) -> float | None:
    try:
        value = float((record or {}).get(key))
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) else None


def early_entry_checklist(row: Mapping[str, Any], signal: Mapping[str, Any] | None,
                          *, horizon: int, review: Mapping[str, Any] | None = None,
                          leaderboard_confirmed: bool = False) -> dict:
    """Explain the precise existing tests; separate technical setup from review.

    Returns two independent lists: ``technical`` (the exact predicate in
    ``plan_signals.early_turn``) and ``review`` (additional confidence/override
    information, NOT additional ingredients of that predicate). The official
    badge always comes from the existing reviewed leaderboard, never here.
    """
    signal = signal or {}
    technical: list[dict] = []
    context: list[dict] = []

    def add(name: str, status: str, observed: str, rule: str, *, section='technical'):
        item = {'condition': name, 'status': status, 'observed': observed, 'requirement': rule}
        (technical if section == 'technical' else context).append(item)

    add('Forecast horizon', 'PASS' if int(horizon) == 20 else 'FAIL',
        f'{int(horizon)} trading sessions', 'Exactly 20 trading sessions')

    def numeric(name: str, key: str, label: str, predicate,
                source: Mapping[str, Any] | None = None):
        value = _number(source if source is not None else signal, key)
        if value is None:
            add(name, 'UNAVAILABLE', 'No verified observation', label)
        else:
            add(name, 'PASS' if predicate(value) else 'FAIL', f'{value:+.2%}', label)

    # The three-model forecast must be assessed separately from indicators.
    numeric('Favorable model outlook', 'forecast_excess', 'SPY-relative forecast > +3%',
            lambda v: v > 0.03, row)
    observed = _number(signal, 'has_252_range')
    add('52-week history available',
        'UNAVAILABLE' if observed is None else ('PASS' if observed == 1 else 'FAIL'),
        'Unknown' if observed is None else ('Available' if observed == 1 else 'Unavailable'),
        '252-session range feature available')
    numeric('52-week range location', 'range_252', 'Between 15% and 72% of annual range',
            lambda v: 0.15 <= v <= 0.72)
    numeric('Recent 5-session momentum', 'mom_5', 'Between +1% and +10%',
            lambda v: 0.01 <= v <= 0.10)
    numeric('5-session acceleration', 'mom_5_accel', 'At least +2 percentage points',
            lambda v: v >= 0.02)
    numeric('5-session SPY-relative momentum', 'rel_5', 'Above +1%',
            lambda v: v > 0.01)
    numeric('20-session momentum', 'mom_20', 'Between −7% and +10%',
            lambda v: -0.07 <= v <= 0.10)
    numeric('20-session moving-average gap', 'ma_gap_20', 'Between −1.8% and +3.5%',
            lambda v: -0.018 <= v <= 0.035)
    numeric('Relative volume activity', 'volume_ratio', 'Above −20%',
            lambda v: v > -0.20)
    numeric('Annualized historical volatility', 'vol_20', 'At most 125%',
            lambda v: v <= 1.25, row)

    exit_label = str(signal.get('exit_review') or '').strip().upper()
    add('No model exit-review trigger',
        'UNAVAILABLE' if not exit_label else ('FAIL' if exit_label == 'REVIEW EXIT' else 'PASS'),
        exit_label or 'Unknown', 'Must not be REVIEW EXIT')

    # Technical verdict requires *all* inputs, and is not an entry instruction.
    technical_ok = bool(technical) and all(item['status'] == 'PASS' for item in technical)
    recorded_early = signal.get('early_trend_watch')
    if recorded_early is not None:
        try:
            recorded_early = bool(recorded_early)
        except Exception:
            recorded_early = None
    if technical_ok and recorded_early is False:
        # Inconsistent inputs: fail closed, e.g. partially mismatched snapshots.
        technical_ok = False

    if review is None:
        add('News and acquisition review', 'UNAVAILABLE', 'Not published',
            'Complete dated headline review required for confirmed entry', section='review')
        add('Published leaderboard signal', 'UNAVAILABLE', 'No matching decision',
            'Same ticker, date, adjusted price and model settings', section='review')
        color = None
    else:
        acq = str(review.get('acquisition_check') or '')
        if not acq or 'not checked' in acq.lower() or 'unavailable' in acq.lower():
            add('News and acquisition review', 'UNAVAILABLE', acq or 'Not verified',
                'Dated news check required', section='review')
        elif 'possible deal' in acq.lower() or 'acquisition' in str(review.get('signal_label') or '').lower():
            add('News and acquisition review', 'FAIL', acq,
                'Possible acquisition requires separate review', section='review')
        else:
            add('News and acquisition review', 'PASS', acq,
                'No flagged event in checked feeds (not exhaustive)', section='review')
        add('Published leaderboard signal', 'PASS' if leaderboard_confirmed else 'UNAVAILABLE',
            'Matching published decision' if leaderboard_confirmed else 'Standalone/unmatched',
            'Same ticker, date, adjusted price and model settings', section='review')
        color = str(review.get('color') or '').upper()
        if leaderboard_confirmed:
            add('Final reviewed entry color', 'PASS' if color == 'GREEN' else 'FAIL',
                color or 'Unknown', 'GREEN after news and exit safeguards', section='review')

    return {'technical': technical, 'review': context,
            'technical_early_turn': technical_ok,
            'recorded_early_turn': recorded_early,
            'confirmed_early_entry': bool(technical_ok and recorded_early is True
                                          and leaderboard_confirmed and color == 'GREEN'),
            'failed': [item['condition'] for item in technical if item['status'] == 'FAIL'],
            'missing': [item['condition'] for item in technical if item['status'] == 'UNAVAILABLE']}


def leaderboard_selection(event: Any, tickers: list[str]) -> str | None:
    """Map Streamlit's selected *displayed* table row to the matching ticker."""
    try:
        selection = event.get('selection') if isinstance(event, dict) else getattr(event, 'selection')
        rows = selection.get('rows', []) if isinstance(selection, dict) else getattr(selection, 'rows', [])
        if len(rows) != 1:
            return None
        index = int(rows[0])
        return str(tickers[index]).strip().upper() if 0 <= index < len(tickers) else None
    except (AttributeError, ValueError, TypeError, IndexError):
        return None
