"""Resource-bounded, genuinely per-stock three-model research (offline only).

This module is an experimental challenger research engine. It never runs inside
Streamlit or silently replaces production rankings. Every independent stock has
its own training, embargoed selection, and untouched audit periods. Across-stock
multiple testing correction is performed only after a COMPLETE batch/universe.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import t as student_t
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES, REGIME_FEATURES, FUNDAMENTAL_FEATURES, NEWS_FEATURES
from .model_tournament import _bh_adjust

# No cross-sectional percentile ranks: those vary with Yahoo download batch size.
TECHNICAL_EXTRA = ["mom_1", "mom_252_skip", "high_252_gap", "range_252",
                   "beta_60", "idio_vol_60", "skew_60", "max_ret_20", "log_dollar_vol_20"]
AGENT_NAMES = ("Ridge", "Gradient Boosting", "Random Forest")
REQUIRED = {"ticker", "date", "label_end", "target", *FEATURES}


@dataclass(frozen=True)
class DepthConfig:
    horizon: int = 20
    min_independent_windows: int = 8
    min_train_sessions: int = 300
    max_train_sessions: int = 1000
    min_audit_lift: float = 0.01
    max_false_discovery_rate: float = 0.05

    def validate(self):
        if self.horizon not in (5, 10, 20, 40, 60) or not 5 <= self.min_independent_windows <= 30:
            raise ValueError("Invalid horizon/window limits")
        if self.min_train_sessions < 200 or self.max_train_sessions < self.min_train_sessions:
            raise ValueError("Invalid bounded training length")
        if not 0 < self.max_false_discovery_rate <= .1:
            raise ValueError("Invalid FDR threshold")


def _features(training: pd.DataFrame) -> dict[str, list[str]]:
    """Predeclared feature families; no model selection on holdout outcomes."""
    baseline = list(FEATURES)
    regime = list(REGIME_FEATURES) if set(REGIME_FEATURES) <= set(training.columns) else []
    extras = [col for col in TECHNICAL_EXTRA if col in training]
    good = lambda cols: all(np.isfinite(training[cols].to_numpy(float)).all(axis=0))
    regime = regime if regime and good(regime) else []
    extras = [col for col in extras if good([col])]
    news = list(NEWS_FEATURES) if (set(NEWS_FEATURES) <= set(training.columns)
        and "news_available" in training and (training.news_available > 0).sum() >= 100
        and good(list(NEWS_FEATURES))) else []
    filings = list(FUNDAMENTAL_FEATURES) if (set(FUNDAMENTAL_FEATURES) <= set(training.columns)
        and "sec_available" in training and (training.sec_available > 0).sum() >= 100
        and good(list(FUNDAMENTAL_FEATURES))) else []
    return {
        "Ridge": baseline + regime,
        "Gradient Boosting": baseline + extras + news,
        "Random Forest": baseline + extras + filings,
    }


def _fit(name: str, features: list[str], training: pd.DataFrame):
    if name == "Ridge":
        model = make_pipeline(StandardScaler(), Ridge(alpha=40))
    elif name == "Gradient Boosting":
        model = HistGradientBoostingRegressor(max_iter=55, max_leaf_nodes=9,
                    max_depth=3, min_samples_leaf=25, l2_regularization=8,
                    learning_rate=.05, early_stopping=False, random_state=41)
    elif name == "Random Forest":
        model = RandomForestRegressor(n_estimators=32, max_depth=6,
                    min_samples_leaf=14, max_features=.75, n_jobs=1, random_state=29)
    else:
        raise ValueError("Unrecognized predictive model")
    x = training[features].to_numpy(float)
    y = np.clip(training.target.to_numpy(float), -.8, .8)
    model.fit(x, y)
    return model


def _predict(model, frame: pd.DataFrame, cols: list[str]) -> np.ndarray:
    return np.clip(model.predict(frame[cols].to_numpy(float)), -.5, .5)


def _independent(frame: pd.DataFrame, horizon: int) -> pd.DataFrame:
    return frame.sort_values("date").iloc[::horizon].copy()


def _paired_test(baseline_error: np.ndarray, challenger_error: np.ndarray) -> float:
    """One-sided paired improvement test on nonoverlapping audit observations."""
    gain = np.asarray(baseline_error, float) - np.asarray(challenger_error, float)
    if len(gain) < 5 or not np.isfinite(gain).all():
        return 1.0
    std = float(gain.std(ddof=1))
    if std < 1e-12:
        return 0.0 if gain.min() > 1e-10 else 1.0
    return float(student_t.sf(float(gain.mean() / (std / np.sqrt(len(gain)))), len(gain) - 1))


def _blank(ticker: str, asof: pd.Timestamp, reason: str) -> dict[str, Any]:
    return dict(ticker=ticker, asof=asof.date().isoformat(), status=reason,
                data_quality="not audited", selected_model="No qualified champion",
                preliminary_pass=False, audit_p_value=np.nan, audit_q_value=np.nan,
                baseline_forecast_excess=np.nan, challenger_forecast_excess=np.nan,
                forecast_excess=np.nan, selection_windows=0, audit_windows=0,
                train_sessions=0, selection_mae=np.nan, selection_baseline_mae=np.nan,
                selection_zero_mae=np.nan, audit_zero_mae=np.nan,
                audit_mae=np.nan, audit_baseline_mae=np.nan,
                audit_direction_hit=np.nan, baseline_direction_hit=np.nan,
                model_features="", residual_p80=np.nan)


def evaluate_stock(frame: pd.DataFrame, asof, config: DepthConfig = DepthConfig()) -> dict[str, Any]:
    """Per-security selection/audit; never uses an audit outcome to pick its model.

    Forecasts here are RESEARCH signals, not verified profits. The final selected
    model can only be called historically qualified after global FDR correction.
    """
    config.validate()
    if not REQUIRED.issubset(frame.columns):
        raise ValueError(f"Missing stock panel columns: {sorted(REQUIRED - set(frame.columns))}")
    asof = pd.Timestamp(asof).normalize()
    tickers = frame.ticker.dropna().astype(str).unique()
    if len(tickers) != 1:
        raise ValueError("evaluate_stock requires exactly one ticker; no pooled model masquerading as deep")
    ticker = tickers[0]
    f = frame.copy()
    f["date"] = pd.to_datetime(f.date).dt.normalize()
    f["label_end"] = pd.to_datetime(f.label_end).dt.normalize()
    f = f.loc[f.date <= asof].sort_values("date")
    if f.date.duplicated().any():
        raise ValueError(f"Duplicate security/date observations for {ticker}")
    current = f.loc[f.date == asof]
    if len(current) != 1:
        return _blank(ticker, asof, "NO_CURRENT_OBSERVATION")
    if not np.isfinite(current[FEATURES].to_numpy(float)).all():
        return _blank(ticker, asof, "INVALID_CURRENT_FEATURES")
    # Today's historical data is excluded from every historical training label.
    dates = pd.DatetimeIndex(f.date.unique())
    block = config.horizon * (config.min_independent_windows + 2)
    if len(dates) < config.min_train_sessions + 2 * block:
        return _blank(ticker, asof, "INSUFFICIENT_HISTORY")
    selection_start = dates[-2 * block]
    audit_start = dates[-block]
    available = f.loc[f.target.notna() & (f.label_end < asof)].copy()
    early = available.loc[(available.date < selection_start) &
                          (available.label_end < selection_start)].tail(config.max_train_sessions)
    selection = _independent(available.loc[(available.date >= selection_start) &
                      (available.date < audit_start) & (available.label_end < audit_start)], config.horizon)
    preaudit = available.loc[(available.date < audit_start) &
                    (available.label_end < audit_start)].tail(config.max_train_sessions)
    audit = _independent(available.loc[available.date >= audit_start], config.horizon)
    if (len(early) < config.min_train_sessions or len(preaudit) < config.min_train_sessions or
        len(selection) < config.min_independent_windows or len(audit) < config.min_independent_windows):
        return _blank(ticker, asof, "INSUFFICIENT_MATURE_HOLDOUTS")
    families = _features(early)
    # No futures/NaN from optional archived sources or split-date availability.
    for cols in families.values():
        if not all(np.isfinite(part[cols].to_numpy(float)).all() for part in (selection, preaudit, audit, current)):
            return _blank(ticker, asof, "FEATURE_HISTORY_GAP")
    early_preds = {name: _predict(_fit(name, cols, early), selection, cols)
                   for name, cols in families.items()}
    ysel = selection.target.to_numpy(float)
    sel_maes = {name:float(np.abs(ysel - p).mean()) for name,p in early_preds.items()}
    # Candidate chosen strictly on selection, compared with fully trained Ridge.
    challenger = min(AGENT_NAMES, key=lambda name:(sel_maes[name], name))
    pre_preds = {name:_predict(_fit(name, cols, preaudit), audit, cols)
                 for name,cols in families.items()}
    yaudit = audit.target.to_numpy(float)
    ridge_errors = np.abs(yaudit - pre_preds["Ridge"])
    winner_errors = np.abs(yaudit - pre_preds[challenger])
    pvalue = (_paired_test(ridge_errors, winner_errors) if challenger != "Ridge" else 1.0)
    sbase = sel_maes["Ridge"]
    sae = float(winner_errors.mean())
    bae = float(ridge_errors.mean())
    prequal = bool(challenger != "Ridge" and
       sel_maes[challenger] < sbase * (1-config.min_audit_lift) and
       sae < bae * (1-config.min_audit_lift) and
       sae < np.abs(yaudit).mean() and
       np.mean((pre_preds[challenger] > 0) == (yaudit > 0)) >=
       np.mean((pre_preds["Ridge"] > 0) == (yaudit > 0)))
    full = available.tail(config.max_train_sessions)
    full_cols = _features(early)  # freeze features and hyperparameters from selection era
    # Do not use any data whose outcome extends beyond the latest completed bar.
    current_forecasts = {name:float(_predict(_fit(name, cols, full), current, cols)[0])
                         for name,cols in full_cols.items()}
    result = _blank(ticker, asof, "AUDITED_RESEARCH_ONLY")
    result.update(
        data_quality="observed prices; provider-dependent; delisting coverage unverified",
        selected_model=challenger, preliminary_pass=prequal,
        audit_p_value=pvalue, selection_windows=len(selection), audit_windows=len(audit),
        train_sessions=len(full), selection_mae=sel_maes[challenger],
        selection_baseline_mae=sbase,
        selection_zero_mae=float(np.abs(ysel).mean()),
        audit_zero_mae=float(np.abs(yaudit).mean()),
        audit_mae=sae, audit_baseline_mae=bae,
        audit_direction_hit=float(np.mean((pre_preds[challenger] > 0) == (yaudit > 0))),
        baseline_direction_hit=float(np.mean((pre_preds["Ridge"] > 0) == (yaudit > 0))),
        model_features=",".join(full_cols[challenger]),
        baseline_forecast_excess=current_forecasts["Ridge"],
        challenger_forecast_excess=current_forecasts[challenger],
        # Default score remains baseline. A contender MUST pass global FDR first.
        forecast_excess=current_forecasts["Ridge"],
        residual_p80=float(np.quantile(winner_errors, .80)),
    )
    return result


def finalize_universe(rows: pd.DataFrame, *, full_coverage: bool = False,
                      max_fdr: float = 0.05) -> pd.DataFrame:
    """Global multiplicity correction. Never label partial-batch evidence as a win."""
    if rows.empty:
        return rows.copy()
    result = rows.copy()
    result["audit_q_value"] = np.nan
    result["global_audit_qualified"] = False
    result["research_scope"] = "complete input scope" if full_coverage else "partial; no promotions"
    passed = result.status.eq("AUDITED_RESEARCH_ONLY")
    if full_coverage and passed.any():
        q = _bh_adjust(pd.to_numeric(result.loc[passed,"audit_p_value"], errors="coerce").fillna(1).to_numpy())
        result.loc[passed,"audit_q_value"] = q
        qualifies = passed & result.preliminary_pass.fillna(False) & result.audit_q_value.le(max_fdr)
        result.loc[qualifies,"global_audit_qualified"] = True
        result.loc[qualifies,"forecast_excess"] = result.loc[qualifies,"challenger_forecast_excess"]
    return result
