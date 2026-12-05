-- Add run summary columns (populated when a run reaches "ready").
alter table public.runs add column if not exists expectancy double precision;
alter table public.runs add column if not exists net_profit double precision;
alter table public.runs add column if not exists n_kept integer;
