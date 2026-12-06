"""Simple threshold rules for V2 Apply-results.

Rules are mined from TRAINING data only, scored on the COMPARISON period, and
never touch the final test. A rule is a per-direction threshold condition on one
indicator; at most two conditions are allowed.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

import pandas as pd

MIN_DIRECTION_TRADES = 60
MIN_KEPT_IN_DIRECTION = 30
QUANTILES = (0.25, 0.4, 0.5, 0.6, 0.75)


@dataclass
class Rule:
    feature: str
    direction: int  # +1 long, -1 short
    operator: str   # ">=" or "<="
    threshold: float

    def to_dict(self) -> Dict:
        return {
            "feature": self.feature,
            "direction": self.direction,
            "operator": self.operator,
            "threshold": round(float(self.threshold), 6),
        }

    def label(self) -> str:
        d = "long" if self.direction == 1 else "short"
        return f"{self.feature} {self.operator} {self.threshold:.3f} ({d})"


def rule_mask(df: pd.DataFrame, rule: Rule) -> pd.Series:
    """True where a trade satisfies the rule (would be kept)."""
    vals = df[rule.feature].astype(float)
    if rule.operator == ">=":
        return vals >= rule.threshold
    return vals <= rule.threshold


def apply_rules_mask(df: pd.DataFrame, rules: List[Rule]) -> pd.Series:
    """True where a trade satisfies every rule. Rules only gate their own direction."""
    keep = pd.Series(True, index=df.index)
    d = df["direction"].astype(int)
    for r in rules:
        in_dir = d == r.direction
        keep &= (~in_dir) | rule_mask(df, r)
    return keep


def _candidate_rules(train: pd.DataFrame, features: List[str]) -> List[Rule]:
    candidates: List[Rule] = []
    for feature in features:
        for direction in (1, -1):
            sub = train[train["direction"].astype(int) == direction]
            if len(sub) < MIN_DIRECTION_TRADES:
                continue
            s = sub[feature].astype(float)
            for q in QUANTILES:
                thr = float(s.quantile(q))
                candidates.append(Rule(feature, direction, ">=", thr))
                candidates.append(Rule(feature, direction, "<=", thr))
    return candidates


def derive_rules(train: pd.DataFrame, compare: pd.DataFrame, features: List[str], max_rules: int = 2) -> List[Rule]:
    """Mine up to max_rules simple rules from training, scored on comparison."""
    candidates = _candidate_rules(train, features)
    base_exp = float(compare["net_profit"].astype(float).mean())
    scored = []
    for r in candidates:
        d = compare["direction"].astype(int)
        in_dir = d == r.direction
        keep = (~in_dir) | rule_mask(compare, r)
        kept_in_dir = compare[keep & in_dir]
        if len(kept_in_dir) < MIN_KEPT_IN_DIRECTION:
            continue
        kept = compare[keep]
        kept_exp = float(kept["net_profit"].astype(float).mean())
        scored.append((kept_exp - base_exp, r))
    scored.sort(key=lambda x: -x[0])

    picked: List[Rule] = []
    used_features = set()
    for score, r in scored:
        if len(picked) >= max_rules:
            break
        if r.feature in used_features or score <= 0:
            continue
        picked.append(r)
        used_features.add(r.feature)
    return picked


def rule_effect(df: pd.DataFrame, rule: Rule) -> Dict:
    """Report what a single rule removes on a given dataframe."""
    d = df["direction"].astype(int)
    sub = df[d == rule.direction]
    satisfy = rule_mask(sub, rule)
    removed = sub[~satisfy]
    top10 = sub.nlargest(10, "net_profit")
    top10_removed = int((~satisfy.loc[top10.index]).sum())
    return {
        "rule": rule.to_dict(),
        "kept_in_direction": int(satisfy.sum()),
        "removed_in_direction": int((~satisfy).sum()),
        "net_removed": float(removed["net_profit"].astype(float).sum()),
        "top10_winners_removed": top10_removed,
    }


def evaluate_rules(df: pd.DataFrame, rules: List[Rule]) -> Dict:
    """Compare unfiltered vs rule-filtered on a given dataframe."""
    keep = apply_rules_mask(df, rules)
    base = df
    kept = df[keep]

    def _metrics(frame: pd.DataFrame) -> Dict:
        net = frame["net_profit"].astype(float)
        return {
            "trades": int(len(frame)),
            "win_rate": float(frame["win"].astype(int).mean()) if len(frame) else None,
            "expectancy": float(net.mean()) if len(net) else None,
            "net_profit": float(net.sum()),
        }

    return {"base": _metrics(base), "kept": _metrics(kept)}
