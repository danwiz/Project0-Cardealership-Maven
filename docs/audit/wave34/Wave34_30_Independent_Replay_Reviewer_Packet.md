# Wave 34.30 — PostgreSQL 16 Replay: Independent Reviewer Reproduction Packet

**29 November 2026 · DRAFT / REVIEW ONLY · NOT RUN by independent QA/AppSec · PRODUCTION NO-GO.**

## Purpose

Reproduce and preserve current-source evidence for the two unresolved historical synthetic PostgreSQL 16 concurrency issues. This packet is **not** a signed independent review. It does not change either test, the production Java application, historical migrations, PostgreSQL fixtures or protected `master`.

Source parent: Wave34.29 [draft PR #64](https://github.com/danwiz/Project0-Cardealership-Maven/pull/64) at `098721d654a278e0a9d099de12401472f5186ff7`. Current-source evidence is collected by GitHub Actions on the exact Wave34.30 PR head. The original test files are frozen by Git blob identity. A separate reviewer must independently reproduce and adjudicate the cases, not merely approve this implementer-operated CI run.

### Issue #51 — settlement batch replay / maker-approval UUID

- [Issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51), historical failure [Actions #42709465166](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42709465166).
- JUnit: `com.revature.repository.jdbc.Wave34PostgresqlSettlementBatchApprovalTest.concurrentReplayIsIdempotentAndBankReferenceCannotBeReused`
- Failed run: Java11/PostgreSQL16 SQLSTATE `23505` on `w3416_batch_reviews_maker_approval_id_key`. Original synthetic insert was targeted `ON CONFLICT (batch_id) DO NOTHING`, while maker/checker approval UUID uniqueness can be violated by racing identical requests.
- Repaired synthetic-fixture strategy (previous milestone): `ON CONFLICT DO NOTHING` plus exact batch-ID look-up of immutable review digest, approval identities, gross/fee/net; different batches reusing approval IDs must fail closed.
- Independent reviewer acceptance: inspect full index/constraint definitions; run concurrent same-batch/identical signed approval replay and changed-batch approval reuse; verify durable batch/source/audit cardinality and no duplicate effect; verify all changed digest, approver, amount, and unexpected reference replays reject without phantom rows; preserve original failure and new tests. A green inherited JUnit method alone is **not** sufficient.

### Issue #53 — provider-event unique-index replay / GL balance

- [Issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53), historical failure [Actions #42714152238](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42714152238).
- JUnit: `com.revature.repository.jdbc.Wave34PostgresqlBalancedGlReconciliationTest.concurrentReplayCommitsOnlyOneBalancedEventAndApprovalCannotBeReused`
- Failed run: Java11/PostgreSQL16 SQLSTATE `23505` on `w3415_gl_events_provider_event_id_key`. Original synthetic insert used `ON CONFLICT (event_id) DO NOTHING` despite other unique indexes.
- Repaired fixture strategy: general `ON CONFLICT DO NOTHING` then mandatory exact event-ID, sequence, kind, currency, amount, canonical digest, approval ID readback; mismatched provider event/sequence/approval identity fails closed.
- Independent reviewer acceptance: construct same-event/different-event provider ID collisions, cross-event approval reuse, sequence changes, tampering, deferred two-line balanced GL rollback SQLSTATE `23514`, and deterministic deadlock victim `40P01` with retry. Preserve independent rollback/data-count checks. No actual financial provider or real GL transaction is implied.

### Reviewer-reproducible commands

The existing Wave34.23 PostgreSQL16 workflow is reused as the authority for **test infrastructure setup**, including a disposable `postgres:16` service with `dealership_ci_owner`, database `dealership_ci`, and a temporarily configured `wal_level=logical`. Test database credentials used below are *CI-only fixture values*, never real finance credentials.

Both selectors run on Java 11 **and** Java 17, four independent Maven invocations per JDK, after clearing Surefire XML reports before each invocation:

```bash
mvn --batch-mode --no-transfer-progress \
  '-Dtest=Wave34PostgresqlSettlementBatchApprovalTest#concurrentReplayIsIdempotentAndBankReferenceCannotBeReused,Wave34PostgresqlBalancedGlReconciliationTest#concurrentReplayCommitsOnlyOneBalancedEventAndApprovalCannotBeReused' test
```

After each execution the new `ci/wave34_30_replay_roster.py` validates the exact two test identities, zero failures/skips/errors, creates a method roster and records SHA-256 of raw Surefire XML. The workflow also re-runs on each JDK:

```bash
mvn --batch-mode --no-transfer-progress clean verify
python3 ci/stage28_check_surefire.py full 450 126 target/surefire-reports /tmp/full.json
rm -rf target/surefire-reports
mvn --batch-mode --no-transfer-progress '-Dgroups=SECURITY | security' test
python3 ci/stage28_check_surefire.py security 151 64 target/surefire-reports /tmp/security.json
```

The 450/126 full and 151/64 SECURITY rosters are **count-checked, not cryptographically cross-matched to a separately obtained canonical method roster**. The targeted exact names are checked explicitly; this limits what a PASS means.

### Evidence-custody and independent-review process

A successful CI job preserves 4 targeted XML manifests, a full-suite roster, SECURITY roster, raw XML test reports, and a JDK-specific summary bound to the PR head. These are **implementation-operated** artifacts. The original 23505 failing runs must remain alongside any success. Source SHA and method names prevent silent substitution, while GitHub artifact retention does **not** establish independent WORM or separate administrative custody.

Real reviewer must use their own GitHub/CI authority and controlled PostgreSQL instance, inspect all SQL constraints and unique indexes, independently author at least the listed negative cases, retain raw test source/logs and immutable SHA-256, verify separate authority, and submit a signed scoped decision. Possible decisions: synthetic fixture reviewed and accepted; changes required; rejected. Issue closure requires owner approval separately, and production approval requires real financial control evidence.

**Independent QA-51: NOT RUN. Independent QA-53: NOT RUN.** W3422-09/10 external witness/receiver, real KMS/HSM/WORM, PVA-01..16, historical Stage27/Phase16 and all twelve W34.19 production gates remain BLOCKED. No branch merge or production use authorized. **NO-GO.**
