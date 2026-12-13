# RuleDelta

[![Build](https://github.com/lakshmisay/RuleDelta/actions/workflows/ci.yml/badge.svg)](https://github.com/lakshmisay/RuleDelta/actions/workflows/ci.yml)
[![Local coverage 98.68%](https://img.shields.io/badge/local%20coverage-98.68%25-brightgreen)](https://github.com/lakshmisay/RuleDelta/blob/main/.github/workflows/ci.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-green)](https://github.com/lakshmisay/RuleDelta/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/ruledelta)](https://pypi.org/project/ruledelta/)

**Decision regression testing and business impact analysis for Python.**

Git tells you what changed in your code. RuleDelta tells you what changed in your business decisions.

**Before you change a business rule, see who would gain or lose eligibility.** RuleDelta runs two Python functions on the same records and reports which decisions changed, overall and by group. It runs locally with Python 3.10+ and has no runtime dependencies.

## When to use RuleDelta

| Question | What to use |
| --- | --- |
| If we raise the free shipping threshold, which orders lose the benefit? | Use `compare` with `include_details=True` to see changed IDs. |
| Do equal approval totals hide a shift between regions? | Set `group_by="region"` and compare losses and gains separately. |
| Which combination of changed criteria flipped a decision? | Use `compare_policies` with named predicates. |
| Should a pull request fail if more than 5% of records lose eligibility? | Call `report.assert_limits(max_loss_rate=0.05)` in a test. |

Use RuleDelta when you have representative records and two deterministic yes/no rules. For questions about future sales, customer behavior or whether a decision was correct, you need additional evidence.

## Install

```sh
python -m pip install ruledelta
```

## Example 1 – Raising the free shipping threshold

Suppose free shipping starts at $50 today and would start at $75 after the change. Try this with three synthetic orders.

```python
from ruledelta import compare

orders = [
    {"id": "A", "subtotal": 40},
    {"id": "B", "subtotal": 60},
    {"id": "C", "subtotal": 75},
]
report = compare(
    data=orders,
    old_rule=lambda order: order["subtotal"] >= 50,
    new_rule=lambda order: order["subtotal"] >= 75,
    id_key="id",
    include_details=True,
)
report.show()
print([change.id for change in report.changes])  # ['B']
```

Order B loses free shipping. A never qualified and C still qualifies at exactly $75. The loss rate is **1 of 3 orders (33.33%)**. Of the two orders that previously qualified, one keeps the benefit, so retention is **50%**.

To review the results or enforce a release limit, continue with the same report.

```python
from ruledelta import GateViolation

report.to_html("impact.html")
report.to_csv("changes.csv")
report.to_json("impact.json")
try:
    report.assert_limits(max_loss_rate=0.05)
except GateViolation as error:
    print(error)
```

The 5% limit fails on this sample. In CI, call `assert_limits` without catching the exception so the test fails. Review IDs and group labels before sharing exports.

## Run the repository examples

To run the example scripts from source, use an activated virtual environment.

```sh
git clone https://github.com/lakshmisay/RuleDelta.git
cd RuleDelta
python -m pip install .
python examples/eligibility.py
python examples/policy_interactions.py
```

To run the test suite, install the development tools with `python -m pip install -e ".[dev]"` and run `python -m pytest -v`.

## Example 2 – Same approval count, different customers

The score requirement tightens from 700 to 750 while the debt ceiling rises from 50,000 to 70,000. First compare final decisions, then replay the criteria separately to check how they interact.

```python
from ruledelta import compare, Policy, compare_policies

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
options = dict(data=records, group_by="region", id_key="id", include_details=True)
report = compare(
    **options,
    old_rule=lambda r: r["score"] >= 700 and r["debt"] <= 50000,
    new_rule=lambda r: r["score"] >= 750 and r["debt"] <= 70000,
)
report.show()
report.assert_limits(max_change_rate=0.50, max_loss_rate=0.25)


def policy(score, debt):
    return Policy(
        {"score": lambda r: r["score"] >= score, "debt": lambda r: r["debt"] <= debt}
    )


named = compare_policies(
    **options,
    old_policy=policy(700, 50000),
    new_policy=policy(750, 70000),
    explain=True,
)
print([(e.id, e.witness) for e in named.policy_explanations if e.latent_reversal])
```

Expected output includes

```text
TT 1 | TF 2 | FT 2 | FF 3
Eligible 3 -> 3 | 4 reversals (50.00%)
Loss 25.00% | gain 25.00% | net 0.00% | retention 33.33%
[('E', ('debt',))]
```

A and G lose eligibility in South. B and H gain it in North. E stays ineligible under both versions, but switching only the debt predicate would make E eligible.

![RuleDelta HTML report showing four changed decisions and one latent reversal](https://raw.githubusercontent.com/lakshmisay/RuleDelta/main/docs/report.png)

## New in 0.2.0

Upgrade with `python -m pip install --upgrade ruledelta`. Run the following three snippets in order or try the [complete simulation example](https://github.com/lakshmisay/RuleDelta/blob/main/examples/simulation.py).

### Which transaction values move?

```python
from ruledelta import compare, sweep, boundary_test

customers = [
    {"score": 720, "debt": 20000, "amount": 4800000, "region": "South"},
    {"score": 780, "debt": 60000, "amount": 3200000, "region": "North"},
    {"score": 750, "debt": 30000, "amount": 100000, "region": "North"},
]
impact = compare(
    data=customers,
    weight_by="amount",
    group_by="region",
    old_rule=lambda r: r["score"] >= 700 and r["debt"] <= 50000,
    new_rule=lambda r: r["score"] >= 750 and r["debt"] <= 70000,
)
print(impact.summary.weighted.net_change)  # -1600000
```

Two customers qualify in each version. Assuming amounts in rupees, ₹48 lakh loses eligibility and ₹32 lakh gains it. The net change is −₹16 lakh in eligible transaction value. This measures exposure only. It cannot tell you realized revenue, loss or profit.

Use one unit across all records. Both comparison APIs accept nonnegative finite int, float or Decimal weights. Missing or invalid values fail validation. Collected callback failures contribute no weight. Totals use Decimal arithmetic and raise on inexact sums. JSON stores amounts as decimal strings. Inspect `group.summary.weighted` for each group. CSV continues to contain changed decisions only. Rate gates still use row counts.

### Where does eligibility drop?

```python
def score_rule(t):
    return lambda r: r["score"] >= t


curve = sweep(
    data=customers,
    rule_factory=score_rule,
    parameter_values=range(700, 801, 10),
    baseline=700,
)
curve.show()
```

This isolates the score rule. At 750, two of three customers qualify. At 760, only one qualifies. Each point has a TransitionSummary relative to the same baseline. Input streams once, with one rule evaluation per distinct threshold per row. Use unique finite integer or float candidates. Empty samples produce undefined rates.

### Check the exact cutoff

```python
probes = boundary_test(
    old_rule=score_rule(700),
    new_rule=score_rule(750),
    boundaries={"score": [700, 750]},
    template={"score": 700},
    offsets=[-1, 0, 1],
)
assert [c.value for c in probes.cases if c.changed] == [700, 701, 749]
probes.show()
```

Each probe varies one template field. The other fields stay fixed. With inclusive cutoffs, 699 fails both rules and 750 passes both. Choose offsets in the field's units. Both simulation reports support `show()` and `to_json()` and stop on rule errors.

## API

| Entry point | Contract |
| --- | --- |
| compare | Keyword arguments as above. Pass any finite iterable of string-keyed mappings, including df.to_dict("records"). Consumes it once. |
| Policy | Nonempty mapping of named predicates with combine="all" or "any". Both versions require the same names and combiner. |
| compare_policies | Matches predicates by name in old policy order. Evaluates every predicate once per successful row. |
| ImpactReport | summary, groups in first-seen order, metadata and opt-in changes, errors and policy_explanations. |
| show(), to_json(), to_json(path), to_html(path), to_csv(path) | Terminal, schema 1 JSON text, UTF-8 JSON, standalone HTML and changed rows CSV. CSV requires details. |
| assert_limits | Raises GateViolation with all failures. Threshold equality passes. |

Use trusted deterministic side-effect-free callbacks returning exactly bool. True means eligible. Each callback gets a separate deepcopy. Custom copy hooks can share objects or fail, and external state is unprotected. Python callbacks run with your privileges. Default on_error="raise" reports position and stage. "collect" counts failed rows once by stage and excludes them from rates. Schema errors always stop comparison.

Optional id_key requires unique integers or nonempty strings, excluding booleans. Default IDs are one-based positions. Optional group_by takes one field with string, finite float, integer, bool or null values. Missing is distinct. JSON preserves group types and missing flags. CSV is for display and prefixes potentially active spreadsheet cells with an apostrophe.

TT and FF are retained decisions. TF and FT are losses and gains. Divide losses, gains, their sum and gains minus losses by successfully evaluated rows overall or per group. Retention divides TT by old approvals. Undefined rates display as N/A or JSON null.

Limits max_change_rate, max_loss_rate and max_group_loss_rate default to None. max_failed_rows defaults to zero and accepts None to disable. Group limits consider evaluated counts at least min_group_size (default 1). Empty inputs, undefined requested rates and group checks without qualifying groups fail.

### Interactions and privacy

Replay tries subsets of differing predicates using cached results. Minimal sufficient change sets describe inclusion-minimal switches that reproduce a reversal. Masked changes leave the decision unchanged. A latent reversal has a smallest hybrid witness. Cost is O(2^k × m) for k differences and m rules. Above max_changed_rules (default 8, range 0–12) status is skipped_limit. With explain=False it is disabled. Skipped latent outcomes are unknown. Check metadata.evaluated_explanations and skipped_explanations for coverage among rows with predicate differences.

Review labels and IDs before sharing. Even with include_details=False, small groups can reveal sensitive information. Exports provide no anonymization. Use synthetic inputs for examples. Results describe this sample only and cannot establish causality, fairness, compliance, profitability or future outcomes. Compared with unit tests on selected cases, replay counts observed changes across the supplied population. Related comparison tools include RuleLift and RuleLens.

### Local measurements

Run `python benchmarks/benchmark_compare.py`. One Windows 11 run on Intel64 Family 6 Model 140, Python 3.12.13, four groups, positional IDs, 5% changed. Times include tracemalloc overhead. Peaks measure traced Python allocations only.

| Rows | Details | Seconds | Peak bytes |
| ---: | --- | ---: | ---: |
| 10000 | off | 0.405 | 9078 |
| 10000 | on | 0.469 | 99575 |
| 100000 | off | 4.905 | 7255 |
| 100000 | on | 4.771 | 908647 |

Streaming storage grows with groups, retained details and explicit IDs tracked for uniqueness. Position IDs need constant bookkeeping. Large record copies, exports and named replay incur additional costs. These measurements cover ordinary compare only.
