-- SefaStack 0011 - Model update flow.
-- An update run references the model it updates (parent_run_id) and carries a
-- version number (1 = initial model, 2 = first update, ...). n_trades is the
-- total number of trades the combined training data contained.
-- Apply via the Supabase SQL editor.

alter table public.runs
  add column if not exists parent_run_id uuid references public.runs(id) on delete set null,
  add column if not exists version        integer not null default 1,
  add column if not exists n_trades       integer;

create index if not exists runs_parent_idx on public.runs(parent_run_id);
