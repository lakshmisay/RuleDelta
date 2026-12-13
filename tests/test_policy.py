import pytest
from policy_interactions import impact, policy

from ruledelta import Policy, compare_policies


def test_fixture():
    r = impact()
    e = next(x for x in r.policy_explanations if x.id == "E")
    assert e.masked_change and e.latent_reversal and e.witness == ("debt",)
    assert r.metadata.latent_reversals == 1 and r.summary.changed == 4


@pytest.mark.parametrize("rules", [{}, {"": bool}, {"x": 1}])
def test_rules(rules):
    with pytest.raises(ValueError):
        Policy(rules)


def test_params():
    p = policy(1, 1)
    for other in [Policy({"a": bool}), Policy(p.rules, "any")]:
        with pytest.raises(ValueError):
            compare_policies(data=[], old_policy=p, new_policy=other)
    for limit in [-1, True, 13]:
        with pytest.raises(ValueError):
            compare_policies(
                data=[], old_policy=p, new_policy=p, max_changed_rules=limit
            )
