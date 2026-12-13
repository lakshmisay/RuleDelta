"""One-pass threshold comparisons and synthetic boundary probes."""

import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from math import isfinite

from .core import RuleEvaluationError, evaluate, summarize, validate_row
from .models import Row, Rule, TransitionSummary
from .report import percent

Number = int | float


def number(value: Number) -> Number:
    if type(value) is int or (type(value) is float and isfinite(value)):
        return value
    raise ValueError("Expected a finite int or float")


def decision(rule: Rule, row: Row, pos: int, stage: str) -> bool:
    try:
        return evaluate(rule, row)
    except Exception:  # noqa: BLE001 - sanitize callback failures
        raise RuleEvaluationError(f"Record {pos} failed at {stage} rule") from None


@dataclass(frozen=True)
class SweepPoint:
    parameter: Number
    summary: TransitionSummary

    @property
    def eligibility_rate(self) -> float | None:
        s = self.summary
        return s.new_eligible / s.evaluated_rows if s.evaluated_rows else None


@dataclass(frozen=True)
class SweepReport:
    baseline: Number
    points: tuple[SweepPoint, ...]

    def show(self) -> None:
        print(f"Baseline {self.baseline}")
        print("Parameter | eligible | rate | lost | gained | net rate")
        for point in self.points:
            s = point.summary
            print(
                f"{point.parameter} | {s.new_eligible} | {percent(point.eligibility_rate)} | {s.tf} | {s.ft} | {percent(s.net_rate_delta)}"
            )

    def to_json(self) -> str:
        return json.dumps(
            {
                "baseline": self.baseline,
                "points": [
                    {**asdict(p), "eligibility_rate": p.eligibility_rate}
                    for p in self.points
                ],
            },
            allow_nan=False,
        )


def sweep(
    *,
    data: Iterable[Row],
    rule_factory: Callable[[Number], Rule],
    parameter_values: Iterable[Number],
    baseline: Number,
) -> SweepReport:
    """Compare each candidate to a fixed baseline on identical rows."""
    values = tuple(number(v) for v in parameter_values)
    if not values or len(set(values)) != len(values):
        raise ValueError("Supply at least one parameter and no duplicates")
    rules = {v: rule_factory(v) for v in dict.fromkeys((number(baseline), *values))}
    if not all(callable(rule) for rule in rules.values()):
        raise TypeError("rule_factory must return a callable")
    counts: dict[Number, Counter[str]] = {v: Counter() for v in values}
    for pos, row in enumerate(data, 1):
        validate_row(row, pos)
        old = decision(rules[baseline], row, pos, "baseline")
        for v in values:
            new = old if v == baseline else decision(rules[v], row, pos, "candidate")
            counts[v][("T" if old else "F") + ("T" if new else "F")] += 1
    return SweepReport(
        baseline, tuple(SweepPoint(v, summarize(counts[v])) for v in values)
    )


@dataclass(frozen=True)
class BoundaryCase:
    field: str
    boundary: Number
    offset: Number
    value: Number
    old_decision: bool
    new_decision: bool

    @property
    def changed(self) -> bool:
        return self.old_decision != self.new_decision


@dataclass(frozen=True)
class BoundaryReport:
    cases: tuple[BoundaryCase, ...]

    def show(self) -> None:
        print("Field | boundary | offset | value | old | new")
        for c in self.cases:
            print(
                f"{json.dumps(c.field)} | {c.boundary} | {c.offset} | {c.value} | {c.old_decision} | {c.new_decision}"
            )

    def to_json(self) -> str:
        return json.dumps(asdict(self), allow_nan=False)


def boundary_test(
    *,
    old_rule: Rule,
    new_rule: Rule,
    boundaries: Mapping[str, Iterable[Number]],
    template: Row,
    offsets: Iterable[Number] = (-1, 0, 1),
) -> BoundaryReport:
    """Change one synthetic field per case, preserving the other template fields."""
    validate_row(template, 1)
    steps = tuple(number(o) for o in offsets)
    if not boundaries or not steps:
        raise ValueError("Provide boundaries and offsets")
    cases: list[BoundaryCase] = []
    for field, limits in boundaries.items():
        if not isinstance(field, str) or not field:
            raise ValueError("Expected a field name")
        points = tuple(number(limit) for limit in limits)
        if not points:
            raise ValueError("Each field needs a threshold")
        for point in points:
            for step in steps:
                value = number(point + step)
                row = {**template, field: value}
                pos = len(cases) + 1
                cases.append(
                    BoundaryCase(
                        field,
                        point,
                        step,
                        value,
                        decision(old_rule, row, pos, "old"),
                        decision(new_rule, row, pos, "new"),
                    )
                )
    return BoundaryReport(tuple(cases))
