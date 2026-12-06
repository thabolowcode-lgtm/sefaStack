-- SefaStack 0010 - Open-source pivot.
-- Adds per-user sefaAI settings (provider + the user's OWN API key) and drops the
-- SaaS/business tables (subscriptions, teams, filter licensing, admin/audit).
-- Apply via the Supabase SQL editor.

-- 1. sefaAI settings live on the user row. The key is never returned in full.
alter table public.users
  add column if not exists ai_provider text not null default 'deepseek',
  add column if not exists ai_api_key  text,
  add column if not exists ai_model     text;

-- 2. Drop the SaaS/business tables.
drop table if exists public.plans          cascade;
drop table if exists public.subscriptions  cascade;
drop table if exists public.usage          cascade;
drop table if exists public.teams          cascade;
drop table if exists public.team_members   cascade;
drop table if exists public.products       cascade;
drop table if exists public.activations    cascade;
drop table if exists public.license_events cascade;
drop table if exists public.api_keys       cascade;
drop table if exists public.licenses       cascade;
drop table if exists public.audit_logs     cascade;

-- 3. Drop the SaaS admin columns on users.
alter table public.users
  drop column if exists is_admin,
  drop column if exists deleted_at;
