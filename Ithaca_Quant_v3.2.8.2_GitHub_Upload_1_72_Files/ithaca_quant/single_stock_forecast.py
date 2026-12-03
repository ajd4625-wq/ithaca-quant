"""Safe standalone 3-model research without weakening leaderboard auditing.

A single ticker may lack the minimum number of *separate* embargoed historical
selection/audit observations required by the full-market tournament. When that
specific resource/evidence limitation occurs, retain the pre-existing ensemble
as the production forecast and separately show Ridge, Gradient Boosting and
Random Forest research-only estimates trained on mature historical labels.

No unvalidated challenger can replace the incumbent. No entry light is computed
here; both application views use the same plan_signals/evaluate_candidate code.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .model import forecast_asof, training_snapshot
from .model_tournament import AGENT_MODELS, _feature_families, _fit_agents, _predictions


def forecast_single_stock_three_models(panel: pd.DataFrame, asof: pd.Timestamp, *,
                                       fast: bool, boom_return: float) -> pd.DataFrame:
    """Return an intact audited tournament, or cautious three-model diagnostics.

    Only a known 'insufficient training observations' failure in the existing
    tournament activates the fallback. Other model/data failures surface to
    the caller rather than being silently replaced.
    """
    tournament_missing = False
    try:
        result = forecast_asof(panel, asof, fast=fast, boom_return=boom_return,
                               enhanced=False, competitive_agents=True)
    except ValueError as exc:
        if "Insufficient mature observations for independent model training" not in str(exc):
            raise
        tournament_missing = True
        result = forecast_asof(panel, asof, fast=fast, boom_return=boom_return,
                               enhanced=False, competitive_agents=False)
        result["agent_winner"] = "Existing ensemble (no audited challenger)"
        result["agent_edge_status"] = (
            "Insufficient independent historical tournament training blocks; "
            "incumbent retained; three alternatives are research-only")
        result["agent_picked_on_historical_evidence"] = False
        result["tournament_diagnostic"] = (
            "No complete embargoed tournament due to insufficient single-stock observations")

    cols = ["agent_" + name.lower().replace(" ", "_") + "_forecast"
            for name in AGENT_MODELS]
    if all(c in result.columns and pd.to_numeric(result[c], errors="coerce").notna().all()
           for c in cols):
        return result

    # The full historical tournament has already refused or withheld model
    # predictions. Train the three alternatives only for diagnostic display.
    # This training set includes ONLY labels matured by the forecast as-of day.
    mature = training_snapshot(panel, asof, window_years=4)
    for col in cols:
        if col not in result:
            result[col] = np.nan
    if len(mature) < 350 or mature["date"].nunique() < 100:
        if tournament_missing:
            result["agent_edge_status"] = "Insufficient matured history for three-model research"
        return result

    features = _feature_families(mature)
    current = panel.loc[panel["date"] == asof].copy()
    if current.empty:
        raise ValueError("Missing as-of features for standalone three-model diagnostics")
    fitted = _fit_agents(mature, features, fast=fast)
    guesses = _predictions(fitted, current, features)
    for name, col in zip(AGENT_MODELS, cols):
        by_ticker = dict(zip(current["ticker"].astype(str), guesses[name].to_numpy(float)))
        result[col] = result["ticker"].astype(str).map(by_ticker)
    spread = guesses.max(axis=1) - guesses.min(axis=1)
    spread_by_ticker = dict(zip(current["ticker"].astype(str), spread.to_numpy(float)))
    result["agent_vote_spread"] = result["ticker"].astype(str).map(spread_by_ticker)

    # Preserve every incumbent forecast and never promote these three raw
    # estimates to an entry signal without the separate historical audit.
    if tournament_missing:
        result["agent_picked_on_historical_evidence"] = False
        result["selected_model"] = "Existing ensemble"
    # If an audited tournament returned a baseline and no 3-way diagnostics,
    # do not overwrite its winner/status; these are research-only projections.
    return result
