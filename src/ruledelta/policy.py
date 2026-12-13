from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .attribution import explain_row
from .core import replay
from .models import ID, PolicyExplanation, Row, Rule
from .report import ImpactReport


@dataclass(frozen=True)
class Policy:
    rules: Mapping[str, Rule]
    combine: str = "all"

    def __post_init__(self) -> None:
        if (
            self.combine not in ("all", "any")
            or not isinstance(self.rules, Mapping)
            or not self.rules
        ):
            raise ValueError(
                "Provide a nonempty rule mapping and combine='all' or 'any'"
            )
        if any(
            type(k) != str or not k or not callable(v) for k, v in self.rules.items()
        ):
            raise ValueError("Each rule needs a nonempty string name and callable")
        object.__setattr__(self, "rules", MappingProxyType(dict(self.rules)))


def compare_policies(
    *,
    data: Iterable[Row],
    old_policy: Policy,
    new_policy: Policy,
    weight_by: str | None = None,
    group_by: str | None = None,
    id_key: str | None = None,
    include_details: bool = False,
    explain: bool = True,
    max_changed_rules: int = 8,
    on_error: str = "raise",
) -> ImpactReport:
    if (
        old_policy.rules.keys() != new_policy.rules.keys()
        or old_policy.combine != new_policy.combine
    ):
        raise ValueError(
            "Replay requires identical rule names and combiner. Added or removed rules are unsupported."
        )
    if (
        type(max_changed_rules) != int
        or not 0 <= max_changed_rules <= 12
        or type(explain) != bool
    ):
        raise ValueError(
            "Expected boolean explain and integer max_changed_rules in 0..12"
        )
    names = tuple(old_policy.rules)

    def resolve(
        rid: ID, old: list[bool], new: list[bool]
    ) -> tuple[bool, bool, PolicyExplanation | None]:
        return explain_row(
            rid, names, old, new, old_policy.combine, explain, max_changed_rules
        )

    return replay(
        data,
        list(old_policy.rules.values()),
        [new_policy.rules[n] for n in names],
        group_by,
        id_key,
        include_details,
        on_error,
        resolve,
        weight_by,
    )
