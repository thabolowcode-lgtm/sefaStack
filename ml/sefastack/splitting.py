"""Leakage-safe chronological split with exit-time overlap removal."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

import pandas as pd


@dataclass
class Split:
    train: pd.DataFrame
    compare: pd.DataFrame
    test: pd.DataFrame
    train_dropped: int = 0
    compare_dropped: int = 0
    boundaries: Dict[str, Optional[str]] = field(default_factory=dict)

    def summary(self) -> Dict[str, object]:
        return {
            "train_trades": int(len(self.train)),
            "compare_trades": int(len(self.compare)),
            "test_trades": int(len(self.test)),
            "train_dropped_overlap": self.train_dropped,
            "compare_dropped_overlap": self.compare_dropped,
            "compare_start": self.boundaries.get("compare_start"),
            "test_start": self.boundaries.get("test_start"),
        }


def split(
    data: pd.DataFrame,
    train_frac: float = 0.6,
    compare_frac: float = 0.2,
    test_frac: float = 0.2,
) -> Split:
    """Split rows by entry time, never shuffling.

    Rows are sorted by entry time. The first train_frac of rows become the
    training period, the next compare_frac the comparison period, and the last
    test_frac the final test. A trade whose exit_time overlaps the start of the
    next period is dropped from the earlier period so its outcome cannot leak
    into a period it was still open into.
    """
    total = train_frac + compare_frac + test_frac
    df = data.sort_values("time").reset_index(drop=True)

    n = len(df)
    i_train = int(round(n * train_frac / total))
    i_compare = int(round(n * (train_frac + compare_frac) / total))

    train = df.iloc[:i_train]
    compare = df.iloc[i_train:i_compare]
    test = df.iloc[i_compare:]

    compare_start = compare["time"].min() if len(compare) else pd.NaT
    test_start = test["time"].min() if len(test) else pd.NaT

    # Drop earlier-period trades whose exit overlaps the next period start.
    if len(train) and pd.notna(compare_start):
        keep = train["exit_time"] < compare_start
        train_dropped = int((~keep).sum())
        train = train[keep]
    else:
        train_dropped = 0

    if len(compare) and pd.notna(test_start):
        keep = compare["exit_time"] < test_start
        compare_dropped = int((~keep).sum())
        compare = compare[keep]
    else:
        compare_dropped = 0

    boundaries = {
        "compare_start": None if pd.isna(compare_start) else str(compare_start),
        "test_start": None if pd.isna(test_start) else str(test_start),
    }

    return Split(
        train=train.reset_index(drop=True),
        compare=compare.reset_index(drop=True),
        test=test.reset_index(drop=True),
        train_dropped=train_dropped,
        compare_dropped=compare_dropped,
        boundaries=boundaries,
    )
