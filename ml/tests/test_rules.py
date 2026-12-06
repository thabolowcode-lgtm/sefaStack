from sefastack.rules import Rule, apply_rules_mask, derive_rules, evaluate_rules, rule_effect
from sefastack.constants import model_features, ALL_GROUPS
from conftest import load_split, make_sample_csv


def _feats():
    return model_features(ALL_GROUPS)[1:]


def test_derive_rules_at_most_two(tmp_path):
    sp = load_split(make_sample_csv(str(tmp_path / "s.csv"), n=900))
    rules = derive_rules(sp.train, sp.compare, _feats(), max_rules=2)
    assert len(rules) <= 2
    assert len({r.feature for r in rules}) == len(rules)  # no duplicate features


def test_apply_rules_mask(tmp_path):
    sp = load_split(make_sample_csv(str(tmp_path / "s.csv"), n=900))
    rules = derive_rules(sp.train, sp.compare, _feats(), max_rules=2)
    mask = apply_rules_mask(sp.test, rules)
    assert mask.dtype == bool
    assert len(mask) == len(sp.test)


def test_evaluate_rules(tmp_path):
    sp = load_split(make_sample_csv(str(tmp_path / "s.csv"), n=900))
    rules = derive_rules(sp.train, sp.compare, _feats(), max_rules=2)
    ev = evaluate_rules(sp.test, rules)
    assert "base" in ev and "kept" in ev
    assert ev["base"]["trades"] >= ev["kept"]["trades"]


def test_rule_effect(tmp_path):
    sp = load_split(make_sample_csv(str(tmp_path / "s.csv"), n=900))
    eff = rule_effect(sp.test, Rule("adx", 1, ">=", 25.0))
    assert eff["rule"]["feature"] == "adx"
    assert "net_removed" in eff and "top10_winners_removed" in eff
