import pandas as pd
import pytest

from sefastack.validation import validate
from conftest import make_sample_csv


def test_valid_sample(tmp_path):
    p = make_sample_csv(str(tmp_path / "ok.csv"), n=600)
    vr = validate(p)
    assert vr.ok, [e.message for e in vr.errors]
    assert vr.n_trades == 600
    assert vr.symbol == "EURUSD"
    assert vr.data_hash and len(vr.data_hash) == 64


def test_wrong_columns_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p)
    df = df.rename(columns={"atr_rel": "atr"})
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any("Columns are wrong" in e.message for e in vr.errors)


def test_wrong_version_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    df.loc[0, "feature_version"] = "v3"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "feature_version" for e in vr.errors)


def test_mixed_symbols_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    df.loc[5, "symbol"] = "GBPUSD"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "symbol" for e in vr.errors)


def test_win_disagrees_with_net(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    win_idx = df[df["net_profit"].astype(float) > 0].index[0]
    df.loc[win_idx, "win"] = "0"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "win" for e in vr.errors)


def test_exit_before_entry_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    t = df.loc[0, "time"]
    df.loc[0, "time"] = df.loc[0, "exit_time"]
    df.loc[0, "exit_time"] = t
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "exit_time" for e in vr.errors)


def test_non_numeric_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    df.loc[3, "rsi"] = "abc"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "rsi" for e in vr.errors)


def test_too_few_trades_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=150)
    vr = validate(p)
    assert not vr.ok
    assert any("at least 200" in e.message for e in vr.errors)


def test_below_500_warns(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=300)
    vr = validate(p)
    assert vr.ok
    assert any("below" in w.message for w in vr.warnings)


def test_class_imbalance_warns(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    df["net_profit"] = "50.0"
    df["win"] = "1"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert vr.ok
    assert any("under 20%" in w.message for w in vr.warnings)


def test_duplicate_position_rejected(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p)
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any(e.field == "position_id" for e in vr.errors)


def test_v4_upload_still_works(tmp_path):
    # Drop the v5 columns and label it v4: a legacy v4 log must still validate.
    p = make_sample_csv(str(tmp_path / "v4.csv"), n=600)
    df = pd.read_csv(p, dtype=str)
    df = df.drop(columns=["position_id", "initial_risk"])
    df["feature_version"] = "v4"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert vr.ok, [e.message for e in vr.errors]
    assert vr.n_trades == 600


def test_exit_as_entry_rejected(tmp_path):
    # Regression: an exit logged as a new entry (zero duration, mirrors another
    # trade) must be rejected.
    p = make_sample_csv(str(tmp_path / "bug.csv"), n=600)
    df = pd.read_csv(p, dtype=str)
    first = df.iloc[0]
    phantom = first.copy()
    phantom["time"] = first["exit_time"]
    phantom["exit_time"] = first["exit_time"]
    phantom["direction"] = str(-int(first["direction"]))
    df = pd.concat([df, phantom.to_frame().T], ignore_index=True)
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    assert any("new entry" in e.message for e in vr.errors)


def test_errors_carry_row_numbers(tmp_path):
    p = make_sample_csv(str(tmp_path / "in.csv"), n=600)
    df = pd.read_csv(p).astype(str)
    df.loc[7, "direction"] = "9"
    df.to_csv(p, index=False)
    vr = validate(p)
    assert not vr.ok
    dir_err = [e for e in vr.errors if e.field == "direction"]
    assert dir_err and dir_err[0].row is not None
