from sefastack.setfile import feature_slot, merge_set, rules_to_set
from sefastack.rules import Rule


def test_feature_slot():
    assert feature_slot("atr_rel") == 0
    assert feature_slot("rsi") == 4
    assert feature_slot("adx") == 14
    assert feature_slot("dist_vwap") == 17


def test_rules_to_set():
    rules = [Rule("adx", 1, ">=", 25.0), Rule("rsi", -1, "<=", 70.0)]
    text = rules_to_set(rules)
    assert "TF_Mode=1" in text
    assert "TF_R1Feature=14" in text
    assert "TF_R1Dir=1" in text
    assert "TF_R1Op=1" in text
    assert "TF_R1Threshold=25.000000" in text
    assert "TF_R2Feature=4" in text
    assert "TF_R2Dir=-1" in text
    assert "TF_R2Op=0" in text


def test_single_rule_second_slot_disabled():
    text = rules_to_set([Rule("adx", 1, ">=", 25.0)])
    assert "TF_R1Feature=14" in text
    assert "TF_R2Feature=-1" in text


def test_merge_set_preserves_other_keys():
    existing = """InpEmaLen=9
InpUseVwap=false
TF_Mode=0
TF_R1Feature=-1
"""
    merged = merge_set(existing, [Rule("adx", 1, ">=", 25.0)])
    assert "InpEmaLen=9" in merged
    assert "InpUseVwap=false" in merged
    assert "TF_Mode=1" in merged
    assert "TF_R1Feature=14" in merged
    assert "TF_Mode=0" not in merged
    assert "TF_R1Feature=-1" not in merged
