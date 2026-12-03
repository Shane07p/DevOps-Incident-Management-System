# Mutation testing

How PIT checks that the tests catch changes to the transition and SLA rules. The plan behind the tests is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md), per-sprint results in [test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv). The [testing summary](testing-summary.md) has the numbers at a glance.

## 6. Mutation testing

PIT runs in CI after the backend tests, on the two core rule classes (`TransitionPolicy`,
`SlaCalculator`) with the STRONGER mutator group, and fails the build below 95% killed.

| Mutator | Killed | Survived |
| --- | ---: | ---: |
| Remove conditional (equality, if and else) | 19 | 1 |
| Remove conditional (order, if and else) | 2 | 0 |
| Boolean true return values | 3 | 0 |
| Conditionals boundary | 1 | 0 |
| Null return values | 1 | 0 |
| Switch | 1 | 0 |
| **Total: 28 mutants** | **27 (96%)** | **1** |

The survivor is in `TransitionPolicy.isLegal`: the `to == null` check replaced by `false`. It is
an equivalent mutant: without that check, every `switch` case compares `to` with `==` against a
constant and returns false for null anyway, so no test can tell the mutant apart. The report is the
`backend-mutation` CI artifact.
