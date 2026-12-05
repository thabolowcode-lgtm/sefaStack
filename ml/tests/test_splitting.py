import pandas as pd

from sefastack.splitting import split
from sefastack.constants import ALL_GROUPS, EXCLUDED_FEATURES, model_features


def _min_df(times, exits):
    return pd.DataFrame({"time": pd.to_datetime(times), "exit_time": pd.to_datetime(exits)})


def test_split_is_time_ordered(tmp_path):
    times = [f"2023-01-{d:02d} 00:00:00" for d in range(1, 31)]
    exits = [f"2023-01-{d:02d} 06:00:00" for d in range(1, 31)]
    sp = split(_min_df(times, exits))
    assert sp.train["time"].max() <= sp.compare["time"].min()
    assert sp.compare["time"].max() <= sp.test["time"].min()


def test_split_proportions(tmp_path):
    n = 1000
    times = [pd.Timestamp("2023-01-01") + pd.Timedelta(hours=2 * i) for i in range(n)]
    exits = [t + pd.Timedelta(hours=1) for t in times]
    sp = split(_min_df(times, exits))
    assert len(sp.train) >= 500
    assert len(sp.compare) >= 150
    assert len(sp.test) >= 150
    assert len(sp.train) + len(sp.compare) + len(sp.test) <= n


def test_overlap_removal_drops_leaky_train_trade():
    times = ["2023-01-01 00:00:00", "2023-01-02 00:00:00", "2023-01-03 00:00:00",
             "2023-01-04 00:00:00", "2023-01-05 00:00:00", "2023-01-06 00:00:00"]
    exits = ["2023-01-06 12:00:00", "2023-01-02 06:00:00", "2023-01-03 06:00:00",
             "2023-01-04 06:00:00", "2023-01-05 06:00:00", "2023-01-06 06:00:00"]
    sp = split(_min_df(times, exits))
    # Row 0 exits after the comparison period starts -> dropped from training.
    assert sp.train_dropped == 1
    assert len(sp.train) == 3
    compare_start = pd.Timestamp(sp.boundaries["compare_start"])
    assert (sp.train["exit_time"] < compare_start).all()


def test_no_leakage_invariant():
    n = 300
    times = [pd.Timestamp("2023-01-01") + pd.Timedelta(hours=3 * i) for i in range(n)]
    exits = [t + pd.Timedelta(hours=20) for t in times]  # long-held trades
    sp = split(_min_df(times, exits))
    assert (sp.train["exit_time"] < pd.Timestamp(sp.boundaries["compare_start"])).all()
    assert (sp.compare["exit_time"] < pd.Timestamp(sp.boundaries["test_start"])).all()


def test_split_is_deterministic(tmp_path):
    n = 400
    times = [pd.Timestamp("2023-01-01") + pd.Timedelta(hours=i) for i in range(n)]
    exits = [t + pd.Timedelta(hours=2) for t in times]
    df = _min_df(times, exits)
    a = split(df)
    b = split(df)
    assert len(a.train) == len(b.train)
    assert len(a.compare) == len(b.compare)
    assert len(a.test) == len(b.test)
    assert a.boundaries == b.boundaries


def test_excluded_columns_never_in_features():
    for groups in (["moving_averages"], ["momentum"], ["volatility"], list(ALL_GROUPS)):
        feats = model_features(groups)
        assert feats[0] == "direction"
        assert set(feats).isdisjoint(EXCLUDED_FEATURES)
        # direction must not appear twice
        assert feats.count("direction") == 1


def test_feature_order_matches_csv_order():
    feats = model_features(["vwap", "momentum"])
    from sefastack.constants import FEATURE_COLUMNS
    order = {c: i for i, c in enumerate(FEATURE_COLUMNS)}
    # direction first, then the rest sorted by CSV position
    assert feats[0] == "direction"
    rest = feats[1:]
    assert rest == sorted(rest, key=lambda c: order[c])
