import numpy as np

from sefastack.report import bootstrap_improvement_ci, random_filter_baseline, verdict


def test_verdict_no_edge():
    assert verdict(50, 5.0, 5.5, 0.1, 1.0)["label"] == "no_edge"


def test_verdict_pass():
    assert verdict(50, 6.0, 5.0, 0.2, 1.0)["label"] == "pass"


def test_verdict_inconclusive_too_few_kept():
    assert verdict(10, 6.0, 5.0, 0.2, 1.0)["label"] == "inconclusive"


def test_verdict_inconclusive_ci_not_positive():
    assert verdict(50, 6.0, 5.0, -0.1, 1.0)["label"] == "inconclusive"


def test_random_baseline_shape_and_range():
    rng = np.random.default_rng(0)
    net = rng.normal(0, 10, 200)
    b = random_filter_baseline(net, 50, n_sims=500, seed=1)
    assert len(b) == 500
    assert b.min() <= b.mean() <= b.max()


def test_bootstrap_ci_positive_when_clear_signal():
    net = np.concatenate([np.ones(50) * 10, np.ones(150) * -5])
    kept = np.array([True] * 50 + [False] * 150)
    lo, hi = bootstrap_improvement_ci(net, kept, n_boot=500, seed=0)
    assert lo > 0
    assert hi > 0
