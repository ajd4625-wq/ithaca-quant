"""Ensemble with a chronological label-availability boundary."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

from .config import MAX_AGENTS, improved_accuracy
from .features import (FEATURES, FUNDAMENTAL_FEATURES, NEWS_FEATURES, REGIME_FEATURES,
                       EXTENDED_FEATURES)
from .probability import annotate_probabilities
from .earnings_expectations import EARNINGS_FEATURES


@dataclass
class Ensemble:
    boosted: HistGradientBoostingRegressor
    forest: RandomForestRegressor
    feature_names: tuple[str, ...] = tuple(FEATURES)

    def predict(self, features: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        x = features[list(self.feature_names)].to_numpy(dtype=float)
        p1 = self.boosted.predict(x)
        p2 = self.forest.predict(x)
        # Regression models can extrapolate wildly; these are bounded model outputs.
        forecast = np.clip((p1 + p2) / 2, -0.5, 0.5)
        disagreement = abs(p1 - p2)
        return forecast, disagreement


def training_snapshot(panel: pd.DataFrame, asof: pd.Timestamp, window_years: int = 4) -> pd.DataFrame:
    """Only labels fully observed strictly before the prediction's as-of date."""
    left = pd.Timestamp(asof) - pd.DateOffset(years=window_years)
    train = panel.loc[
        (panel["date"] >= left) & (panel["date"] < asof) &
        (panel["label_end"] < asof) & panel["target"].notna()
    ]
    return train


def _sample_mature_training_rows(panel: pd.DataFrame, asof: pd.Timestamp,
                                 window_years: int = 4, max_rows: int = 120_000) -> pd.DataFrame:
    """The exact incumbent chronological training sample without a full-copy peak.

    Pandas .sample uses RandomState.choice on positions. Selecting positions
    before copying avoids duplicating hundreds of thousands of unused history
    rows. Original row order, random seed, labels, target and feature values
    remain unchanged. For short histories return the standard snapshot.
    """
    left = pd.Timestamp(asof) - pd.DateOffset(years=window_years)
    eligible = ((panel['date'] >= left) & (panel['date'] < asof) &
                (panel['label_end'] < asof) & panel['target'].notna())
    positions = np.flatnonzero(eligible.to_numpy())
    if len(positions) <= max_rows:
        return panel.iloc[positions].copy()
    draw = np.random.RandomState(42).choice(len(positions), size=max_rows,
                                              replace=False)
    return panel.iloc[positions[draw]].copy().sort_values('date')


MIN_SHRINKAGE = 0.15  # keeps the forecast ordering (a zero factor would tie every stock)


def robust_target(y: np.ndarray) -> np.ndarray:
    """Winsorize a training target at its own 0.5% / 99.5% quantiles.

    A fixed +/-80% clip barely touches 20-day excess returns, so a handful of
    takeover / crash events can dominate squared-error fits. Quantile
    winsorization is data-scaled (works for 1-day and 60-day horizons alike).
    """
    y = np.asarray(y, dtype=float)
    if not improved_accuracy() or len(y) < 200:
        return np.clip(y, -0.8, 0.8)
    low, high = np.nanquantile(y, [0.005, 0.995])
    return np.clip(y, max(low, -0.8), min(high, 0.8))


