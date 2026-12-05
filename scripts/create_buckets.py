"""Create the private datasets + models buckets via the Supabase Storage API.

Run after api/.env is filled in:
    python scripts/create_buckets.py
"""

from __future__ import annotations

import os
import sys

import httpx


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
    env = _read_env(os.path.join(os.path.dirname(__file__), "..", "api", ".env"))
    url = env.get("SEFASTACK_SUPABASE_URL", "").rstrip("/")
    key = env.get("SEFASTACK_SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        print("api/.env is missing SEFASTACK_SUPABASE_URL / SEFASTACK_SUPABASE_SERVICE_KEY")
        return 1

    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    for name in ("datasets", "models"):
        r = httpx.post(
            f"{url}/storage/v1/bucket",
            headers=headers,
            json={"name": name, "public": False},
            timeout=30.0,
        )
        if r.status_code in (200, 201, 400):
            print(f"bucket {name}: {r.status_code} ({r.text[:120]})")
        else:
            print(f"bucket {name}: FAILED {r.status_code} {r.text[:200]}")
            return 1
    print("buckets ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
