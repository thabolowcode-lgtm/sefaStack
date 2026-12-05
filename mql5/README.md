# SefaStack MQL5 - logger and live filter

Two include files plus one generated config. The filter reuses the logger's
feature function so the live feature vector is bit-for-bit the same code path
that produced the training CSV.

| File | Purpose |
|------|---------|
| TradeLogger.mqh | v4 logger: logs entry features + outcome + exit_time. |
| TradeFilter.mqh | Live ONNX filter: TF_Init / TF_Allow / TF_Deinit. |
| TradeFilterConfig.mqh | Generated per model (feature order, threshold, symbol, timeframe). |

## 1. Export the model

From the repo root (see ml/README.md), run:

```bash
.venv/Scripts/python -m sefastack run --csv sample_v4.csv --out run1 --timeframe H1
```

This writes run1/model.onnx, run1/metadata.json and
run1/TradeFilterConfig.mqh (only after ONNX parity passes).

## 2. Install into MetaTrader 5

- Copy TradeLogger.mqh and TradeFilter.mqh into
  `<data folder>/MQL5/Include/`.
- Copy the generated TradeFilterConfig.mqh into the same Include folder.
- Copy model.onnx into `<common data folder>/Files/` (open a chart and press
  Ctrl+Shift+D, or use File > Open Data Folder and go to the common folder).
  The filter loads it from Common\Files so it works live and in the Strategy
  Tester.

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
   TL_Export("my_ea_v4.csv");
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
     run it through onnxruntime; the win probability must match the filter's
     score within a stated tolerance (expect < 1e-4; exact float rounding).

A small helper: print the feature vector from TF_Score by uncommenting a
PrintFormat of the input[] array, then compare with the CSV row for the same
entry time.

## Documented limitations

- Pending orders, multi-symbol EAs, scaling in/out and netting adds are
  unsupported: the filter gates market entries on a single symbol/timeframe.
- On any error the filter blocks entries by default. Pass
  `allowUnfilteredOnError=true` to TF_Init only if you accept unfiltered
  trading during a filter failure.
- The ONNX output array is read flattened in graph order (label, then the two
  class probabilities). This matches the MQL5 ONNX runtime's behaviour but must
  be confirmed by the parity test above.
