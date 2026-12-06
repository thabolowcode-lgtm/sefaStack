-- Add an optional free-text note to each run (experiment/test).
alter table public.runs add column if not exists notes text;
