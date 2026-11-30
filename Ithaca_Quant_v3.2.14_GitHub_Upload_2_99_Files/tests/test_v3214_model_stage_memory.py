"""Original tournament decisions preserved despite disposing unused fit phases."""
import numpy as np
import pandas as pd
from ithaca_quant.data import demo_market_data
from ithaca_quant.features import build_panel
from ithaca_quant.model_tournament import run_model_tournament
from ithaca_quant.model import training_snapshot


def test_six_year_predicate_matches_original_mature_training_rows():
    market=demo_market_data([f'T{i:02d}' for i in range(8)],sessions=500,seed=51)
    panel=build_panel(market.close,market.volume,horizon=20,low_memory=True)
    asof=pd.Timestamp(panel.date.max())
    left=asof-pd.DateOffset(years=6)
    mature=((panel.date>=left) & (panel.date<asof) &
            (panel.label_end<asof) & panel.target.notna())
    pd.testing.assert_frame_equal(panel.loc[mature],training_snapshot(panel,asof,window_years=6),check_exact=True)


def test_tournament_retain_three_agent_golden_predictions():
    """Reference values are v3.2.13's unchanged algorithms on a fixed fixture."""
    market=demo_market_data(['AAA','BBB','CCC','DDD','EEE','FFF','GGG','HHH'],
                            sessions=1190,seed=31)
    panel=build_panel(market.close,market.volume,horizon=20,low_memory=True)
    result=run_model_tournament(panel,panel.date.max(),horizon=20,fast=True)
    expected={
        'agent_ridge_forecast':[-.006002063464069934,-.01104285252106384,-.01322433339044422,-.0017585227291184499,-.004605576311072401,-.008639958259699954,-.017644068920776062,-.00800688222817388],
        'agent_gradient_boosting_forecast':[.02584841001627642,-.002558399299962056,.007774171371753699,.010922216685980493,.01097709314340172,-.012660158101613753,.010287789843730119,-.01649014595889054],
        'agent_random_forest_forecast':[.024659325131439033,.018876873018690753,.0006369371566278962,.022615907127752646,.01563780471901484,-.004682273337862165,.018336188610177506,-.01032561831951881],
    }
    assert result.predictions.ticker.tolist()==['AAA','BBB','CCC','DDD','EEE','FFF','GGG','HHH']
    for name, values in expected.items():
        np.testing.assert_allclose(result.predictions[name].to_numpy(float),values,rtol=1e-9,atol=1e-12)
    assert result.qualified_tickers==0
    assert not result.predictions.agent_picked_on_historical_evidence.any()
    assert result.audit.selected_champion.tolist()==['Ridge','Ridge','Ridge','Gradient Boosting','Ridge','Ridge','Ridge','Ridge']
