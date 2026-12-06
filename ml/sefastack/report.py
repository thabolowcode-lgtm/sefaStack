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
