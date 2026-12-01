# P0 master authentication containment — 2026-12-01

**DRAFT / NO-GO / REVIEW REQUIRED / do not deploy or merge without independent AppSec and owner authorization.**

## Evidence and source baseline

The immutable protected `master` source commit is `a8dce295b9ab45ca6e896035bb81788bd4aff217`. [P0 issue #69](https://github.com/danwiz/Project0-Cardealership-Maven/issues/69) documents unconditional `authenticateUser(User)` in default Customer/Employee/Admin login services, plaintext stored/printed passwords, and resettable static identity array.

This draft is a **contained, alternate branch rooted directly on that master**. It does not incorporate 53 pre-existing stacked audit PRs or claim to supersede them. In particular, [PR #68](https://github.com/danwiz/Project0-Cardealership-Maven/pull/68) is a separate descendant of Wave34.31 with stronger multi-identity and purchase logic; do not blindly merge or transplant its unrelated changes.

## Immediate protective behavior introduced

1. New `Pbkdf2CredentialCodec`: JDK PBKDF2-HMAC-SHA256, **600,000 iterations**, 16-byte random salt, 256-bit derived key, verification cost and field-length bounds, constant-time digest match, no external service or secret.
2. `UserLoginService`: one process-local concurrent account registry; duplicate username registration rejected atomically; hash stored instead of password; no password/hash returned in registration receipt or printed by authentication. Each new login-service instance shares, rather than resets, the in-process registry. Actorless `removeUser(User)` fails closed.
3. `CustomerLoginService`: credential verification delegates to the base service, never unconditional true.
4. `EmployeeLoginService` and `AdminLoginService`: old unauthenticated login and self-provisioning reject all callers; actorless admin delete rejects.
5. `CarDealership` console: customer registration only; employee/admin console menu disabled; customer menu reachable only after valid account/password; active customer identity populated from **authenticated** input and plaintext credential immediately cleared. Direct `loadData()`/`saveData()` reject before filesystem operations.
6. JUnit4 regression class `LegacyAuthenticationContainmentTest`: **12 tests** for correct/wrong customer credentials, no account reset on constructor, fail-closed admin and employee operations, duplicate identities, at least 12 accounts, no plaintext/hash output, malformed credentials, salted hash tamper rejection, direct file snapshot blocks.

## Explicit remaining risks and limitations

- **NOT a production IAM design.** Account registry is JVM-local and nonpersistent, account data disappears on process restart, no independent admin provisioning/credential recovery, role directory, multi-process session, WebAuthn, MFA, user deletion auditing, or durable revocation mechanism exists. The decision to disable privileged paths is intentional containment. 
- Console's original purchase-request and ownership functions are legacy training logic, not a production transactional payment application. The new tests do **not** prove inventory/purchase ACID, JWT/session security, a network API, bank/provider/GL operations or persisted provenance.
- Passwords are still typed into an in-process console; sensitive input handling, JVM memory exposure, UI masking and strong password policy are not claimed as solved. No authenticated client-to-server boundary has been established.
- User identity model remains `User{username,password}` for compatibility; the returned registration receipt has a null password. Complete redesign should use explicit account IDs, verified roles, secure persistence and durable auth revision as covered in the private audit.
- No historical PR merged; no master changed by this DRAFT. Any production use must adopt/review an explicit canonical candidate and its own authenticated operation, atomic purchase and independent signoffs.

## CI and acceptance criteria

- [ ] Exact-head CI on PR rooted at `a8dce295...` reports a **real** Maven clean verify PASS on JDK17; target JUnit4 tests actually executed with 0 failures/errors/skips; preserve immutable run and test logs.
- [ ] Different passwords, missing customer and null credential all DENY; customer success requires verified stored hash. Employee/admin access and provisioning, direct saved-file IO all DENY in the legacy containment mode.
- [ ] Same username cannot be overwritten, account setup does not emit raw/hash, account registry not cleared on service construction.
- [ ] Independent AppSec reviewer inspects console/direct-service escape paths and no-secret-output. Owner accepts tradeoff of disabled staff/admin flows and the still-ephemeral process-local registry.
- [ ] Final chosen integration SHA receives dedicated source-level security scans, negative auth + purchase/atomicity suite, SCA/SBOM and an authorized merge policy; no green branch CI replaces those prerequisites.
- [ ] After **explicit** authorized merge only: rerun exact-master validation and signed release gates; issue #69 remains open until scoped acceptance has been recorded.

All other Wave34 external witness/receiver/controller release gates, legacy purchase atomicity, and P0 issue dependency checks remain separate. **PRODUCTION NO-GO.**
