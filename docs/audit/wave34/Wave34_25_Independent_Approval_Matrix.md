# Wave34.25 — Independent Approval & Engineering Controls Matrix

**Created 2026-11-29. ALL real-world approvals pending. Review only; RELEASE NO-GO.**

The Wave34.25 protocol changes are **synthetic CI fixtures**. Test green is not a release signature or proof of identity separation.

| Category | Required independently demonstrable evidence | Owner | Current |
| --- | --- | --- | --- |
| WIT-01 | Witness admin account outside primary owner permission scope; adversarial primary DBA cannot write/read private key or anchors | Independent witness operator / AppSec | NOT RUN / BLOCKED |
| WIT-02 | Non-exportable signer key lifecycle, verified key rotation and controlled revocation with signer audit | Independent KMS custodian | NOT RUN / BLOCKED |
| WIT-03 | Monotonic append-only/WORM attestations, independently auditable retained digests | Independent auditor | NOT RUN / BLOCKED |
| RCV-01 | Receiver administrator separation and production-grade mTLS or equivalent mutual workload identity | Receiver operator / AppSec | NOT RUN / BLOCKED |
| RCV-02 | Receiver-signed ACK from protected private key and independently verified actual durable effect | Receiver operator / DBA / QA | NOT RUN / BLOCKED |
| RCV-03 | Independently controlled durable inbox + effect atomicity and cross-region crash/failover replay | SRE / QA / DBA | NOT RUN / BLOCKED |
| RCV-04 | Signed ACK covers canonical request/effect identity, replay nonce, key ID, commit provenance, and external timestamp anchoring | AppSec / Receiver operator | NOT RUN / BLOCKED |
| RCV-05 | Incident/recovery, DLQ, split-brain fencing, dead-letter retention, RTO/RPO thresholds | SRE | NOT RUN / BLOCKED |
| FIN-01 | Actual independently provided provider/bank/GL reconciliation, PVA-01..16 | Financial controller / provider | NOT RUN / BLOCKED |
| QA-51 | Independent review of synthetic issue #51 unique collision and exact readback tests | Independent QA + AppSec | NOT REVIEWED / OPEN |
| QA-53 | Independent review of synthetic issue #53 unique collision and exact readback tests | Independent QA + AppSec | NOT REVIEWED / OPEN |
| GOV-01 | Historical Stage27 and Phase16 release gates | Engineering owner | NOT CLEARED |
| GOV-02 | All 12 Wave34.19 production release gates, owner/legal/controller/DBA/AppSec/QA/SRE approvals | Named signatories | NOT CLEARED |

## Source and scope control

- Source parent: Wave34.24 draft PR #58 commit \`522b4cbbbe59fc25d30dc9a4b2e935505edcb230\`.
- New proposed branch changes only five separate test, CI and documentation paths. Protected \`master\`, parent PRs, prior test fixtures, application Java and SQL stay untouched.
- The Wave34.24 negative observation of forged hash-only ACK is preserved. Wave34.25 adds a positive isolated test-contract design that denies such ACK without independently verifying actual host separation.
- Independent reviewers must supply their **own** test infrastructure, identities, evidence links and signed dispositions; documentation prepared by this implementation cannot substitute for their signoff.
- Production deployment, real payments, credential provisioning, provider APIs, real legal entity or actual accounting authorization are **not requested or executed**.

**Current conclusion: synthetic signed-ACK protocol readiness may be tested; operational independence and financial release remain NO-GO.**
