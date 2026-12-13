from ruledelta import boundary_test, compare, sweep

customers = [
    {"score": 720, "amount": 4800000, "region": "South", "debt": 20000},
    {"score": 780, "amount": 3200000, "region": "North", "debt": 60000},
    {"score": 750, "amount": 100000, "region": "North", "debt": 30000},
]


def threshold(t):
    return lambda row: row["score"] >= t


if __name__ == "__main__":
    compare(
        data=customers,
        old_rule=lambda r: r["score"] >= 700 and r["debt"] <= 50000,
        new_rule=lambda r: r["score"] >= 750 and r["debt"] <= 70000,
        weight_by="amount",
        group_by="region",
    ).show()
    sweep(
        data=customers,
        rule_factory=threshold,
        parameter_values=range(700, 801, 10),
        baseline=700,
    ).show()
    boundary_test(
        old_rule=threshold(700),
        new_rule=threshold(750),
        boundaries={"score": [700, 750]},
        template={"score": 700},
    ).show()
