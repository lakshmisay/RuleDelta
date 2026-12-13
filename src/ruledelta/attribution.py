from itertools import combinations

from .models import ID, PolicyExplanation


def explain_row(
    rid: ID,
    names: tuple[str, ...],
    old: list[bool],
    new: list[bool],
    combine: str,
    enabled: bool,
    limit: int,
) -> tuple[bool, bool, PolicyExplanation | None]:
    decide = all if combine == "all" else any
    a, b = decide(old), decide(new)
    diff = [i for i, v in enumerate(old) if v != new[i]]
    if not diff:
        return a, b, None
    changed = tuple(names[i] for i in diff)
    if not enabled or len(diff) > limit:
        return (
            a,
            b,
            PolicyExplanation(
                rid, changed, "disabled" if not enabled else "skipped_limit", a == b
            ),
        )
    minimal: list[tuple[str, ...]] = []
    witness = None
    for size in range(1, len(diff) + 1):
        for subset in combinations(diff, size):
            hybrid = old.copy()
            for i in subset:
                hybrid[i] = new[i]
            if decide(hybrid) == a:
                continue
            choice = tuple(names[i] for i in subset)
            if a == b:
                if witness is None:
                    witness = choice
            # For all/any, a flip either requires every differing bit or
            # can be achieved by a singleton. Larger successes then contain one.
            elif size == 1 or size == len(diff) and not minimal:
                minimal.append(choice)
    return (
        a,
        b,
        PolicyExplanation(
            rid,
            changed,
            "evaluated",
            a == b,
            witness is not None,
            witness,
            tuple(minimal),
        ),
    )
