# Wave34.31 Adversarial SQL Evidence and Release Gate Register

**2026-11-29 · DRAFT / UNMERGED / REVIEW ONLY · ALL EXTERNAL APPROVALS NOT RUN · PRODUCTION NO-GO.**

## Verifiable test scope

Parent SHA: `2e669c7893a86d8cac2908da99377ece1ed15ea3` (Wave34.30 PR #65). Five proposed additive review-only paths; original production Java, W34.15/W34.16 SQL, historical JUnit test fixtures, pom.xml and protected `master` are frozen.

New work: PG16 constraint and transaction challenge runner with **20 targeted SQL cases**, five expected success and fifteen expected failure. Every case runs in a new random disposable schema and must report an exact SQLSTATE, original DDL SHA-256 and durable rows before automatic schema teardown.

| Control | Required truth | Initially recorded |
| --- | --- | --- |
| SRC-01 | Parent is ancestor, exact five additive paths, protected source blobs unchanged | NOT RUN until CI |
| PG16-01 | Confirm container image `postgres:16`, real server_version_num 16xxxx, isolated `dealership_ci` | NOT RUN until CI |
| PG16-02 | Load exact checked-in SQL DDL and record file SHA-256 | NOT RUN until CI |
| PG16-03 | 20 distinct cases; five success, fifteen precise rejected SQLSTATEs; durable counts match | NOT RUN until CI |
| PG16-04 | All twenty schema namespaces dropped even on failures | NOT RUN until CI |
| QA-51 | Independent human QA and AppSec assessment of issue #51, including concurrency | NOT RUN, issue OPEN |
| QA-53 | Independent human QA and AppSec assessment of issue #53, including deadlocks | NOT RUN, issue OPEN |
| W3422-09 | Real separate witness signing and immutable evidence custody | NOT RUN |
| W3422-10 | Real separate receiver, signed actual durable provider effect | NOT RUN |
| FIN-01 | Actual independent provider/bank/GL PVA-01..16 and Controller | NOT RUN |
| GOV-01 | Stage27/Phase16 and 12 W34.19 production gates; Owner/Legal/QA/AppSec/DBA/SRE/Controller approvals | NOT RUN |
| REL-01 | Named release authority, all predecessors signed and verified | BLOCKED — NO-GO |

Passing a SQLSTATE test is a **database-fixture observation only**, not cryptographic, organizational or financial approval. Tests for PostgreSQL `40P01` deadlocks, independent signer administration, real signed receiver effect, cross-organization trust and real finance flows are **not included** in this milestone.

## Evidence and exception tracking

For each case, the JSON evidence records: exact head SHA; case ID; scenario; source type; expected/observed SQLSTATE; durable table counts; explicit false external-review and real-provider fields. GitHub Actions retains the JSON under an exact-head artifact; exceptions stop the job with nonzero status and retain partial logs. Source custody is checked separately.

If a case fails, log the failing source SHA, SQLSTATE, fixture digest, requested mutation, actual persisted rows and whether the failure was due to setup, database constraint or validator. Preserve failure evidence and open a new investigation; never hide it by replacing the old run with a later successful rerun.

Independent review requests are linked to [issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51), [issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53) and [owner-action #63](https://github.com/danwiz/Project0-Cardealership-Maven/issues/63); all remain **unassigned** until actual reviewers accept the work.

**NO-GO. This register is not an approval and cannot authorize merges, deployments, payments, issue closures or production use.**
