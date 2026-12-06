from sefastack.range_analysis import range_analysis
from sefastack.constants import model_features, ALL_GROUPS
from conftest import load_split, make_sample_csv


def test_range_analysis_shape(tmp_path):
    sp = load_split(make_sample_csv(str(tmp_path / "s.csv"), n=900))
    feats = model_features(ALL_GROUPS)[1:]  # 18 logger features (no direction)
    ra = range_analysis(sp.train, feats)
    assert set(ra.keys()) == set(feats)
    for feature, dirs in ra.items():
        assert set(dirs.keys()) == {"long", "short"}
        for bins in dirs.values():
            for b in bins:
                assert {"min", "max", "count", "win_rate", "expectancy", "net_profit", "low_sample"} <= set(b.keys())
                assert b["count"] > 0
                assert 0.0 <= b["win_rate"] <= 1.0
