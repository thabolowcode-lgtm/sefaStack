"""Model export: native tree file + metadata + MQL5 config (plus best-effort ONNX).

The shipped model is the native LightGBM tree file (MT5 cannot load LightGBM via
ONNX). ONNX is exported only as a Python-side diagnostic; its parity vs LightGBM
is recorded but never blocks the download.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import constants as C
from .reproducibility import library_versions, stable_json

PARITY_TOLERANCE = 1e-5
TARGET_OPSET = 13

TIMEFRAME_MAP = {
    "M1": "PERIOD_M1",
    "M5": "PERIOD_M5",
    "M15": "PERIOD_M15",
    "M30": "PERIOD_M30",
    "H1": "PERIOD_H1",
    "H4": "PERIOD_H4",
    "D1": "PERIOD_D1",
    "W1": "PERIOD_W1",
    "MN1": "PERIOD_MN1",
}


def logger_feature_order() -> List[str]:
    """The 18 logger features in the order TL_Features fills f[0..17]."""
    return list(C.FEATURE_COLUMNS[1:])


def slot_mapping(features: List[str]) -> List[int]:
    """For each of the 18 logger slots, the model input index, or -1."""
    feat_index = {name: i for i, name in enumerate(features)}
    return [feat_index.get(name, -1) for name in logger_feature_order()]


def _strip_zipmap(model_proto):
    """Remove the ZipMap node so outputs are a label tensor and a probability tensor."""
    import onnx
    from onnx import TensorProto, helper

    g = model_proto.graph
    zip_node = None
    for n in g.node:
        if n.op_type == "ZipMap":
            zip_node = n
            break
    if zip_node is None:
        return model_proto

    prob_input = zip_node.input[0]   # raw probability tensor feeding the ZipMap
    prob_output = zip_node.output[0]  # 'probabilities'

    # 1. Drop the ZipMap node.
    new_nodes = [n for n in g.node if n.op_type != "ZipMap"]
    del g.node[:]
    g.node.extend(new_nodes)

    # 2. Rename the node that produced prob_input so it emits prob_output.
    for i, n in enumerate(g.node):
        if prob_input in list(n.output):
            new_out = [prob_output if o == prob_input else o for o in n.output]
            new_node = helper.make_node(n.op_type, list(n.input), new_out, name=n.name)
            new_node.attribute.extend(n.attribute)
            g.node[i].CopyFrom(new_node)
            break

    # 3. Normalise the two outputs: label int64 [None], probabilities float32 [None, 2].
    for o in g.output:
        if o.name == prob_output:
            o.type.CopyFrom(helper.make_tensor_type_proto(TensorProto.FLOAT, [None, 2]))
        else:
            o.type.CopyFrom(helper.make_tensor_type_proto(TensorProto.INT64, [None]))

    onnx.checker.check_model(model_proto)
    return model_proto


def convert_model(model: object, features: List[str], target_opset: int = TARGET_OPSET):
    """Convert a fitted LGBMClassifier to ONNX without a ZipMap node."""
    from onnxmltools.convert import convert_lightgbm
    from onnxmltools.convert.common.data_types import FloatTensorType

    initial_types = [("input", FloatTensorType([None, len(features)]))]
    onx = convert_lightgbm(model, initial_types=initial_types, target_opset=target_opset)
    return _strip_zipmap(onx)


def _shape_dims(value_info) -> List[Optional[int]]:
    dims: List[Optional[int]] = []
    for d in value_info.type.tensor_type.shape.dim:
        if d.HasField("dim_value"):
            dims.append(int(d.dim_value))
        else:
            dims.append(None)
    return dims


def introspect_onnx(model_proto) -> Dict[str, object]:
    graph = model_proto.graph
    inputs = []
    for inp in graph.input:
        inputs.append({"name": inp.name, "shape": _shape_dims(inp), "elem_type": int(inp.type.tensor_type.elem_type)})
    outputs = []
    for o in graph.output:
        outputs.append({"name": o.name, "shape": _shape_dims(o), "elem_type": int(o.type.tensor_type.elem_type)})
    return {"inputs": inputs, "outputs": outputs}


def _find_probability_output(outputs: List[Dict[str, object]]) -> Dict[str, object]:
    for o in outputs:
        shape = o["shape"]
        if len(shape) == 2 and shape[-1] == 2:
            return o
    for o in outputs:
        if o["elem_type"] == 1:  # FLOAT
            return o
    raise RuntimeError("could not locate a probability output tensor")


def verify_parity(model: object, features: List[str], test_df: pd.DataFrame, onnx_path: str) -> float:
    """Return the max absolute difference between LightGBM and onnxruntime."""
    import onnxruntime as ort

    X = test_df[features].astype("float32").to_numpy()
    lgb_proba = np.asarray(model.predict_proba(X), dtype=np.float32)

    sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
    input_name = sess.get_inputs()[0].name
    out_names = [o.name for o in sess.get_outputs()]
    results = sess.run(out_names, {input_name: X})

    # Locate the [N, 2] probability tensor among the outputs.
    proba = None
    for arr in results:
        a = np.asarray(arr)
        if a.ndim == 2 and a.shape[1] == 2:
            proba = a
            break
    if proba is None:
        raise RuntimeError("no [N, 2] probability tensor in ONNX outputs")
    proba = np.asarray(proba, dtype=np.float32)
    return float(np.max(np.abs(proba - lgb_proba)))


def _timeframe_mql(timeframe: Optional[str]) -> str:
    if timeframe is None:
        return "PERIOD_CURRENT"
    return TIMEFRAME_MAP.get(str(timeframe).upper(), "PERIOD_CURRENT")


def dump_trees(model: object, out_path: str) -> str:
    """Export the LightGBM tree ensemble to plain text for native MQL5 evaluation."""
    NL = chr(10)
    booster = model.booster_
    dump = booster.dump_model()

    nodes = []  # (feature, threshold, left, right, value); feature == -1 => leaf
    roots = []
    for tree in dump["tree_info"]:
        roots.append(len(nodes))
        structure = tree["tree_structure"]

        def flatten(node):
            idx = len(nodes)
            nodes.append(None)
            if "leaf_value" in node:
                nodes[idx] = (-1, 0.0, 0, 0, node["leaf_value"])
                return idx
            feat = node["split_feature"]
            thr = node["threshold"]
            decision = node.get("decision_type", "no_greater")
            left = flatten(node["left_child"])
            right = flatten(node["right_child"])
            if decision not in ("no_greater", "<="):
                left, right = right, left
            nodes[idx] = (feat, thr, left, right, 0.0)
            return idx

        flatten(structure)

    with open(out_path, "w", newline=chr(10)) as f:
        f.write(str(len(roots)) + NL)
        f.write(str(len(nodes)) + NL)
        for r in roots:
            f.write(str(r) + NL)
        for (feat, thr, left, right, val) in nodes:
            f.write(str(feat) + NL)
            f.write("{:.17f}".format(thr) + NL)
            f.write(str(left) + NL)
            f.write(str(right) + NL)
            f.write("{:.17f}".format(val) + NL)
    return out_path


def tree_filename(symbol: Optional[str], timeframe: Optional[str]) -> str:
    """Unique per-run tree file name: <symbol>_<timeframe>_sefastack_model.txt."""
    bad = frozenset(chr(c) for c in (34, 42, 47, 58, 60, 62, 92, 124, 63, 32, 9, 10, 13))
    sym = "".join(ch for ch in (symbol or "").strip() if ch not in bad) or "UNKNOWN"
    tf = "".join(ch for ch in (timeframe or "").strip() if ch not in bad) or "CURRENT"
    return f"{sym}_{tf}_sefastack_model.txt"


def generate_trade_filter_config(
    features: List[str],
    threshold: float,
    symbol: Optional[str],
    timeframe: Optional[str],
    verdict_label: str,
    data_hash: Optional[str],
    io: Dict[str, object],
) -> str:
    """Generate TradeFilterConfig.mqh from the exported model."""
    mapping = slot_mapping(features)
    dir_index = features.index("direction")

    map_parts = ", ".join(str(i) for i in mapping)
    feat_parts = ", ".join('"' + f + '"' for f in features)

    return f'''//+------------------------------------------------------------------+
//| TradeFilterConfig.mqh - generated by SefaStack. Do not edit.     |
//+------------------------------------------------------------------+
#ifndef SEFASTACK_TRADEFILTERCONFIG_MQH
#define SEFASTACK_TRADEFILTERCONFIG_MQH

#define TF_TREE_FILE          "{tree_filename(symbol, timeframe)}"
#define TF_SYMBOL             "{symbol or ""}"
#define TF_TIMEFRAME          {_timeframe_mql(timeframe)}
#define TF_FEATURE_VERSION    "{C.FEATURE_VERSION}"
#define TF_THRESHOLD          {threshold:.9f}
#define TF_N_INPUT            {len(features)}
#define TF_DIR_INDEX          {dir_index}

// Model feature order (input vector), direction first.
static const string TF_FEATURES[{len(features)}] = {{ {feat_parts} }};

// TF_SLOT_TO_INDEX[i] = model input index for logger feature f[i], or -1.
static const int TF_SLOT_TO_INDEX[18] = {{ {map_parts} }};

// Metadata
#define TF_DATA_HASH         "{data_hash or ""}"
#define TF_VERDICT           "{verdict_label}"
#define TF_MODEL_TYPE        "lightgbm_binary"

#endif
'''


def build_metadata(
    features: List[str],
    threshold: float,
    symbol: Optional[str],
    timeframe: Optional[str],
    seed: int,
    data_hash: Optional[str],
    config: Dict[str, object],
    verdict_label: str,
    io: Dict[str, object],
) -> Dict[str, object]:
    return {
        "format": "sefastack-v1-model",
        "model_type": "lightgbm_binary",
        "feature_version": C.FEATURE_VERSION,
        "feature_order": features,
        "slot_mapping": slot_mapping(features),
        "threshold": threshold,
        "symbol": symbol,
        "timeframe": timeframe,
        "data_hash": data_hash,
        "seed": seed,
        "verdict": verdict_label,
        "config": config,
        "onnx": io,
        "libraries": library_versions(),
    }


def export(
    model: object,
    features: List[str],
    threshold: float,
    test_df: pd.DataFrame,
    out_dir: str,
    symbol: Optional[str],
    timeframe: Optional[str],
    seed: int,
    data_hash: Optional[str],
    config: Dict[str, object],
    verdict_label: str,
) -> Dict[str, object]:
    os.makedirs(out_dir, exist_ok=True)

    # The shipped model is the native tree file (written below). ONNX is only a
    # Python-side diagnostic, so its parity is recorded but never blocks.
    parity_ok = True
    max_diff = 0.0
    io: Dict[str, object] = {"inputs": [], "outputs": []}
    try:
        onx = convert_model(model, features)
        io = introspect_onnx(onx)
        from onnx import save as onnx_save

        model_path = os.path.join(out_dir, "model.onnx")
        onnx_save(onx, model_path)
        max_diff = verify_parity(model, features, test_df, model_path)
        parity_ok = max_diff <= PARITY_TOLERANCE
    except Exception:  # noqa: BLE001
        parity_ok = False

    metadata = build_metadata(features, threshold, symbol, timeframe, seed, data_hash, config, verdict_label, io)
    with open(os.path.join(out_dir, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, sort_keys=True)

    mqh = generate_trade_filter_config(features, threshold, symbol, timeframe, verdict_label, data_hash, io)
    with open(os.path.join(out_dir, "TradeFilterConfig.mqh"), "w", encoding="utf-8") as f:
        f.write(mqh)

    tree_path = dump_trees(model, os.path.join(out_dir, tree_filename(symbol, timeframe)))

    return {
        "parity_ok": parity_ok,
        "max_abs_diff": max_diff,
        "tolerance": PARITY_TOLERANCE,
        "paths": {
            "model": os.path.join(out_dir, "model.onnx"),
            "metadata": os.path.join(out_dir, "metadata.json"),
            "config": os.path.join(out_dir, "TradeFilterConfig.mqh"),
            "trees": tree_path,
        },
        "io": io,
    }
