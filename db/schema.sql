-- SefaStack V1 - Supabase (Postgres) schema with row-level security.
-- Every row belongs to a user. Apply via the Supabase SQL editor.

-- ============================================================
-- users: one row per authenticated account
-- ============================================================
create table if not exists public.users (
  id          uuid primary key references auth.users(id) on delete cascade,
  email       text not null,
  created_at  timestamptz not null default now()
);

-- Keep public.users in sync with auth.users on signup.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  insert into public.users (id, email)
  values (new.id, new.email)
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ============================================================
-- projects: one symbol + timeframe per project (V1)
-- ============================================================
create table if not exists public.projects (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.users(id) on delete cascade,
  name        text not null,
  description text,
  symbol      text not null,
  timeframe   text not null,
  created_at  timestamptz not null default now()
);

-- ============================================================
-- datasets: an uploaded, validated CSV
-- ============================================================
create table if not exists public.datasets (
  id           uuid primary key default gen_random_uuid(),
  project_id   uuid not null references public.projects(id) on delete cascade,
  user_id      uuid not null references public.users(id) on delete cascade,
  filename     text not null,
  description  text,
  storage_path text not null,
  data_hash    text,
  symbol       text,
  n_trades     integer,
  status       text not null default 'uploaded',  -- uploaded|validating|ready|failed
  validation   jsonb,
  created_at   timestamptz not null default now()
);

-- ============================================================
-- runs: one training/export job (experiment or locked final test)
-- ============================================================
create table if not exists public.runs (
  id            uuid primary key default gen_random_uuid(),
  project_id    uuid not null references public.projects(id) on delete cascade,
  dataset_id    uuid not null references public.datasets(id) on delete cascade,
  user_id       uuid not null references public.users(id) on delete cascade,
  seed          integer not null default 0,
  groups        jsonb not null default '[]'::jsonb,
  timeframe     text,
  status        text not null default 'queued',  -- queued|training|reporting|ready|failed|contaminated
  threshold     double precision,
  verdict       text,
  expectancy    double precision,
  net_profit    double precision,
  n_kept        integer,
  report        jsonb,
  model_path    text,
  metadata_path text,
  config_path   text,
  tree_path     text,
  error         text,
  notes         text,
  locked        boolean not null default false,
  contaminated  boolean not null default false,
  created_at    timestamptz not null default now(),
  completed_at  timestamptz
);

-- ============================================================
-- trade_decisions: the per-trade table on the final test
-- ============================================================
create table if not exists public.trade_decisions (
  id          bigint generated always as identity primary key,
  run_id      uuid not null references public.runs(id) on delete cascade,
  user_id     uuid not null references public.users(id) on delete cascade,
  trade_time  timestamptz not null,
  direction   integer not null,
  score       double precision,
  decision    text not null,            -- keep | skip
  win         integer,
  net_profit  double precision,
  top_drivers jsonb,
  constraint trade_decisions_direction_check check (direction in (-1, 1))
);

-- ============================================================
-- models: shipped model artifacts (one per locked run)
-- ============================================================
create table if not exists public.models (
  id           uuid primary key default gen_random_uuid(),
  run_id       uuid not null references public.runs(id) on delete cascade,
  user_id      uuid not null references public.users(id) on delete cascade,
  model_path   text not null,
  tree_path    text,
  metadata     jsonb,
  threshold    double precision,
  verdict      text,
  created_at   timestamptz not null default now()
);

-- ============================================================
-- indexes
-- ============================================================
create index if not exists projects_user_idx      on public.projects(user_id);
create index if not exists datasets_project_idx   on public.datasets(project_id);
create index if not exists datasets_user_idx      on public.datasets(user_id);
create index if not exists runs_project_idx       on public.runs(project_id);
create index if not exists runs_user_idx          on public.runs(user_id);
create index if not exists trade_decisions_run_idx on public.trade_decisions(run_id);
create index if not exists models_run_idx         on public.models(run_id);

-- ============================================================
-- row-level security: a user can only touch their own rows
-- ============================================================
alter table public.users           enable row level security;
alter table public.projects        enable row level security;
alter table public.datasets        enable row level security;
alter table public.runs            enable row level security;
alter table public.trade_decisions enable row level security;
alter table public.models          enable row level security;

create policy "users_select_own" on public.users
  for select using (id = auth.uid());

create policy "projects_own" on public.projects
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy "datasets_own" on public.datasets
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy "runs_own" on public.runs
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy "trade_decisions_own" on public.trade_decisions
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy "models_own" on public.models
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());
