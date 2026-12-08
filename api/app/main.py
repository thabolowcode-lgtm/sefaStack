"""SefaStack API - FastAPI entrypoint."""

from __future__ import annotations

import io
import os
import tempfile
import zipfile
from typing import List, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from .auth import get_current_user
from .config import settings
from .deepseek import generate_insights, modify_ea, modify_ea_logger
from . import llm
from .queue import enqueue_training
from .schemas import AiSettingsOut, AiSettingsUpdate, CombineConfigRequest, DatasetOut, EaModifyRequest, EaModifyResponse, HealthOut, InsightResponse, ProductionSetRequest, ProjectCreate, ProjectOut, ProjectUpdate, RunCreate, RunOut, SetMergeRequest, ValidationOut
from .security import modify_limiter, run_limiter, upload_limiter
from .store import SupabaseStore

app = FastAPI(title="SefaStack API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("WEB_ORIGIN", "http://localhost:3000")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Stock MQL5 include files served for download (the canonical copies in mql5/).
_MQL5_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "mql5"))
_MQL5_FILES = frozenset({"TradeLogger.mqh", "TradeFilter.mqh"})


def get_store() -> SupabaseStore:
    return SupabaseStore()


async def _ai_config(store: SupabaseStore, user_id: str) -> dict:
    """Fetch the user's sefaAI provider/key/model (falls back to server default)."""
    try:
        return await store.get_ai_settings(user_id)
    except Exception:  # noqa: BLE001 - column may be missing until migration 000010
        return {"provider": "deepseek", "api_key": "", "model": ""}


def _project_out(row: dict) -> ProjectOut:
    return ProjectOut(
        id=row["id"],
        name=row["name"],
        description=row.get("description"),
        symbol=row["symbol"],
        timeframe=row["timeframe"],
        production_run_id=row.get("production_run_id"),
        created_at=str(row.get("created_at", "")),
    )


def _dataset_out(row: dict) -> DatasetOut:
    return DatasetOut(
        id=row["id"],
        project_id=row["project_id"],
        filename=row["filename"],
        description=row.get("description"),
        status=row.get("status", "uploaded"),
        symbol=row.get("symbol"),
        n_trades=row.get("n_trades"),
        validation=row.get("validation"),
        created_at=str(row.get("created_at", "")),
    )


def _run_out(row: dict) -> RunOut:
    return RunOut(
        id=row["id"],
        project_id=row["project_id"],
        dataset_id=row["dataset_id"],
        status=row["status"],
        seed=row.get("seed", 0),
        groups=row.get("groups", []),
        threshold=row.get("threshold"),
        verdict=row.get("verdict"),
        expectancy=row.get("expectancy"),
        net_profit=row.get("net_profit"),
        n_kept=row.get("n_kept"),
        locked=row.get("locked", False),
        contaminated=row.get("contaminated", False),
        error=row.get("error"),
        notes=row.get("notes"),
        insight=row.get("insight"),
        parent_run_id=row.get("parent_run_id"),
        version=row.get("version", 1),
        n_trades=row.get("n_trades"),
        created_at=str(row.get("created_at", "")),
    )


def _insight_summary(row: dict, report: dict) -> Dict[str, object]:
    """Build a compact summary of a run for the sefaAI insight generator."""
    ft = report.get("final_test", {})
    sel = ft.get("selected", {})
    unf = ft.get("unfiltered", {})
    sel_model = sel.get("model", {})
    sel_metrics = sel_model.get("metrics", {})

    def _metrics(m: dict) -> Dict[str, object]:
        return {
            "trades": m.get("trades"),
            "win_rate": m.get("win_rate"),
            "net_profit": m.get("net_profit"),
            "expectancy": m.get("expectancy"),
            "profit_factor": m.get("profit_factor"),
            "max_drawdown": m.get("max_drawdown"),
        }

    return {
        "symbol": report.get("symbol"),
        "timeframe": report.get("timeframe"),
        "groups": sel_model.get("groups"),
        "threshold": sel_model.get("threshold"),
        "n_kept": sel_model.get("n_kept"),
        "verdict": sel.get("verdict", {}).get("label"),
        "unfiltered": _metrics(unf),
        "filtered": _metrics(sel_metrics),
        "feature_importance": (sel.get("feature_importance") or [])[:10],
    }


