"""End-to-end orchestration: validate -> split -> train -> report -> export.

Pure and web-free: the worker and the CLI both call run_pipeline().
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import constants as C
from .constants import normalize_groups
from .export import export
from .reproducibility import library_versions
from .report import build_apply_results, build_final_report, feature_drift, run_ablation, walk_forward_eval
from .splitting import split
from .training import GRID, train_model
from .validation import validate

SPLIT_FRACS = {"train": 0.6, "compare": 0.2, "test": 0.2}
MIN_KEEP_FRAC = 0.3


def _default_json(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is None or isinstance(o, (str, bool, int, float)):
        return o
    return str(o)


def write_json(obj: object, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, default=_default_json)


def _config_dict(groups: List[str], selected) -> Dict[str, object]:
    return {
        "schema_version": 1,
        "feature_version": C.FEATURE_VERSION,
        "groups": groups,
        "seed": selected.seed,
        "best_params": selected.best_params,
        "n_estimators": selected.n_estimators,
        "cv_auc": selected.cv_auc,
        "grid": GRID,
        "min_keep_frac": MIN_KEEP_FRAC,
        "split_fracs": SPLIT_FRACS,
        "target_opset": 13,
        "libraries": library_versions(),
    }


def run_pipeline(
    csv_path: str,
    out_dir: str,
    groups: Optional[List[str]] = None,
    seed: int = 0,
    timeframe: Optional[str] = None,
    with_ablation: bool = False,
    with_walk_forward: bool = False,
    locked: bool = False,
) -> Dict[str, object]:
    """Run the full V1 pipeline and write report.json + model artifacts to out_dir."""
    os.makedirs(out_dir, exist_ok=True)

    vr = validate(csv_path)
    if not vr.ok:
        return {"ok": False, "stage": "validation", "validation": vr.to_dict()}

    df = vr.data
    symbol = vr.symbol
    data_hash = vr.data_hash
    sp = split(df, train_frac=SPLIT_FRACS["train"], compare_frac=SPLIT_FRACS["compare"], test_frac=SPLIT_FRACS["test"])

    sel_groups = normalize_groups(groups)
    selected = train_model(sp.train, sp.compare, sel_groups, seed)

    if sel_groups == list(C.ALL_GROUPS):
        all_groups_model = selected
    else:
        all_groups_model = train_model(sp.train, sp.compare, list(C.ALL_GROUPS), seed)

    config = _config_dict(sel_groups, selected)
    report = build_final_report(sp, selected, all_groups_model, seed, symbol, timeframe, data_hash, config)
    report["apply_results"] = build_apply_results(sp, selected)
    report["drift"] = feature_drift(sp.train, sp.test, selected.features)
    if with_walk_forward:
        report["walk_forward"] = walk_forward_eval(df, sel_groups, seed)

    verdict_label = report["final_test"]["selected"].get("verdict", {}).get("label", "inconclusive")

    exp = export(
        model=selected.model,
        features=selected.features,
        threshold=selected.threshold,
        test_df=sp.test,
        out_dir=out_dir,
        symbol=symbol,
        timeframe=timeframe,
        seed=seed,
        data_hash=data_hash,
        config=config,
        verdict_label=verdict_label,
    )

    ablation = run_ablation(sp.train, sp.compare, sel_groups, seed) if with_ablation else None

    result: Dict[str, object] = {
        "ok": True,
        "validation": vr.to_dict(),
        "report": report,
        "ablation": ablation,
        "export": exp,
    }
    write_json(result, os.path.join(out_dir, "report.json"))
    return result
