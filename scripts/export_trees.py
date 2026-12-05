import numpy as np
from sefastack.validation import validate
from sefastack.splitting import split
from sefastack.training import train_model
from sefastack.constants import ALL_GROUPS

# 1. Reproduce the trained model (same settings as the exported ONNX).
vr = validate("ml/data/sample_v4.csv")
sp = split(vr.data)
model = train_model(sp.train, sp.compare, list(ALL_GROUPS), seed=0)
booster = model.model.booster_
dump = booster.dump_model()

print("num trees:", len(dump["tree_info"]))
print("features:", len(model.features), model.features[:3], "...")
print("threshold:", model.threshold)

# 2. Flatten each tree into a node array.
nodes = []   # (feature, threshold, left, right, value); feature == -1 => leaf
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
        # split node
        feat = node["split_feature"]
        thr = node["threshold"]
        decision = node.get("decision_type", "no_greater")
        left = flatten(node["left_child"])
        right = flatten(node["right_child"])
        # LightGBM: decision_type "no_greater" => left if value <= threshold.
        # decision_type ">" => left if value > threshold. Encode dir in threshold sign trick
        # by storing a flipped threshold marker via feature encoding; simpler: store "lt" bool as
        # a separate field is avoided -- we keep (feature, threshold, left, right, value) and use <= .
        if decision not in ("no_greater", "<="):
            # ">" split: swap children so <= still works (left <- right).
            left, right = right, left
        nodes[idx] = (feat, thr, left, right, 0.0)
        return idx

    flatten(structure)

# 3. Write the tree file.
out = "ml/data/run1/sefastack_model.txt"
with open(out, "w") as f:
    f.write(str(len(roots)) + " " + str(len(nodes)) + "\n")
    f.write(" ".join(str(r) for r in roots) + "\n")
    for (feat, thr, left, right, val) in nodes:
        f.write(str(feat) + " " + str(thr) + " " + str(left) + " " + str(right) + " " + str(val) + "\n")
print("wrote", out, "nodes:", len(nodes))

# 4. Verify traversal matches LightGBM predict_proba.
def sigmoid(s):
    return 1.0 / (1.0 + np.exp(-s))

def predict_raw(x):
    score = 0.0
    for r in roots:
        node = r
        while nodes[node][0] >= 0:
            feat, thr, left, right, _ = nodes[node]
            node = left if x[feat] <= thr else right
        score += nodes[node][4]
    return score

X = sp.test[model.features].astype(float).to_numpy()
proba = model.model.predict_proba(X)[:, 1]
trav = np.array([sigmoid(predict_raw(x)) for x in X])
print("max abs diff (traversal vs LightGBM):", float(np.max(np.abs(proba - trav))))
