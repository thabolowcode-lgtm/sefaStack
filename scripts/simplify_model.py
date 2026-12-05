import onnx
from onnx import helper, TensorProto

src = "ml/data/run1/model.onnx"
m = onnx.load(src)
g = m.graph

tec = next(n for n in g.node if n.op_type == "TreeEnsembleClassifier")
print("TEC attrs:")
for a in tec.attribute:
    if a.name in ("post_transform", "n_trees"):
        print("  ", a.name, "=", a.i if a.type == onnx.AttributeProto.INT else a.s.decode() if a.type == onnx.AttributeProto.STRING else "?")

# Rebuild: only the TreeEnsembleClassifier + the float32 probability output.
new_tec = helper.make_node(
    "TreeEnsembleClassifier",
    list(tec.input),
    ["label_tensor", "probabilities"],
    name=tec.name,
    domain="ai.onnx.ml",
)
new_tec.attribute.extend(tec.attribute)

new_graph = helper.make_graph(
    [new_tec],
    "sefastack_simplified",
    [helper.make_tensor_value_info("input", TensorProto.FLOAT, [None, 19])],
    [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [None, 2])],
)

new_model = helper.make_model(new_graph, opset_imports=m.opset_import)
new_model.ir_version = m.ir_version
onnx.checker.check_model(new_model)
onnx.save(new_model, "ml/data/run1/model_simplified.onnx")
print("saved ml/data/run1/model_simplified.onnx")
