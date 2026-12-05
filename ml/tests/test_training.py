import numpy as np

from sefastack.training import select_threshold, train_model
from sefastack.constants import ALL_GROUPS, FEATURE_GROUPS
from conftest import load_split, make_sample_csv


def _split(tmp_path, n=900):
    return load_split(make_sample_csv(str(tmp_path / "s.csv"), n=n))


def test_feature_order_direction_first(tmp_path):
    sp = _split(tmp_path)
    m = train_model(sp.train, sp.compare, ["momentum"], 0)
    assert m.features[0] == "direction"
    assert set(m.features) == {"direction"} | set(FEATURE_GROUPS["momentum"])


def test_threshold_keeps_at_least_30pct(tmp_path):
    sp = _split(tmp_path)
    m = train_model(sp.train, sp.compare, ALL_GROUPS, 0)
    assert m.compare_keep_frac >= 0.3 - 1e-9


def test_reproducible_same_seed(tmp_path):
    sp = _split(tmp_path)
    a = train_model(sp.train, sp.compare, ["momentum", "volatility"], 123)
    b = train_model(sp.train, sp.compare, ["momentum", "volatility"], 123)
    assert a.threshold == b.threshold
    X = sp.compare[a.features].astype(float)
    assert np.allclose(a.score(X), b.score(X), atol=1e-12)


def test_select_threshold_prefers_profitable_region():
    scores = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0])
    net = np.array([100, 100, 100, 100, 100, -50, -50, -50, -50, -50])
    c = select_threshold(scores, net, 0.3)
    assert c.keep_frac >= 0.3 - 1e-9
    assert c.expectancy > 0
