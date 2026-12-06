""".set export for simple rules (V2).

A .set file is a plain-text list of "Key=Value" input parameters. We generate the
Sefa rule inputs and merge them into a trader's existing .set without touching
their other settings.
"""

from __future__ import annotations

from typing import List

from . import constants as C
from .rules import Rule

NL = chr(10)

# f[] order used by TradeLogger.mqh TL_Features (slot -> feature name).
LOGGER_FEATURE_ORDER: List[str] = list(C.FEATURE_COLUMNS[1:])
FEATURE_SLOT = {name: i for i, name in enumerate(LOGGER_FEATURE_ORDER)}

MODE_SMART = 0
MODE_RULES = 1


def feature_slot(name: str) -> int:
    return FEATURE_SLOT.get(name, -1)


def rules_to_set(rules: List[Rule], mode: int = MODE_RULES) -> str:
    """Render the Sefa rule inputs as .set lines (two rule slots)."""
    lines = [f"TF_Mode={mode}"]
    for i in range(2):
        n = i + 1
        if i < len(rules):
            r = rules[i]
            lines.append(f"TF_R{n}Feature={feature_slot(r.feature)}")
            lines.append(f"TF_R{n}Dir={r.direction}")
            lines.append(f"TF_R{n}Op={1 if r.operator == '>=' else 0}")
            lines.append(f"TF_R{n}Threshold={float(r.threshold):.6f}")
        else:
            lines.append(f"TF_R{n}Feature=-1")
    return NL.join(lines)


def merge_set(existing_text: str, rules: List[Rule], mode: int = MODE_RULES) -> str:
    """Replace Sefa TF_* keys in an existing .set, preserving all other keys."""
    kept = []
    for line in existing_text.splitlines():
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith(";") and not stripped.startswith("["):
            key = stripped.split("=", 1)[0].strip()
            if key.startswith("TF_"):
                continue
        kept.append(line)
    block = rules_to_set(rules, mode)
    return NL.join(kept + [block]) if kept else block
