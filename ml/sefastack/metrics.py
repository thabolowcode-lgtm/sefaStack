"""Trade metrics shared by the report and the CLI."""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np


def equity_curve(net: np.ndarray) -> np.ndarray:
    return np.cumsum(np.asarray(net, dtype=float))


def max_drawdown(net: np.ndarray) -> float:
    curve = equity_curve(net)
    if len(curve) == 0:
        return 0.0
    peak = np.maximum.accumulate(curve)
    return float(np.max(peak - curve))


def longest_losing_run(net: np.ndarray) -> int:
    """Longest consecutive run of non-winning trades (net_profit <= 0)."""
    best = 0
    cur = 0
    for v in np.asarray(net, dtype=float):
        if v <= 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def compute_metrics(net: np.ndarray, win: Optional[np.ndarray] = None) -> Dict[str, object]:
    net = np.asarray(net, dtype=float)
    if win is None:
        win = (net > 0).astype(int)
    else:
        win = np.asarray(win, dtype=int)

    n = int(len(net))
    if n == 0:
        return {
            "trades": 0,
            "win_rate": None,
            "net_profit": 0.0,
            "expectancy": None,
            "profit_factor": None,
            "max_drawdown": 0.0,
            "longest_losing_run": 0,
        }

    gross_profit = float(net[net > 0].sum())
    gross_loss = float(-net[net < 0].sum())
    if gross_loss > 0:
        profit_factor = gross_profit / gross_loss
    elif gross_profit > 0:
        profit_factor = None  # no losing trades
    else:
        profit_factor = 0.0

    return {
        "trades": n,
        "win_rate": float(win.mean()),
        "net_profit": float(net.sum()),
        "expectancy": float(net.mean()),
        "profit_factor": profit_factor,
        "max_drawdown": max_drawdown(net),
        "longest_losing_run": longest_losing_run(net),
    }


def metric_delta(base: Dict[str, object], alt: Dict[str, object]) -> Dict[str, object]:
    """Difference (alt - base) for the scalar metrics, where defined."""
    out: Dict[str, object] = {}
    for key in ("trades", "win_rate", "net_profit", "expectancy", "profit_factor", "max_drawdown", "longest_losing_run"):
        b = base.get(key)
        a = alt.get(key)
        if b is None or a is None:
            out[key] = None
        else:
            out[key] = float(a) - float(b)
    return out
