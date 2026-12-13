from ruledelta import compare

records = [
    {"id": i, "region": region, "score": score, "debt": debt}
    for i, region, score, debt in [
        ("A", "South", 720, 20000),
        ("B", "North", 780, 60000),
        ("C", "South", 760, 20000),
        ("D", "North", 680, 20000),
        ("E", "South", 730, 60000),
        ("F", "North", 790, 80000),
        ("G", "South", 740, 50000),
        ("H", "North", 800, 65000),
    ]
]


def impact():
    return compare(
        data=iter(records),
        old_rule=lambda r: r["score"] >= 700 and r["debt"] <= 50000,
        new_rule=lambda r: r["score"] >= 750 and r["debt"] <= 70000,
        group_by="region",
        id_key="id",
        include_details=True,
    )


if __name__ == "__main__":
    impact().show()
