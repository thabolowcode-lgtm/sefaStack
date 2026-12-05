from sefastack.metrics import compute_metrics, equity_curve, longest_losing_run, max_drawdown


def test_compute_metrics_basic():
    net = [10, -5, 20, -10, 15]
    m = compute_metrics(net)
    assert m["trades"] == 5
    assert abs(m["win_rate"] - 0.6) < 1e-12
    assert m["net_profit"] == 30
    assert m["expectancy"] == 6.0
    assert m["profit_factor"] == 3.0
    assert m["longest_losing_run"] == 1


def test_max_drawdown():
    assert max_drawdown([10, 10, -25, 10]) == 25
    assert max_drawdown([1, 2, 3]) == 0
    assert max_drawdown([]) == 0


def test_longest_losing_run():
    assert longest_losing_run([5, -1, -2, -3, 4, -1, -1]) == 3
    assert longest_losing_run([1, 2, 3]) == 0
    assert longest_losing_run([0, -1, 0, -2]) == 4


def test_equity_curve():
    assert list(equity_curve([1, 2, -1])) == [1, 3, 2]


def test_empty_metrics():
    m = compute_metrics([])
    assert m["trades"] == 0
    assert m["expectancy"] is None
    assert m["profit_factor"] is None


def test_no_losses_profit_factor():
    m = compute_metrics([10, 20, 5])
    assert m["profit_factor"] is None  # no losing trades
    assert m["win_rate"] == 1.0
