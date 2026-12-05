import json

import numpy as np

from sefastack.constants import ALL_GROUPS, model_features
from sefastack.export import export, logger_feature_order, slot_mapping
from sefastack.training import train_model
from conftest import load_split, make_sample_csv


def _split(tmp_path, n=900):
    return load_split(make_sample_csv(str(tmp_path / "s.csv"), n=n))


def _model(sp):
    return train_model(sp.train, sp.compare, ALL_GROUPS, 0)


def test_onnx_parity_passes(tmp_path):
    sp = _split(tmp_path)
    m = _model(sp)
    out = tmp_path / "out"
    r = export(m.model, m.features, m.threshold, sp.test, str(out), "EURUSD", "H1", 0, "hash123", {}, "pass")
    assert r["parity_ok"] is True
    assert r["max_abs_diff"] <= 1e-5
    assert (out / "model.onnx").exists()
    assert (out / "metadata.json").exists()
    assert (out / "TradeFilterConfig.mqh").exists()


def test_metadata_contents(tmp_path):
    sp = _split(tmp_path)
    m = _model(sp)
    out = tmp_path / "out"
    export(m.model, m.features, m.threshold, sp.test, str(out), "EURUSD", "H1", 0, "hash123", {}, "inconclusive")
    meta = json.loads((out / "metadata.json").read_text())
    assert meta["feature_order"] == m.features
    assert meta["feature_order"][0] == "direction"
    assert meta["threshold"] == m.threshold
    assert meta["symbol"] == "EURUSD"
    assert meta["timeframe"] == "H1"
    assert meta["data_hash"] == "hash123"
    assert meta["verdict"] == "inconclusive"
    assert meta["feature_version"] == "v4"


def test_export_blocks_on_parity_failure(tmp_path, monkeypatch):
    sp = _split(tmp_path)
    m = _model(sp)
    import sefastack.export as ex

    monkeypatch.setattr(ex, "verify_parity", lambda *a, **k: 1.0)
    out = tmp_path / "out"
    r = ex.export(m.model, m.features, m.threshold, sp.test, str(out), "EURUSD", "H1", 0, "hash123", {}, "pass")
    assert r["parity_ok"] is False
    assert r["max_abs_diff"] == 1.0
    assert not (out / "model.onnx").exists()


def test_slot_mapping_consistent_with_features():
    feats = model_features(["momentum", "vwap"])
    sm = slot_mapping(feats)
    assert feats[0] == "direction"
    order = logger_feature_order()
    for i, name in enumerate(order):
        if name in feats:
            assert sm[i] == feats.index(name)
        else:
            assert sm[i] == -1
