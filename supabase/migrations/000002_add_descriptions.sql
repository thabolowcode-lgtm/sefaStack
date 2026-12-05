-- Add optional description columns to projects and datasets.
alter table public.projects add column if not exists description text;
alter table public.datasets add column if not exists description text;
