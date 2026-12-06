import json
from pathlib import Path

import numpy as np

from sefastack.constants import ALL_GROUPS, model_features
from sefastack.export import export, logger_feature_order, slot_mapping, tree_filename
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
    assert meta["feature_version"] == "v5"


def test_export_does_not_block_on_parity_failure(tmp_path, monkeypatch):
    sp = _split(tmp_path)
    m = _model(sp)
    import sefastack.export as ex

    monkeypatch.setattr(ex, "verify_parity", lambda *a, **k: 1.0)
    out = tmp_path / "out"
    r = ex.export(m.model, m.features, m.threshold, sp.test, str(out), "EURUSD", "H1", 0, "hash123", {}, "pass")
    assert r["parity_ok"] is False
    assert r["max_abs_diff"] == 1.0
    # The tree file + config are the shipped artifacts and are always written.
    assert Path(r["paths"]["trees"]).exists()
    assert (out / "TradeFilterConfig.mqh").exists()
    assert (out / "model.onnx").exists()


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


def _tree_predict(txt_path, X):
    lines = txt_path.read_text().splitlines()
    nt = int(lines[0])
    nn = int(lines[1])
    idx = 2
    roots = [int(lines[idx + i]) for i in range(nt)]
    idx += nt
    nodes = []
    for _ in range(nn):
        feat = int(lines[idx])
        thr = float(lines[idx + 1])
        left = int(lines[idx + 2])
        right = int(lines[idx + 3])
        val = float(lines[idx + 4])
        idx += 5
        nodes.append((feat, thr, left, right, val))

    def score(x):
        s = 0.0
        for r in roots:
            i = r
            while True:
                feat, thr, left, right, val = nodes[i]
                if feat == -1:
                    s += val
                    break
                i = left if x[feat] <= thr else right
        return 1.0 / (1.0 + np.exp(-s))

    return np.array([score(x) for x in X])


def test_tree_file_matches_lightgbm(tmp_path):
    sp = _split(tmp_path)
    m = _model(sp)
    out = tmp_path / "out"
    r = export(m.model, m.features, m.threshold, sp.test, str(out), "EURUSD", "H1", 0, "hash123", {}, "pass")
    assert r["parity_ok"] is True

    txt = Path(r["paths"]["trees"])
    assert txt.exists()
    assert txt.name == "EURUSD_H1_sefastack_model.txt"
    header = txt.read_text().splitlines()
    nt = int(header[0])
    nn = int(header[1])
    assert nt == m.model.n_estimators
    # 2 header lines + nt roots + nn * 5 node values
    assert len(header) == 2 + nt + nn * 5

    X = sp.test[m.features].to_numpy()
    expected = m.model.predict_proba(X)[:, 1]
    got = _tree_predict(txt, X)
    np.testing.assert_allclose(got, expected, atol=1e-6)
    # Native tree traversal matches LightGBM up to sigmoid float rounding.
    assert float(np.max(np.abs(got - expected))) <= 1e-9


def test_tree_filename():
    assert tree_filename("EURUSD", "H1") == "EURUSD_H1_sefastack_model.txt"
    assert tree_filename("EURUSDm", "H1") == "EURUSDm_H1_sefastack_model.txt"
    assert tree_filename("XAU/USD", "M15") == "XAUUSD_M15_sefastack_model.txt"
    assert tree_filename(None, None) == "UNKNOWN_CURRENT_sefastack_model.txt"
    assert tree_filename("", "") == "UNKNOWN_CURRENT_sefastack_model.txt"
