# IAM-03 — Controlled PostgreSQL16 Schema-v6 Candidate and Review Gates

**2026-12-01 · DRAFT / REVIEW ONLY · NOT A PRODUCTION MIGRATOR · PRODUCTION NO-GO**

## Source lineage, scope, and authority

Exact parent is [IAM-02.01 test-only draft PR #74](https://github.com/danwiz/Project0-Cardealership-Maven/pull/74) at `aea30c17af02ade0d3cf58ec0fc3b7ed7277e4d5`, itself based on [modernization draft PR #68](https://github.com/danwiz/Project0-Cardealership-Maven/pull/68). No historical PR was merged. Protected `master` remains `a8dce295b9ab45ca6e896035bb81788bd4aff217`.

The normal application `JdbcDatabase.CURRENT_SCHEMA_VERSION` deliberately remains **5**. Existing v5 production-facing JDBC repository, authorized admin writer, active migration startup behavior, source Java and original payment workflows are **unchanged**. The new v6 candidate is explicitly applied by test code to **disposable isolated PostgreSQL 16 schemas** only, under one transaction owned by its caller; it is **not integrated into runtime startup or production deployment**.

This is an engineering candidate for [P0 IAM-03 #73](https://github.com/danwiz/Project0-Cardealership-Maven/issues/73), not an issue closure or accepted release.

## Candidate components

- `PG16_V6_ACCOUNT_ID_MIGRATION_CANDIDATE.sql`: one caller-owned transaction, new server-generated UUID `account_id` in `accounts`; immutability on username/ID; historical `purchase_requests.customer_account_id`, `owned_vehicles.owner_account_id`, `payment_transactions.customer_account_id` backfill; composite foreign keys to preserve real legacy name/UUID and ownership matching. An invalid payment's owner or missing `ownership_id` **must fail and rollback all DDL, account IDs, financial changes and schema_history v6**. Existing payment balances and receipt amounts are never updated.
- `JdbcV6IdentityReadOnlyRepository.java`: **opt-in only**, requires schema version 6 before any account read, maps `account_id` + `session_revision` as nonnull valid UUID strings, and returns the current persisted hash/role solely to the internal verified-session authorization service. All account mutations and account enumeration fail closed. It is not automatically wired to the normal application.
- `PostgresqlV6IdentityMigrationCandidateTest.java`: nine new JUnit5 tests on real `postgres:16`, each with its own random schema and historical customer/ownership/payment records. Normal v5 `JdbcDatabase` and `JdbcUserAccountRepository` are used to **seed** data before applying v6 SQL; post-v6 mapping uses only the new strict reader.
- Exact SHA, five-file scope and original source custody; read-only GitHub Actions JDK11/17 isolated PG16 matrix, with full inherited regression plus target JUnit XML, count, error, skip and SHA-256 validation.

## Nine acceptance experiments (no real financial effects)

| ID | Test | Expected controlled outcome |
| --- | --- | --- |
| V6-01 | `populatedMigrationBindsAllHistoricalAccountOwnershipAndPaymentReferences` | Valid v5 customers/requests/owned vehicles/payments are linked to the same server-generated account UUID; balances and receipt amounts/counts unchanged; schema history advances only after success |
| V6-02 | `strictV6JdbcReaderMapsNonNullIdentityAndAuthenticatesRealStoredAccount` | V5 rejected by strict reader; v6 JDBC mapping returns nonnull account ID + revision; permission given only to verified current customer, not admin; old v5 runtime repository cannot silently operate on v6 |
| V6-03 | `missingAndForgedAccountIdsCannotEstablishOrMaintainVerifiedV6Session` | Missing/forged ID cannot bind session or retain permission; changing actor back does not revive invalidated local session |
| V6-04 | `invalidHistoricalPaymentOwnerFailsWithNoSchemaOrFinanceChanges` | A historically cross-owner receipt yields **SQLSTATE 23503**, entire candidate transaction rolls back, v5 version/column state and financial rows unchanged |
| V6-05 | `missingLegacyPaymentOwnershipFailsEntireMigrationWithoutFabrication` | Nullable v5 payment ownership yields **SQLSTATE 23502**, no fabricated attribution and full schema/data rollback |
| V6-06 | `v6ConstraintsRejectCrossOwnerIdentitySwapsAndProtectReceipt` | Cross-owner vehicle/account and payment/customer UUID changes yield **SQLSTATE 23503**, source owner and balance unchanged |
| V6-07 | `accountIdAndUsernameAreImmutableAndReferencedAccountCannotBeDeleted` | UUID and username changes yield **23514**, referenced account deletion **23503** |
| V6-08 | `deleteRecreateUnreferencedUsernameReceivesFreshIdAndOldVerifiedActorDies` | Unreferenced test account recreated with same name obtains different immutable ID/revision; earlier verified session cannot reactivate |
| V6-09 | `v6ReaderCannotModifyOrEnumerateAccountsOrRunMigration` | Candidate reader rejects any write or enumeration; normal runtime v5 migrator rejects version 6 instead of falsely claiming support |

Test results are **PENDING** until exact-head GitHub Actions executes and artifacts are inspected. A passing code test is **engineering acceptance only**, not independent QA, DBA, Controller, legal or production release approval.

## Critical migration and security boundaries not yet solved

1. The normal `JdbcDatabase` still demands v5; normal JDBC application composition is **NOT** v6-enabled. A later separately authorized integration must update schema versioning, migration orchestration, actual JDBC write paths, account projections, runtime session policy and direct role/credential operations together.
2. The candidate backfills historical ownership and payment references under the assumption that v5 username foreign keys are correct. Disagreement between a payment customer and the actual owned vehicle causes transaction rollback, **not heuristic repair**. Real pre-migration provenance, backups, privacy and human ownership adjudication must be completed before any production plan.
3. The candidate migration runs under a disposable schema owner's privileges. Database role separation, `SECURITY DEFINER` routine ownership, least-privilege grants, WAL/backup, locking, downtime, concurrent writer fencing, rollback drills, and full cross-domain financial attribution require DBA/AppSec review.
4. No trusted first-administrator bootstrap, revocation across two OS processes, managed identity provider, cache invalidation/outage, KMS/HSM or externally signed audit evidence is implemented.
5. The reader's `findByUsername` internally returns an encoded hash to the **existing internal** authorization service. Public API use must always wrap/limit it using an approved redacted projection; do not expose this reader directly to a client.
6. Existing [P0 #69](https://github.com/danwiz/Project0-Cardealership-Maven/issues/69) default-master flaws, [IAM-02 #72](https://github.com/danwiz/Project0-Cardealership-Maven/issues/72), [IAM-03 #73](https://github.com/danwiz/Project0-Cardealership-Maven/issues/73), and external PG16 QA [#51/#53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51) still require separate accepted evidence and real reviewers.

## Explicit v6 promotion gates

**DBA-01**: approve source SHA, actual backed-up dataset and data rights; preflight counts, expected ownership of every payment, estimated downtime/locks and rollback steps.

**DBA-02**: privileged operator executes a rehearsed reversible migration in an approved *non-production* environment and independently compares account IDs, owner/request/payment foreign keys and financial balances.

**IAM-03-01**: integrate v6 within an owner-selected normal runtime branch; fail closed without a nonnull server-provided account ID, correct revision, current persisted account/role and valid session.

**IAM-03-02**: independent two-OS-process and restart/role/credential/delete/recreate/outage simulations with real JDBC connections, no public admin bootstrap and no production data.

**FIN/SEC**: negative payment-owner attribution, concurrent writes, idempotency, financial Controller and independent security reviewer evidence; confirm all applicable prior release gates and approvals.

**GOV-01**: human owner selects canonical repo and approved merge order; post-merge exact default branch CI and release signs; do not close #73 before then.

**Engineering candidate only. Independent acceptance = NOT RUN. Protected master unchanged. Production NO-GO.**
