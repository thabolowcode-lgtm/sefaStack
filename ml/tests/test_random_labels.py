"""Acceptance: on random labels the pipeline does not routinely report Pass."""

import numpy as np
import pandas as pd

from sefastack import constants as C
from sefastack.pipeline import run_pipeline


def _random_csv(path, n=900, seed=0):
    rng = np.random.default_rng(seed)
    times = pd.date_range("2023-01-01", periods=n, freq="3h")
    df = pd.DataFrame(
        {
            "time": times,
            "symbol": ["EURUSD"] * n,
            "direction": rng.choice([-1, 1], n),
            "atr_rel": rng.uniform(0.001, 0.008, n),
            "dist_fast": rng.normal(0, 1, n),
            "trend": rng.normal(0, 1, n),
            "slope": rng.normal(0, 1, n),
            "rsi": rng.uniform(20, 80, n),
            "spread_atr": rng.uniform(0.05, 0.5, n),
            "hour": rng.integers(0, 24, n),
            "weekday": rng.integers(0, 5, n),
            "dist_sma200": rng.normal(0, 2, n),
            "stoch_k": rng.uniform(0, 100, n),
            "stoch_d": rng.uniform(0, 100, n),
            "bb_pctb": rng.uniform(0, 1, n),
            "bb_width": rng.uniform(0.5, 3, n),
            "macd_hist": rng.normal(0, 0.5, n),
            "adx": rng.uniform(10, 40, n),
            "di_diff": rng.normal(0, 15, n),
            "cci": rng.normal(0, 80, n),
            "dist_vwap": rng.normal(0, 1.5, n),
            "exit_time": times + pd.Timedelta(hours=5),
            "win": rng.integers(0, 2, n),
        }
    )
    df["net_profit"] = np.where(df["win"] == 1, 30.0 + np.abs(rng.normal(0, 3, n)), -(25.0 + np.abs(rng.normal(0, 3, n))))
    df["feature_version"] = C.FEATURE_VERSION
    df["position_id"] = np.arange(n, dtype=np.int64)
    df["initial_risk"] = np.round(rng.uniform(5.0, 60.0, n), 2)
    df = df[C.COLUMNS]
    df["time"] = df["time"].dt.strftime(C.TIME_FORMAT)
    df["exit_time"] = df["exit_time"].dt.strftime(C.TIME_FORMAT)
    df.to_csv(path, index=False)
    return path


def test_random_labels_do_not_routinely_pass(tmp_path):
    p = _random_csv(str(tmp_path / "random.csv"), n=900, seed=0)
    labels = []
    for seed in range(6):
        r = run_pipeline(p, str(tmp_path / f"out{seed}"), seed=seed, timeframe="H1")
        assert r["ok"], r.get("validation")
        lbl = r["report"]["final_test"]["selected"]["verdict"]["label"]
        labels.append(lbl)
    passes = sum(1 for l in labels if l == "pass")
    # Random labels must not routinely report Pass.
    assert passes <= 1, f"too many passes on random labels: {labels}"