def shrinkage_factor(truth, predicted) -> float:
    """Out-of-sample slope of realized on predicted excess return, clipped to [0.15, 1].

    Tree ensembles fit to noisy returns are over-dispersed; predictions whose
    realized slope is below one should be scaled toward zero. Never amplifies.
    Multiplying by a positive constant leaves every ranking unchanged.
    """
    if not improved_accuracy():
        return 1.0
    truth = np.asarray(truth, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    ok = np.isfinite(truth) & np.isfinite(predicted)
    if ok.sum() < 50:
        return 1.0
    denominator = float(np.dot(predicted[ok], predicted[ok]))
    if denominator <= 1e-12:
        return 1.0
    slope = float(np.dot(predicted[ok], truth[ok]) / denominator)
    return float(np.clip(slope, MIN_SHRINKAGE, 1.0))


def _selection_split(train: pd.DataFrame):
    """Embargoed chronological (early, holdout) split, or None if too short."""
    dates = train["date"].sort_values().unique()
    if len(dates) < 300:
        return None
    cutoff = pd.Timestamp(dates[len(dates) - 100])
    early = train.loc[(train["date"] < cutoff) & (train["label_end"] < cutoff)]
    holdout = train.loc[train["date"] >= cutoff]
    if len(early) < 350 or len(holdout) < 50:
        return None
    return early, holdout


def estimate_shrinkage(train: pd.DataFrame, features: tuple[str, ...], fast: bool = False) -> float:
    """Shrink factor learned on the embargoed holdout (1.0 if there is too little history)."""
    if not improved_accuracy():
        return 1.0
    split = _selection_split(train)
    if split is None:
        return 1.0
    early, holdout = split
    try:
        model = fit_ensemble(early, fast=fast, features=tuple(features))
    except ValueError:
        return 1.0
    predicted, _ = model.predict(holdout)
    return shrinkage_factor(robust_target(holdout["target"].to_numpy(dtype=float)), predicted)


def fit_ensemble(train: pd.DataFrame, fast: bool = False,
                 features: tuple[str, ...] | None = None) -> Ensemble:
    if len(train) < 350 or train["date"].nunique() < 100:
        raise ValueError("Not enough training history. Try more years of data.")
    if len(train) > 120_000:
        train = train.sample(n=120_000, random_state=42).sort_values("date")
    columns = tuple(features or FEATURES)
    x = train[list(columns)].to_numpy(dtype=float)
    y = train["target"].to_numpy(dtype=float)
    # Truncation reduces sensitivity to extraordinary historical jumps.
    y = robust_target(y)
    boosted = HistGradientBoostingRegressor(
        learning_rate=0.045, max_iter=40 if fast else 90,
        max_leaf_nodes=11, max_depth=4, min_samples_leaf=25,
        l2_regularization=5, random_state=42,
        early_stopping=False,
    )
    forest = RandomForestRegressor(
        n_estimators=30 if fast else 90, max_depth=7,
        min_samples_leaf=12, max_features=0.7,
        random_state=21, n_jobs=MAX_AGENTS,
    )
    boosted.fit(x, y)
    forest.fit(x, y)
    return Ensemble(boosted, forest, columns)


def _choose_with_scale(train: pd.DataFrame, asof, fast=False):
    """Purged three-way feature evaluation with a separate scale-fit period.

    A model is fit before the calibration period; its scale is learned there,
    then competing feature groups are compared in a strictly LATER period.
    The later scores never set their own scale. This prevents selecting the
    best-looking in-sample scale/feature pair on the same labels.
    """
    base = tuple(FEATURES)
    dates = train["date"].sort_values().unique()
    if not improved_accuracy():
        return _legacy_choose_with_scale(train, asof, fast)
    if len(dates) < 390:
        return base, "Price/volume baseline: insufficient independent scale and selection windows", None, 1.0
    scale_start, selection_start = map(pd.Timestamp, (dates[-180], dates[-90]))
    early = train.loc[(train["date"] < scale_start) & (train["label_end"] < scale_start)]
    calibration = train.loc[(train["date"] >= scale_start) &
                            (train["date"] < selection_start) &
                            (train["label_end"] < selection_start)]
    selection = train.loc[train["date"] >= selection_start]
    if min(len(early), len(calibration), len(selection)) < 50 or len(early) < 350:
        return base, "Price/volume baseline: insufficient purged independent samples", None, 1.0

    groups = []
    if all(f in train for f in REGIME_FEATURES):
        groups.append((tuple(REGIME_FEATURES), 'Observable SPY regime indicators', .01))
    if all(f in train for f in EXTENDED_FEATURES):
        groups.append((tuple(EXTENDED_FEATURES), 'Extended price/liquidity/cross-sectional features', .01))
    issuer_min = max(1, int(np.ceil(train['ticker'].nunique() * .10)))
    if all(f in train for f in EARNINGS_FEATURES):
        if (early.loc[early['earnings_surprise_available'] > 0, 'date'].nunique() >= 100 and
                selection.loc[selection['earnings_surprise_available'] > 0, 'date'].nunique() >= 20):
            groups.append((tuple(EARNINGS_FEATURES), 'Timestamped analyst EPS surprise', .01))
    if all(f in train for f in FUNDAMENTAL_FEATURES):
        if (early.loc[early['sec_available'] > 0, 'ticker'].nunique() >= issuer_min and
                early['sec_available'].sum() >= 100 and selection['sec_available'].sum() >= 25):
            groups.append((tuple(FUNDAMENTAL_FEATURES), 'Dated SEC quarterly filings', .01))
    if all(f in train for f in NEWS_FEATURES):
        if (early.loc[early['news_available'] > 0, 'ticker'].nunique() >= issuer_min and
                early.loc[early['news_available'] > 0, 'date'].nunique() >= 65 and
                selection.loc[selection['news_available'] > 0, 'date'].nunique() >= 25):
            groups.append((tuple(NEWS_FEATURES), 'Timestamped news archive', .02))

    calibrate_y = calibration['target'].to_numpy(dtype=float)
    select_y = selection['target'].to_numpy(dtype=float)
    def score_group(cols):
        fitted = fit_ensemble(early, fast=True, features=cols)
        predicted_cal, _ = fitted.predict(calibration)
        scale = shrinkage_factor(calibrate_y, predicted_cal)
        predicted_selection, _ = fitted.predict(selection)
        error = float(np.mean(np.abs(select_y - predicted_selection * scale)))
        return error, scale

    baseline_mae, baseline_scale = score_group(base)
    best_error, best_scale, best_cols = baseline_mae, baseline_scale, base
    best_note = 'Price-only model retained: no new evidence improved independent selection MAE'
    winners = []
    for additions, name, threshold in groups:
        error, scale = score_group(base + additions)
        if np.isfinite(error) and error < baseline_mae * (1.0 - threshold):
            winners.append((additions, name, threshold))
            if error < best_error:
                best_error, best_scale, best_cols = error, scale, base + additions
                best_note = 'Price/volume + ' + name + ' passed independent chronological selection'
    # More complex feature combinations are considered only if each group won alone.
    from itertools import combinations
    for left, right in combinations(winners, 2):
        additions = left[0] + right[0]
        threshold = max(left[2], right[2])
        error, scale = score_group(base + additions)
        if np.isfinite(error) and error < baseline_mae * (1 - threshold) and error < best_error:
            best_error, best_scale, best_cols = error, scale, base + additions
            best_note = 'Price/volume + ' + left[1] + ' + ' + right[1] + ' passed independent chronological selection'
    return best_cols, best_note, (baseline_mae, best_error), best_scale


def _legacy_choose_with_scale(train: pd.DataFrame, asof, fast=False):
    """Conservative opt-out when ITHACA_LEGACY_MODEL=1 is set."""
    base = tuple(FEATURES)
    split = _selection_split(train)
    if split is None:
        return base, 'Legacy price-only baseline (insufficient history)', None, 1.0
    early, holdout = split
    candidate_groups = []
    if all(f in train for f in REGIME_FEATURES):
        candidate_groups.append((tuple(REGIME_FEATURES), 'Observable SPY regime indicators'))
    if all(f in train for f in FUNDAMENTAL_FEATURES) and early['sec_available'].sum() >= 100 and holdout['sec_available'].sum() >= 25:
        candidate_groups.append((tuple(FUNDAMENTAL_FEATURES), 'Dated SEC quarterly filings'))
    if all(f in train for f in NEWS_FEATURES) and early['news_available'].sum() >= 65 and holdout['news_available'].sum() >= 25:
        candidate_groups.append((tuple(NEWS_FEATURES), 'Timestamped news archive'))
    basic = fit_ensemble(early, fast=True, features=base)
    truth = holdout['target'].to_numpy(float)
    base_err = float(np.mean(abs(truth - basic.predict(holdout)[0])))
    best_cols, best_err = base, base_err
    for extras, _ in candidate_groups:
        model = fit_ensemble(early, fast=True, features=base + extras)
        error = float(np.mean(abs(truth - model.predict(holdout)[0])))
        if error < .98 * base_err and error < best_err:
            best_cols, best_err = base + extras, error
    return best_cols, 'Legacy feature selection', (base_err, best_err), 1.0

def choose_evidence_features(train: pd.DataFrame, asof, fast=False):
    """(features, note, (baseline_mae, selected_mae) | None); see _choose_with_scale."""
    return _choose_with_scale(train, asof, fast=fast)[:3]


def choose_financial_features(train: pd.DataFrame, asof, fast=False):
    """Backwards-compatible alias for SEC/news evidence-aware feature selection."""
    return choose_evidence_features(train, asof, fast=fast)


def _infer_horizon(panel: pd.DataFrame) -> int:
    """Infer exact session horizon from panel decision and label dates."""
    all_dates = pd.DatetimeIndex(sorted(pd.to_datetime(panel['date'].unique())))
    if len(all_dates) < 2:
        raise ValueError('Insufficient session dates to establish prediction horizon')
    mapping = pd.Series(np.arange(len(all_dates)), index=all_dates)
    sample = panel.loc[panel['label_end'].notna(), ['date','label_end']].drop_duplicates().head(150)
    starts = sample['date'].map(mapping)
    ends = pd.to_datetime(sample['label_end']).map(mapping)
    steps = (ends - starts).dropna()
    if steps.empty or steps.min() < 1 or steps.nunique() != 1:
        raise ValueError('Unable to verify a consistent session horizon')
    return int(steps.iloc[0])


def forecast_asof(panel: pd.DataFrame, asof: pd.Timestamp, fast: bool = False,
                  boom_return: float = 0.20, enhanced: bool = False,
                  competitive_agents: bool = False) -> pd.DataFrame:
    if enhanced and competitive_agents:
        raise ValueError('Choose either enhanced laboratory promotion or the three-model tournament; they cannot safely promote competing models together')
    # Same random 120k-sample as before; avoids materializing and copying
    # every mature row twice before dropping the unused ones.
    train = _sample_mature_training_rows(panel, asof)
    feature_set, selection_note, holdout_maes, shrink = _choose_with_scale(train, asof, fast=fast)
    ensemble = fit_ensemble(train, fast=fast, features=feature_set)
    current = panel.loc[panel["date"] == asof].copy()
    if current.empty:
        raise ValueError("No feature rows for the latest available session.")
    forecast, disagreement = ensemble.predict(current)
    forecast = forecast * shrink
    current["forecast_shrinkage"] = shrink
    current["selected_model"] = "Existing ensemble"
    current["lab_calibration_n"] = 0
    current["lab_mae"] = np.nan
    current["lab_zero_mae"] = np.nan
    current["lab_interval_low"] = np.nan
    current["lab_interval_high"] = np.nan
    current["lab_explanation"] = ""
    current["lab_diagnostic"] = "Run enhanced model comparison to audit candidates and uncertainty."
    if enhanced:
        from .research_lab import fit_validated_forecaster
        lab = fit_validated_forecaster(train, current, feature_set, fast=fast)
        if lab.calibration_n > 0:  # otherwise the lab fell back; keep the calibrated ensemble
            forecast = lab.forecast  # already calibrated on its own validation block
            current["forecast_shrinkage"] = lab.shrinkage
        current["selected_model"] = lab.model_name
        current["lab_calibration_n"] = lab.calibration_n
        current["lab_mae"] = lab.calibration_mae
        current["lab_zero_mae"] = lab.zero_baseline_mae
        current["lab_interval_low"] = lab.interval_low
        current["lab_interval_high"] = lab.interval_high
        current["lab_explanation"] = "; ".join(lab.explanation)
        current["lab_diagnostic"] = lab.diagnostic
    current["forecast_excess"] = forecast
    current['incumbent_forecast_excess'] = forecast.copy() if not competitive_agents else (
        ensemble.predict(current)[0]*shrink)
    if competitive_agents:
        from .model_tournament import run_model_tournament
        arena = run_model_tournament(panel, asof, fast=fast,
            horizon=_infer_horizon(panel), production_features=tuple(feature_set),
            boom_return=boom_return,
            baseline_forecasts=current[['ticker','forecast_excess']])
        # A tournament winner is promoted only after a separate untouched audit
        # proves its predictive MAE improves on the existing ensemble.
        contest = arena.predictions.set_index('ticker')
        for key in contest.columns:
            current[key] = current.ticker.map(contest[key])
        promoted = current['agent_picked_on_historical_evidence'].fillna(False).astype(bool)
        # The tournament itself audits against the exact incumbent pipeline,
        # including eligible timestamped news, earnings and SEC features.
        # It blocks promotion if the production feature set changed between
        # historical comparison blocks and the live ranking.
        current.loc[promoted, 'forecast_excess'] = current.loc[promoted, 'agent_winning_forecast']
        current.loc[promoted, 'selected_model'] = current.loc[promoted, 'agent_winner']
        current['tournament_diagnostic'] = arena.status
    current["model_disagreement"] = disagreement
    if competitive_agents:
        promoted = current['agent_picked_on_historical_evidence'].fillna(False).astype(bool)
        # Residual error scale, not disagreement from the retired ensemble.
        current.loc[promoted,'model_disagreement'] = current.loc[promoted,'agent_vote_spread']
        current['model_uncertainty_type'] = np.where(promoted,
           'Independent agent vote spread (residual error separately)', 'Incumbent ensemble disagreement')
    current["feature_selection"] = selection_note
    current["uses_sec_filings"] = "sec_revenue_yoy" in feature_set
    current["uses_news_history"] = "news_sentiment_7d" in feature_set
    current["filing_tech_holdout_mae"] = holdout_maes[0] if holdout_maes else np.nan
    current["filing_model_holdout_mae"] = holdout_maes[1] if holdout_maes else np.nan
    current = annotate_probabilities(current, train, boom_return=boom_return)
    if competitive_agents:
        promoted=current['agent_picked_on_historical_evidence'].fillna(False).astype(bool)
        current.loc[promoted,'prob_gain']=current.loc[promoted,'agent_prob_gain']
        current.loc[promoted,'prob_boom']=current.loc[promoted,'agent_prob_boom']
        current['probability_status']=np.where(promoted,
           current['agent_probability_status'], 'Baseline event classifier; not winner-specific')
    return current.sort_values("forecast_excess", ascending=False).reset_index(drop=True)
