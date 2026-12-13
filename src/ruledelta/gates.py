from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .report import ImpactReport


class GateViolation(AssertionError):
    """One or more release limits failed."""


def check(
    report: "ImpactReport",
    change: float | None,
    loss: float | None,
    failed: int | None,
    group: float | None,
    size: int,
) -> None:
    for rate in (change, loss, group):
        if rate is not None and (type(rate) not in (int, float) or not 0 <= rate <= 1):
            raise ValueError("Rates must be finite numbers in [0,1]")
    if (
        type(size) != int
        or size < 1
        or (failed is not None and (type(failed) != int or failed < 0))
    ):
        raise ValueError("Invalid count limit")
    s = report.summary
    issues = []
    if not s.total_rows:
        issues.append("Empty input")
    if failed is not None and s.failed_rows > failed:
        issues.append(f"max_failed_rows {s.failed_rows} > {failed}")
    for name, actual, limit in (
        ("max_change_rate", s.change_rate, change),
        ("max_loss_rate", s.loss_rate, loss),
    ):
        if limit is not None and (actual is None or actual > limit):
            issues.append(f"{name} observed {actual}, limit {limit}")
    if group is not None:
        eligible = [
            (i, g)
            for i, g in enumerate(report.groups, 1)
            if g.summary.evaluated_rows >= size
        ]
        if not eligible:
            issues.append("max_group_loss_rate requires group_by and qualifying groups")
        for i, g in eligible:
            if g.summary.loss_rate is None or g.summary.loss_rate > group:
                issues.append(
                    f"max_group_loss_rate group {i} observed {g.summary.loss_rate}, limit {group}"
                )
        if issues:
            issues.append(f"skipped groups {len(report.groups) - len(eligible)}")
    if issues:
        raise GateViolation(" | ".join(issues))
