"""Generate a realistic sample v5 CSV for demos and tests.

The generated edge is modest and honest: a few features weakly drive the win
probability, so the pipeline can demonstrate either a Pass or an honest
"no reliable edge" depending on the seed and the chosen groups.
"""

from __future__ import annotations

import os
from typing import Optional

import numpy as np
import pandas as pd

from . import constants as C


def generate_sample(
    path: str,
    n_trades: int = 1500,
    seed: int = 42,
    symbol: str = "EURUSD",
    start: str = "2023-01-02 00:00:00",
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start_ts = pd.Timestamp(start)

    # Entry times: irregular spacing, mostly intraday.
    gaps_hours = np.clip(rng.exponential(3.0, size=n_trades), 0.25, 20.0)
    hours = np.cumsum(gaps_hours)
    time = start_ts + pd.to_timedelta(hours, unit="h")

    n = n_trades
    direction = rng.choice([-1, 1], size=n)

    atr_rel = rng.uniform(0.001, 0.008, n)
    dist_fast = rng.normal(0.0, 1.0, n)
    trend = rng.normal(0.0, 1.5, n)
    slope = rng.normal(0.0, 1.0, n)
    rsi = rng.uniform(18.0, 82.0, n)
    spread_atr = rng.uniform(0.05, 0.5, n)
    hour = rng.integers(0, 24, n)
    weekday = rng.integers(0, 5, n)
    dist_sma200 = rng.normal(0.0, 2.0, n)
    stoch_k = rng.uniform(0.0, 100.0, n)
    stoch_d = rng.uniform(0.0, 100.0, n)
    bb_pctb = rng.uniform(0.0, 1.0, n)
    bb_width = rng.uniform(0.5, 3.0, n)
    macd_hist = rng.normal(0.0, 0.5, n)
    adx = rng.uniform(10.0, 40.0, n)
    di_diff = rng.normal(0.0, 15.0, n)
    cci = rng.normal(0.0, 80.0, n)
    dist_vwap = rng.normal(0.0, 1.5, n)

    # A modest, honest signal: standardise a few features and combine.
    def z(x):
        return (x - x.mean()) / (x.std() + 1e-9)

    logit = (
        0.45 * z(dist_fast)
        + 0.40 * z(trend)
        - 0.35 * z(rsi)
        + 0.35 * z(macd_hist)
        + 0.30 * z(di_diff)
        + 0.25 * z(dist_vwap)
        + rng.normal(0.0, 0.9, n)
    )
    p_win = 1.0 / (1.0 + np.exp(-logit))
    p_win = np.clip(p_win, 0.12, 0.88)
    win = (rng.random(n) < p_win).astype(int)

    # Fixed-lot-ish sizes: similar magnitudes, small spread (no lot-size warning).
    winner_profit = np.abs(rng.normal(28.0, 6.0, n)) + 1.0
    loser_loss = np.abs(rng.normal(24.0, 5.0, n)) + 1.0
    net_profit = np.where(win == 1, winner_profit, -loser_loss)

    # Exit times after entry.
    exit_time = time + pd.to_timedelta(rng.uniform(0.5, 24.0, n), unit="h")

    df = pd.DataFrame(
        {
            "time": time,
            "symbol": [symbol] * n,
            "direction": direction,
            "atr_rel": atr_rel,
            "dist_fast": dist_fast,
            "trend": trend,
            "slope": slope,
            "rsi": rsi,
            "spread_atr": spread_atr,
            "hour": hour,
            "weekday": weekday,
            "dist_sma200": dist_sma200,
            "stoch_k": stoch_k,
            "stoch_d": stoch_d,
            "bb_pctb": bb_pctb,
            "bb_width": bb_width,
            "macd_hist": macd_hist,
            "adx": adx,
            "di_diff": di_diff,
            "cci": cci,
            "dist_vwap": dist_vwap,
            "exit_time": exit_time,
            "net_profit": net_profit,
            "win": win,
            "feature_version": [C.FEATURE_VERSION] * n,
            "position_id": np.arange(n, dtype=np.int64),
            "initial_risk": np.round(rng.uniform(5.0, 60.0, n), 2),
        }
    )

    df = df[C.COLUMNS]
    df["time"] = df["time"].dt.strftime(C.TIME_FORMAT)
    df["exit_time"] = df["exit_time"].dt.strftime(C.TIME_FORMAT)

    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        df.to_csv(path, index=False)
    return df


if __name__ == "__main__":
    import sys

    out = sys.argv[1] if len(sys.argv) > 1 else "sample_v4.csv"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
    generate_sample(out, n_trades=n)
    print(f"wrote {out}")
