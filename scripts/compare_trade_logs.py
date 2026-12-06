"""Compare two MT5 trade logs and report deal differences.

Matches deals on (time, direction, volume) by default. The patched EA must
produce the same deals, times, prices and sizes as the original.

Usage:
  python scripts/compare_trade_logs.py original.csv patched.csv
"""
from __future__ import annotations

import csv
import sys


def _find(cols, *names):
    lowered = [c.strip().lower() for c in cols]
    for n in names:
        if n in lowered:
            return cols[lowered.index(n)]
    return None


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        rows = list(reader)
    time_col = _find(cols, "time", "entry_time", "deal_time", "open_time")
    dir_col = _find(cols, "direction", "dir", "type")
    vol_col = _find(cols, "volume", "lots", "size")
    price_col = _find(cols, "price", "open_price", "entry_price")
    keys = []
    for r in rows:
        keys.append((
            r.get(time_col, "") if time_col else "",
            r.get(dir_col, "") if dir_col else "",
            r.get(vol_col, "") if vol_col else "",
            r.get(price_col, "") if price_col else "",
        ))
    return keys


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: python scripts/compare_trade_logs.py original.csv patched.csv")
        return 1
    a = load(sys.argv[1])
    b = load(sys.argv[2])
    set_a = set(a)
    set_b = set(b)
    only_a = [k for k in a if k not in set_b]
    only_b = [k for k in b if k not in set_a]
    print("original deals:", len(a))
    print("patched deals: ", len(b))
    print("only in original:", len(only_a))
    print("only in patched: ", len(only_b))
    if not only_a and not only_b:
        print("MATCH: same deals, times, prices and sizes.")
        return 0
    print("MISMATCH: deal sets differ.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
