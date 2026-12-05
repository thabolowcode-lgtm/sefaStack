"""Check whether the configured JWT secret actually verifies Supabase tokens."""

from __future__ import annotations

import time

import httpx
import jwt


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
    SECRET = env["SEFASTACK_SUPABASE_JWT_SECRET"]
    ANON = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imd0Y3F1a3JkbHBkbHJncnp2aGNkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY0OTMxMTEsImV4cCI6MjExMjA2OTExMX0.ptX5xeFz9vUlAepGN85AIQnFc6-KQYl8Uav8h-_vWqE"

    admin_h = {"apikey": SERVICE, "Authorization": "Bearer " + SERVICE, "Content-Type": "application/json"}
    email = f"jwtcheck{int(time.time())}@sefastack.local"
    password = "CheckPass123!"
    r = httpx.post(SUPA + "/auth/v1/admin/users", headers=admin_h, json={"email": email, "password": password, "email_confirm": True}, timeout=30)
    print("create user:", r.status_code)

    r = httpx.post(
        SUPA + "/auth/v1/token?grant_type=password",
        headers={"apikey": ANON, "Content-Type": "application/json"},
        json={"email": email, "password": password},
        timeout=30,
    )
    print("password grant:", r.status_code)
    tok = r.json().get("access_token", "")
    print("access_token len:", len(tok), "| head:", tok[:30])

    try:
        payload = jwt.decode(tok, SECRET, algorithms=["HS256"], audience="authenticated")
        print("DECODE OK -> sub:", payload.get("sub"))
        return 0
    except Exception as e:
        print("DECODE FAILED:", type(e).__name__, str(e)[:200])
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
