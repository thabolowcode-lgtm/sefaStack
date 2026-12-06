-- Cache the sefaAI insight report so it is generated exactly once per run.
alter table public.runs add column if not exists insight text;
