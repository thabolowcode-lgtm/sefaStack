import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import pytest

from sefastack.combine import combine_csvs, symbol_base

NL = chr(10)
HEADER = "time,symbol,direction,exit_time,net_profit,win"


def _csv(*rows: str) -> str:
    return NL.join([HEADER] + list(rows)) + NL


def test_symbol_base():
    assert symbol_base("XAUUSDm") == "XAUUSD"
    assert symbol_base("EURUSD.a") == "EURUSD"
    assert symbol_base("GBPUSD-") == "GBPUSD"
    assert symbol_base("US30") == "US30"
    assert symbol_base("XAUUSD") == "XAUUSD"


def test_combine_csvs_sorts_dedupes_and_normalizes(tmp_path):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text(_csv(
        "2026.01.01 00:00:00,XAUUSDm,1,2026.01.01 10:00:00,10,1",
        "2026.02.01 00:00:00,XAUUSDm,-1,2026.02.01 10:00:00,-5,0",
    ))
    new.write_text(_csv(
        "2026.03.01 00:00:00,XAUUSD,1,2026.03.01 10:00:00,8,1",
        "2026.02.01 00:00:00,XAUUSDm,-1,2026.02.01 10:00:00,-5,0",  # exact duplicate of old row 2
    ))

    out = tmp_path / "combined.csv"
    r = combine_csvs([str(old), str(new)], str(out))
    df = pd.read_csv(out, dtype=str, keep_default_na=False)

    assert r["n_trades"] == 3
    assert r["symbol"] == "XAUUSD"
    assert list(df["time"]) == ["2026.01.01 00:00:00", "2026.02.01 00:00:00", "2026.03.01 00:00:00"]
    assert set(df["symbol"]) == {"XAUUSD"}


def test_combine_rejects_mixed_instruments(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text(_csv("2026.01.01 00:00:00,XAUUSD,1,2026.01.01 10:00:00,10,1"))
    b.write_text(_csv("2026.01.02 00:00:00,EURUSD,1,2026.01.02 10:00:00,5,1"))

    with pytest.raises(ValueError):
        combine_csvs([str(a), str(b)], str(tmp_path / "out.csv"))


def test_combine_rejects_mismatched_headers(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text("time,symbol" + NL + "2026.01.01 00:00:00,XAUUSD" + NL)
    b.write_text("time,instrument" + NL + "2026.01.02 00:00:00,XAUUSD" + NL)

    with pytest.raises(ValueError):
        combine_csvs([str(a), str(b)], str(tmp_path / "out.csv"))
