# Wave 34.28 — Independent Operator and QA/AppSec Action Register

**2026-11-29 | REVIEW REQUESTS PREPARED, NONE ASSIGNED | PRODUCTION NO-GO.**

This is a coordination register, **not an approval** or external service agreement. No real witness custodian, independent receiver operator, independent QA/AppSec reviewer or financial Controller has been appointed, authenticated or contacted by this milestone. No provider credentials, actual payment, production signing key, KMS service or external certificate has been provisioned. All independent operating gates remain **NOT RUN**.

| Workstream | Next action requiring a real authorized human | Independently owned evidence for acceptance | Status |
|---|---|---|---|
| Witness custody | Appoint a separate witness operator with independent admin scope | Primary DBA cannot export/use signing key; protected HSM/KMS evidence; immutable anchor; revoked-key refusal with logs | NOT RUN |
| Receiver authority | Appoint separately administered receiver and test identity issuer | mTLS workload identity, genuine signed durable sandbox effect and independent primary-admin attack denial | NOT RUN |
| QA #51 | Appoint named QA + AppSec reviewers not involved in implementation | Original 23505 maker-approval race [issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51); reviewer-authored concurrent exact/altered replay and cross-batch UUID abuse tests | NOT RUN; OPEN |
| QA #53 | Appoint named QA + AppSec reviewers not involved in implementation | Original 23505 provider-event collision [issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53); independent sequence/approval misuse, balance rollback 23514, deadlock 40P01 | NOT RUN; OPEN |
| Finance | Commission independently reconciled provider, bank and GL witness | PVA-01..16, signed durable real-world effects, financial Controller acceptance | NOT RUN |
| Release authority | Independent closure review after actual operator and reviewer proof | Stage27/Phase16, 12 Wave34.19 release gates, QA/AppSec/DBA/SRE/Owner/Controller/Legal approvals | NO-GO |

## Independent review handoff

The source chain is [Wave34.23 PR #57](https://github.com/danwiz/Project0-Cardealership-Maven/pull/57) through [Wave34.27 PR #61](https://github.com/danwiz/Project0-Cardealership-Maven/pull/61), each draft/unmerged. The Wave34.24 adversarial lab found that a same-admin operator could forge a hash-only ACK for a never-delivered synthetic message. W34.25 introduced a new test-only receiver-signed ACK, W34.26 verified test-only mutual TLS, and W34.27 supplied a metadata-only external evidence preflight. Wave34.28 tests separately pinned key signatures and actual artifact-byte hashes using **synthetic mock signers only**.

For every actual external claim, the independent auditor must verify trust roots, operator administration, certificate/key lifecycle, actual signed evidence bytes, organizational authority, revocation, the original logs and whether the business effect happened. A green CI check cannot substitute. External archives should preserve evidence append-only with redactable public references, but must **never expose private keys or financial secrets in this repository**.

The original Java11 PostgreSQL16 failure for #51 was recorded in [run #42709465166](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42709465166) involving the maker approval UUID unique index. The original #53 failure appears in [run #42714152238](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42714152238) involving a provider event unique index. Reviewer-authored negative and positive reproductions should be measured against the corrected synthetic test fixture and preserved historical deterministic barrier tests in [run #42736600354](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42736600354). No live financial API or provider testing is authorized.

**An unassigned GitHub tracking issue is a request for coordination, not proof a real independent reviewer received or accepted it.** Do not assign unknown people or fabricate signatures. Keep both original issues open until actual attributed review and owner authorization.

**Next substantive execution depends on separately managed trust infrastructure and real independent people. All eleven external controls NOT RUN; release NO-GO.**