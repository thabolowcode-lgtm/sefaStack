"""Apply supabase/migrations/*.sql in order (idempotent).

Connects directly to Postgres via SEFASTACK_DATABASE_URL (see api/.env.example).
Each migration runs once and is recorded in _sefastack_migrations.

    python scripts/migrate.py
"""

from __future__ import annotations

import glob
import os
import sys

import psycopg

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MIGRATIONS_DIR = os.path.join(ROOT, "supabase", "migrations")


def _read_env() -> dict:
    env: dict = {}
    path = os.path.join(ROOT, "api", ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def split_statements(sql: str) -> list:
    """Split SQL into statements on top-level semicolons.

    Respects single/double quotes, dollar-quoted bodies ($$ ... $$) and
    line/block comments.
    """
    out = []
    buf = []
    i = 0
    n = len(sql)
    while i < n:
        c = sql[i]
        if c == "-" and i + 1 < n and sql[i + 1] == "-":  # line comment
            j = sql.find(chr(10), i)
            j = n if j < 0 else j
            buf.append(sql[i:j])
            i = j
            continue
        if c == "/" and i + 1 < n and sql[i + 1] == "*":  # block comment
            j = sql.find("*/", i + 2)
            j = n if j < 0 else j + 2
            buf.append(sql[i:j])
            i = j
            continue
        if c == "$":  # dollar-quoted $$ ... $$ or $tag$ ... $tag$
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            if j < n and sql[j] == "$":
                tag = sql[i:j + 1]
                k = sql.find(tag, j + 1)
                k = n if k < 0 else k + len(tag)
                buf.append(sql[i:k])
                i = k
                continue
        if c == "'":  # single-quoted string
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            buf.append(sql[i:j])
            i = j
            continue
        if c == '"':  # double-quoted identifier
            j = i + 1
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            buf.append(sql[i:j])
            i = j
            continue
        if c == ";":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def main() -> int:
    url = os.getenv("SEFASTACK_DATABASE_URL") or _read_env().get("SEFASTACK_DATABASE_URL", "")
    if not url:
        print(
            "SEFASTACK_DATABASE_URL is not set. Add it to api/.env "
            "(Supabase -> Project Settings -> Database -> Connection string)."
        )
        return 1

    files = sorted(glob.glob(os.path.join(MIGRATIONS_DIR, "*.sql")))
    if not files:
        print("No migrations found in", MIGRATIONS_DIR)
        return 1

    with psycopg.connect(url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "create table if not exists _sefastack_migrations "
                "(filename text primary key, applied_at timestamptz not null default now())"
            )
            for path in files:
                name = os.path.basename(path)
                cur.execute("select 1 from _sefastack_migrations where filename = %s", (name,))
                if cur.fetchone():
                    print("skip   ", name)
                    continue
                sql = open(path, encoding="utf-8").read()
                for stmt in split_statements(sql):
                    cur.execute(stmt)
                cur.execute("insert into _sefastack_migrations (filename) values (%s)", (name,))
                print("applied", name)
    print("Migrations up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
