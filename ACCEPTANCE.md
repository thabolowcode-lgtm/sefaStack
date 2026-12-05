# SefaStack V1 acceptance checklist

| # | Item | Status |
|---|------|--------|
| 1 | A sample CSV goes from upload to downloaded model without manual steps | **Automated** (API upload -> RQ -> pipeline -> signed download). Verified end-to-end via the ml CLI; Supabase/Redis wiring is code-complete but not run against a live Supabase here. |
| 2 | Leakage tests prove split order, overlap removal and excluded columns | **Passing** (`ml/tests/test_splitting.py`) |
| 3 | On random labels, the pipeline does not routinely report Pass | **Passing** (`ml/tests/test_random_labels.py`, 0 passes in 6 seeds) |
| 4 | Model parity passes (LightGBM -> ONNX and -> native MQL5 trees) | **Passing** (`ml/tests/test_export.py`; ONNX max abs diff 5.96e-08 < 1e-5; native tree traversal diff 0.0) |
| 5 | The EA and filter compile with no errors in MetaEditor | **Not run** - no MetaEditor here. Steps in `mql5/README.md`. |
| 6 | In the Strategy Tester, MQL5 feature vectors and scores match Python within a tolerance | **Not run** - no MT5 here. Steps in `mql5/README.md`. |
| 7 | One user cannot access another user's data | **Enforced in code + RLS** (`db/schema.sql` + app-layer user scoping). Not verified against a live Supabase here. |

## How to run the automated checks

```bash
.venv/Scripts/python -m pytest ml/tests api/tests
.venv/Scripts/python -m sefastack run --csv ml/data/sample_v4.csv --out /tmp/run1 --timeframe H1
```

## Items 5 and 6 (MetaTrader 5) - exact steps

1. Open each file in `mql5/` in MetaEditor and press F7 - all must compile with
   zero errors and zero warnings.
2. Run the logger and the filter on the same backtest, then for a few sampled
   trades compare the 18 logger features and the filter's native-tree score
   against Python + LightGBM (or onnxruntime) (expect < 1e-4, allowing float
   rounding).
