"""Combine single-symbol TradeFilterConfig.mqh files into one multi-symbol config.

Usage:
    python scripts/build_multi_symbol.py A.mqh B.mqh C.mqh -o TradeFilterConfig.mqh

(You can also download the combined config straight from the app - see the
"Combine models" button on a project page.)
"""

from __future__ import annotations

import argparse
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_ML = os.path.join(_ROOT, "ml")
if _ML not in sys.path:
    sys.path.insert(0, _ML)

from sefastack.multisymbol import combine_configs  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Combine single-symbol TradeFilterConfig.mqh files")
    ap.add_argument("configs", nargs="+", help="one or more single-symbol TradeFilterConfig.mqh files")
    ap.add_argument("-o", "--out", default="TradeFilterConfig.mqh")
    args = ap.parse_args()

    texts = []
    for p in args.configs:
        with open(p, encoding="utf-8") as f:
            texts.append(f.read())

    try:
        out = combine_configs(texts)
    except ValueError as exc:
        print("Error: " + str(exc))
        return 1

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(out)
    print("wrote " + args.out + " (" + str(len(texts)) + " models)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
