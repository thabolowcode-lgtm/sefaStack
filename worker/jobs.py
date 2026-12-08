"""RQ job: download the CSV, run the ml pipeline, store artifacts and decisions."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "api"))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.config import settings
from app.store import SupabaseStore
from sefastack.combine import combine_csvs
from sefastack.pipeline import run_pipeline


async def _run(store: SupabaseStore, run_id: str, dataset_storage_path: str) -> None:
    run_row = await store.get_run_by_id(run_id)
    if not run_row:
        raise RuntimeError(f"run {run_id} not found")

    await store.update_run(run_id, {"status": "training"})

    data = await store.download_bytes(settings.datasets_bucket, dataset_storage_path)
    workdir = Path(tempfile.mkdtemp(prefix="sefastack-"))
    csv_path = workdir / "input.csv"
    csv_path.write_bytes(data)

    # Model update: retrain on the parent model's full training data + the new trades.
    parent_run_id = run_row.get("parent_run_id")
    update_mode = run_row.get("update_mode") or "new_trades"
    if parent_run_id and update_mode != "appended":
        parent = await store.get_run_by_id(parent_run_id)
        parent_ds = await store.get_dataset(parent["dataset_id"]) if (parent and parent.get("dataset_id")) else None
        if not parent or not parent_ds:
            raise RuntimeError(f"parent model {parent_run_id} or its dataset is missing")
        previous_data = await store.download_bytes(settings.datasets_bucket, parent_ds["storage_path"])
        previous_csv = workdir / "previous.csv"
        previous_csv.write_bytes(previous_data)
        combined_path = workdir / "combined.csv"
        combined = combine_csvs([str(previous_csv), str(csv_path)], str(combined_path))
        combined_id = str(uuid4())
        combined_storage = f"{run_row['user_id']}/{run_row['project_id']}/{combined_id}.csv"
        await store.upload_bytes(settings.datasets_bucket, combined_storage, combined_path.read_bytes(), "text/csv")
        await store.create_dataset(
            {
                "id": combined_id,
                "project_id": run_row["project_id"],
                "user_id": run_row["user_id"],
                "filename": "combined_training_data.csv",
                "description": "Combined training data (model v" + str(run_row.get("version", 1)) + ")",
                "storage_path": combined_storage,
                "symbol": combined.get("symbol") or parent_ds.get("symbol"),
                "n_trades": combined["n_trades"],
                "status": "ready",
            }
        )
        await store.update_run(run_id, {"dataset_id": combined_id})
        csv_path = combined_path

    result = run_pipeline(
        csv_path=str(csv_path),
        out_dir=str(workdir / "out"),
        groups=run_row.get("groups") or None,
        seed=int(run_row.get("seed", 0)),
        timeframe=run_row.get("timeframe"),
        with_ablation=False,
        with_walk_forward=True,
    )

    if not result.get("ok"):
        stage = str(result.get("stage") or "validation")
        detail = ""
        vr = result.get("validation") or {}
        errs = vr.get("errors") or []
        if errs:
            first = errs[0]
            detail = str(first.get("message") or "invalid data")
            if first.get("row"):
                detail += " (row " + str(first["row"]) + ")"
        await store.update_run(run_id, {"status": "failed", "error": (stage + " failed: " + detail) if detail else (stage + " failed")})
        return

    export = result["export"]

    report = result["report"]
    selected = report["final_test"]["selected"]
    verdict = selected["verdict"]["label"]
    threshold = selected["model"]["threshold"]

    base = f"{run_row['user_id']}/{run_id}"
    tree_name = os.path.basename(export["paths"]["trees"])
    for local_name, mime in (
        ("model.onnx", "application/octet-stream"),
        (tree_name, "text/plain"),
        ("metadata.json", "application/json"),
        ("TradeFilterConfig.mqh", "text/plain"),
    ):
        src = workdir / "out" / local_name
        if src.exists():
            await store.upload_bytes(settings.models_bucket, f"{base}/{local_name}", src.read_bytes(), mime)

    decisions = []
    for pt in selected.get("per_trade", []):
        decisions.append(
            {
                "run_id": run_id,
                "user_id": run_row["user_id"],
                "trade_time": pt["time"],
                "direction": pt["direction"],
                "score": pt["score"],
                "decision": pt["decision"],
                "win": pt["win"],
                "net_profit": pt["net_profit"],
                "top_drivers": pt["top_drivers"],
            }
        )
    await store.insert_trade_decisions(decisions)

    await store.create_model(
        {
            "run_id": run_id,
            "user_id": run_row["user_id"],
            "model_path": f"{base}/model.onnx",
            "metadata": json.loads((workdir / "out" / "metadata.json").read_text()),
            "threshold": threshold,
            "verdict": verdict,
        }
    )

    await store.update_run(
        run_id,
        {
            "status": "ready",
            "verdict": verdict,
            "threshold": threshold,
            "expectancy": selected["model"]["metrics"]["expectancy"],
            "net_profit": selected["model"]["metrics"]["net_profit"],
            "n_kept": selected["model"]["n_kept"],
            "report": report,
            "model_path": f"{base}/model.onnx",
            "metadata_path": f"{base}/metadata.json",
            "config_path": f"{base}/TradeFilterConfig.mqh",
            "n_trades": result.get("validation", {}).get("n_trades"),
            "completed_at": "now()",
        },
    )
    # Best-effort: populate the tree-file path. Requires migration 000004
    # (runs.tree_path); skip silently until that column exists.
    try:
        await store.update_run(run_id, {"tree_path": f"{base}/{tree_name}"})
    except Exception:  # noqa: BLE001
        pass


def run_training_job(run_id: str, dataset_storage_path: str) -> None:
    store = SupabaseStore()
    try:
        asyncio.run(_run(store, run_id, dataset_storage_path))
    except Exception as exc:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        message = (str(exc) or exc.__class__.__name__).strip()
        asyncio.run(store.update_run(run_id, {"status": "failed", "error": message[:2000]}))
