"""Entry and exit colors must be identical in search and universe views."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import pandas as pd
import pytest

from ithaca_quant.signal_consistency import publish_universe_decisions, read_universe_decision


def _frames():
    reviewed = pd.DataFrame([{
        "ticker": "NVDA", "date": "2026-11-23", "close": 160.,
        "forecast_excess": 0.08, "prob_boom": .23, "prob_gain": .6,
        "vol_20": .44, "signal_label": "🟡 DEAL REVIEW", "color": "YELLOW",
        "reason": "Acquisition event requires review", "exit_label": "🟢 MONITOR",
        "exit_color": "GREEN", "exit_reason": "No review trigger",
        "news_52w_context": "Checked", "entry_priority_score": 12.0,
    }])
    signals = pd.DataFrame([{
        "ticker": "NVDA", "entry_watch": "ENTRY WATCH", "exit_review": "MONITOR",
        "review_level": 140., "max_starter_weight_pct": 2.4,
    }])
    return reviewed, signals


def test_published_leaderboard_labels_are_identical_for_individual_search(tmp_path):
    frame, signals = _frames()
    database = tmp_path / "signal.sqlite3"
    n = publish_universe_decisions(frame, signals, asof="2026-11-23", horizon=20,
                                   mode="Yahoo Finance", fast=True, risk_pct=1., path=database)
    assert n == 1
    actual = read_universe_decision("nvda", asof=pd.Timestamp("2026-11-23"), horizon=20,
                                    mode="Yahoo Finance", fast=True, risk_pct=1., path=database)
    assert actual["review"]["signal_label"] == frame.iloc[0].signal_label
    assert actual["review"]["exit_label"] == frame.iloc[0].exit_label
    assert actual["review"]["color"] == "YELLOW"
    assert actual["review"]["exit_color"] == "GREEN"
    assert actual["rank"]["forecast_excess"] == pytest.approx(.08)
    assert actual["signal"]["entry_watch"] == "ENTRY WATCH"


@pytest.mark.parametrize("changes", [
    {"asof": "2026-11-20"}, {"horizon": 10}, {"risk_pct": .5},
    {"fast": False}, {"mode": "Synthetic demo"},
    {"boom_return": 0.30},
    {"ticker": "AAPL"},
])
def test_mismatched_context_never_reuses_old_green_or_red(tmp_path, changes):
    frame, signals = _frames()
    database = tmp_path / "signal.sqlite3"
    publish_universe_decisions(frame, signals, asof="2026-11-23", horizon=20,
                               mode="Yahoo Finance", fast=True, risk_pct=1., path=database)
    request = dict(ticker="NVDA", asof="2026-11-23", horizon=20,
                   mode="Yahoo Finance", fast=True, risk_pct=1., path=database)
    request.update(changes)
    assert read_universe_decision(**request) is None


def test_expired_snapshot_is_rejected(tmp_path):
    frame, signals = _frames()
    path = tmp_path / "signal.sqlite3"
    publish_universe_decisions(frame, signals, asof="2026-11-23", horizon=20,
                               mode="Yahoo Finance", fast=True, risk_pct=1., path=path)
    future = datetime.now(timezone.utc) + timedelta(days=9)
    assert read_universe_decision("NVDA", asof="2026-11-23", horizon=20,
                                  mode="Yahoo Finance", fast=True, risk_pct=1.,
                                  path=path, now=future) is None


def test_duplicate_or_absent_reviews_not_falsely_published(tmp_path):
    frame, signals = _frames()
    path = tmp_path / "signal.sqlite3"
    with pytest.raises(ValueError, match="Duplicate"):
        publish_universe_decisions(pd.concat([frame, frame]), signals,
                                    asof="2026-11-23", horizon=20,
                                    mode="Yahoo Finance", fast=True, risk_pct=1., path=path)
    frame.loc[0, "exit_reason"] = ""
    assert publish_universe_decisions(frame, signals, asof="2026-11-23", horizon=20,
                                      mode="Yahoo Finance", fast=True, risk_pct=1., path=path) == 0


def test_streamlit_entry_exit_reads_one_universe_decision_and_same_horizon():
    app = (Path(__file__).resolve().parents[1] / "app.py").read_text()
    assert "daily_model_horizon = horizon" in app
    assert 'quick_review = shared_decision["review"]' in app
    assert 'model_row = pd.Series(shared_decision["rank"])' in app
    assert 'model_signal = pd.Series(shared_decision["signal"])' in app
    assert "publish_universe_decisions(leaders, signals" in app
    assert "chart_horizon == daily_model_horizon" in app


def test_adjusted_price_basis_mismatch_never_claims_synced_signal(tmp_path):
    frame, signals = _frames()
    path = tmp_path / "signal.sqlite3"
    publish_universe_decisions(frame, signals, asof="2026-11-23", horizon=20,
                               mode="Yahoo Finance", fast=True, risk_pct=1., path=path)
    args = dict(ticker="NVDA", asof="2026-11-23", horizon=20,
                mode="Yahoo Finance", fast=True, risk_pct=1., path=path)
    assert read_universe_decision(**args, expected_close=160.) is not None
    assert read_universe_decision(**args, expected_close=130.) is None
