import pytest
from eligibility import impact

from ruledelta import RuleEvaluationError, compare


def test_fixture():
    s = impact().summary
    assert (s.evaluated_rows, s.tt, s.tf, s.ft, s.ff) == (8, 1, 2, 2, 3)
    assert (s.old_eligible, s.new_eligible, s.changed) == (3, 3, 4)
    assert (
        s.change_rate,
        s.loss_rate,
        s.gain_rate,
        s.net_rate_delta,
        s.retention_rate,
    ) == (0.5, 0.25, 0.25, 0, 1 / 3)


def test_isolation():
    row = {"a": []}
    calls = []

    def rule(r):
        assert not r["a"]
        r["a"].append(1)
        calls.append(1)
        return True

    assert (
        compare(data=(row for _ in range(2)), old_rule=rule, new_rule=rule).summary.tt
        == 2
    )
    assert calls == [1] * 4 and row == {"a": []}


@pytest.mark.parametrize("v", [0, 1, None, "yes"])
def test_errors(v):
    def bad(r):
        raise RuntimeError("secret")

    with pytest.raises(RuleEvaluationError, match="1.*old") as e:
        compare(data=[{}], old_rule=bad, new_rule=bool)
    assert "secret" not in str(e.value)
    r = compare(
        data=[{}],
        old_rule=lambda _: v,
        new_rule=bad,
        on_error="collect",
        include_details=True,
        group_by="x",
    )
    assert r.errors[0].stage == "old+new" and r.groups[0].summary.change_rate is None
    assert "secret" not in r.to_json()


@pytest.mark.parametrize(
    "rows", [[{}], [{"id": True}], [{"id": ""}], [{"id": 2}] * 2, [None], [{1: 1}]]
)
def test_invalid(rows):
    with pytest.raises(ValueError):
        compare(
            data=rows, id_key="id", old_rule=bool, new_rule=bool, on_error="collect"
        )