@app.get("/health", response_model=HealthOut)
async def health() -> HealthOut:
    return HealthOut()


@app.get("/api/mql5/{filename}")
async def download_mql5(filename: str) -> FileResponse:
    """Download a stock MQL5 include (TradeLogger.mqh / TradeFilter.mqh)."""
    if filename not in _MQL5_FILES:
        raise HTTPException(404, "File not found.")
    path = os.path.join(_MQL5_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(404, "File not found.")
    return FileResponse(path, media_type="text/plain", filename=filename)


@app.post("/api/projects", response_model=ProjectOut)
async def create_project(
    body: ProjectCreate,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> ProjectOut:
    row = await store.create_project(user["id"], body.name, body.symbol, body.timeframe, body.description)
    return _project_out(row)


@app.get("/api/projects", response_model=List[ProjectOut])
async def list_projects(user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> List[ProjectOut]:
    rows = await store.list_projects(user["id"])
    return [_project_out(r) for r in rows]


@app.get("/api/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> ProjectOut:
    row = await store.get_project(user["id"], project_id)
    if not row:
        raise HTTPException(404, "Project not found.")
    return _project_out(row)


@app.post("/api/projects/{project_id}/production", response_model=ProjectOut)
async def set_production(
    project_id: str,
    body: ProductionSetRequest,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> ProjectOut:
    """Mark a run as the production model (set it again on an older run to roll back)."""
    run = await store.get_run(user["id"], body.run_id)
    if not run or run.get("project_id") != project_id:
        raise HTTPException(404, "Run not found in this project.")
    if run.get("status") != "ready":
        raise HTTPException(409, "Only a ready model can be set as production.")
    row = await store.update_project(user["id"], project_id, {"production_run_id": body.run_id})
    if not row:
        raise HTTPException(404, "Project not found.")
    return _project_out(row)


@app.post("/api/runs/combine-config")
async def combine_config(
    body: CombineConfigRequest,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> Response:
    """Combine several ready models into one multi-symbol TradeFilterConfig.mqh."""
    from sefastack.multisymbol import combine_configs

    texts = []
    for run_id in body.run_ids:
        run = await store.get_run(user["id"], run_id)
        if not run or run.get("status") != "ready" or not run.get("config_path"):
            raise HTTPException(404, "Model not ready: " + run_id)
        raw = await store.download_bytes(settings.models_bucket, run["config_path"])
        texts.append(raw.decode("utf-8", errors="replace"))

    try:
        combined = combine_configs(texts)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    return Response(
        content=combined,
        media_type="text/plain",
        headers={"Content-Disposition": 'attachment; filename="TradeFilterConfig.mqh"'},
    )


@app.patch("/api/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str,
    body: ProjectUpdate,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> ProjectOut:
    row = await store.update_project(user["id"], project_id, body.model_dump(exclude_unset=True))
    if not row:
        raise HTTPException(404, "Project not found.")
    return _project_out(row)


@app.delete("/api/projects/{project_id}", status_code=204)
async def delete_project(project_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> None:
    await store.delete_project(user["id"], project_id)


@app.post("/api/validate", response_model=ValidationOut)
async def validate_csv(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
) -> ValidationOut:
    """Validate an upload without storing it (used by the upload screen)."""
    if not upload_limiter.allow(user["id"]):
        raise HTTPException(429, "Upload rate limit exceeded. Try again in a minute.")
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        return ValidationOut(ok=False, errors=[{"row": None, "message": "File is over the 20 MB limit.", "field": None}])
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        from sefastack.validation import validate

        vr = validate(tmp_path)
        return ValidationOut(
            ok=vr.ok,
            errors=[{"row": e.row, "message": e.message, "field": e.field} for e in vr.errors],
            warnings=[{"row": w.row, "message": w.message, "field": w.field} for w in vr.warnings],
            symbol=vr.symbol,
            n_trades=vr.n_trades,
        )
    finally:
        os.unlink(tmp_path)


@app.post("/api/projects/{project_id}/datasets", response_model=DatasetOut)
async def upload_dataset(
    project_id: str,
    timeframe: str,
    file: UploadFile = File(...),
    description: Optional[str] = None,
    filename: Optional[str] = None,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> DatasetOut:
    if not upload_limiter.allow(user["id"]):
        raise HTTPException(429, "Upload rate limit exceeded.")
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File over the 20 MB limit.")

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        from sefastack.validation import validate

        vr = validate(tmp_path)
    finally:
        os.unlink(tmp_path)

    dataset_id = str(uuid4())
    storage_path = f"{user['id']}/{project_id}/{dataset_id}.csv"

    if not vr.ok:
        row = await store.create_dataset(
            {
                "id": dataset_id,
                "project_id": project_id,
                "user_id": user["id"],
                "filename": filename or file.filename or "upload.csv",
                **( {"description": description} if description else {} ),
                "storage_path": storage_path,
                "status": "failed",
                "validation": {
                    "ok": False,
                    "errors": [{"row": e.row, "message": e.message, "field": e.field} for e in vr.errors],
                    "warnings": [{"row": w.row, "message": w.message, "field": w.field} for w in vr.warnings],
                },
            }
        )
        return _dataset_out(row)

    await store.upload_bytes(settings.datasets_bucket, storage_path, data, "text/csv")
    row = await store.create_dataset(
        {
            "id": dataset_id,
            "project_id": project_id,
            "user_id": user["id"],
            "filename": file.filename or "upload.csv",
            "storage_path": storage_path,
            "data_hash": vr.data_hash,
            "symbol": vr.symbol,
            "n_trades": vr.n_trades,
            "status": "ready",
            "validation": {
                "ok": True,
                "errors": [],
                "warnings": [{"row": w.row, "message": w.message, "field": w.field} for w in vr.warnings],
            },
        }
    )
    run_id = str(uuid4())
    await store.create_run(
        {
            "id": run_id,
            "project_id": project_id,
            "dataset_id": dataset_id,
            "user_id": user["id"],
            "groups": ["moving_averages", "momentum", "volatility", "trend_strength", "vwap", "context"],
            "timeframe": timeframe,
            "status": "queued",
        }
    )
    enqueue_training(run_id, storage_path)
    return _dataset_out(row)


@app.get("/api/projects/{project_id}/datasets", response_model=List[DatasetOut])
async def list_datasets(project_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> List[DatasetOut]:
    rows = await store.list_datasets(project_id)
    return [_dataset_out(r) for r in rows]


@app.post("/api/projects/{project_id}/runs", response_model=RunOut)
async def create_run(
    project_id: str,
    body: RunCreate,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> RunOut:
    if not run_limiter.allow(user["id"]):
        raise HTTPException(429, "Run rate limit exceeded.")
    ds_rows = await store.list_datasets(project_id)
    if body.dataset_id:
        ds = next((d for d in ds_rows if d.get("id") == body.dataset_id and d.get("status") == "ready"), None)
        if not ds:
            raise HTTPException(404, "Dataset not found or not ready.")
    else:
        ready = [d for d in ds_rows if d.get("status") == "ready"]
        if not ready:
            raise HTTPException(404, "No ready dataset for this project.")
        ds = ready[0]
    run_id = str(uuid4())
    run_row = {
        "id": run_id,
        "project_id": project_id,
        "dataset_id": ds["id"],
        "user_id": user["id"],
        "seed": body.seed,
        "groups": body.groups,
        "timeframe": body.timeframe,
        "status": "queued",
    }
    if body.notes:
        run_row["notes"] = body.notes
    row = await store.create_run(run_row)
    enqueue_training(run_id, ds["storage_path"])
    return _run_out(row)


@app.get("/api/projects/{project_id}/runs", response_model=List[RunOut])
async def list_runs(project_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> List[RunOut]:
    rows = await store.list_runs(project_id)
    return [_run_out(r) for r in rows]


@app.get("/api/datasets", response_model=List[DatasetOut])
async def list_all_datasets(user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> List[DatasetOut]:
    rows = await store.list_all_datasets(user["id"])
    return [_dataset_out(r) for r in rows]


@app.get("/api/runs", response_model=List[RunOut])
async def list_all_runs(user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> List[RunOut]:
    rows = await store.list_all_runs(user["id"])
    return [_run_out(r) for r in rows]


@app.get("/api/runs/{run_id}", response_model=RunOut)
async def get_run(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> RunOut:
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    return _run_out(row)


@app.post("/api/runs/{run_id}/lock", response_model=RunOut)
async def lock_run(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> RunOut:
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if row.get("status") != "ready":
        raise HTTPException(409, "Run is not ready to lock.")
    await store.update_run(run_id, {"locked": True})
    row["locked"] = True
    return _run_out(row)


@app.post("/api/runs/{run_id}/update", response_model=RunOut)
async def update_model(
    run_id: str,
    file: UploadFile = File(...),
    timeframe: Optional[str] = None,
    mode: str = "new_trades",
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> RunOut:
    """Update an existing model with new trades (forward-test / live)."""
    if mode not in ("new_trades", "appended"):
        raise HTTPException(400, "mode must be 'new_trades' or 'appended'.")
    if not upload_limiter.allow(user["id"]):
        raise HTTPException(429, "Upload rate limit exceeded.")
    parent = await store.get_run(user["id"], run_id)
    if not parent:
        raise HTTPException(404, "Model not found.")
    if parent.get("status") != "ready":
        raise HTTPException(409, "The model is not ready to update yet.")

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File over the 20 MB limit.")

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        from sefastack.validation import validate

        vr = validate(tmp_path)
    finally:
        os.unlink(tmp_path)

    if not vr.ok:
        detail = "; ".join(e.message for e in vr.errors[:3]) or "invalid CSV"
        raise HTTPException(400, "New trades CSV is invalid: " + detail)

    dataset_id = str(uuid4())
    storage_path = f"{user['id']}/{parent['project_id']}/{dataset_id}.csv"
    await store.upload_bytes(settings.datasets_bucket, storage_path, data, "text/csv")
    await store.create_dataset(
        {
            "id": dataset_id,
            "project_id": parent["project_id"],
            "user_id": user["id"],
            "filename": file.filename or "update.csv",
            "description": "New trades for model v" + str((parent.get("version") or 1) + 1),
            "storage_path": storage_path,
            "data_hash": vr.data_hash,
            "symbol": vr.symbol,
            "n_trades": vr.n_trades,
            "status": "ready",
            "validation": {
                "ok": True,
                "errors": [],
                "warnings": [{"row": w.row, "message": w.message, "field": w.field} for w in vr.warnings],
            },
        }
    )

    new_run_id = str(uuid4())
    try:
        row = await store.create_run(
            {
                "id": new_run_id,
                "project_id": parent["project_id"],
                "dataset_id": dataset_id,
                "user_id": user["id"],
                "parent_run_id": run_id,
                "version": (parent.get("version") or 1) + 1,
                "update_mode": mode,
                "seed": parent.get("seed", 0),
                "groups": parent.get("groups", []),
                "timeframe": timeframe or parent.get("timeframe"),
                "status": "queued",
            }
        )
    except Exception as exc:
        raise HTTPException(
            500,
            "Could not queue the model update. Apply migrations 000011 and 000012 "
            "(runs.parent_run_id / version / n_trades / update_mode). " + str(exc),
        )
    enqueue_training(new_run_id, storage_path)
    return _run_out(row)


@app.get("/api/runs/{run_id}/report")
async def run_report(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> dict:
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if not row.get("report"):
        raise HTTPException(409, "Report not ready.")
    return row["report"]


@app.post("/api/runs/{run_id}/insights", response_model=InsightResponse)
async def run_insights(
    run_id: str,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> InsightResponse:
    """Generate (once) and return the cached sefaAI insight report."""
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if not row.get("report"):
        raise HTTPException(409, "Report not ready.")
    if row.get("insight"):
        return InsightResponse(ok=True, insight=row["insight"])
    if not modify_limiter.allow(user["id"]):
        raise HTTPException(429, "Insight generation rate limit reached. Try again later.")

    result = await generate_insights(_insight_summary(row, report=row["report"]), await _ai_config(store, user["id"]))
    if result.get("ok"):
        try:
            await store.update_run(run_id, {"insight": result["insight"]})
        except Exception as exc:  # pragma: no cover - column may be missing until migration 000006
            result = {**result, "reason": "Insight generated but could not be cached: " + str(exc)}
    return InsightResponse(**result)


@app.get("/api/runs/{run_id}/insights", response_model=InsightResponse)
async def get_run_insights(
    run_id: str,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> InsightResponse:
    """Return the cached sefaAI insight (if it was already generated)."""
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if row.get("insight"):
        return InsightResponse(ok=True, insight=row["insight"])
    return InsightResponse(ok=False)


def _rules_from_report(report: dict):
    from sefastack.rules import Rule

    apply_results = report.get("apply_results") or {}
    out = []
    for d in apply_results.get("rules", []):
        out.append(
            Rule(
                feature=d["feature"],
                direction=int(d["direction"]),
                operator=d["operator"],
                threshold=float(d["threshold"]),
            )
        )
    return out


@app.get("/api/runs/{run_id}/set")
async def run_set(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> Response:
    """Download the simple-rule .set for a completed run."""
    from sefastack.setfile import rules_to_set

    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if not row.get("report"):
        raise HTTPException(409, "Report not ready.")
    text = rules_to_set(_rules_from_report(row["report"]))
    return Response(
        content=text,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=sefastack_rules.set"},
    )


@app.post("/api/runs/{run_id}/set", response_model=dict)
async def merge_run_set(
    run_id: str,
    body: SetMergeRequest,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> dict:
    """Merge the simple-rule .set into a trader's uploaded .set."""
    from sefastack.setfile import merge_set

    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if not row.get("report"):
        raise HTTPException(409, "Report not ready.")
    text = merge_set(body.existing_set, _rules_from_report(row["report"]))
    return {"set": text}


@app.get("/api/runs/{run_id}/download")
async def run_download(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> dict:
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if row.get("status") != "ready" or not row.get("model_path"):
        raise HTTPException(409, "Model not ready.")
    ttl = settings.download_link_ttl
    urls = {}
    names = {}
    for key in ("model_path", "tree_path", "config_path", "metadata_path"):
        p = row.get(key)
        if p:
            short = key.replace("_path", "")
            urls[short] = await store.signed_url(settings.models_bucket, p, ttl)
            names[short] = p.rsplit("/", 1)[-1]
    return {"urls": urls, "names": names, "expires_in": ttl, "verdict": row.get("verdict")}


_PACKAGE_INSTALL = r"""SefaStack filter package
========================

Extract this zip, then copy the files into your MetaTrader 5 data folder
(File -> Open Data Folder):

  1. Include\TradeFilter.mqh          ->  MQL5\Include\TradeFilter.mqh
  2. Include\TradeLogger.mqh          ->  MQL5\Include\TradeLogger.mqh
  3. Include\TradeFilterConfig.mqh    ->  MQL5\Include\TradeFilterConfig.mqh
  4. Common_Files\<tree>.txt          ->  MQL5\Common\Files\<tree>.txt

The tree filename in step 4 must match the TF_TREE_FILE line inside
TradeFilterConfig.mqh exactly.

Then recompile your EA (F7) in MetaEditor. The filter only gates NEW entries;
it never touches exits, stops or sizing.
"""


@app.get("/api/runs/{run_id}/download-package")
async def run_download_package(run_id: str, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> Response:
    """Download the full filter package (includes + config + tree) as a zip."""
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if row.get("status") != "ready" or not row.get("config_path") or not row.get("tree_path"):
        raise HTTPException(409, "Model not ready.")

    config_bytes = await store.download_bytes(settings.models_bucket, row["config_path"])
    tree_bytes = await store.download_bytes(settings.models_bucket, row["tree_path"])
    tree_name = row["tree_path"].rsplit("/", 1)[-1]

    filter_path = os.path.join(_MQL5_DIR, "TradeFilter.mqh")
    logger_path = os.path.join(_MQL5_DIR, "TradeLogger.mqh")
    with open(filter_path, "r", encoding="utf-8") as f:
        filter_bytes = f.read()
    with open(logger_path, "r", encoding="utf-8") as f:
        logger_bytes = f.read()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("sefastack_filter/Include/TradeFilter.mqh", filter_bytes)
        z.writestr("sefastack_filter/Include/TradeLogger.mqh", logger_bytes)
        z.writestr("sefastack_filter/Include/TradeFilterConfig.mqh", config_bytes.decode("utf-8", errors="replace"))
        z.writestr("sefastack_filter/Common_Files/" + tree_name, tree_bytes)
        z.writestr("sefastack_filter/INSTALL.txt", _PACKAGE_INSTALL)

    buf.seek(0)
    version = row.get("version") or 1
    return Response(
        content=buf.read(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="sefastack_filter_v{version}.zip"'},
    )


@app.post("/api/runs/{run_id}/modify-ea", response_model=EaModifyResponse)
async def auto_wire_ea(
    run_id: str,
    body: EaModifyRequest,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> EaModifyResponse:
    """Rewrite a user's EA source to include the Sefa filter (via sefaAI)."""
    row = await store.get_run(user["id"], run_id)
    if not row:
        raise HTTPException(404, "Run not found.")
    if not modify_limiter.allow(user["id"]):
        raise HTTPException(429, "EA modification rate limit reached. Try again later.")

    result = await modify_ea(
        body.source,
        {"timeframe": row.get("timeframe"), "verdict": row.get("verdict")},
        await _ai_config(store, user["id"]),
    )
    return EaModifyResponse(**result)


@app.post("/api/wire-logger", response_model=EaModifyResponse)
async def wire_logger(
    body: EaModifyRequest,
    user: dict = Depends(get_current_user),
    store: SupabaseStore = Depends(get_store),
) -> EaModifyResponse:
    """Rewrite a user's EA source to include the Sefa trade logger (via sefaAI)."""
    if not modify_limiter.allow(user["id"]):
        raise HTTPException(429, "EA modification rate limit reached. Try again later.")

    result = await modify_ea_logger(body.source, ai=await _ai_config(store, user["id"]))
    return EaModifyResponse(**result)


# ---- sefaAI settings (user's own provider + API key) ----
@app.get("/api/ai-settings", response_model=AiSettingsOut)
async def read_ai_settings(user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> AiSettingsOut:
    s = await _ai_config(store, user["id"])
    return AiSettingsOut(
        provider=s.get("provider") or "deepseek",
        model=s.get("model") or "",
        has_key=bool(s.get("api_key")),
        key_masked=llm.mask_key(s.get("api_key") or ""),
    )


@app.put("/api/ai-settings", response_model=AiSettingsOut)
async def write_ai_settings(body: AiSettingsUpdate, user: dict = Depends(get_current_user), store: SupabaseStore = Depends(get_store)) -> AiSettingsOut:
    patch: dict = {"ai_provider": body.provider}
    if body.model is not None:
        patch["ai_model"] = body.model
    if body.api_key:
        patch["ai_api_key"] = body.api_key
    await store.update_ai_settings(user["id"], patch)
    return await read_ai_settings(user, store)
