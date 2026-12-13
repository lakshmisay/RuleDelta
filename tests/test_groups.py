import pytest
from eligibility import impact

from ruledelta import compare


def test_groups():
    a, b = impact().groups
    assert (a.group, a.summary.tf, a.summary.ft) == ("South", 2, 0)
    assert (b.group, b.summary.tf, b.summary.ft) == ("North", 0, 2)
    g = compare(
        data=[{}] + [{"x": v} for v in (None, "missing", True, 1, 1.0)],
        old_rule=bool,
        new_rule=bool,
        group_by="x",
    ).groups
    assert len(g) == 6 and g[0].missing and not g[1].missing


@pytest.mark.parametrize("v", [[], float("inf"), float("nan")])
def test_bad_group(v):
    with pytest.raises(ValueError):
        compare(data=[{"x": v}], old_rule=bool, new_rule=bool, group_by="x")
