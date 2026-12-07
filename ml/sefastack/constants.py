"""CSV contract, feature groups and shared constants for SefaStack V1.

This module is the single source of truth for the column order and the feature
groups. The MQL5 logger (TradeLogger.mqh v5) must emit exactly these columns in
exactly this order, and the live filter must build its feature vector in exactly
the order described by model_features().
"""

from __future__ import annotations

from typing import Dict, List, Sequence, Set

# Current log version; V1 accepts v4 (legacy) and v5 (current).
FEATURE_VERSION = "v5"
ACCEPTED_FEATURE_VERSIONS = ("v4", "v5")

# Minimum / warning trade counts.
MIN_TRADES = 200
WARN_TRADES = 500
MAX_FILE_BYTES = 20 * 1024 * 1024

# v4 column contract (legacy) and v5 (adds position_id + initial_risk).
V4_COLUMNS: List[str] = [
    "time",
    "symbol",
    "direction",
    "atr_rel",
    "dist_fast",
    "trend",
    "slope",
    "rsi",
    "spread_atr",
    "hour",
    "weekday",
    "dist_sma200",
    "stoch_k",
    "stoch_d",
    "bb_pctb",
    "bb_width",
    "macd_hist",
    "adx",
    "di_diff",
    "cci",
    "dist_vwap",
    "exit_time",
    "net_profit",
    "win",
    "feature_version",
]

V5_COLUMNS: List[str] = V4_COLUMNS + ["position_id", "initial_risk"]

# The current contract; new exports are v5.
COLUMNS: List[str] = V5_COLUMNS

# Columns that must never be used as model inputs.
EXCLUDED_FEATURES: Set[str] = {
    "time",
    "exit_time",
    "net_profit",
    "win",
    "symbol",
    "feature_version",
    "position_id",
    "initial_risk",
}

# Columns eligible as model inputs, in CSV order (direction is always first in
# the trained feature vector).
FEATURE_COLUMNS: List[str] = [
    "direction",
    "atr_rel",
    "dist_fast",
    "trend",
    "slope",
    "rsi",
    "spread_atr",
    "hour",
    "weekday",
    "dist_sma200",
    "stoch_k",
    "stoch_d",
    "bb_pctb",
    "bb_width",
    "macd_hist",
    "adx",
    "di_diff",
    "cci",
    "dist_vwap",
]

# Numeric columns parsed from the CSV (everything except the two timestamps,
# the symbol, and the feature version).
NUMERIC_COLUMNS: List[str] = [
    "direction",
    "atr_rel",
    "dist_fast",
    "trend",
    "slope",
    "rsi",
    "spread_atr",
    "hour",
    "weekday",
    "dist_sma200",
    "stoch_k",
    "stoch_d",
    "bb_pctb",
    "bb_width",
    "macd_hist",
    "adx",
    "di_diff",
    "cci",
    "dist_vwap",
    "net_profit",
    "win",
]

# Feature groups. "direction" is always included separately.
FEATURE_GROUPS: Dict[str, List[str]] = {
    "moving_averages": ["dist_fast", "trend", "slope", "dist_sma200"],
    "momentum": ["rsi", "stoch_k", "stoch_d", "macd_hist", "cci"],
    "volatility": ["atr_rel", "bb_pctb", "bb_width"],
    "trend_strength": ["adx", "di_diff"],
    "vwap": ["dist_vwap"],
    "context": ["spread_atr", "hour", "weekday"],
}

GROUP_LABELS: Dict[str, str] = {
    "moving_averages": "Moving averages",
    "momentum": "Momentum (RSI, Stochastic, MACD, CCI)",
    "volatility": "Volatility (ATR, Bollinger)",
    "trend_strength": "Trend strength (ADX, DI)",
    "vwap": "VWAP",
    "context": "Context (spread, hour, weekday)",
}

ALL_GROUPS: List[str] = list(FEATURE_GROUPS.keys())

# Time format used by the logger (broker server time).
TIME_FORMAT = "%Y.%m.%d %H:%M:%S"


def model_features(groups: Sequence[str]) -> List[str]:
    """Return the model feature vector for the given groups.

    Always starts with "direction", then the selected features in CSV column
    order. This exact order is what the live MQL5 filter must reproduce.
    """
    selected: Set[str] = set()
    for g in groups:
        if g not in FEATURE_GROUPS:
            raise KeyError(f"unknown feature group: {g!r}")
        selected.update(FEATURE_GROUPS[g])
    order = {c: i for i, c in enumerate(FEATURE_COLUMNS)}
    ordered = sorted(selected, key=lambda c: order[c])
    return ["direction"] + ordered


def normalize_groups(groups: Sequence[str] | None) -> List[str]:
    """Return a canonical, de-duplicated, order-preserving list of group keys."""
    if groups is None:
        return list(ALL_GROUPS)
    seen: List[str] = []
    for g in groups:
        if g in FEATURE_GROUPS and g not in seen:
            seen.append(g)
    return seen
