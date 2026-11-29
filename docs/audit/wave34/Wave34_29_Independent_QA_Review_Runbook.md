# Wave 34.29 — Independent QA/AppSec Review and Assurance Critical Path

**November 29, 2026 · Draft engineering handoff only · NOT an approval · PRODUCTION NO-GO.**

The Wave34.28 offline evidence-integrity verifier at [draft PR #62](https://github.com/danwiz/Project0-Cardealership-Maven/pull/62) and [CI #46316390363](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/46316390363) passed 27/27 synthetic/mock-key tests, but no real independent operator, verified keys, financial effects or signed reviewers exist. Wave34.29 replaces repetitive simulator testing with a **dependency-aware assurance and human review work queue**. It does not merge, deploy, provision external services, or assume outside identities.

## The authoritative (snapshot-only) dependency graph

`docs/audit/wave34/Wave34_29_Assurance_Dependency_Graph.json` contains **eleven required external gates** and one final blocked release decision `REL-01`. All eleven gates are `NOT_RUN`, owner assignment `false`, reviewer assignment `false`, evidence received `false`, independent verification `false`. The release is `BLOCKED` and `NO-GO`. This is a dated engineering snapshot, **not a live read of every external authority**.

`ci/wave34_29_assurance_graph.py --report` computes the dependency order, counts, root owner-assignment candidates and longest dependency chain. Its deterministic graph uses:

- WIT-01 (independent witness custody) → WIT-02 (independent key custody) → WIT-03 (immutable external records).
- RCV-01 (independent receiver identity) → RCV-02 (receiver-owned signed real effect) → RCV-03 (primary-administrator compromise isolation) → RCV-04 (recovery/HA/poison queue).
- FIN-01 follows WIT-03, RCV-02 and RCV-04.
- **Issue #51 (QA-51)** and **issue #53 (QA-53)** can be sent for independent synthetic-fixture assessment **in parallel**, without waiting for the external witness or provider.
- GOV-01 depends on *all* ten WIT/RCV/FIN/QA gates and includes Stage27/Phase16, the twelve Wave34.19 release gates, financial and legal signoffs; REL-01 depends on GOV-01.

The computed longest chain is an **ordering of dependencies, not a time estimate**. Even a hypothetical completed technical test cannot automatically clear any human signature or actual money/GL acceptance.

## Immediate actionable requests — four root gates

**WIT-01 — independent witness operator.** Owner must appoint a separate administrative authority, with a verifiably independent signing domain. Reviewers must test that a privileged primary administrator cannot export the witness signing key, sign arbitrary receipt content or replace immutable anchor history. Continue WIT-02/03 only with separately held key/anchor trust roots, actual signed evidence and verified revocation. **Status: NOT RUN, unassigned.**

**RCV-01 — independent receiver operator.** Owner must appoint a separate receiver organization/operator and issuer of authorized workload identities. Reviewers must validate server/client authentication, principal-level authorizer, default-deny, changed issuer/revoked identity and ability to prevent primary-admin receiver DB writes. RCV-02/03/04 then require real independently durable sandbox effects and separately keyed signed ACK/replay/HA results. **Status: NOT RUN, unassigned.**

**QA-51 — independent reviewer packet for [issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51).** Original [Java11 PG16 failure #42709465166](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42709465166) returned SQLSTATE 23505 on `w3416_batch_reviews_maker_approval_id_key`. A separately identified QA and AppSec reviewer should inspect exact producer/fixture commits, all unique constraints, the corrected all-unique `ON CONFLICT DO NOTHING` plus exact batch-ID readback; independently reproduce four-way identical replay vs cross-batch maker/checker approval UUID reuse; validate rollback, source rows and audit count; attach an independent signed verdict. Historical stress and deterministic barriers are implementation evidence only. **Status: NOT RUN / NOT REVIEWED / OPEN.**

**QA-53 — independent reviewer packet for [issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53).** Original [Java11 PG16 failure #42714152238](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42714152238) returned SQLSTATE 23505 on `w3415_gl_events_provider_event_id_key`. Reviewers should check event/provider/sequence/approval unique identities, exact stored replay (amount, currency, digest, kind), cross-event collision rejection, deferred two-line balanced ledger rollback (23514) and deterministic deadlock (40P01) recovery. Attach reviewer-owned tests and signed disposition. Original fix/stress source remains a synthetic test fixture, not verified real bank/GL behavior. **Status: NOT RUN / NOT REVIEWED / OPEN.**

These are **review requests, not assigned people**, nor proof that someone agreed to do them. [Owner-action issue #63](https://github.com/danwiz/Project0-Cardealership-Maven/issues/63) remains the task intake point.

## Reviewer acceptance record (human-controlled, external)

For each review: record exact repository commit under test, reviewer identity and organization, verified reviewer authority and separately pinned public key (see Wave34.28), original failing CI URL, independent negative and positive test case IDs/results, actual signed artifact bytes and SHA-256, originating identity domain, access-control/chain-of-custody evidence, scoped disposition (changes requested, accepted for *synthetic fixture only*, or rejected), residual risk and immutable archive URI. Reviewer must be an actual independent person and the credentials independently established. **A valid signature is not proof of a legal/organizational separation unless the trust root is authenticated outside the CI runner.**

An AI-authored readiness report, PR comment, checklist or generated signature cannot count as a review. Do not assign an unknown individual, close issues #51/#53, or change any release gate based on a green graph run.

## Monitoring, traceability and quality loop

Input: source SHA, issue/PR status, declared operator commitments and external evidence object manifest. Transform: validate evidence custody (Wave34.27), check actual bytes and dual signatures against independently pinned keys (Wave34.28), then have real external reviewers adjudicate. Output: audit register with `NOT_RUN`, `SUBMITTED`, `FAILED` and human-authored decision states **outside this frozen test snapshot**; independent review must be recorded before acceptance.

Apply PDCA/DMAIC to rejected or incomplete proof sets: document discrepancy, isolate faulty custody/contract, correct controls, independently retest, preserve both failed and passing evidence and update the register. Do not rewrite old failed test history.

### Execution restrictions

Inherited Wave34.23 JDK11/17 PostgreSQL16 full 450 and SECURITY 151 tests per JDK are historical and **not rerun in Wave34.29**. No new application Java, schema v5, provider/bank/GL endpoints, payment authority, protected master changes or real external roles are established.

W3422-09 independent witness: **NOT RUN**. W3422-10 real independent receiver: **NOT RUN**. PVA-01..16, Stage27, Phase16, twelve Wave34.19 gates, Controller/Owner/DBA/AppSec/QA/SRE/Legal permissions: **NOT CLEARED**.

**Release remains NO-GO. This document is NOT an approval or an authorization to merge, deploy, pay, or close issues.**
