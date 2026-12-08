"""Report assembly: honest comparison, verdict, bootstrap and baselines.

Never promises or implies profit. "No reliable edge found" is a valid, successful
result and is reported as such.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from . import constants as C
from .metrics import compute_metrics, equity_curve
from .splitting import split as _split
from .training import TrainedModel, train_model

MIN_KEPT_FOR_PASS = 30
BOOTSTRAP_ALPHA = 0.10
BOOTSTRAP_N = 2000
RANDOM_BASELINE_N = 1000


def random_filter_baseline(
    net_test: np.ndarray, n_keep: int, n_sims: int = RANDOM_BASELINE_N, seed: int = 0
) -> np.ndarray:
    """Expectancy of n_sims random filters that each keep exactly n_keep trades."""
    net = np.asarray(net_test, dtype=float)
    n = len(net)
    rng = np.random.default_rng(seed)
    if n_keep <= 0 or n_keep > n or n == 0:
        return np.array([], dtype=float)
    kept = np.empty(n_sims, dtype=float)
    for i in range(n_sims):
        idx = rng.choice(n, size=n_keep, replace=False)
        kept[i] = net[idx].mean()
    return kept


def bootstrap_improvement_ci(
    net_test: np.ndarray, kept_mask: np.ndarray, n_boot: int = BOOTSTRAP_N, seed: int = 0
) -> tuple[float, float]:
    """90% paired bootstrap CI for (kept expectancy - unfiltered expectancy)."""
    net = np.asarray(net_test, dtype=float)
    kept = np.asarray(kept_mask, dtype=bool)
    n = len(net)
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        idx = rng.integers(0, n, size=n)
        n_samp = net[idx]
        k_samp = kept[idx]
        all_m = n_samp.mean()
        k = n_samp[k_samp]
        kept_m = k.mean() if len(k) else all_m
        diffs[i] = kept_m - all_m
    lo = float(np.percentile(diffs, 100 * BOOTSTRAP_ALPHA / 2))
    hi = float(np.percentile(diffs, 100 * (1 - BOOTSTRAP_ALPHA / 2)))
    return lo, hi


def verdict(
    n_kept: int,
    kept_expectancy: Optional[float],
    unfiltered_expectancy: Optional[float],
    ci_lower: float,
    ci_upper: float,
) -> Dict[str, object]:
    eps = 1e-12
    if kept_expectancy is None or unfiltered_expectancy is None:
        return {"label": "inconclusive", "reason": "Not enough data to compare."}
    if kept_expectancy <= unfiltered_expectancy + eps:
        return {
            "label": "no_edge",
            "reason": "Expectancy was not improved over unfiltered trading on unseen trades. No reliable edge found.",
        }
    if n_kept >= MIN_KEPT_FOR_PASS and ci_lower > 0:
        return {
            "label": "pass",
            "reason": (
                f"Kept {n_kept} trades with higher expectancy and a 90% bootstrap interval "
                f"({ci_lower:.4f}, {ci_upper:.4f}) entirely above zero."
            ),
        }
    if n_kept < MIN_KEPT_FOR_PASS:
        return {
            "label": "inconclusive",
            "reason": f"Expectancy improved but only {n_kept} trades were kept (fewer than {MIN_KEPT_FOR_PASS}).",
        }
    return {
        "label": "inconclusive",
        "reason": (
            f"Expectancy improved but the 90% bootstrap interval ({ci_lower:.4f}, {ci_upper:.4f}) "
            "is not entirely above zero."
        ),
    }


def _top_drivers(model: object, X: pd.DataFrame, features: Sequence[str], n_top: int = 3) -> List[List[Dict[str, object]]]:
    """Per-row top SHAP drivers for the win class, with a gain-importance fallback."""
    rows: List[List[Dict[str, object]]] = []
    try:
        import shap  # type: ignore

        expl = shap.TreeExplainer(model)
        sv = expl.shap_values(X)
        if isinstance(sv, list):
            sv = sv[1]  # win class for a binary classifier
        sv = np.asarray(sv, dtype=float)
        if sv.ndim == 1:
            sv = sv.reshape(1, -1)
        for i in range(len(X)):
            order = np.argsort(-np.abs(sv[i]))[:n_top]
            rows.append([{"feature": features[j], "shap": float(sv[i, j])} for j in order])
        return rows
    except Exception:
        pass

    # Fallback: global gain importance repeated per row.
    imp = getattr(model, "feature_importances_", None)
    if imp is None or len(features) == 0:
        return [[{"feature": features[0] if features else "", "shap": 0.0}] for _ in range(len(X))]
    imp = np.asarray(imp, dtype=float)
    top = [int(j) for j in np.argsort(-imp)[:n_top]]
    fallback = [{"feature": features[j], "shap": float(imp[j])} for j in top]
    return [[dict(d) for d in fallback] for _ in range(len(X))]


def _global_importance(model: object, X: pd.DataFrame, features: Sequence[str]) -> List[Dict[str, object]]:
    """Mean absolute SHAP per feature across the test rows, sorted descending."""
    try:
        import shap  # type: ignore

        expl = shap.TreeExplainer(model)
        sv = expl.shap_values(X)
        if isinstance(sv, list):
            sv = sv[1]  # win class for a binary classifier
        sv = np.asarray(sv, dtype=float)
        if sv.ndim == 1:
            sv = sv.reshape(1, -1)
        imp = np.abs(sv).mean(axis=0)
    except Exception:
        imp = getattr(model, "feature_importances_", None)
        if imp is None:
            return []
        imp = np.asarray(imp, dtype=float)

    order = np.argsort(-imp)
    out = []
    for j in order:
        j = int(j)
        if j < len(features):
            out.append({"feature": features[j], "importance": float(imp[j])})
    return out


def _subset_report(
    test: pd.DataFrame,
    model: Optional[TrainedModel],
    label: str,
    seed: int,
    include_per_trade: bool,
) -> Dict[str, object]:
    net = test["net_profit"].to_numpy(dtype=float)
    win = test["win"].to_numpy(dtype=int)
    unfiltered = compute_metrics(net, win)
    out: Dict[str, object] = {"label": label, "unfiltered": unfiltered}

    if model is None:
        return out

    scores = model.score(test)
    keep = scores >= model.threshold
    kept_net = net[keep]
    kept_win = win[keep]
    kept_metrics = compute_metrics(kept_net, kept_win)
    n_kept = int(keep.sum())

    out["model"] = {
        "groups": model.groups,
        "features": model.features,
        "threshold": model.threshold,
        "n_kept": n_kept,
        "kept_fraction": float(keep.mean()) if len(keep) else 0.0,
        "metrics": kept_metrics,
    }

    if include_per_trade:
        X = test[model.features].astype(float)
        drivers = _top_drivers(model.model, X, model.features)
        out["feature_importance"] = _global_importance(model.model, X, model.features)
        out["per_trade"] = []
        for i, (_, row) in enumerate(test.iterrows()):
            out["per_trade"].append(
                {
                    "time": str(row["time"]),
                    "direction": int(row["direction"]),
                    "score": float(scores[i]),
                    "decision": "keep" if bool(keep[i]) else "skip",
                    "win": int(row["win"]),
                    "net_profit": float(row["net_profit"]),
                    "top_drivers": drivers[i],
                }
            )

    ci = bootstrap_improvement_ci(net, keep, seed=seed)
    kept_expectancy = kept_metrics["expectancy"] if len(kept_net) else None
    out["improvement"] = {
        "expectancy_delta": (kept_expectancy - unfiltered["expectancy"]) if kept_expectancy is not None else None,
        "bootstrap_ci_90": list(ci),
    }
    baseline = random_filter_baseline(net, n_kept, seed=seed)
    if len(baseline) and kept_expectancy is not None:
        pctile = float((baseline <= kept_expectancy).mean())
        out["random_baseline"] = {
            "n_sims": int(len(baseline)),
            "mean_expectancy": float(baseline.mean()),
            "model_percentile": pctile,
        }
    else:
        out["random_baseline"] = None

    out["verdict"] = verdict(n_kept, kept_expectancy, unfiltered["expectancy"], ci[0], ci[1])
    return out


def build_final_report(
    split: object,
    selected_model: Optional[TrainedModel],
    all_groups_model: Optional[TrainedModel],
    seed: int,
    symbol: Optional[str],
    timeframe: Optional[str],
    data_hash: Optional[str],
    config: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    test = split.test.sort_values("time").reset_index(drop=True)

    sel_report = _subset_report(test, selected_model, "selected", seed, include_per_trade=True)
    all_report = _subset_report(test, all_groups_model, "all_groups", seed, include_per_trade=False)
    unfiltered_metrics = sel_report["unfiltered"]

    equity = {"unfiltered": [float(x) for x in equity_curve(test["net_profit"].to_numpy(float))]}
    if selected_model is not None:
        s = selected_model.score(test) >= selected_model.threshold
        equity["selected_kept"] = [float(x) for x in equity_curve(test.loc[s, "net_profit"].to_numpy(float))]
    if all_groups_model is not None:
        a = all_groups_model.score(test) >= all_groups_model.threshold
        equity["all_groups_kept"] = [float(x) for x in equity_curve(test.loc[a, "net_profit"].to_numpy(float))]

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "data_hash": data_hash,
        "seed": seed,
        "config": config or {},
        "split": split.summary(),
        "final_test": {
            "unfiltered": unfiltered_metrics,
            "selected": sel_report,
            "all_groups": all_report,
        },
        "equity": equity,
        "disclaimer": (
            "Results are historical and exclude effects the backtest did not model "
            "(spread changes, slippage, requotes, latency, gaps, swaps, commissions). "
            "Past performance does not guarantee future results. This is a research tool, not financial advice."
        ),
    }


def build_driver_simulations(split: object, model: object, n_top: int = 8) -> List[Dict[str, object]]:
    """Pre-compute single-driver neutralization results for the top drivers.

    "Neutralising" a driver means setting it to its training mean, which removes
    that feature's variation without retraining. Re-scoring the final test shows
    how the filter's decision would change if that driver carried no information.
    """
    test = split.test
    feats = [f for f in model.features if f != "direction"]
    means = split.train[feats].astype(float).mean()
    X = test[model.features].astype(float)
    importance = _global_importance(model.model, X, model.features)
    top = [d["feature"] for d in importance if d["feature"] != "direction"][:n_top]

    sims: List[Dict[str, object]] = []
    for feat in top:
        modified = test.copy()
        modified[feat] = float(means[feat])
        scores = model.score(modified)
        keep = scores >= model.threshold
        kept = test[keep]
        net = kept["net_profit"].astype(float)
        win = kept["win"].astype(int)
        sims.append(
            {
                "feature": feat,
                "neutral": float(means[feat]),
                "n_kept": int(keep.sum()),
                "expectancy": float(net.mean()) if len(net) else None,
                "net_profit": float(net.sum()),
                "win_rate": float(win.mean()) if len(win) else None,
            }
        )
    return sims


def build_apply_results(split: object, model: object) -> Dict[str, object]:
    """Range analysis, simple rules and driver simulations (train + comparison only)."""
    from .range_analysis import range_analysis
    from .rules import derive_rules, evaluate_rules, rule_effect

    feats = [f for f in model.features if f != "direction"]
    rules = derive_rules(split.train, split.compare, feats, max_rules=2)
    return {
        "range_analysis": range_analysis(split.train, feats),
        "rules": [r.to_dict() for r in rules],
        "rule_effects": [rule_effect(split.compare, r) for r in rules],
        "comparison": evaluate_rules(split.compare, rules),
        "driver_simulations": build_driver_simulations(split, model),
    }


def walk_forward_eval(
    data: pd.DataFrame,
    groups: Sequence[str],
    seed: int,
    folds: int = 3,
) -> Optional[Dict[str, object]]:
    """Rolling-window evaluation: retrain on an expanding window, test the next fold.

    This is a stronger honesty check than a single held-out split: an edge should
    survive being re-trained as new data arrives, not just on one lucky slice.
    Returns None when there is not enough data to form windows.
    """
    df = data.sort_values("time").reset_index(drop=True)
    n = len(df)
    if n < 200 or folds < 1:
        return None
    edges = [int(n * k / (folds + 1)) for k in range(folds + 2)]
    windows: List[Dict[str, object]] = []
    for i in range(folds):
        train_end = edges[i + 1]
        test_start = edges[i + 1]
        test_end = edges[i + 2]
        train_df = df.iloc[:train_end]
        test_df = df.iloc[test_start:test_end]
        if len(train_df) < 50 or len(test_df) < 20:
            continue
        sp = _split(train_df, 0.8, 0.1, 0.1)
        if len(sp.train) < 20 or len(sp.compare) < 10:
            continue
        model = train_model(sp.train, sp.compare, groups, seed)
        net = test_df["net_profit"].to_numpy(float)
        scores = model.score(test_df)
        keep = scores >= model.threshold
        kept_net = net[keep]
        kept_exp = float(kept_net.mean()) if len(kept_net) else None
        unf_exp = float(net.mean()) if len(net) else None
        windows.append(
            {
                "window": i + 1,
                "test_start": str(test_df["time"].min()) if len(test_df) else None,
                "test_trades": int(len(test_df)),
                "n_kept": int(keep.sum()),
                "unfiltered_expectancy": unf_exp,
                "filtered_expectancy": kept_exp,
                "improved": bool(kept_exp is not None and unf_exp is not None and kept_exp > unf_exp + 1e-12),
            }
        )
    if not windows:
        return None
    return {
        "folds": folds,
        "improved_windows": int(sum(1 for w in windows if w["improved"])),
        "total_windows": len(windows),
        "windows": windows,
    }


def feature_drift(
    train: pd.DataFrame,
    test: pd.DataFrame,
    features: Sequence[str],
    z_threshold: float = 2.0,
) -> Dict[str, object]:
    """Compare held-out feature means to training means (z-score).

    A large |z| means a feature shifted between training and the test period,
    which is a warning that the market regime may have changed and results are
    less reliable. This is a drift flag, not a trading signal.
    """
    feats = [f for f in features if f != "direction"]
    items: List[Dict[str, object]] = []
    for f in feats:
        tmean = float(train[f].astype(float).mean())
        tstd = float(train[f].astype(float).std())
        tmean_test = float(test[f].astype(float).mean())
        z = float((tmean_test - tmean) / tstd) if tstd > 1e-12 else 0.0
        items.append(
            {
                "feature": f,
                "train_mean": tmean,
                "test_mean": tmean_test,
                "z": z,
                "drifted": bool(abs(z) >= z_threshold),
            }
        )
    drifted = [d for d in items if d["drifted"]]
    max_z = max((abs(float(d["z"])) for d in items), default=0.0)
    return {
        "z_threshold": z_threshold,
        "drifted_count": len(drifted),
        "max_abs_z": max_z,
        "drifted_features": [str(d["feature"]) for d in drifted],
        "features": items,
    }


def run_ablation(
    train: pd.DataFrame,
    compare: pd.DataFrame,
    groups: Sequence[str],
    seed: int,
) -> Dict[str, object]:
    """Add-or-remove-one-group results on the comparison period (no final test)."""
    base = train_model(train, compare, groups, seed)
    items: List[Dict[str, object]] = []
    for g in C.ALL_GROUPS:
        alt_groups = [x for x in groups if x != g] if g in groups else list(groups) + [g]
        alt = train_model(train, compare, alt_groups, seed)
        items.append(
            {
                "group": g,
                "label": C.GROUP_LABELS[g],
                "added": g not in groups,
                "comparison_expectancy": alt.compare_expectancy,
                "comparison_keep_frac": alt.compare_keep_frac,
                "cv_auc": alt.cv_auc,
                "delta_expectancy": alt.compare_expectancy - base.compare_expectancy,
            }
        )
    return {
        "base": {
            "groups": base.groups,
            "threshold": base.threshold,
            "cv_auc": base.cv_auc,
            "comparison_expectancy": base.compare_expectancy,
            "comparison_keep_frac": base.compare_keep_frac,
        },
        "groups": items,
    }
