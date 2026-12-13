# Release notes

## 0.2.0

- Sum the value of records gaining and losing eligibility overall and by group with `weight_by`.
- Compare thresholds against a baseline in one pass with `sweep`.
- Probe rules on synthetic records near declared thresholds with `boundary_test`.
- Existing unweighted comparisons retain the original JSON format and require no migration.

## 0.1.0

Adds streaming comparisons, typed group summaries, exact named predicate replay, release gates and local exports.
