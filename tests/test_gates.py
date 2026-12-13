import pytest
from eligibility import impact

from ruledelta import GateViolation, compare


def test_limits():
    r = impact()
    r.assert_limits(max_change_rate=0.5, max_loss_rate=0.25, max_group_loss_rate=0.5)
    with pytest.raises(
        GateViolation, match="max_change_rate.*max_loss_rate.*max_group_loss_rate"
    ):
        r.assert_limits(max_change_rate=0.4, max_loss_rate=0, max_group_loss_rate=0.2)
    with pytest.raises(GateViolation, match="skipped groups 2"):
        r.assert_limits(max_group_loss_rate=1, min_group_size=5)
    with pytest.raises(GateViolation):
        compare(data=[], old_rule=bool, new_rule=bool).assert_limits()
    bad = compare(data=[{}], old_rule=lambda _: 1, new_rule=bool, on_error="collect")
    with pytest.raises(GateViolation):
        bad.assert_limits()
    with pytest.raises(GateViolation):
        bad.assert_limits(max_failed_rows=None, max_loss_rate=1)


@pytest.mark.parametrize("v", [True, -1, 1.1, float("nan"), float("inf"), "1"])
def test_invalid(v):
    with pytest.raises(ValueError):
        impact().assert_limits(max_loss_rate=v)
    with pytest.raises(ValueError):
        impact().assert_limits(min_group_size=v)
