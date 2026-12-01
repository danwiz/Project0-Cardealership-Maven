# IAM-02 — PostgreSQL 16 Session Revocation and Account-ID Gap Evidence

**Work package:** IAM-02.01 / 2026-12-01  
**Source:** unmerged [M02.06 modernization draft PR #68](https://github.com/danwiz/Project0-Cardealership-Maven/pull/68) at exact parent `99e1e68ae597bdc11dc957b150e697b335642921`  
**Status:** ENGINEERING TESTS PENDING · INDEPENDENT ACCEPTANCE NOT RUN · PRODUCTION **NO-GO**

## Why this adds information beyond the existing five durable-identity rehearsal tests

The original [`PostgresqlDurableIdentityRehearsalTest`](https://github.com/danwiz/Project0-Cardealership-Maven/blob/99e1e68ae597bdc11dc957b150e697b335642921/src/test/java/com/revature/repository/jdbc/PostgresqlDurableIdentityRehearsalTest.java) tests **a transient SQL upgrade script** within a disposable PG16 schema, independently validating historical owner/payment references and rollback. Its five tests passed on Java 11 and 17 in [run #46360843479](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/46360843479). However, runtime `JdbcDatabase.CURRENT_SCHEMA_VERSION` remains **5** and the ordinary `JdbcUserAccountRepository` does not map `accountId`. The rehearsal does **not** automatically make the schema or repository a production-ready durable account-ID authority.

This new suite exercises the **actual normal v5 JDBC runtime adapter** and the `RoleAuthorizationService` verified-session policy with two **separate JDBC repository objects/connections** using the *same isolated PostgreSQL16 schema* in a GitHub Actions `postgres:16` container. These are **not two OS processes** and do not test a horizontally distributed credential service.

## Six controlled experiments

| ID | JUnit method | Oracle / evidence interpretation |
| --- | --- | --- |
| IAM02-PG-01 | `credentialRotationRevokesBothPreviouslyVerifiedJdbcRepositorySessions` | Password hash rotation from repository B advances owner-held PG16 `session_revision` and denies two previously bound actor sessions; original plaintext cannot reestablish; new plaintext may establish after re-read |
| IAM02-PG-02 | `demotionRestorationDoesNotRevivePreviouslyVerifiedEmployeeSession` | Employee role→customer→employee changes revision; old session remains denied despite restored original role; newly verified employee can act |
| IAM02-PG-03 | `deleteRecreateSameUsernameCannotReawakenPreviousSession` | Deleting and recreating same username/password grants a new revision; stale session remains denied and new actor may reauthenticate |
| IAM02-PG-04 | `forgedUnboundAndMutatedPrincipalCannotAcquirePermission` | A copied/unbound `User` object cannot borrow a verified actor; mutation to ADMIN and restoration invalidates original verified object |
| IAM02-PG-05 | `wrongCredentialOrStaleRevisionCannotEstablishTrustedJdbcSession` | Wrong credentials and forged session revision cannot establish a policy-bound session; correct current credentials may |
| IAM02-PG-06 | `documentsKnownMissingRuntimeAccountIdAsReleaseBlockingGap` | **EXPECTED GAP WITNESS, NOT A SUCCESSFUL SECURITY CONTROL:** normal JDBC v5 account row maps `accountId=null`, schema has no `account_id` column and the current policy still authorizes that actor using revision/role/hash. A passing test **confirms that IAM-03 remains unsolved**, not that immutable identity enforcement passes |

The suite **requires** `CI=true`, `W34_DISPOSABLE_ONLY=true`, exact `jdbc:postgresql://localhost:5432/dealership_ci`, dedicated fixture owner credentials, PostgreSQL major version 16, and **a newly randomized schema per test**. `@AfterEach` drops every created schema. No customer data, live accounts, real passwords, bank/payment provider, or production migration.

## Source evidence and risk

- [`JdbcDatabase.java`](https://github.com/danwiz/Project0-Cardealership-Maven/blob/99e1e68ae597bdc11dc957b150e697b335642921/src/main/java/com/revature/repository/jdbc/JdbcDatabase.java) — v5 session revision; no ordinary runtime account ID column.
- [`JdbcUserAccountRepository.java`](https://github.com/danwiz/Project0-Cardealership-Maven/blob/99e1e68ae597bdc11dc957b150e697b335642921/src/main/java/com/revature/repository/jdbc/JdbcUserAccountRepository.java) — `map(ResultSet)` does not populate `User.accountId`; a runtime session's ID equality currently compares two `null` values.
- [`RoleAuthorizationService.java`](https://github.com/danwiz/Project0-Cardealership-Maven/blob/99e1e68ae597bdc11dc957b150e697b335642921/src/main/java/com/revature/service/RoleAuthorizationService.java) — two modes: verified-session when repository supplier installed, **standalone policy-only mode otherwise**. No default production guarantee that the verified mode is always enabled.
- Open [P0 IAM-03 issue #73](https://github.com/danwiz/Project0-Cardealership-Maven/issues/73) for account-ID schema/mapping, and [P0 IAM-02 issue #72](https://github.com/danwiz/Project0-Cardealership-Maven/issues/72) for integration, cross-process revocation and trusted first admin.
- The branch is **test and documentation only**. The same-source release chain still has independent QA/AppSec, trusted admin bootstrap, source supply-chain, financial integrity, witness/receiver, canonical owner and protected-master merge gates blocked.

## Acceptance of this *limited* work package

A passing CI result **must** demonstrate:

1. Exact commit checked out and original `JdbcDatabase`, `JdbcUserAccountRepository`, `RoleAuthorizationService` and production Java/SQL remain identical to the PR #68 parent.
2. Two JDK targets (11 and 17), each using an actual `postgres:16` service, report exactly **six executed JUnit5 tests with zero failures/errors/skips**, and no accidental mock fallback.
3. Raw Surefire XML and reproducible exact SHA are preserved under per-JDK nonexpired GitHub Actions artifacts. Every test is scoped to a new schema and explicit cleanup.
4. The gap witness `IAM02-PG-06` is **classified as KNOWN_OPEN_SECURITY_GAP** in any summary, regardless of CI status. The set is **not six cleared IAM production gates**.
5. An independently authorized QA/AppSec reviewer must still reproduce/adjudicate these results; no author-only or GitHub-bot-generated signoff can clear that requirement.

**Required later work:** review-only v6 migration design, source-vetted `account_id` mapping and strict missing-ID deny, old data and payment-owner reconciliation, privileged first-admin initiation, two-OS-process negative tests, multi-node session invalidation, outage behavior, and owner-selected protected integration candidate.

**Release disposition: NO-GO. No merges, production migrations, default-branch updates, client authentication or real financial operations performed.**
