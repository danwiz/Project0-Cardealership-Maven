# P0.02 — Credential Lifecycle and Durable Identity Integration ADR

**Status: PROPOSED / DRAFT / REVIEW ONLY / PRODUCTION NO-GO**  
**Date: 2026-12-01**  
**Decision owners:** not yet appointed or approved  
**Scope:** Maven Car Dealership identity integration, not a general public identity provider

## 1. Verified lineage and non-equivalent source states

| Source | Immutable evidence | Role in this work |
|---|---|---|
| Default Maven `master` | `a8dce295b9ab45ca6e896035bb81788bd4aff217` | Vulnerable training baseline; unconditional login and plaintext handling, tracked as [issue #69](https://github.com/danwiz/Project0-Cardealership-Maven/issues/69) |
| [PR #70](https://github.com/danwiz/Project0-Cardealership-Maven/pull/70) | `a356512cea8e1da6a420125a3a2cd5a9bb3cc8b9` | **Independent, unmerged, draft** containment on top of default master; 12 JUnit4 tests, two successful CI workflows; process-local identity only |
| This P0.02 follow-up | Stacked **on PR #70's branch**, exact head verified separately | Adds bounded credential-rotation CAS, anonymous enumeration denial, eight regression tests, and this ADR; **not a production durable identity implementation** |
| [PR #68](https://github.com/danwiz/Project0-Cardealership-Maven/pull/68) | `99e1e68ae597bdc11dc957b150e697b335642921` | Separate unmerged modernization stack with `RoleAuthorizationService`, `InMemoryUserAccountRepository`, `ReadOnlyUserAccountRepository`, account-ID/session revision controls and PostgreSQL16 durable identity rehearsal |

**Not established:** that PR #68's code is independently accepted, that its PostgreSQL rehearsal is a complete supported production migrator, or that its branch can be safely merged with PR #70. No owner has selected an authoritative release candidate.

## 2. This work package: P0.02 contained improvements

This branch changes only the process-local login service and tests:

- `changePassword(currentCredentials, newPassword)` revalidates the stored salted PBKDF2 hash and rejects absent/wrong current credentials, malformed replacement, or same-password reuse. `ConcurrentMap.replace(username, expectedHash, rotatedHash)` enforces compare-and-swap so concurrent requests with the same old password cannot both win. Once the hash changes, the old password fails **future logins in the same JVM**. This is **credential replacement, not session revocation**.
- `getUserNames()` throws `SecurityException` to block unauthenticated identity enumeration. Its method signature is kept solely for compatibility and must not be used for privileged listing. Verified customer login remains available.
- Eight new `LegacyCredentialLifecycleTest` JUnit4 methods: success across service instances, incorrect password, nonexistent/null input, same-secret rejection, invalid replacement, enumeration denial, two-thread simultaneous CAS race, and secret-free output.
- Parent PR #70's 12 tests remain required. Source-only CI checks actual raw Surefire XML for both test classes; **20 distinct test methods required**.

This process-local registry remains ephemeral. It loses credentials on JVM exit; no login session tokens are issued and no external sessions exist to revoke.

## 3. Canonical durable IAM contract — proposed, not implemented here

The durable design should reuse/reconcile the existing PR #68 identity abstractions rather than invent a second mutable account model:

| Contract | Mandatory invariant and failure mode |
| --- | --- |
| **Account identity** | Server-generated immutable `account_id` independent of mutable username; changing username does not silently reassign ownership |
| **Credential** | Strong salted KDF hash stored only in restricted account table; no plaintext credentials in logs, repositories, read-only projections or events |
| **Role** | `CUSTOMER`, `EMPLOYEE`, `ADMINISTRATOR` validated from current persisted record, not caller-supplied `User` role |
| **Session revision** | Nonnull, server-generated unpredictable `session_revision` or monotonic durable generation, advanced on password rotation, role change, deletion/recreation, and administrative revocation |
| **Session authorization** | Authenticate current credentials first; bind session to `account_id`, current revision, role, bounded expiry and audience; revalidate current account and revocation at sensitive service/database boundaries; default deny on DB outage |
| **Account incarnation** | Delete/recreate identical username must issue a new immutable ID; all earlier sessions remain invalid even if password and role return to previous values |
| **Admin provisioning** | No public admin/employee registration, no default credential. Trusted out-of-band first-admin process requiring explicit operator authorization, provenance and two-person acceptance where required |
| **Persistence** | PostgreSQL 16 controlled migrations, connection least privilege, identity uniqueness and FK ownership; revert/rollback plan, backup verification and SHA-bound migration evidence; no automatic schema promotion |
| **Concurrency** | Account updates and session revision changes in one transaction (locking/CAS). Lost-ACK retries idempotent and incompatible terms rejected; state re-read after commit |
| **Recovery & audit** | Credential recovery/rotation is authenticated, scoped, nonenumerating and audit-recorded; retention/redaction/consent policies approved; external finance/GL references cannot be silently rewritten |
| **Composition boundary** | No production instance may use standalone policy-only `RoleAuthorizationService`. `requireVerifiedSessions` or an equivalent enforced runtime contract must be mandatory before any privileged operation |
| **Payment approvals** | The purchase-approval port uses a verified principal and a single durable transaction for stock, request, ownership, payment and audit. The separate fallback in draft PR #68 requires reachability analysis and test-driven elimination/fencing. |

### Proposed integration paths

**A. Review and promote the PR #68 identity architecture selectively (preferred for technical evaluation, not yet approved).** Compare its code and security tests against this contained PR #70/P0.02 branch, classify overlapping edits, and cherry-pick/test narrowly into an owner-selected integration branch. Validate JDBC schema v5 and the `PostgresqlDurableIdentityRehearsalTest` against a brand-new isolated PostgreSQL 16 dataset, with human review of migration from legacy account/ownership associations. Keep both original PR histories intact.

**B. Retain PR #70/P0.02 as training-only containment.** Leave staff/admin and snapshot operations disabled, explicitly do not deploy to clients or claim production IAM. This avoids an unreviewed merge but does not meet durable-identity objectives.

**C. Introduce a new provider-neutral IAM adapter.** Require a separately reviewed threat model, data ownership/retention and migration plan; possible future Keycloak/managed adapter remains evaluation only. No third-party subscription or secrets introduced here.

The tradeoff cannot be closed by green JUnit tests alone. A named owner must choose the release candidate, approve branch lineage and authorize a controlled integration PR.

## 4. Acceptance gates and outstanding dependencies

- **AUTH-LC-01..08 (this PR)**: eight exact-head JUnit lifecycle tests PASS, including concurrency and denial; parent 12 tests retained; no skipped cases.
- **DB-IAM-01**: run a **real** PostgreSQL16 migration rehearsal against prepopulated legacy/ownership/payment fixtures, compare before/after row counts, FK identities, session generation and full rollback on invalid attribution; no production DB.
- **IAM-REV-01**: old authenticated sessions denied after password rotation, role demotion→restoration, delete→recreate, expired session, multi-process restart and stale cache; **not provided by current process-local CAS**.
- **ADMIN-01**: independently verified first-admin bootstrap, no public privileged registration, no last-admin unsafe demotion/removal; bounded audit.
- **ACL-01**: no menu, CLI, direct service, snapshot or adapter bypass; production startup refuses policy-only mode.
- **TX-01..08**: purchase ACID/failures and identity scoping on owner-selected integration candidate.
- **SEC-GOV-01**: independent QA/AppSec review, source-level SCA/SBOM, human owner release authorization. All previous financial independent witness/receiver/controller gates remain blocked.

**Completion metrics:** P0.02 can claim only 20/20 implementation tests when the actual run passes; zero durable cross-process session-revocation tests and zero independently signed approvals until independently evidenced. A full identity completion date is **not estimable** until integration scope and reviewer/operator availability are approved.

**Release disposition: NO-GO.** This document and the associated tests are review artifacts; they neither close #69 nor authorize merge, deployment, migration, account creation, or real payment processing.
