from sefastack.multisymbol import combine_configs

NL = chr(10)

SHARED = NL.join([
    "//+---",
    "#ifndef SEFASTACK_TRADEFILTERCONFIG_MQH",
    "#define SEFASTACK_TRADEFILTERCONFIG_MQH",
    '#define TF_TREE_FILE          "TREE"',
    '#define TF_SYMBOL             "SYM"',
    "#define TF_TIMEFRAME          PERIOD_M30",
    '#define TF_FEATURE_VERSION    "v5"',
    "#define TF_THRESHOLD          0.5000",
    "#define TF_N_INPUT            19",
    "#define TF_DIR_INDEX          0",
    'static const string TF_FEATURES[19] = { "direction", "rsi" };',
    "static const int TF_SLOT_TO_INDEX[18] = { 1, 2 };",
    "#endif",
    "",
])


def _cfg(symbol, tree, thresh):
    return SHARED.replace('"SYM"', '"' + symbol + '"').replace('"TREE"', '"' + tree + '"').replace("0.5000", str(thresh))


def test_combine_configs():
    a = _cfg("XAUUSDm", "XAUUSDm_M30_sefastack_model.txt", 0.5123)
    c = _cfg("EURUSD", "EURUSD_M30_sefastack_model.txt", 0.4801)
    out = combine_configs([a, c])
    assert "TF_MODEL_COUNT 2" in out
    assert "XAUUSDm_M30_sefastack_model.txt" in out
    assert "EURUSD_M30_sefastack_model.txt" in out
    assert "TF_FEATURES[19]" in out
    assert "TF_SLOT_TO_INDEX[18]" in out
    assert '"XAUUSDm"' in out and '"EURUSD"' in out


def test_combine_rejects_mismatch():
    a = _cfg("XAUUSDm", "XAUUSDm_M30.txt", 0.5)
    c = _cfg("EURUSD", "EURUSD_M30.txt", 0.5).replace("PERIOD_M30", "PERIOD_H1")
    try:
        combine_configs([a, c])
        assert False, "should have raised"
    except ValueError:
        pass
