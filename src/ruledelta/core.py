from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal, Inexact, localcontext
from math import isfinite

from .models import (
    ID,
    ChangeRecord,
    ErrorRecord,
    GroupSummary,
    Label,
    Metadata,
    PolicyExplanation,
    Row,
    Rule,
    TransitionSummary,
    WeightedImpact,
)
from .report import ImpactReport


class RuleEvaluationError(Exception):
    """A callback or record copy failed."""


@dataclass
class Totals:
    counts: Counter[str] = field(default_factory=Counter)
    lost: Decimal = Decimal(0)
    gained: Decimal = Decimal(0)

    def add(self, key: str, weight: Decimal | None) -> None:
        self.counts[key] += 1
        if weight is not None:
            with localcontext() as ctx:
                ctx.traps[Inexact] = True
                if key == "TF":
                    self.lost += weight
                elif key == "FT":
                    self.gained += weight


def summarize(
    c: Counter[str], weighted: WeightedImpact | None = None
) -> TransitionSummary:
    tt, tf, ft, ff = (c[k] for k in ("TT", "TF", "FT", "FF"))
    n = tt + tf + ft + ff
    assert c.total() == n + c["failed"]

    def rate(x: int) -> float | None:
        return x / n if n else None

    return TransitionSummary(
        c.total(),
        n,
        c["failed"],
        tt,
        tf,
        ft,
        ff,
        tt + tf,
        tt + ft,
        tf + ft,
        rate(tf + ft),
        rate(tf),
        rate(ft),
        rate(ft - tf),
        tt / (tt + tf) if tt + tf else None,
        weighted,
    )


def finish(t: Totals, name: str | None) -> TransitionSummary:
    if name is None:
        return summarize(t.counts)
    with localcontext() as ctx:
        ctx.traps[Inexact] = True
        return summarize(
            t.counts, WeightedImpact(name, t.lost, t.gained, t.gained - t.lost)
        )


def evaluate(rule: Rule, row: Row) -> bool:
    answer = rule(deepcopy(row))
    if type(answer) != bool:
        raise TypeError
    return answer


def validate_row(row: Row, pos: int) -> None:
    if not isinstance(row, Mapping) or any(not isinstance(k, str) for k in row):
        raise ValueError(f"Invalid row at position {pos}")


Resolver = Callable[
    [ID, list[bool], list[bool]], tuple[bool, bool, PolicyExplanation | None]
]


def replay(
    data: Iterable[Row],
    old: Sequence[Rule],
    new: Sequence[Rule],
    group_by: str | None,
    id_key: str | None,
    include_details: bool,
    on_error: str,
    resolve: Resolver | None = None,
    weight_by: str | None = None,
) -> ImpactReport:
    if on_error not in ("raise", "collect") or type(include_details) != bool:
        raise ValueError("Invalid on_error or include_details")
    if any(k is not None and type(k) != str for k in (group_by, id_key, weight_by)):
        raise ValueError("Field names must be strings")
    if not all(callable(f) for f in (*old, *new)):
        raise TypeError("Expected callable rules")
    seen: set[ID] = set()
    groups: dict[tuple[bool, type, Label], Totals] = {}
    counts = Totals()
    failures: Counter[str] = Counter()
    changes = []
    errors = []
    explanations = []
    masked = latent = evaluated = skipped = 0
    for pos, row in enumerate(data, 1):
        validate_row(row, pos)
        weight = None
        if weight_by is not None:
            raw = row.get(weight_by)
            if type(raw) not in (int, float, Decimal):
                raise ValueError(f"Missing or invalid weight at position {pos}")
            weight = Decimal(str(raw))
            if not weight.is_finite() or weight < 0:
                raise ValueError(f"Invalid weight at position {pos}")
        rid: ID = pos
        if id_key is not None:
            value = row.get(id_key)
            if (
                value is None
                or type(value) not in (int, str)
                or value == ""
                or value in seen
            ):
                raise ValueError(f"Missing, invalid or duplicate ID at position {pos}")
            rid = value
            seen.add(rid)
        missing = group_by is not None and group_by not in row
        label: Label = row.get(group_by) if group_by is not None else None
        if type(label) not in (str, int, float, bool, type(None)) or (
            isinstance(label, float) and not isfinite(label)
        ):
            raise ValueError(f"Invalid group at position {pos}")
        bucket = None
        if group_by is not None:
            group_key = (missing, type(label), label)
            if group_key not in groups:
                groups[group_key] = Totals()
            bucket = groups[group_key]
        results: list[list[bool]] = [[], []]
        failed = []
        for i, (stage, rules) in enumerate((("old", old), ("new", new))):
            for rule in rules:
                try:
                    results[i].append(evaluate(rule, row))
                except Exception:  # noqa: BLE001 - sanitize callback failures
                    if stage not in failed:
                        failed.append(stage)
                if failed and on_error == "raise":
                    raise RuleEvaluationError(
                        f"Record {pos} failed at {stage} rule"
                    ) from None
        if failed:
            key = "failed"
            stage = "+".join(failed)
            failures[stage] += 1
            if include_details:
                errors.append(ErrorRecord(rid, pos, stage))
        else:
            exp = None
            if resolve:
                a, b, exp = resolve(rid, *results)
            else:
                a, b = results[0][0], results[1][0]
            key = ("T" if a else "F") + ("T" if b else "F")
            if exp:
                masked += exp.masked_change
                latent += bool(exp.latent_reversal)
                evaluated += exp.explanation_status == "evaluated"
                skipped += exp.explanation_status != "evaluated"
                if include_details:
                    explanations.append(exp)
            if include_details and a != b:
                changes.append(
                    ChangeRecord(
                        rid,
                        label,
                        missing,
                        a,
                        b,
                        exp.changed_rules if exp else (),
                        exp.minimal_sets if exp else (),
                        exp.explanation_status if exp else "not_applicable",
                    )
                )
        counts.add(key, weight)
        if bucket is not None:
            bucket.add(key, weight)
    return ImpactReport(
        finish(counts, weight_by),
        tuple(
            GroupSummary(v, m, finish(c, weight_by)) for (m, _, v), c in groups.items()
        ),
        tuple(changes),
        tuple(errors),
        Metadata(
            group_by,
            include_details,
            dict(failures),
            resolve is not None,
            masked,
            latent,
            evaluated,
            skipped,
        ),
        tuple(explanations),
    )


def compare(
    *,
    data: Iterable[Row],
    old_rule: Rule,
    new_rule: Rule,
    weight_by: str | None = None,
    group_by: str | None = None,
    id_key: str | None = None,
    include_details: bool = False,
    on_error: str = "raise",
) -> ImpactReport:
    """Replay two boolean rules in one pass over data."""
    return replay(
        data,
        [old_rule],
        [new_rule],
        group_by,
        id_key,
        include_details,
        on_error,
        weight_by=weight_by,
    )
