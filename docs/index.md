---
title: RuleDelta user guide
---

# RuleDelta

Use RuleDelta to check how new Python rules affect decisions on a fixed sample. It runs locally on Python 3.10 or newer.

[Source and installation](https://github.com/lakshmisay/RuleDelta) · [PyPI](https://pypi.org/project/ruledelta/) · [Sample HTML report](report.html)

## Check a rule before deployment

Install the published package with `python -m pip install ruledelta`.

```python
from ruledelta import compare

orders = [{"total": 40}, {"total": 60}, {"total": 75}]
report = compare(
    data=orders,
    old_rule=lambda r: r["total"] >= 50,
    new_rule=lambda r: r["total"] >= 75,
    include_details=True,
)
report.show()
assert report.summary.tf == 1
assert report.changes[0].id == 2
report.to_html("shipping.html")
```

The second order loses free shipping. Loss rate is one third of all orders. Retention is one half of the orders previously eligible. To block this change in CI, use `report.assert_limits(max_loss_rate=0.05)`. That assertion intentionally fails here.

## Read a grouped report

![Two losses in South and two gains in North](report.png)

Read TF as lost eligibility and FT as gained eligibility. TT and FF are stable decisions. A masked change means at least one named rule changed outcome while the final decision stayed the same. A latent reversal means that switching only a subset could flip that decision. Keep group labels and IDs private.

## Explore the 0.2.0 features

Upgrade with `python -m pip install --upgrade ruledelta` and try the [simulation example](https://github.com/lakshmisay/RuleDelta/blob/main/examples/simulation.py).

| Question | API | Interpret the result |
| --- | --- | --- |
| How much eligible value changes? | `compare(weight_by="amount", ...)` | Subtract lost from gained transaction value. This does not estimate profit. |
| Which cutoff matters? | `sweep(...)` | Compare each point's eligibility rate with the baseline on identical rows. |
| Is the cutoff inclusive? | `boundary_test(...)` | Inspect old and new decisions just below, at and above each threshold. |

Choose a representative sample and deterministic boolean functions. A small synthetic example demonstrates behavior only.

## Reproduce the measurements

From the checkout, run `python benchmarks/benchmark_compare.py`. Each row gives sample size, detail flag, change count, elapsed seconds and peak traced bytes. Scores cycle from 0 through 999 and the threshold moves from 700 to 750. Expect 500 changes in 10,000 rows and 5,000 in 100,000. Compare repeated runs on the same machine and interpreter.

## Roadmap

The proposed 0.3 series explores multi-class decisions and scenario comparisons. The 0.4 proposal covers deterministic guardrail and tool-permission checks. A stable 1.0 release depends on API review, independent validation and community feedback.
