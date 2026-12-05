"""Drive the full flow programmatically to verify it before the user clicks through it."""

from __future__ import annotations

import time

import httpx
import jwt

URL = "http://127.0.0.1:8000"


def _read_env(path: str) -> dict:
    env = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def main() -> int:
    env = _read_env("api/.env")
    SUPA = env["SEFASTACK_SUPABASE_URL"].rstrip("/")
    SERVICE = env["SEFASTACK_SUPABASE_SERVICE_KEY"]
    SECRET = env["SEFASTACK_SUPABASE_JWT_SECRET"]

    admin_h = {"apikey": SERVICE, "Authorization": "Bearer " + SERVICE, "Content-Type": "application/json"}

    # 1. schema check
    r = httpx.get(SUPA + "/rest/v1/projects?select=id", headers=admin_h, timeout=20)
    print("schema projects table:", r.status_code, r.text[:120])

    # 2. create a test user via Auth admin (email confirmed)
    email = f"demo{int(time.time())}@sefastack.local"
    password = "SefaStackDemo123!"
    r = httpx.post(SUPA + "/auth/v1/admin/users", headers=admin_h, json={"email": email, "password": password, "email_confirm": True}, timeout=30)
    print("create user:", r.status_code, r.text[:200])
    if r.status_code >= 400:
        return 1
    uid = r.json()["id"]

    # Sign in via password grant to get a real Supabase access token (ES256).
    anon = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imd0Y3F1a3JkbHBkbHJncnp2aGNkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY0OTMxMTEsImV4cCI6MjExMjA2OTExMX0.ptX5xeFz9vUlAepGN85AIQnFc6-KQYl8Uav8h-_vWqE"
    r = httpx.post(SUPA + "/auth/v1/token?grant_type=password", headers={"apikey": anon, "Content-Type": "application/json"}, json={"email": email, "password": password}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": "Bearer " + r.json()["access_token"]}

    # 3. create project
    r = httpx.post(URL + "/api/projects", headers=h, json={"name": "EURUSD H1", "symbol": "EURUSD", "timeframe": "H1"}, timeout=30)
    print("create project:", r.status_code, r.text[:200])
    if r.status_code >= 400:
        return 1
    pid = r.json()["id"]

    # 4. upload CSV
    with open("ml/data/sample_v4.csv", "rb") as f:
        r = httpx.post(URL + f"/api/projects/{pid}/datasets?timeframe=H1", headers=h, files={"file": ("sample_v4.csv", f, "text/csv")}, timeout=180)
    print("upload dataset:", r.status_code, r.text[:300])

    # 5. list runs
    r = httpx.get(URL + f"/api/projects/{pid}/runs", headers=h, timeout=30)
    runs = r.json()
    print("runs:", [(x["id"], x["status"]) for x in runs])
    if not runs:
        print("NO RUNS - upload may not have enqueued")
        return 1
    run_id = runs[0]["id"]

    # 6. poll until ready/failed
    final = None
    for i in range(40):
        time.sleep(5)
        r = httpx.get(URL + f"/api/runs/{run_id}", headers=h, timeout=30)
        final = r.json()
        print(f"  poll {i}: status={final['status']} verdict={final['verdict']} error={final.get('error')}")
        if final["status"] in ("ready", "failed"):
            break

    # 7. report + download
    r = httpx.get(URL + f"/api/runs/{run_id}/report", headers=h, timeout=30)
    print("report:", r.status_code, (r.text[:200] if r.status_code < 400 else r.text[:200]))
    r = httpx.get(URL + f"/api/runs/{run_id}/download", headers=h, timeout=30)
    print("download:", r.status_code, r.text[:400])

    print("RESULT:", final["status"], final["verdict"], final.get("error"))
    return 0 if final["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
