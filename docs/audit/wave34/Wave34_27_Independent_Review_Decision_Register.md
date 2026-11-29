# Wave34.27 — Independent Assurance Decision Register & QA/AppSec Handoff

**Status date: 2026-11-29. Prepared by engineering, NOT an independent signed review. Production NO-GO.**

## Current status and evidence classification

| Gate | Required owner | External evidence | Independent verdict | Closure |
|---|---|---|---|---|
| WIT-01 | External Witness Operator / AppSec | NOT RUN | NOT REVIEWED | BLOCKED |
| WIT-02 | Independent KMS/HSM Custodian | NOT RUN | NOT REVIEWED | BLOCKED |
| WIT-03 | External Evidence/WORM Custodian | NOT RUN | NOT REVIEWED | BLOCKED |
| RCV-01 | External Receiver Identity Operator / AppSec | NOT RUN | NOT REVIEWED | BLOCKED |
| RCV-02 | External Receiver/Controller | NOT RUN | NOT REVIEWED | BLOCKED |
| RCV-03 | AppSec Independent Red Team | NOT RUN | NOT REVIEWED | BLOCKED |
| RCV-04 | Receiver Operator / SRE / QA | NOT RUN | NOT REVIEWED | BLOCKED |
| FIN-01 | Controller/Bank/GL Provider | NOT RUN | NOT REVIEWED | BLOCKED |
| QA-51 | Independent QA and AppSec | NOT RUN | NOT REVIEWED | ISSUE OPEN |
| QA-53 | Independent QA and AppSec | NOT RUN | NOT REVIEWED | ISSUE OPEN |
| GOV-01 | Named Release Authority | NOT RUN | NOT REVIEWED | BLOCKED |

No one has supplied an independent identity, immutable attestation, production financial permission or review approval in this wave. All eleven evidence gates **remain NOT RUN**. Source-only automated checks cannot silently promote any of them to PASSED/APPROVED.

## Independent issue #51 review

[Issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51) arose from a PostgreSQL 16 Java11 concurrent replay test (original failure [Actions #42709465166](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42709465166)) where `w3416_batch_reviews_maker_approval_id_key` returned SQLSTATE 23505. The original fixture targeted `ON CONFLICT (batch_id) DO NOTHING` while maker/checker approvals were independently unique. Later synthetic fixture code changed to all-index `ON CONFLICT DO NOTHING` with exact immutable identity, digest, approval and amount lookup. Wave34.21-B repeated stress and Wave34.22 controlled PostgreSQL unique blocking provide **implementation-authored synthetic evidence**, not independent reviewer signoff.

Reviewer must:
- Reproduce the initial failing condition or assess immutable log evidence and the PG16 uniqueness/index semantics.
- Independently generate exact replay and cross-batch approval reuse negative cases under concurrent threads, check durable 1 review/3 source/1 audit result and absence of phantom posting.
- Inspect changed digest/amount/maker-checker credentials, rollback, SQLSTATE and query isolation policies.
- Record reviewer identity, UTC timestamp, immutable reviewed commit, test source/CI job links and independently held result checksums.
- Explicitly decide **ACCEPTED FOR SYNTHETIC FIXTURE ONLY**, **CHANGES REQUESTED**, or **REJECTED**, and separately decide whether issue closure is justified. Approval for synthetic replay is not approval for real provider reconciliation.

**Current QA-51:** NOT RUN / NOT REVIEWED / ISSUE OPEN.

## Independent issue #53 review

[Issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53) arose from a PostgreSQL 16 Java11 concurrent replay test ([Actions #42714152238](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42714152238)) returning SQLSTATE 23505 for `w3415_gl_events_provider_event_id_key`. The earlier synthetic insert targeted `ON CONFLICT (event_id) DO NOTHING`, while provider event ID, sequence and approval ID had independent unique constraints. The revised fixture uses general `ON CONFLICT DO NOTHING` plus mandatory event-ID exact readback. Historical stress and deterministic barrier suites provide implementation-authored test evidence.

Reviewer must:
- Inspect all unique constraints and exact replay identity (provider event, sequence, kind, amount, currency, digest and approval).
- Reproduce same-event duplicates and different-event key reuse with SQLSTATE/collisions; check no duplicate GL event or unbalanced ledger.
- Independently test deferred two-line debit/credit constraint (SQLSTATE 23514), rollback, deadlock victim (40P01) and bounded retry semantics.
- Preserve original failed run, successful repair run, reviewer-authored evidence, hashes, acceptance limitations, and attributed signed verdict.
- Keep production-provider acceptance and accounting approvals entirely separate.

**Current QA-53:** NOT RUN / NOT REVIEWED / ISSUE OPEN.

## Reviewer independence and governance

The implementer or an automated assistant cannot assert a signed review on behalf of another person. Neither self-attested key ownership nor role strings in a JSON file prove the operator's organizational independence. An auditor must verify identities, authority and data provenance *outside the PR's own CI runner*, not solely accept a green check or machine-readable `SUBMITTED` status.

Suggested review decision schema, **to be collected outside this repository**: gate ID; reviewer identity/organization; organization attestation; exact source commit and artifact digests; negative-test methods; independent raw result location; detailed exceptions and residual risk; scoped verdict; review timestamp; cryptographic reviewer signature; owner/Controller signoff if applicable. Reference only non-sensitive digests/URLs during intake.

The actual production release remains **NO-GO** until all independent gates, Stage27/Phase16 and twelve Wave34.19 gates, PVA-01..16 and required Owner/Controller/DBA/AppSec/QA/SRE/Legal signatures are properly evidenced and approved. No production credentials, payments, database schema migrations, merges or issue closures are authorized.
