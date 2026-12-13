from eligibility import records

from ruledelta import Policy, compare_policies


def policy(score, debt):
    return Policy(
        {"score": lambda r: r["score"] >= score, "debt": lambda r: r["debt"] <= debt}
    )


def impact():
    return compare_policies(
        data=records,
        old_policy=policy(700, 50000),
        new_policy=policy(750, 70000),
        group_by="region",
        id_key="id",
        include_details=True,
    )


if __name__ == "__main__":
    report = impact()
    report.show()
    for row in report.policy_explanations:
        print(row.id, row.minimal_sets, row.witness)
