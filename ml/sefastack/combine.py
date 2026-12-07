"""Combine multiple logger CSV exports into one time-sorted training file.

Used by the model-update flow: a trader uploads NEW trades (forward-test / live)
and the worker merges them with the previous training data before retraining.
"""

from __future__ import annotations

from typing import Dict, List

import pandas as pd


def symbol_base(s: str) -> str:
    """Strip a trailing broker suffix (lowercase letters, dots, dashes).

    "XAUUSDm" -> "XAUUSD", "EURUSD.a" -> "EURUSD". Digits are left alone so
    index symbols like "US30" are not mangled.
    """
    s = str(s).strip()
    i = len(s)
    while i > 0 and (s[i - 1].islower() or s[i - 1] in ".-"):
        i -= 1
    return s[:i] if i > 0 else s


def combine_csvs(csv_paths: List[str], out_path: str) -> Dict[str, object]:
    """Concatenate logger CSVs (identical header) and sort by entry time.

    Rows are de-duplicated exactly (the same trade logged twice across exports),
    and broker symbol suffixes are normalised so XAUUSDm + XAUUSD merge cleanly.
    Returns {"n_trades": int, "symbol": str}.
    """
    frames: List[pd.DataFrame] = []
    header = None
    for p in csv_paths:
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
        cols = list(df.columns)
        if header is None:
            header = cols
        elif cols != header:
            raise ValueError(
                "Logger exports have different columns. Re-export all periods with "
                "the same (current) TradeLogger.mqh version."
            )
        frames.append(df)

    if header is None:
        raise ValueError("No CSV files to combine.")

    combined = pd.concat(frames, ignore_index=True)

    if "symbol" in combined.columns:
        combined["symbol"] = combined["symbol"].map(symbol_base)
        bases = sorted({s for s in combined["symbol"].unique() if s})
        if len(bases) > 1:
            raise ValueError("Mixed instruments: " + ", ".join(bases))

    combined = combined.drop_duplicates(keep="first")
    combined = combined.sort_values("time")  # "YYYY.MM.DD HH:MM:SS" sorts lexicographically
    combined.to_csv(out_path, index=False)

    symbol = bases[0] if (len(bases) == 1) else None
    return {"n_trades": len(combined), "symbol": symbol}
