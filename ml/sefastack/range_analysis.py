"""Per-feature range analysis for the Apply-results (V2) screen.

Everything here is computed from TRAINING data only (no leakage). For each
indicator, trades are bucketed into quantile ranges and, for longs and shorts
separately, we report trade count, win rate, expectancy and net profit.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

MIN_BIN_TRADES = 30


def _bin_stats(df: pd.DataFrame, feature: str, n_bins: int = 4) -> List[Dict]:
    """Bucket one feature into quantile ranges and return per-bin stats."""
    s = df[feature].astype(float)
    if len(s) < MIN_BIN_TRADES:
        return []
    try:
        edges = np.quantile(s.to_numpy(), np.linspace(0.0, 1.0, n_bins + 1))
    except Exception:
        return []
    edges = np.unique(edges)
    if len(edges) < 2:
        return []

    out: List[Dict] = []
    for i in range(len(edges) - 1):
        lo, hi = float(edges[i]), float(edges[i + 1])
        mask = (s > lo) & (s <= hi) if i > 0 else (s >= lo) & (s <= hi)
        sub = df[mask]
        if len(sub) == 0:
            continue
        net = sub["net_profit"].astype(float)
        out.append(
            {
                "min": lo,
                "max": hi,
                "count": int(len(sub)),
                "win_rate": float(sub["win"].astype(int).mean()),
                "expectancy": float(net.mean()),
                "net_profit": float(net.sum()),
                "low_sample": int(len(sub)) < MIN_BIN_TRADES,
            }
        )
    return out


def range_analysis(train: pd.DataFrame, features: List[str], n_bins: int = 4) -> Dict[str, Dict[str, List[Dict]]]:
    """Per-feature, per-direction range stats computed from training data."""
    long_df = train[train["direction"].astype(int) == 1]
    short_df = train[train["direction"].astype(int) == -1]
    result: Dict[str, Dict[str, List[Dict]]] = {}
    for feature in features:
        result[feature] = {
            "long": _bin_stats(long_df, feature, n_bins),
            "short": _bin_stats(short_df, feature, n_bins),
        }
    return result
