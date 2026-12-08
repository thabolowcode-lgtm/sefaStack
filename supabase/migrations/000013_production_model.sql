-- SefaStack 0013 - production model pointer + rollback.
-- projects.production_run_id points at the run the trader has deployed live.
-- "Rollback" is just pointing it back at an older ready run (its files stay in
-- storage, so the trader can re-download them). Apply via SQL editor.

alter table public.projects
  add column if not exists production_run_id uuid references public.runs(id) on delete set null;
