# Docs

The documents for Settle, IT314 Group 2, in the order of the software lifecycle: requirements,
design, project management, and testing. The specification here is the source of truth for the code.

## Deliverables

| Deliverable | Where | Notes |
| --- | --- | --- |
| Software requirements specification | [1-requirements/srs.md](1-requirements/srs.md) | Current FRs, NFRs, and DRs; the submitted version is [Group-2.pdf](1-requirements/Group-2.pdf) |
| User stories | [1-requirements/user-stories.md](1-requirements/user-stories.md) | With acceptance criteria |
| Use cases | [1-requirements/use-cases.md](1-requirements/use-cases.md) | Actors, four UML use case diagrams (`diagrams/use-case/use-cases.puml`), all 42 use cases with their endpoints, and the six main ones in full |
| Requirements not completed | [1-requirements/requirements-not-completed.md](1-requirements/requirements-not-completed.md) | What is not built or only partly built, what is built but untested, NFRs not met, and open issues |
| Elicitation, epics, and conflicts | [1-requirements/epics-and-conflicts.md](1-requirements/epics-and-conflicts.md) | Survey findings and how conflicts were resolved |
| System design | [2-design/system-design.md](2-design/system-design.md) | The whole system in short: high-level design, parts, deployment, technology, main flows |
| Architecture and design | [2-design/architecture.md](2-design/architecture.md) | Components, data model, and the incident rules |
| Diagrams | [2-design/diagrams/](2-design/diagrams/) | High-level design (`hld.png`), UML class diagram (`class-diagram.drawio`), sequence diagrams (`sequence-diagrams.drawio`), state diagrams (`state-diagrams.drawio`), Lab 6 activity diagram |
| Deployment | [2-design/deployment.md](2-design/deployment.md) | Where each part runs, how they connect, and how a merge reaches production; UML deployment diagram `diagrams/deployment/deployment.puml` |
| Relational schema | [2-design/relational-schema.md](2-design/relational-schema.md) | Every table, column, key and constraint, read from the database after all migrations; ER diagrams per area |
| Object design | [2-design/object-design.md](2-design/object-design.md) | Classes by module, patterns, key operations and contracts; the full version is [object-design-detail.md](2-design/object-design-detail.md) |
| State diagrams | [2-design/state-diagrams.md](2-design/state-diagrams.md) | Incident, escalation task, uptime monitor and heartbeat lifecycles, plus nine smaller ones |
| Features | [2-design/features.md](2-design/features.md) | Every feature, how it is used, its requirement, and its sprint |
| Project guide and decision log | [3-project-management/project.md](3-project-management/project.md) | Scope, stack, team, and every decision (D1 onward) |
| Sprint plan and records | [3-project-management/sprint-plan.md](3-project-management/sprint-plan.md) | Roadmap and what each sprint delivered |
| Sprint details | [3-project-management/sprints/](3-project-management/sprints/README.md) | Each sprint's goal, issues, pull requests, owners, verification, and what slipped |
| Submission PDFs | [pdf/](pdf/) | One PDF per document the IT314 evaluation asks for, in a folder per item |
| Contribution document | [3-project-management/contribution/Group2-Contribution.pdf](3-project-management/contribution/Group2-Contribution.pdf) | Each member's tasks, documents, modules and pull requests; the Word file is next to it |
| Presentation slides | [presentation/Group2_Settle_Presentation.pptx](presentation/Group2_Settle_Presentation.pptx) | The 10 slides for the presentation (S1 to S10); the PDF is next to it |
| Implementation plan | [3-project-management/implementation-plan.md](3-project-management/implementation-plan.md) | Who builds what, with each issue's status |
| Test plan | [4-testing/test-plan.md](4-testing/test-plan.md) | What is tested, at which level, by whom |
| Testing summary | [4-testing/testing-summary.md](4-testing/testing-summary.md) | The numbers at a glance, and an index of the testing documents |
| Unit testing, white box, coverage | [4-testing/unit-testing.md](4-testing/unit-testing.md) | How unit tests were written (JUnit, pytest, Vitest), basis-path testing, coverage per part |
| System testing | [4-testing/system-testing.md](4-testing/system-testing.md) | Black-box test design, acceptance testing, the test-case spreadsheet |
| GUI testing | [4-testing/gui-testing.md](4-testing/gui-testing.md) | Component, page, end-to-end and accessibility tests |
| Mutation testing | [4-testing/mutation-testing.md](4-testing/mutation-testing.md) | PIT on the transition and SLA rules |
| Non-functional testing | [4-testing/non-functional-testing.md](4-testing/non-functional-testing.md) | Performance, security, reliability, AI quality; with the [NFR verification report](4-testing/nfr-verification-report.md) |
| Test cases | [4-testing/test-cases.md](4-testing/test-cases.md) | Every case by ID, with technique and status; as a spreadsheet grouped by topic in [test-cases.csv](4-testing/test-cases.csv) |
| Test report | [4-testing/test-report.md](4-testing/test-report.md) | Real results per sprint |
| Traceability | [4-testing/traceability.csv](4-testing/traceability.csv) | Each requirement, its check, and its status |
| Demo day checklist | [demo-day-checklist.md](demo-day-checklist.md) | Day-before free-tier readiness, warmup, and fallbacks |

