-- SefaStack 0012 - distinguish the two kinds of model-update uploads.
-- update_mode = 'new_trades' (only trades since the last model) | 'appended'
-- (full backtest history with the new trades appended). Apply via SQL editor.

alter table public.runs
  add column if not exists update_mode text;
