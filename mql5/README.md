# SefaStack MQL5 - logger and live filter

Two include files plus one generated config. The filter reuses the logger's
feature function so the live feature vector is bit-for-bit the same code path
that produced the training CSV.

| File | Purpose |
|------|---------|
| TradeLogger.mqh | v5 logger: logs entry features + outcome + exit_time + position_id/initial_risk. |
| TradeFilter.mqh | Live native tree filter (no ONNX): TF_Init / TF_Allow / TF_Deinit. |
| TradeFilterConfig.mqh | Generated per model (feature order, threshold, symbol, timeframe). |

## 1. Export the model

From the repo root (see ml/README.md), run:

```bash
.venv/Scripts/python -m sefastack run --csv sample_v4.csv --out run1 --timeframe H1
```

This writes run1/model.onnx (Python parity check), run1/<symbol>_<timeframe>_sefastack_model.txt
(the tree file MT5 loads; e.g. EURUSD_H1_sefastack_model.txt), run1/metadata.json
and run1/TradeFilterConfig.mqh (all written only after the ONNX parity check passes).
The tree file name is unique per symbol+timeframe, and TradeFilterConfig.mqh
defines TF_TREE_FILE with that exact name.

## 2. Install into MetaTrader 5

- Copy TradeLogger.mqh and TradeFilter.mqh into
  `<data folder>/MQL5/Include/`.
- Copy the generated TradeFilterConfig.mqh into the same Include folder.
- Copy the generated <symbol>_<timeframe>_sefastack_model.txt (the exact name
  is in TradeFilterConfig.mqh as TF_TREE_FILE) into `<common data folder>/Files/`
  (open a chart and press Ctrl+Shift+D, or use File > Open Data Folder and go to
  the common folder). The filter loads it from Common\Files so it works live and
  in the Strategy Tester.

## 2b. Multi-symbol models

Train one model per symbol (same timeframe and feature groups), download each
symbol's TradeFilterConfig.mqh and tree file, then combine them into one config:

```bash
.venv/Scripts/python scripts/build_multi_symbol.py XAUUSD.mqh EURUSD.mqh -o TradeFilterConfig.mqh
```

This writes a single TradeFilterConfig.mqh holding a TF_MODELS[] table. Copy it
into MQL5/Include and copy ALL the tree files into Common/Files. At init the
filter picks the model matching the chart symbol (suffix-agnostic, so a XAUUSDm
chart matches a XAUUSD model). If the chart symbol has no model, the filter
allows entries unfiltered (or blocks, if allowUnfilteredOnError=false).

All symbols must share the same timeframe and feature groups - the script errors
if they differ.

## 3. Wire the logger into your EA (once, for backtesting)

```mql5
#include <TradeLogger.mqh>

int OnInit()
  {
   if(!TL_Init(_Symbol, _Period)) return INIT_FAILED;
   return INIT_SUCCEEDED;
  }

// Right after an entry deal fills (pass the deal ticket):
void OnTradeTransaction(...) { ... TL_LogEntry(deal_ticket); }

double OnTester()
  {
   TL_Export("trades_" + _Symbol + ".csv");
   return 0.0;
  }
```

Run a single (non-optimisation) backtest. The CSV appears in Common\Files.

## 4. Wire the filter into your EA (live / tester)

```mql5
#include <TradeFilter.mqh>

int OnInit()
  {
   if(!TF_Init(_Symbol, _Period)) return INIT_FAILED;  // block entries on failure
   return INIT_SUCCEEDED;
  }

// Before opening a long or short (entries only):
void OnNewBar()
  {
   ...
   if(longSignal && TF_Allow(1))  OpenLong();
   if(shortSignal && TF_Allow(-1)) OpenShort();
   ...
  }

void OnDeinit(const int) { TF_Deinit(); }
```

Never call TF_Allow for exits, stops, closes or position management. The filter
only decides whether a new entry proceeds.

## 5. Verify in MetaEditor and the Strategy Tester

SefaStack could not run MetaEditor or MT5 here, so these two acceptance items
must be verified by hand:

1. **Compile with no errors.** Open each .mqh in MetaEditor and press F7. All
   three files must compile with zero errors and zero warnings.
2. **Feature/score parity.** Run the logger and the filter on the same
   backtest, then compare sampled trades:
   - For a handful of trades, log the raw 18 logger features and the filter's
     score (see TF_Score).
   - Recompute the model input in Python with the same direction + features and
     run it through LightGBM (or onnxruntime); the win probability must match
     the filter's native-tree score within a stated tolerance (expect < 1e-4;
     exact float rounding).

A small helper: print the feature vector from TF_Score by uncommenting a
PrintFormat of the input[] array, then compare with the CSV row for the same
entry time.

## Documented limitations

- Pending orders, scaling in/out and netting adds are unsupported: the filter
  gates market entries on the chart symbol/timeframe. (Multiple symbols are
  supported one chart at a time via the multi-symbol config above.)
- On any error the filter blocks entries by default. Pass
  `allowUnfilteredOnError=true` to TF_Init only if you accept unfiltered
  trading during a filter failure.
- MT5's ONNX runtime does not support the LightGBM tree-ensemble op set, so the
  filter evaluates the exported trees natively in MQL5 (a
  <symbol>_<timeframe>_sefastack_model.txt file) instead of loading an ONNX graph.
  The tree file is one value per line:
  num_trees, num_nodes, each tree's root index, then per node
  (feature, threshold, left, right, value); feature = -1 marks a leaf whose
  value is the leaf score.