## Every document, and when to open it

Open only what the task needs: a long file read end to end crowds out what matters. To change code,
read [AGENTS.md](../AGENTS.md) and the `AGENTS.md` of the part you change. Before opening a pull
request, read [lessons.md](lessons.md).

### Rules and how we work

| File | Holds | Open it when |
| --- | --- | --- |
| [../AGENTS.md](../AGENTS.md) | Project-wide rules: domain rules, decisions, secrets, git, finishing a change | Before any change |
| [../backend/AGENTS.md](../backend/AGENTS.md), [../frontend/AGENTS.md](../frontend/AGENTS.md), [../ai-service/AGENTS.md](../ai-service/AGENTS.md) | The rules of each part | Before changing that part |
| [lessons.md](lessons.md) | Mistakes we have made, and the rule each one taught | Before opening a pull request |
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | Issues, branches, pull requests, review | Starting or handing in work |
| [4-testing/testing-and-workflow.md](4-testing/testing-and-workflow.md) | How we test, track, and review; traceability statuses | Deciding what to test, or updating a status |
| [../README.md](../README.md) | Run, test, and deploy; live links | Running the app or its tests |
| [../SECURITY.md](../SECURITY.md) | Reporting a vulnerability | A security problem |

### 1. Requirements

| File | Holds | Open it when |
| --- | --- | --- |
| [1-requirements/srs.md](1-requirements/srs.md) | FRs, NFRs, and DRs by ID | A task names an FR, NFR, or DR |
| [1-requirements/user-stories.md](1-requirements/user-stories.md) | User stories with acceptance criteria | A task names a US ID |
| [1-requirements/use-cases.md](1-requirements/use-cases.md) | Actors, use case diagrams, every use case with its endpoint and status | Explaining who may do what, or presenting the system |
| [1-requirements/requirements-not-completed.md](1-requirements/requirements-not-completed.md) | What the requirements ask for that is not built, or not yet proven by a test | Asking whether a requirement is done |
| [1-requirements/epics-and-conflicts.md](1-requirements/epics-and-conflicts.md) | Epics, survey findings, stakeholder conflicts | Asking why a requirement exists |

### 2. Design

