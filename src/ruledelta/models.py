from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

Row = Mapping[str, Any]
Rule = Callable[[Row], bool]
Label = str | int | float | bool | None
ID = str | int
Sets = tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class WeightedImpact:
    field: str
    lost_value: Decimal
    gained_value: Decimal
    net_change: Decimal


@dataclass(frozen=True)
class TransitionSummary:
    total_rows: int
    evaluated_rows: int
    failed_rows: int
    tt: int
    tf: int
    ft: int
    ff: int
    old_eligible: int
    new_eligible: int
    changed: int
    change_rate: float | None
    loss_rate: float | None
    gain_rate: float | None
    net_rate_delta: float | None
    retention_rate: float | None
    weighted: WeightedImpact | None = None


@dataclass(frozen=True)
class GroupSummary:
    group: Label
    missing: bool
    summary: TransitionSummary


@dataclass(frozen=True)
class ChangeRecord:
    id: ID
    group: Label
    group_missing: bool
    old_decision: bool
    new_decision: bool
    changed_rules: tuple[str, ...] = ()
    minimal_sets: Sets = ()
    explanation_status: str = "not_applicable"


@dataclass(frozen=True)
class ErrorRecord:
    id: ID
    position: int
    stage: str


@dataclass(frozen=True)
class PolicyExplanation:
    id: ID
    changed_rules: tuple[str, ...]
    explanation_status: str
    masked_change: bool
    latent_reversal: bool | None = None
    witness: tuple[str, ...] | None = None
    minimal_sets: Sets = ()

    @property
    def changed_predicate_count(self) -> int:
        return len(self.changed_rules)


@dataclass(frozen=True)
class Metadata:
    group_by: str | None
    include_details: bool
    failures_by_stage: dict[str, int]
    policy: bool
    masked_changes: int
    latent_reversals: int
    evaluated_explanations: int
    skipped_explanations: int
