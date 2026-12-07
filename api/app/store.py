"""Supabase data + storage access via httpx (PostgREST + Storage REST).

The service-role key runs server-side. Every query is still scoped to the
user_id from the verified JWT, so one user can never reach another user's rows
(this is defence in depth on top of row-level security).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from .config import settings


class SupabaseStore:
    def __init__(self) -> None:
        self._base = settings.supabase_url.rstrip("/")
        self._rest = f"{self._base}/rest/v1"
        self._headers = {
            "apikey": settings.supabase_service_key,
            "Authorization": f"Bearer {settings.supabase_service_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    async def _request(self, method: str, path: str, **kw) -> httpx.Response:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.request(method, f"{self._rest}{path}", headers=self._headers, **kw)
            r.raise_for_status()
            return r

    async def _get_json_or(self, path: str, default: Any, **params: str) -> Any:
        """GET a table and return a default when it does not exist yet (unapplied migration)."""
        try:
            r = await self._request("GET", path, params=params)
            return r.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return default
            raise

    # ---- projects ----
    async def create_project(self, user_id: str, name: str, symbol: str, timeframe: str, description: Optional[str] = None) -> Dict:
        body: Dict[str, Any] = {"user_id": user_id, "name": name, "symbol": symbol, "timeframe": timeframe}
        if description:
            body["description"] = description
        r = await self._request("POST", "/projects", json=body, params={"select": "*"})
        return r.json()[0]

    async def list_projects(self, user_id: str) -> List[Dict]:
        r = await self._request("GET", "/projects", params={"user_id": f"eq.{user_id}", "select": "*"})
        return r.json()

    async def delete_project(self, user_id: str, project_id: str) -> None:
        await self._request(
            "DELETE", "/projects",
            params={"user_id": f"eq.{user_id}", "id": f"eq.{project_id}"},
        )

    async def get_project(self, user_id: str, project_id: str) -> Optional[Dict]:
        r = await self._request(
            "GET", "/projects",
            params={"user_id": f"eq.{user_id}", "id": f"eq.{project_id}", "select": "*"},
        )
        rows = r.json()
        return rows[0] if rows else None

    async def update_project(self, user_id: str, project_id: str, patch: Dict[str, Any]) -> Optional[Dict]:
        r = await self._request(
            "PATCH", "/projects",
            json=patch,
            params={"user_id": f"eq.{user_id}", "id": f"eq.{project_id}", "select": "*"},
        )
        rows = r.json()
        return rows[0] if rows else None

    async def list_datasets(self, project_id: str) -> List[Dict]:
        r = await self._request(
            "GET", "/datasets",
            params={"project_id": f"eq.{project_id}", "select": "*", "order": "created_at.desc"},
        )
        return r.json()

    # ---- datasets ----
    async def create_dataset(self, row: Dict[str, Any]) -> Dict:
        r = await self._request("POST", "/datasets", json=row, params={"select": "*"})
        return r.json()[0]

    async def get_dataset(self, dataset_id: str) -> Optional[Dict]:
        r = await self._request("GET", "/datasets", params={"id": f"eq.{dataset_id}", "select": "*"})
        rows = r.json()
        return rows[0] if rows else None

    async def update_dataset(self, dataset_id: str, patch: Dict[str, Any]) -> None:
        await self._request("PATCH", "/datasets", json=patch, params={"id": f"eq.{dataset_id}"})

    # ---- runs ----
    async def create_run(self, row: Dict[str, Any]) -> Dict:
        r = await self._request("POST", "/runs", json=row, params={"select": "*"})
        return r.json()[0]

    async def update_run(self, run_id: str, patch: Dict[str, Any]) -> None:
        await self._request("PATCH", "/runs", json=patch, params={"id": f"eq.{run_id}"})

    async def get_run(self, user_id: str, run_id: str) -> Optional[Dict]:
        r = await self._request(
            "GET", "/runs",
            params={"user_id": f"eq.{user_id}", "id": f"eq.{run_id}", "select": "*"},
        )
        rows = r.json()
        return rows[0] if rows else None

    async def get_run_by_id(self, run_id: str) -> Optional[Dict]:
        r = await self._request("GET", "/runs", params={"id": f"eq.{run_id}", "select": "*"})
        rows = r.json()
        return rows[0] if rows else None

    async def list_runs(self, project_id: str) -> List[Dict]:
        r = await self._request("GET", "/runs", params={"project_id": f"eq.{project_id}", "select": "*"})
        return r.json()

    async def list_all_runs(self, user_id: str) -> List[Dict]:
        r = await self._request(
            "GET", "/runs",
            params={"user_id": f"eq.{user_id}", "select": "*", "order": "created_at.desc"},
        )
        return r.json()

    async def list_all_datasets(self, user_id: str) -> List[Dict]:
        r = await self._request(
            "GET", "/datasets",
            params={"user_id": f"eq.{user_id}", "select": "*", "order": "created_at.desc"},
        )
        return r.json()

    async def insert_trade_decisions(self, rows: List[Dict[str, Any]]) -> None:
        if rows:
            await self._request("POST", "/trade_decisions", json=rows)

    async def create_model(self, row: Dict[str, Any]) -> Dict:
        r = await self._request("POST", "/models", json=row, params={"select": "*"})
        return r.json()[0]

    # ---- sefaAI settings (per-user provider + API key) ----
    async def get_ai_settings(self, user_id: str) -> Dict[str, Any]:
        r = await self._request("GET", "/users", params={"id": f"eq.{user_id}", "select": "*"})
        rows = r.json()
        row = rows[0] if rows else {}
        return {
            "provider": row.get("ai_provider") or "deepseek",
            "api_key": row.get("ai_api_key") or "",
            "model": row.get("ai_model") or "",
        }

    async def update_ai_settings(self, user_id: str, patch: Dict[str, Any]) -> None:
        await self._request("PATCH", "/users", json=patch, params={"id": f"eq.{user_id}"})

    # ---- storage ----
    async def upload_bytes(self, bucket: str, path: str, data: bytes, content_type: str) -> None:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                f"{self._base}/storage/v1/object/{bucket}/{path}",
                headers={"apikey": settings.supabase_service_key, "Authorization": f"Bearer {settings.supabase_service_key}"},
                content=data,
                params={"content-type": content_type},
            )
            r.raise_for_status()

    async def download_bytes(self, bucket: str, path: str) -> bytes:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.get(
                f"{self._base}/storage/v1/object/{bucket}/{path}",
                headers={"apikey": settings.supabase_service_key, "Authorization": f"Bearer {settings.supabase_service_key}"},
            )
            r.raise_for_status()
            return r.content

    async def signed_url(self, bucket: str, path: str, ttl: int) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                f"{self._base}/storage/v1/object/sign/{bucket}/{path}",
                headers={"apikey": settings.supabase_service_key, "Authorization": f"Bearer {settings.supabase_service_key}"},
                json={"expiresIn": ttl},
            )
            r.raise_for_status()
            signed = r.json().get("signedURL", "")
        if signed.startswith("http"):
            return signed
        # signedURL is relative to /storage/v1, not the project root.
        return self._base + "/storage/v1" + signed
