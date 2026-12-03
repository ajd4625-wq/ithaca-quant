"""Verify early-entry explanations and click-to-inspect without retraining."""
import math
from pathlib import Path
import numpy as np
import pandas as pd

from ithaca_quant.entry_explain import early_entry_checklist, leaderboard_selection
from ithaca_quant.signals import plan_signals


def _row(**kwargs):
    row = dict(ticker='NVDA', close=160., forecast_excess=.07, vol_20=.45,
               ma_gap_20=.01, ma_gap_60=-.01, rel_20=-.01,
               has_252_range=1, range_252=.35, mom_5=.035,
               mom_5_accel=.032, rel_5=.025, mom_20=.02,
               volume_ratio=.25)
    row.update(kwargs)
    return row


def _signal(row, horizon=20):
    return plan_signals(pd.DataFrame([row]), horizon=horizon).iloc[0].to_dict()


def test_checklist_matches_the_real_entry_function_for_passing_case():
    row = _row()
    sig = _signal(row)
    checklist = early_entry_checklist(row, sig, horizon=20)
    assert sig['early_trend_watch']
    assert sig['entry_watch'] == 'EARLY ENTRY WATCH'
    assert checklist['technical_early_turn']
    assert len(checklist['technical']) == 12
    assert not checklist['confirmed_early_entry']
    assert all(t['status'] == 'PASS' for t in checklist['technical'])


def test_checklist_reports_precisely_why_a_stock_fails():
    row = _row(range_252=.85, mom_5_accel=.01)
    sig = _signal(row)
    result = early_entry_checklist(row, sig, horizon=20)
    assert result['technical_early_turn'] is False
    assert '52-week range location' in result['failed']
    assert '5-session acceleration' in result['failed']
    assert sig['early_trend_watch'] == result['technical_early_turn']


def test_news_and_publication_do_not_change_the_technical_predicate():
    row = _row()
    sig = _signal(row)
    approved = dict(color='GREEN', acquisition_check='No qualifying headline in checked feeds',
                    signal_label='🟢 EARLY ENTRY WATCH')
    blocked = dict(color='YELLOW', acquisition_check='Possible deal review',
                   signal_label='🟡 DEAL REVIEW')
    yes = early_entry_checklist(row, sig, horizon=20, review=approved,
                                leaderboard_confirmed=True)
    no = early_entry_checklist(row, sig, horizon=20, review=blocked,
                               leaderboard_confirmed=True)
    assert yes['confirmed_early_entry']
    assert not no['confirmed_early_entry']
    assert yes['technical'] == no['technical']


def test_missing_observation_is_not_misreported_as_passed():
    row = _row(mom_5_accel=np.nan)
    sig = _signal(row)
    checks = early_entry_checklist(row, sig, horizon=20)
    assert '5-session acceleration' in checks['missing']
    assert not checks['technical_early_turn']


def test_horizon_is_fixed_to_twenty_sessions():
    row = _row()
    sig = _signal(row, horizon=10)
    result = early_entry_checklist(row, sig, horizon=10)
    assert result['technical'][0]['status'] == 'FAIL'
    assert not result['technical_early_turn']


def test_checklist_matches_original_on_300_randomized_rows():
    rng = np.random.default_rng(1234)
    rows = []
    for idx in range(300):
        row = _row(
            ticker=f'R{idx}', forecast_excess=float(rng.uniform(-.08,.13)),
            vol_20=float(rng.uniform(.1,1.5)), has_252_range=int(rng.choice([0,1])),
            range_252=float(rng.uniform(.05,.95)),
            mom_5=float(rng.uniform(-.10,.20)),
            mom_5_accel=float(rng.uniform(-.04,.08)),
            rel_5=float(rng.uniform(-.08,.15)), mom_20=float(rng.uniform(-.16,.16)),
            ma_gap_20=float(rng.uniform(-.06,.06)),
            volume_ratio=float(rng.uniform(-.5,.5)))
        rows.append(row)
    plan = plan_signals(pd.DataFrame(rows), horizon=20).set_index('ticker')
    for row in rows:
        expected = bool(plan.loc[row['ticker'], 'early_trend_watch'])
        actual = early_entry_checklist(row, plan.loc[row['ticker']].to_dict(), horizon=20)
        assert actual['technical_early_turn'] == expected, row['ticker']


def test_leaderboard_click_maps_display_row_not_original_sort_order():
    display_order = ['AAPL','TSLA','NVDA']
    event = {'selection':{'rows':[2]}}
    assert leaderboard_selection(event, display_order) == 'NVDA'
    assert leaderboard_selection({'selection':{'rows':[3]}}, display_order) is None
    assert leaderboard_selection({'selection':{'rows':[]}}, display_order) is None
    assert leaderboard_selection({'selection':{'rows':[0,2]}}, display_order) is None


def test_click_to_inspect_uses_existing_models_and_keeps_leaderboard():
    root = Path(__file__).resolve().parents[1]
    app = (root/'app.py').read_text()
    panel = app[app.index('            _clicked = leaderboard_selection('):
                app.index('            flagged_exits = leaders.loc[')]
    assert "on_select='rerun', selection_mode='single-row'" in app
    assert 'with st.container(border=True)' in panel
    assert 'render_early_entry_checklist' in panel
    assert 'market.close[_inspected]' in panel
    assert 'checked.get(_inspected)' in panel
    for forbidden in ('cached_three_ai_single_stock(', 'cached_ranking(',
                      'download_market_data(', 'forecast_asof(', 'cached_screen('):
        assert forbidden not in panel
    assert 'with leaderboard_tab:' in app
    assert 'with search_tab:' in app


def test_original_universe_models_unchanged_from_rollback_base():
    original = Path('/mnt/data/ithaca_v328_unified_work')
    new = Path(__file__).resolve().parents[1]
    for relative in ('ithaca_quant/model.py','ithaca_quant/model_tournament.py',
                     'ithaca_quant/features.py','ithaca_quant/universe.py',
                     'ithaca_quant/single_stock_forecast.py',
                     'ithaca_quant/leaderboard_review.py','ithaca_quant/signals.py'):
        assert (original/relative).read_bytes() == (new/relative).read_bytes()
