"""LightGBM win/loss classifier: walk-forward grid search and threshold choice.

The threshold is chosen on the comparison period only and is never tuned on the
final test. Reproducibility comes from a fixed seed, deterministic LightGBM
settings and a single training thread.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score

from . import constants as C
from .constants import model_features

# Small fixed grid: shallow trees, strong regularisation.
GRID: List[Dict[str, float]] = [
    {"num_leaves": 15, "learning_rate": 0.05, "min_child_samples": 20, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 1.0},
    {"num_leaves": 15, "learning_rate": 0.05, "min_child_samples": 50, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 10.0},
    {"num_leaves": 31, "learning_rate": 0.05, "min_child_samples": 20, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 10.0},
    {"num_leaves": 31, "learning_rate": 0.10, "min_child_samples": 50, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 1.0},
    {"num_leaves": 15, "learning_rate": 0.10, "min_child_samples": 20, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 10.0},
    {"num_leaves": 31, "learning_rate": 0.05, "min_child_samples": 50, "feature_fraction": 0.8, "bagging_fraction": 0.8, "lambda_l2": 1.0},
]

MIN_KEEP_FRAC = 0.3
MAX_TREES = 600
MIN_TREES = 30


@dataclass
class ThresholdChoice:
    threshold: float
    keep_frac: float
    expectancy: float


@dataclass
class TrainedModel:
    model: object
    features: List[str]
    groups: List[str]
    seed: int
    best_params: Dict[str, float]
    cv_auc: float
    best_iterations: List[int]
    n_estimators: int
    threshold: float
    compare_keep_frac: float
    compare_expectancy: float
    cv_detail: List[Dict[str, float]] = field(default_factory=list)

    def score(self, X: pd.DataFrame) -> np.ndarray:
        """Probability of win for each row."""
        Xv = X[self.features].to_numpy(dtype=float) if hasattr(X, "to_numpy") else X
        return self.model.predict_proba(Xv)[:, 1]


def _n_windows(n: int) -> int:
    if n >= 400:
        return 3
    if n >= 150:
        return 2
    return 1


def _expanding_windows(n: int, n_windows: int) -> List[Tuple[int, int, int]]:
    """Return (train_end, val_start, val_end) index triples, time-ordered."""
    edges = [int(n * k / (n_windows + 1)) for k in range(n_windows + 2)]
    windows: List[Tuple[int, int, int]] = []
    for i in range(1, n_windows + 1):
        windows.append((edges[i], edges[i], edges[i + 1]))
    return windows


def _safe_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return 0.5
    return float(roc_auc_score(y_true, y_score))


def _base_params(params: Dict[str, float], seed: int) -> Dict[str, object]:
    p: Dict[str, object] = {
        "objective": "binary",
        "boosting_type": "gbdt",
        "num_leaves": int(params["num_leaves"]),
        "learning_rate": float(params["learning_rate"]),
        "min_child_samples": int(params["min_child_samples"]),
        "colsample_bytree": float(params["feature_fraction"]),
        "subsample": float(params["bagging_fraction"]),
        "subsample_freq": 1,
        "reg_lambda": float(params["lambda_l2"]),
        "random_state": seed,
        "deterministic": True,
        "force_row_wise": True,
        "n_jobs": 1,
        "verbosity": -1,
    }
    return p


def walk_forward_cv(
    X, y, params: Dict[str, float], seed: int
) -> Tuple[float, List[int], List[Dict[str, float]]]:
    """Expanding-window walk-forward CV inside the training period."""
    Xv = np.asarray(X, dtype=float)
    yv = np.asarray(y, dtype=float)
    n = len(Xv)
    n_windows = _n_windows(n)
    windows = _expanding_windows(n, n_windows)
    aucs: List[float] = []
    iters: List[int] = []
    detail: List[Dict[str, float]] = []

    for (train_end, val_start, val_end) in windows:
        X_tr = Xv[:train_end]
        y_tr = yv[:train_end]
        X_val = Xv[val_start:val_end]
        y_val = yv[val_start:val_end]
        if len(X_tr) == 0 or len(X_val) == 0:
            continue
        single_class = len(np.unique(y_val)) < 2
        callbacks = [] if single_class else [lgb.early_stopping(50, verbose=False)]
        model = lgb.LGBMClassifier(**_base_params(params, seed), n_estimators=MAX_TREES)
        model.fit(X_tr, y_tr, eval_X=X_val, eval_y=y_val, callbacks=callbacks)
        proba = model.predict_proba(X_val)[:, 1]
        aucs.append(_safe_auc(np.asarray(y_val), proba))
        iters.append(int(getattr(model, "best_iteration_", MAX_TREES)))
        detail.append({"train_end": train_end, "val_start": val_start, "val_end": val_end, "auc": aucs[-1], "best_iteration": iters[-1]})

    mean_auc = float(np.mean(aucs)) if aucs else 0.5
    return mean_auc, iters, detail


def _select_best_params(
    X: pd.DataFrame, y: np.ndarray, seed: int
) -> Tuple[Dict[str, float], float, List[int], List[Dict[str, float]]]:
    best_params: Optional[Dict[str, float]] = None
    best_auc = -1.0
    best_iters: List[int] = []
    best_detail: List[Dict[str, float]] = []
    for params in GRID:
        auc, iters, detail = walk_forward_cv(X, y, params, seed)
        if auc > best_auc:
            best_auc = auc
            best_params = params
            best_iters = iters
            best_detail = detail
    assert best_params is not None
    return best_params, best_auc, best_iters, best_detail


def select_threshold(
    scores: np.ndarray, net_profit: np.ndarray, min_keep_frac: float = MIN_KEEP_FRAC
) -> ThresholdChoice:
    """Pick the score threshold on the comparison period, keeping >= min_keep_frac."""
    scores = np.asarray(scores, dtype=float)
    net = np.asarray(net_profit, dtype=float)
    n = len(scores)
    candidates = [float(np.quantile(scores, q)) for q in np.linspace(0.0, 0.95, 20)]
    candidates.append(0.5)
    candidates = sorted(set(candidates))

    best_t: Optional[float] = None
    best_exp = -np.inf
    best_frac = 0.0
    for t in candidates:
        keep = scores >= t
        frac = float(keep.mean())
        if frac + 1e-9 < min_keep_frac:
            continue
        exp = float(net[keep].mean()) if keep.any() else -np.inf
        if exp > best_exp + 1e-12 or (abs(exp - best_exp) <= 1e-12 and frac > best_frac):
            best_t, best_exp, best_frac = t, exp, frac

    if best_t is None:  # pragma: no cover - t=min keeps everything
        best_t = float(np.min(scores)) if n else 0.5
        keep = scores >= best_t
        best_frac = float(keep.mean()) if n else 0.0
        best_exp = float(net[keep].mean()) if keep.any() else 0.0

    return ThresholdChoice(threshold=best_t, keep_frac=best_frac, expectancy=best_exp)


def train_model(
    train: pd.DataFrame,
    compare: pd.DataFrame,
    groups: Sequence[str],
    seed: int,
) -> TrainedModel:
    groups = list(groups)
    features = model_features(groups)

    X_train = train[features].astype(float).to_numpy()
    y_train = train["win"].to_numpy()
    X_compare = compare[features].astype(float).to_numpy()

    best_params, cv_auc, best_iters, cv_detail = _select_best_params(X_train, y_train, seed)
    n_estimators = int(np.clip(round(float(np.mean(best_iters))) if best_iters else MAX_TREES, MIN_TREES, MAX_TREES))

    final = lgb.LGBMClassifier(**_base_params(best_params, seed), n_estimators=n_estimators)
    final.fit(X_train, y_train)

    scores_compare = final.predict_proba(X_compare)[:, 1]
    choice = select_threshold(scores_compare, compare["net_profit"].to_numpy())

    return TrainedModel(
        model=final,
        features=features,
        groups=groups,
        seed=seed,
        best_params=best_params,
        cv_auc=cv_auc,
        best_iterations=best_iters,
        n_estimators=n_estimators,
        threshold=choice.threshold,
        compare_keep_frac=choice.keep_frac,
        compare_expectancy=choice.expectancy,
        cv_detail=cv_detail,
    )
