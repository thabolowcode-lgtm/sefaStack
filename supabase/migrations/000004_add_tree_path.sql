-- Add the native tree-model file path (MT5 can't load LightGBM via ONNX).
-- The tree file is named <symbol>_<timeframe>_sefastack_model.txt and holds the
-- LightGBM tree ensemble for native MQL5 traversal.
alter table public.runs   add column if not exists tree_path text;
alter table public.models add column if not exists tree_path text;
