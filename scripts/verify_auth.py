"""Verify a real Supabase access token (ES256) is accepted by the API."""

from __future__ import annotations

import time

import httpx


def _read_env(path: str) -> dict:
    env = {}
    for line in open(path, encoding="utf-8"):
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
    ANON = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imd0Y3F1a3JkbHBkbHJncnp2aGNkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY0OTMxMTEsImV4cCI6MjExMjA2OTExMX0.ptX5xeFz9vUlAepGN85AIQnFc6-KQYl8Uav8h-_vWqE"

    admin_h = {"apikey": SERVICE, "Authorization": "Bearer " + SERVICE, "Content-Type": "application/json"}
    email = f"authcheck{int(time.time())}@sefastack.local"
    password = "CheckPass123!"
    httpx.post(SUPA + "/auth/v1/admin/users", headers=admin_h, json={"email": email, "password": password, "email_confirm": True}, timeout=30)

    r = httpx.post(
        SUPA + "/auth/v1/token?grant_type=password",
        headers={"apikey": ANON, "Content-Type": "application/json"},
        json={"email": email, "password": password},
        timeout=30,
    )
    tok = r.json()["access_token"]
    print("real token acquired (len", len(tok), ")")

    h = {"Authorization": "Bearer " + tok}
    r = httpx.post("http://127.0.0.1:8000/api/projects", headers=h, json={"name": "AuthCheck", "symbol": "EURUSD", "timeframe": "H1"}, timeout=30)
    print("create project with REAL token:", r.status_code, r.text[:160])
    r = httpx.get("http://127.0.0.1:8000/api/projects", headers=h, timeout=30)
    print("list projects:", r.status_code)
    return 0 if r.status_code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
