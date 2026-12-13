import pytest

from ruledelta import Policy, compare_policies


@pytest.mark.parametrize(
    "mode,sets", [("all", (("a", "b"),)), ("any", (("a",), ("b",)))]
)
def test_sets(mode, sets):
    calls = []

    def rule(r):
        calls.append(1)
        return False

    old = Policy(dict.fromkeys("ab", rule), mode)
    new = Policy(dict.fromkeys("ba", lambda r: True), mode)

    def run(**kw):
        return compare_policies(
            data=[{}], old_policy=old, new_policy=new, include_details=True, **kw
        )

    assert run().changes[0].minimal_sets == sets and len(calls) == 2
    for kw, status in [
        ({"max_changed_rules": 1}, "skipped_limit"),
        ({"explain": False}, "disabled"),
    ]:
        r = run(**kw)
        e = r.policy_explanations[0]
        assert e.explanation_status == status and e.changed_predicate_count == 2
        assert (
            e.latent_reversal is None
            and r.metadata.skipped_explanations == 1
            and r.summary.ft == 1
        )
