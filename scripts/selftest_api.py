"""Quick live check: mint a Supabase JWT with the real secret and hit the API."""

from __future__ import annotations

import time

import httpx
import jwt

URL = "http://127.0.0.1:8000"
SECRET = "U+0eq/m12RKswzv5CpUV1vqX7R+pTVz0fIcVYy91zjbgJirA2YvT1hcTW/LsZK6fNvTAB4/zlLeV5CotMYLTzw=="
SUB = "00000000-0000-0000-0000-000000000001"


def token() -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": SUB, "role": "authenticated", "aud": "authenticated", "email": "test@example.com", "iat": now, "exp": now + 3600},
        SECRET,
        algorithm="HS256",
    )


def main() -> int:
    t = token()
    headers = {"Authorization": "Bearer " + t}

    h = httpx.get(URL + "/health", timeout=10)
    print("health:", h.status_code, h.text)

    with open("ml/data/sample_v4.csv", "rb") as f:
        r = httpx.post(URL + "/api/validate", headers=headers, files={"file": ("sample_v4.csv", f, "text/csv")}, timeout=120)
    print("validate:", r.status_code, r.text[:400])

    r2 = httpx.post(URL + "/api/validate", headers={"Authorization": "Bearer bad.token.here"})
    print("validate (bad token):", r2.status_code, r2.text[:120])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
