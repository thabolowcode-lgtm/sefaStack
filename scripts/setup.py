"""One-command setup: apply migrations and create storage buckets.

    python scripts/setup.py

Run this once after filling in api/.env (Supabase URL, service key, JWT secret,
and SEFASTACK_DATABASE_URL). Then start the services.
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _py() -> str:
    candidates = [
        os.path.join(ROOT, ".venv", "Scripts", "python.exe"),
        os.path.join(ROOT, ".venv", "bin", "python"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return sys.executable


def _run(script: str) -> int:
    return subprocess.run([_py(), os.path.join(ROOT, "scripts", script)]).returncode


def main() -> int:
    print("== SefaStack setup ==")
    print()
    print("[1/2] Applying database migrations...")
    if _run("migrate.py") != 0:
        print("Migration failed - fix the error above and re-run setup.")
        return 1
    print()
    print("[2/2] Creating storage buckets...")
    if _run("create_buckets.py") != 0:
        print("Bucket creation failed - fix the error above and re-run setup.")
        return 1
    print()
    print("Setup complete. Start the services:")
    print("  api:    .venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000   (from api/)")
    print("  worker: .venv/Scripts/python worker/worker.py")
    print("  web:    pnpm dev   (from web/)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
