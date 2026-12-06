# SefaStack ml - the pure training pipeline

This package is the heart of SefaStack V1. It validates a v4 or v5 logger CSV, splits
it without leakage, trains a LightGBM win/loss filter with walk-forward grid
search, reports honestly, and exports a model verified against LightGBM (ONNX
for a Python parity check, plus a plain-text tree file that MT5 evaluates
natively).

It runs standalone from the command line - no web app, database or worker is
needed. The web worker calls the exact same `run_pipeline()` function.

## Install

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock.txt
.venv/Scripts/python -m pip install -e .
```

(The exact pinned versions are in `requirements.lock.txt` at the repo root.)

## Quick start

```bash
# 1. Generate a sample v5 CSV
sefastack sample --out sample_v4.csv --n 1500

# 2. Validate it
sefastack validate --csv sample_v4.csv

# 3. Full run: validate -> split -> train -> report -> export
sefastack run --csv sample_v4.csv --out run1 --timeframe H1
```

`run1/report.json` holds the report; `run1/model.onnx`,
`run1/<symbol>_<timeframe>_sefastack_model.txt` (the tree file MT5 loads, e.g.
`run1/EURUSD_H1_sefastack_model.txt`), `run1/metadata.json` and
`run1/TradeFilterConfig.mqh` are the download artifacts (written only after the
ONNX parity check passes). The tree file name is unique per symbol+timeframe.

## Feature groups

Pass a comma-separated list of group keys with `--groups`. Direction is always
included. The default is all groups.

```
moving_averages   dist_fast, trend, slope, dist_sma200
momentum          rsi, stoch_k, stoch_d, macd_hist, cci
volatility        atr_rel, bb_pctb, bb_width
trend_strength    adx, di_diff
vwap              dist_vwap
context           spread_atr, hour, weekday
```

```bash
# Experiments: training + comparison only (never touches the final test)
sefastack experiment --csv sample_v4.csv --groups momentum,volatility --ablation
```

## What the pipeline guarantees

- **No leakage.** Rows are sorted by entry time and split 60/20/20 into
  training, comparison and final test. Trades whose exit overlaps the next
  period are dropped. The threshold is chosen on the comparison period only;
  the final test is computed once and the tested model is the shipped model.
- **Identical features.** Training features and the live MQL5 filter features
  share one order (direction first, then selected features in CSV order),
  derived from the same logger feature function.
- **Honest verdict.** Pass / No reliable edge / Inconclusive. "No reliable edge
  found" is a successful result, not a failure.
- **Reproducible.** Every run stores the data hash, settings, library versions
  and the random seed.

## Tests

```bash
.venv/Scripts/python -m pytest
```

The suite covers validation, leakage (split order, overlap removal, excluded
columns), model parity (LightGBM -> ONNX -> native trees), and the "random
labels do not routinely pass" acceptance test.

## Notes and limitations

- Results are historical and exclude effects the backtest did not model
  (slippage, latency, gaps, swaps, spread changes).
- This is a research tool, not financial advice. Nothing here promises profit.
