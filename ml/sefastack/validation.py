"""CSV validation for the v4/v5 logger contract.

Every check that can point at a row reports the 1-based file line number
(header = line 1, first data row = line 2) and a plain fix.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np
import pandas as pd

from . import constants as C
from .reproducibility import sha256_file


@dataclass
class Issue:
    row: Optional[int]  # 1-based file line number (None = file-level)
    message: str
    field: Optional[str] = None

    def to_dict(self):
        return {"row": self.row, "message": self.message, "field": self.field}


@dataclass
class ValidationResult:
    ok: bool
    errors: List[Issue] = field(default_factory=list)
    warnings: List[Issue] = field(default_factory=list)
    data: Optional[pd.DataFrame] = None
    symbol: Optional[str] = None
    n_trades: int = 0
    data_hash: Optional[str] = None

    def to_dict(self):
        return {
            "ok": self.ok,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
            "symbol": self.symbol,
            "n_trades": self.n_trades,
            "data_hash": self.data_hash,
        }


def _line(idx: int) -> int:
    # df index 0 is the first data row, which is file line 2.
    return int(idx) + 2


def _rows_of(mask: pd.Series, limit: int = 10) -> List[int]:
    idx = np.flatnonzero(mask.to_numpy() if hasattr(mask, "to_numpy") else np.asarray(mask))
    return [_line(int(i)) for i in idx[:limit]]


def validate(path: str) -> ValidationResult:
    result = ValidationResult(ok=False)

    if not os.path.exists(path):
        result.errors.append(Issue(None, "File does not exist.", None))
        return result

    size = os.path.getsize(path)
    if size > C.MAX_FILE_BYTES:
        result.errors.append(
            Issue(
                None,
                f"File is {size} bytes, over the {C.MAX_FILE_BYTES}-byte (20 MB) limit. "
                "Split the backtest into smaller exports.",
            )
        )
        return result

    result.data_hash = sha256_file(path)

    # --- header / columns -------------------------------------------------
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            header_line = f.readline().rstrip("\r\n")
    except Exception as exc:  # pragma: no cover - defensive
        result.errors.append(Issue(None, f"Could not read file: {exc}"))
        return result

    header_cols = [c.strip() for c in header_line.split(",")]
    v3_cols = [c for c in C.V4_COLUMNS if c != "exit_time"]
    if header_cols == v3_cols:
        result.errors.append(
            Issue(
                1,
                "This CSV is the v3 format (it is missing the exit_time column). "
                "Re-export with the current TradeLogger.mqh (v4 or v5), which adds exit_time.",
                "header",
            )
        )
        return result
    if header_cols == C.V4_COLUMNS:
        is_v5 = False
    elif header_cols == C.V5_COLUMNS:
        is_v5 = True
    else:
        result.errors.append(
            Issue(
                1,
                "Columns are wrong or out of order. "
                f"Expected v4: {', '.join(C.V4_COLUMNS)} or v5: {', '.join(C.V5_COLUMNS)}. "
                f"Got: {', '.join(header_cols) if header_cols else '(empty)'}.",
                "header",
            )
        )
        return result

    # --- read everything as strings for precise error detection ----------
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    except Exception as exc:
        result.errors.append(Issue(None, f"Could not parse CSV: {exc}"))
        return result

    if len(df) == 0:
        result.errors.append(Issue(None, "The CSV has a header but no trade rows."))
        return result

    errors: List[Issue] = result.errors
    n = len(df)

    # --- feature version -------------------------------------------------
    bad_ver = ~df["feature_version"].isin(list(C.ACCEPTED_FEATURE_VERSIONS))
    if bad_ver.any():
        rows = _rows_of(bad_ver)
        errors.append(
            Issue(
                rows[0],
                f"feature_version must be v4 or v5; "
                f"found other values on {int(bad_ver.sum())} row(s), e.g. line(s) {rows}. "
                "Re-export with the current logger.",
                "feature_version",
            )
        )

    # --- numeric parsing -------------------------------------------------
    parsed: dict = {}
    for col in C.NUMERIC_COLUMNS:
        vals = pd.to_numeric(df[col], errors="coerce")
        bad = vals.isna() & (df[col].str.strip() != "")
        if bad.any():
            rows = _rows_of(bad)
            errors.append(
                Issue(
                    rows[0],
                    f"Column {col!r} has non-numeric values on {int(bad.sum())} row(s), e.g. line(s) {rows}. "
                    "Use a number (no currency sign, comma or blank).",
                    col,
                )
            )
        parsed[col] = vals
        # empty strings also become NaN -> treat as non-numeric
        empty = df[col].str.strip() == ""
        if empty.any():
            rows = _rows_of(empty)
            errors.append(
                Issue(
                    rows[0],
                    f"Column {col!r} is empty on {int(empty.sum())} row(s), e.g. line(s) {rows}. "
                    "Fill in the missing number.",
                    col,
                )
            )

    # --- infinite values -------------------------------------------------
    for col in C.NUMERIC_COLUMNS:
        vals = parsed[col]
        inf = np.isinf(vals.to_numpy(dtype=float))
        if inf.any():
            rows = _rows_of(pd.Series(inf))
            errors.append(
                Issue(
                    rows[0],
                    f"Column {col!r} has infinite values on {int(inf.sum())} row(s), e.g. line(s) {rows}. "
                    "Remove rows with divide-by-zero or unbounded values.",
                    col,
                )
            )

    # --- integer / range constraints ------------------------------------
    direction = parsed["direction"]
    bad_dir = ~direction.isin([1, -1]) & ~direction.isna()
    if bad_dir.any():
        rows = _rows_of(bad_dir)
        errors.append(
            Issue(rows[0], f"direction must be 1 or -1; found other values, e.g. line(s) {rows}.", "direction")
        )

    win = parsed["win"]
    bad_win = ~win.isin([0, 1]) & ~win.isna()
    if bad_win.any():
        rows = _rows_of(bad_win)
        errors.append(
            Issue(rows[0], f"win must be 0 or 1; found other values, e.g. line(s) {rows}.", "win")
        )

    hour = parsed["hour"]
    bad_hour = (hour < 0) | (hour > 23) | (hour != np.floor(hour))
    bad_hour = bad_hour & ~hour.isna()
    if bad_hour.any():
        rows = _rows_of(bad_hour)
        errors.append(Issue(rows[0], f"hour must be an integer 0-23, e.g. line(s) {rows}.", "hour"))

    weekday = parsed["weekday"]
    bad_wd = (weekday < 0) | (weekday > 6) | (weekday != np.floor(weekday))
    bad_wd = bad_wd & ~weekday.isna()
    if bad_wd.any():
        rows = _rows_of(bad_wd)
        errors.append(Issue(rows[0], f"weekday must be an integer 0-6, e.g. line(s) {rows}.", "weekday"))

    # --- timestamps ------------------------------------------------------
    time = pd.to_datetime(df["time"], format=C.TIME_FORMAT, errors="coerce")
    bad_time = time.isna()
    if bad_time.any():
        rows = _rows_of(bad_time)
        errors.append(
            Issue(
                rows[0],
                f"time must look like yyyy.mm.dd hh:mm:ss, e.g. line(s) {rows}. "
                "Use broker server time in that exact format.",
                "time",
            )
        )

    exit_time = pd.to_datetime(df["exit_time"], format=C.TIME_FORMAT, errors="coerce")
    bad_exit = exit_time.isna()
    if bad_exit.any():
        rows = _rows_of(bad_exit)
        errors.append(
            Issue(
                rows[0],
                f"exit_time must look like yyyy.mm.dd hh:mm:ss, e.g. line(s) {rows}. ",
                "exit_time",
            )
        )

    # --- exit before entry ----------------------------------------------
    exited_before = exit_time < time
    if exited_before.any():
        rows = _rows_of(exited_before)
        errors.append(
            Issue(
                rows[0],
                f"exit_time is before time (entry) on {int(exited_before.sum())} row(s), e.g. line(s) {rows}. "
                "The logger records entry and exit in broker server time; re-export.",
                "exit_time",
            )
        )

    # --- mixed symbols ---------------------------------------------------
    symbols = df["symbol"].astype(str).str.strip()
    unique_symbols = sorted(set(s for s in symbols.unique() if s != ""))
    if len(unique_symbols) > 1:
        errors.append(
            Issue(
                None,
                f"Mixed symbols found: {', '.join(unique_symbols)}. "
                "V1 trains one symbol per project; export each symbol separately.",
                "symbol",
            )
        )
    elif len(unique_symbols) == 0:
        errors.append(Issue(None, "symbol column is empty on every row.", "symbol"))

    # --- win agrees with net_profit -------------------------------------
    net = parsed["net_profit"]
    win_expected = (net > 0).astype(int)
    disagree = (~net.isna()) & (~win.isna()) & (win_expected != win.astype(int))
    if disagree.any():
        rows = _rows_of(disagree)
        errors.append(
            Issue(
                rows[0],
                f"win disagrees with net_profit on {int(disagree.sum())} row(s), e.g. line(s) {rows}. "
                "win must be 1 when net_profit > 0, otherwise 0.",
                "win",
            )
        )

    # --- exit-as-entry mirror (the logger recorded an exit as a new entry) ---
    et = exit_time.to_numpy()
    tm = time.to_numpy()
    dr = direction.to_numpy(dtype=float)
    nt = net.to_numpy(dtype=float)
    valid = (~np.isnat(et)) & (~np.isnat(tm)) & (~np.isnan(dr)) & (~np.isnan(nt))
    zero_dur = valid & (et == tm)
    if zero_dur.any():
        nz = valid & ~zero_dur
        key_set = set()
        for j in np.flatnonzero(nz):
            key_set.add((et[j], int(dr[j]), round(float(nt[j]), 2)))
        phantom = np.zeros(len(df), dtype=bool)
        for i in np.flatnonzero(zero_dur):
            if (tm[i], -int(dr[i]), round(float(nt[i]), 2)) in key_set:
                phantom[i] = True
        if phantom.any():
            rows = _rows_of(pd.Series(phantom))
            errors.append(
                Issue(
                    rows[0],
                    f"{int(phantom.sum())} row(s) look like an exit logged as a new entry "
                    f"(zero duration and mirrors another trade), e.g. line(s) {rows}. "
                    "Re-export with the fixed TradeLogger.mqh that records only DEAL_ENTRY_IN deals.",
                    "exit_time",
                )
            )

    # --- duplicate positions (v5 position_id) -----------------------------
    if is_v5:
        pos_ids = df["position_id"].astype(str).str.strip()
        dup_pos = (pos_ids != "") & pos_ids.duplicated(keep=False)
        if dup_pos.any():
            rows = _rows_of(dup_pos)
            errors.append(
                Issue(
                    rows[0],
                    f"Duplicate position_id on {int(dup_pos.sum())} row(s), e.g. line(s) {rows}. "
                    "The same position was logged more than once (an exit recorded as a new entry, "
                    "or unsupported scaling-in). Re-export with the fixed logger.",
                    "position_id",
                )
            )

    # --- stop early on errors -------------------------------------------
    if errors:
        result.errors = errors
        return result

    # --- build a clean typed frame --------------------------------------
    clean = pd.DataFrame(index=df.index)
    clean["time"] = time
    clean["exit_time"] = exit_time
    clean["symbol"] = symbols
    clean["direction"] = direction.astype(int)
    for col in C.FEATURE_COLUMNS:
        if col == "direction":
            continue
        clean[col] = parsed[col].astype(float)
    clean["net_profit"] = net.astype(float)
    clean["win"] = win.astype(int)

    result.ok = True
    result.data = clean
    result.n_trades = len(clean)
    result.symbol = unique_symbols[0] if unique_symbols else None

    # --- trade count -----------------------------------------------------
    if result.n_trades < C.MIN_TRADES:
        result.ok = False
        result.errors.append(
            Issue(
                None,
                f"Only {result.n_trades} trades; at least {C.MIN_TRADES} are required to train a filter. "
                "Run a longer backtest.",
            )
        )
        return result
    if result.n_trades < C.WARN_TRADES:
        result.warnings.append(
            Issue(
                None,
                f"Only {result.n_trades} trades (below {C.WARN_TRADES}). "
                "Results will be less reliable; consider a longer backtest.",
            )
        )

    # --- duplicates ------------------------------------------------------
    dup_cols = ["time", "symbol", "direction", "exit_time", "net_profit"]
    dup = clean.duplicated(subset=dup_cols, keep=False)
    if dup.any():
        result.warnings.append(
            Issue(
                None,
                f"{int(dup.sum())} row(s) look like duplicate trades (same time, symbol, direction, exit and profit). "
                "Check that the same deal was not logged twice.",
            )
        )

    # --- class balance ---------------------------------------------------
    win_rate = float(clean["win"].mean())
    if win_rate < 0.2 or win_rate > 0.8:
        result.warnings.append(
            Issue(
                None,
                f"One class is under 20% (win rate {win_rate:.1%}). "
                "A very imbalanced sample may produce an unreliable model.",
            )
        )

    return result
