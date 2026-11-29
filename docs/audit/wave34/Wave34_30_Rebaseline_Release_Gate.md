# Wave 34.30 — Source-frozen Regression Rebaseline and Unapproved Release Gate

**29 November 2026 · REVIEW ONLY / DRAFT / UNMERGED · PRODUCTION NO-GO.**

## Baseline and technical scope

The source base is Wave34.29 draft PR #64 at immutable SHA `098721d654a278e0a9d099de12401472f5186ff7`. Exactly five new files are permitted: the PR-only CI workflow, a source-custody gate, a JUnit XML evidence recorder, and these two documentation packets. Original Java production code, original PG16 SQL and JUnit test fixtures, pom.xml, historical audit history, and protected master remain unchanged.

The goal is **current-source reproducibility**, not continued production simulation proliferation. The specific review blockers are still [issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51) and [issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53). They arose from non-target unique constraints during concurrent replay. Both remain OPEN with no assigned independent reviewers, as tracked by [issue #63](https://github.com/danwiz/Project0-Cardealership-Maven/issues/63).

### Proposed exact-head acceptance conditions

- Source custody checks the five permitted additions, frozen Java/SQL and earlier CI/test source blobs, the two exact JUnit method names, and mandatory release restrictions.
- On **each** of Java 11 and Java 17 against disposable PostgreSQL 16, rerun each inherited selected method four times through four Maven invocations; collect two methods per attempt, without failure/error/skip/duplicate, with Surefire XML SHA-256.
- On **each** JDK, rerun full inherited Maven clean verify: exactly **450 methods across 126 classes**. In a second separate test invocation rerun the **SECURITY** tag selection: **151 methods across 64 classes**. XML reports are preserved and their counts separately checked. Counts do not establish method-list equality unless a reviewer independently reviews the full identity manifest.
- Preserve exact-head partial failures as artifacts, distinguishing a Maven failure from a missing/incorrect roster check. No conditional success from a partial run.
- Do not infer independent QA/AppSec signoff from an implementer-operated GitHub Actions success. W34.23 previous full suite results are historical unless these **new** exact-head jobs actually complete.

### Release-gate framework — unchanged

| Gate | Needed beyond source-frozen CI | Current |
| --- | --- | --- |
| QA-51 | Independent review of settlement batch unique-index and exact-replay oracle | NOT RUN |
| QA-53 | Independent review of balanced-GL provider-event unique-index and rollback | NOT RUN |
| W3422-09 | External witness key, independent admin, revocation, WORM | NOT RUN |
| W3422-10 | Independent receiver identity, signed real durable effect and provider reconciliation | NOT RUN |
| FIN-01 | Real provider/bank/GL PVA-01..16 and Controller | NOT RUN |
| GOV-01 | Stage27, Phase16, all 12 W34.19 release gates; Owner/QA/AppSec/DBA/SRE/Controller/Legal approval | NOT RUN |
| REL-01 | Named production release authority after all predecessors | BLOCKED |

Source-only CI can measure pass/fail but cannot assign a real independent operator, authenticate their keys, verify bank postings or sign on a reviewer's behalf. Corrective action requires human authorities on [issue #63](https://github.com/danwiz/Project0-Cardealership-Maven/issues/63). Source-custody violations or newly failing replay tests should keep production NO-GO and receive evidence-linked independent investigation, not be masked by rerunning until green.

**NO-GO.** This document is NOT an independent approval, reviewer commitment, bank integration or permission to merge or deploy.
