"""Command-line interface for SefaStack V1.

Runs the exact same code as the worker: validate, split, train, report, export.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import constants as C
from .constants import normalize_groups
from .pipeline import run_pipeline, write_json
from .report import run_ablation
from .splitting import split
from .synthetic import generate_sample
from .training import train_model
from .validation import validate


def _print_issues(title: str, issues) -> None:
    if not issues:
        return
    print(f"{title}:")
    for it in issues:
        row = f"line {it.row}" if it.row is not None else "file"
        print(f"  [{row}] {it.message}")


def cmd_validate(args) -> int:
    vr = validate(args.csv)
    _print_issues("Errors", vr.errors)
    _print_issues("Warnings", vr.warnings)
    print(f"Validation: {'OK' if vr.ok else 'FAILED'} ({vr.n_trades} trades, symbol={vr.symbol})")
    return 0 if vr.ok else 1


def cmd_sample(args) -> int:
    generate_sample(args.out, n_trades=args.n, seed=args.seed, symbol=args.symbol)
    print(f"wrote {args.out}")
    return 0


def cmd_experiment(args) -> int:
    """Train on the training period and report comparison-only results (no final test)."""
    vr = validate(args.csv)
    if not vr.ok:
        _print_issues("Errors", vr.errors)
        return 1
    sp = split(vr.data)
    groups = normalize_groups(args.groups)
    model = train_model(sp.train, sp.compare, groups, args.seed)
    out = {
        "groups": model.groups,
        "features": model.features,
        "cv_auc": model.cv_auc,
        "best_params": model.best_params,
        "n_estimators": model.n_estimators,
        "threshold": model.threshold,
        "comparison_keep_frac": model.compare_keep_frac,
        "comparison_expectancy": model.compare_expectancy,
        "split": sp.summary(),
    }
    if args.ablation:
        out["ablation"] = run_ablation(sp.train, sp.compare, groups, args.seed)
    print(json.dumps(out, indent=2))
    return 0


def cmd_run(args) -> int:
    result = run_pipeline(
        csv_path=args.csv,
        out_dir=args.out,
        groups=args.groups,
        seed=args.seed,
        timeframe=args.timeframe,
        with_ablation=args.ablation,
    )
    if not result["ok"]:
        vr = result["validation"]
        _print_issues("Errors", vr["errors"])
        _print_issues("Warnings", vr["warnings"])
        print("Pipeline stopped at validation.")
        return 1

    rep = result["report"]
    ft = rep["final_test"]
    sel = ft["selected"]
    verdict = sel.get("verdict", {})
    exp = result["export"]

    print("=== SefaStack V1 run ===")
    print(f"symbol={rep.get('symbol')} timeframe={rep.get('timeframe')} trades={rep['split']}")
    u = ft["unfiltered"]
    m = sel.get("model", {})
    print("Unfiltered final-test expectancy:", u["expectancy"])
    print("Selected  final-test expectancy:", m.get("metrics", {}).get("expectancy"))
    print("Verdict:", verdict.get("label"), "-", verdict.get("reason"))
    print("ONNX parity:", "PASS" if exp.get("parity_ok") else "FAIL", f"(max abs diff {exp.get('max_abs_diff')})")
    if exp.get("parity_ok"):
        for k, p in exp["paths"].items():
            print(f"  {k}: {p}")
    print("Report written to:", args.out + "/report.json")

    if not exp.get("parity_ok"):
        print("ERROR: ONNX parity failed; model download blocked.")
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sefastack", description="SefaStack V1 trade-filter pipeline")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="Validate a v4 CSV")
    v.add_argument("--csv", required=True)
    v.set_defaults(func=cmd_validate)

    s = sub.add_parser("sample", help="Generate a synthetic sample CSV")
    s.add_argument("--out", default="sample_v4.csv")
    s.add_argument("--n", type=int, default=1500)
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--symbol", default="EURUSD")
    s.set_defaults(func=cmd_sample)

    e = sub.add_parser("experiment", help="Train + comparison-only results (no final test)")
    e.add_argument("--csv", required=True)
    e.add_argument("--groups", default=None, help="comma-separated group keys")
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--ablation", action="store_true")
    e.set_defaults(func=cmd_experiment)

    r = sub.add_parser("run", help="Full pipeline: validate, split, train, report, export")
    r.add_argument("--csv", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--groups", default=None, help="comma-separated group keys (default: all)")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--timeframe", default="H1")
    r.add_argument("--ablation", action="store_true")
    r.set_defaults(func=cmd_run)
    return p


def _split_groups(s: Optional[str]) -> Optional[List[str]]:
    if s is None:
        return None
    return [g.strip() for g in s.split(",") if g.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(args, "groups"):
        args.groups = _split_groups(args.groups)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
