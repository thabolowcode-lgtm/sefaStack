import numpy as np
from sefastack.validation import validate
from sefastack.splitting import split
from sefastack.training import train_model
from sefastack.constants import ALL_GROUPS

vr = validate("ml/data/sample_v4.csv")
sp = split(vr.data)
model = train_model(sp.train, sp.compare, list(ALL_GROUPS), seed=0)
booster = model.model.booster_
dump = booster.dump_model()

nodes = []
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

# One value per line, fixed decimals (no scientific notation), LF only.
# Note: this one-off is superseded by sefastack.export.dump_trees().
out = "ml/data/run1/EURUSD_H1_sefastack_model.txt"
with open(out, "w", newline="\n") as f:
    f.write(str(len(roots)) + "\n")
    f.write(str(len(nodes)) + "\n")
    for r in roots:
        f.write(str(r) + "\n")
    for (feat, thr, left, right, val) in nodes:
        f.write(str(feat) + "\n")
        f.write("{:.17f}".format(thr) + "\n")
        f.write(str(left) + "\n")
        f.write(str(right) + "\n")
        f.write("{:.17f}".format(val) + "\n")
print("wrote", out, "nodes:", len(nodes))

# Verify traversal still matches.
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
print("max abs diff:", float(np.max(np.abs(proba - trav))))
