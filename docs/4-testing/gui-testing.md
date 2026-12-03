# GUI testing

How the user interface is tested: component and page tests, the end-to-end test, and accessibility. The plan behind the tests is in [test-plan.md](test-plan.md), every designed case in [test-cases.md](test-cases.md), per-sprint results in [test-report.md](test-report.md), and the requirement-to-test map in [traceability.csv](traceability.csv). The [testing summary](testing-summary.md) has the numbers at a glance.

## 7. GUI testing

| Kind | Tool | What it covers | Cases |
| --- | --- | --- | ---: |
| Component and page tests | Vitest, Testing Library | Forms and field errors, what each role sees, loading, empty and error states, dialogs and focus | 125 designed cases tagged with the Vitest level alone. The full suite count is in the [testing summary](testing-summary.md#1-at-a-glance). |
| End to end | Cypress | The complete incident flow in a browser ([acceptance testing](system-testing.md#acceptance-testing)) | 1 browser test, 5 designed cases |
| Accessibility, automated | axe-core in Vitest | No serious or critical WCAG violations; keyboard focus moves into dialogs and back out | Part of the suite |
| Accessibility, browser | Edge with axe-core | 0 colour-contrast violations on 5 main pages in light and dark themes; Tab order on Home ([report](test-report.md#sprint-6--accessibility-pass-issue-251)) | TC-A11Y-01 to 04 |
| Manual | Chrome, Firefox, Edge; desktop and 390 px | Sprint demos and page checks | Rows marked Manual |
