# SefaStack

SefaStack is a lean platform that trains a **trade filter** for MetaTrader 5
Expert Advisors. A trader backtests their EA with our logger, uploads the CSV,
and the platform trains a model that decides whether to **take or skip** each
signal. It reports honestly on unseen trades and exports a model that MT5
evaluates natively (a plain-text tree file — no ONNX runtime).

Your EA keeps deciding direction, entry, stop and exit. The filter only votes on
whether a new entry should proceed.

> SefaStack is a research tool, not financial advice. Nothing here promises or
> implies profit. "No reliable edge found" is a valid, successful result.

## Quickstart

1. Copy `api/.env.example` to `api/.env` and fill in your Supabase URL, service
   role key, JWT secret, and `SEFASTACK_DATABASE_URL` (Supabase → Project
   Settings → Database → Connection string).
2. Run the one-command setup — applies migrations and creates the storage buckets:

   ```bash
   .venv/Scripts/python scripts/setup.py
   ```

3. Start Redis, then the services:

   ```bash
   docker compose up -d redis                     # or a local Redis on :6379
   cd api && ../.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ../.venv/Scripts/python worker/worker.py        # from the repo root
   cd web && pnpm install && pnpm dev              # http://localhost:3000
   ```

## Repository layout

```
web/      Next.js + TypeScript + Tailwind + Recharts interface
api/      FastAPI + Pydantic (typed validation, Supabase auth/storage, RQ)
worker/   RQ worker (validate -> train -> report -> export)
ml/       Pure, testable pipeline (runs standalone from the command line)
mql5/     TradeLogger.mqh (v5), TradeFilter.mqh, TradeFilterConfig.mqh
db/       Supabase Postgres schema with row-level security
tests/    (ml/tests and api/tests hold the pytest suites)
```

The `ml/` package is the heart and runs without the web app:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock.txt
.venv/Scripts/python -m pip install -e ml

.venv/Scripts/python -m sefastack sample --out sample_v4.csv --n 1500
.venv/Scripts/python -m sefastack validate --csv sample_v4.csv
.venv/Scripts/python -m sefastack run --csv sample_v4.csv --out run1 --timeframe H1
```

See `ml/README.md` and `mql5/README.md` for the details.

## Flow

```
browser -> API -> Supabase storage + Postgres -> Redis/RQ queue -> worker
                (validate, train, report, export) -> downloads
```

## What V1 proves

Whether a model filter improves an EA's results on trades it has never seen.
The pipeline splits by entry time (never shuffles), drops trades whose exit
overlaps the next period, tunes a small LightGBM grid with walk-forward
validation, chooses the threshold on the comparison period only, and evaluates
once on a locked final test.

## Verified in this build

- 40 `ml/` tests pass: validation (row-level errors), leakage (split order,
  overlap removal, excluded columns), model parity (LightGBM -> ONNX -> native
  trees), and the "random labels do not routinely report Pass" acceptance test.
- 4 `api/` smoke tests pass (health, validate, project create).
- End-to-end sample run: verdict Pass; ONNX parity max abs diff 5.96e-08, native
  tree traversal diff 0.0.

## Not verifiable here (needs MetaTrader 5)

SefaStack could not run MetaEditor or MT5. The EA/filter compile check and the
Strategy-Tester feature/score parity check must be run by hand - exact steps are
in `mql5/README.md`.

## Security

- Private storage, row-level security, short-lived download links, upload and
  run rate limits.
- Uploads are treated as untrusted; spreadsheet formulas are escaped on export;
  no pickled files are ever loaded from users.
- Secrets stay server-side. Users can permanently delete projects (cascade).

See `ACCEPTANCE.md` for the full V1 checklist and `terms.md` for the research
disclaimer and legal-review flags.