| File | Holds | Open it when |
| --- | --- | --- |
| [2-design/architecture.md](2-design/architecture.md) | Architecture, data model, and the incident rules (§1–§10) | Any backend change to incidents, SLAs, escalation, alerts, or orgs |
| [2-design/features.md](2-design/features.md) | Every feature, how it is used, its requirement, and its sprint | Building or explaining a feature |
| [2-design/organizations-design.md](2-design/organizations-design.md) | How orgs and sign-up work (D48) | Anything touching `org_id`, sign-up, or memberships |
| [2-design/ai-ml-roadmap.md](2-design/ai-ml-roadmap.md) | The AI features, the AI SRE and its evidence, the MCP server | Any `ai-service` work |
| [2-design/demo-shop-scenarios.md](2-design/demo-shop-scenarios.md) | The five fault switches and what each should show | Demo-shop or AI SRE evidence work |
| [2-design/deployment.md](2-design/deployment.md) | Hosts, links between them, environment variable names, the deploy pipeline | Changing hosting, a setting, or how parts connect |
| [2-design/object-design-detail.md](2-design/object-design-detail.md) | Every backend module: classes, responsibilities, operations, rules, tests; patterns and contracts | Explaining how a feature is built, or changing a module |
| [2-design/state-diagrams.md](2-design/state-diagrams.md) | How incidents, escalations, monitors and heartbeats change state, with code and tests | Changing a lifecycle rule or a status |
| [2-design/relational-schema.md](2-design/relational-schema.md) | The 37 tables as the database has them: columns, keys, checks, triggers, indexes, and the deliberate copies | Writing a migration, a query, or explaining what the database guarantees |
| [2-design/diagrams/sequence/sequence-diagrams.drawio](2-design/diagrams/sequence/sequence-diagrams.drawio) | UML sequence diagrams, one page per sprint, drawn from the Mermaid in each sprint file (open in draw.io) | Presenting or reviewing a sprint's main flow |
| [2-design/diagrams/class/class-diagram.drawio](2-design/diagrams/class/class-diagram.drawio) | UML class diagram of the 35 entities and their enums (open in draw.io) | Explaining or changing the data model |

### 3. Project management

| File | Holds | Open it when |
| --- | --- | --- |
| [3-project-management/project.md](3-project-management/project.md) | Product, scope, stack, team, and the decision log | Checking scope, who owns what, or a decision |
| [3-project-management/implementation-plan.md](3-project-management/implementation-plan.md) | Who builds what, per sprint, with each issue's status and contract | Finding an issue's owner, contract, or proposed endpoints |
| [3-project-management/sprint-plan.md](3-project-management/sprint-plan.md) | Roadmap and sprint records | Sprint scope or end-of-sprint results |
| [3-project-management/sprints/](3-project-management/sprints/README.md) | One file per sprint: goal, issues and pull requests with owners, verification | Asking who built what, when, and how it was checked |
| [demo-day-checklist.md](demo-day-checklist.md) | Free-tier readiness, warmup, and day-before verification | Preparing for a live demo |
| [3-project-management/done/](3-project-management/done/) | Finished step-by-step plans, kept for the record | Rarely: only to see how finished work was planned |

### 4. Testing

| File | Holds | Open it when |
| --- | --- | --- |
| [4-testing/test-plan.md](4-testing/test-plan.md) | What is tested, at which level, by whom | Choosing how to test something |
| [4-testing/testing-summary.md](4-testing/testing-summary.md) | How each kind of testing was done, with coverage, mutation and performance numbers | Quoting test results or coverage |
| [4-testing/test-cases.md](4-testing/test-cases.md) | Every test case by ID, grouped by area under `###` headings | Adding or updating a test case: search for its `###` area rather than reading it all |
| [4-testing/test-report.md](4-testing/test-report.md) | Real results per sprint | Recording or quoting results |
| [4-testing/traceability.csv](4-testing/traceability.csv) | Each FR sub-ID, its check, and its status | Marking a check Passed (with date and commit) |
| [4-testing/test-cases.csv](4-testing/test-cases.csv) | Every test case grouped by area and topic, with its level | Filtering cases in a spreadsheet; never edit it by hand: `python scripts/export_test_cases.py` regenerates it |

`scripts/check_docs.py` runs in CI: it fails on a broken link or `#anchor`, a Passed row without a date
and commit, a test case ID in the traceability file with no row in the test cases, and a `test-cases.csv` that
no longer matches `test-cases.md`. Run it with
`python scripts/check_docs.py` before pushing docs changes.
