import json
from decimal import Decimal

import pytest
from simulation import customers, threshold

from ruledelta import (
    Policy,
    RuleEvaluationError,
    boundary_test,
    compare,
    compare_policies,
    sweep,
)


def test_weights(tmp_path):
    r = compare(
        data=iter(customers),
        old_rule=lambda x: x["debt"] <= 50000,
        new_rule=threshold(750),
        weight_by="amount",
        group_by="region",
    )
    w = r.summary.weighted
    assert (w.lost_value, w.gained_value, w.net_change) == (4800000, 3200000, -1600000)
    assert r.groups[0].summary.weighted.net_change == -4800000
    assert json.loads(r.to_json())["summary"]["weighted"]["net_change"] == "-1600000"
    r.to_html(tmp_path / "r.html")
    assert "net -1600000" in (tmp_path / "r.html").read_text()


def test_decimal_failures():
    r = compare_policies(
        data=[{"x": 0.1}, {"x": Decimal("0.2")}, {"x": 99}],
        old_policy=Policy({"a": lambda r: True}),
        new_policy=Policy({"a": lambda r: False if r["x"] != 99 else None}),
        weight_by="x",
        on_error="collect",
    )
    assert r.summary.weighted.lost_value == Decimal("0.3")
    assert r.summary.failed_rows == 1
    assert "weighted" not in compare(data=[{}], old_rule=bool, new_rule=bool).to_json()


@pytest.mark.parametrize("x", [None, True, -1, "1", float("nan"), float("inf")])
def test_invalid(x):
    with pytest.raises(ValueError):
        compare(data=[{"x": x}], old_rule=bool, new_rule=bool, weight_by="x")


def test_sweep(capsys):
    calls = []

    def factory(t):
        def rule(r):
            calls.append(t)
            return r.pop("score") >= t

        return rule

    r = sweep(
        data=iter(customers),
        rule_factory=factory,
        parameter_values=iter([750, 700, 800]),
        baseline=700,
    )
    assert len(calls) == 9
    assert [p.eligibility_rate for p in r.points] == [2 / 3, 1, 0]
    assert r.points[0].summary.tf == 1
    assert json.loads(r.to_json())["points"][1]["eligibility_rate"] == 1
    r.show()
    assert "66.67%" in capsys.readouterr().out
    assert (
        sweep(data=[], rule_factory=threshold, parameter_values=[1], baseline=0)
        .points[0]
        .eligibility_rate
        is None
    )


@pytest.mark.parametrize("values", [[], [1, 1], [True], [float("nan")]])
def test_params(values):
    with pytest.raises(ValueError):
        sweep(data=[], rule_factory=threshold, parameter_values=values, baseline=0)


def test_boundary(capsys):
    r = boundary_test(
        old_rule=threshold(700),
        new_rule=threshold(750),
        boundaries={"score": [700, 750]},
        template={"score": 700},
    )
    assert [c.value for c in r.cases] == [699, 700, 701, 749, 750, 751]
    assert [c.changed for c in r.cases] == [False, True, True, True, False, False]
    assert len(json.loads(r.to_json())["cases"]) == 6
    r.show()
    assert "749" in capsys.readouterr().out


@pytest.mark.parametrize("limits", [{}, {"": [1]}, {"score": []}, {"score": [False]}])
def test_bad_boundary(limits):
    with pytest.raises(ValueError):
        boundary_test(old_rule=bool, new_rule=bool, boundaries=limits, template={})


def test_bad_factory():
    with pytest.raises(TypeError):
        sweep(data=[], rule_factory=lambda _: None, parameter_values=[1], baseline=0)


def test_sweep_matches_compare():
    sweep_result = sweep(
        data=iter(customers),
        rule_factory=threshold,
        parameter_values=[699, 750, 800],
        baseline=720,
    )
    for p in sweep_result.points:
        assert (
            p.summary
            == compare(
                data=customers, old_rule=threshold(720), new_rule=threshold(p.parameter)
            ).summary
        )


def test_no_weight_when_unchanged():
    result = compare(
        data=[{"amount": 5}], old_rule=bool, new_rule=bool, weight_by="amount"
    )
    assert result.summary.weighted.net_change == 0
    with pytest.raises(ValueError):
        compare(
            data=[{}],
            old_rule=bool,
            new_rule=bool,
            weight_by="amount",
            on_error="collect",
        )


def test_independence():
    template = {"a": 0, "b": 0}
    r = boundary_test(
        old_rule=lambda r: bool(r.pop("a")),
        new_rule=lambda r: r["a"] + r["b"] == 1,
        boundaries={"a": [1], "b": [1]},
        template=template,
        offsets=iter([0]),
    )
    assert [c.changed for c in r.cases] == [False, True]
    assert template == {"a": 0, "b": 0}
    with pytest.raises(RuleEvaluationError, match="new"):
        boundary_test(
            old_rule=bool, new_rule=lambda r: 1, boundaries={"x": [1]}, template={}
        )
