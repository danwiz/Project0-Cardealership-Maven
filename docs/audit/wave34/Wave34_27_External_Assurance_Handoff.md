# Wave 34.27 — Independent Trust Assurance: Evidence Collection and Intake Contract

**November 29, 2026 · DRAFT / UNMERGED / REVIEW ONLY / PRODUCTION NO-GO.**

## Why this milestone exists

Wave34.23 used process-separated witness and receiver services with a shared CI administrator. Wave34.24 demonstrated that shared administrator could replace witness evidence, tamper with receiver effects and acknowledge an undelivered message using a predictable hash. Wave34.25 introduced a *new disposable* receiver-signed ACK contract. Wave34.26 added test-only mTLS certificate and application signature enforcement, with **14/14 synthetic cases passed** at [Actions #46315128799](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/46315128799). No prior runnable fixture is replaced here.

The remaining obstacle is institutional and cryptographic *independence*, not another green same-administrator test. This wave establishes an evidence intake contract and reviewer handoff. **No new external service, credential, signing key or operator has been provisioned or represented as verified.**

### Exactly what Wave34.27 automated checks mean

The source-locked `ci/wave34_27_external_evidence_preflight.py` accepts a bounded JSON envelope listing all eleven independent gates and their externally supplied evidence references. It can reject structural misstatements (forbidden approval status, missing proof IDs, malformed hashes, unauthorized fields, weak links or declared actor conflicts). An accepted envelope is only **STRUCTURALLY_ACCEPTED_ONLY**, *not an authentication or independent-control acceptance*.

- This checker does **not** download linked artifacts or hash their bytes, fetch live IAM roles, interrogate KMS/HSM hardware, verify a receipt signature, establish a human's identity, or determine whether organizational control is actually independent.
- Declared external operator and reviewer identities can be fabricated. Distinct strings are not proof of independent control. A successful parse must never automatically change the PR status, issues or release-gate state.
- The reference JSON is **all eleven gates NOT_RUN**, with no evidence URLs, no signatures and no secret material. Automated tests use synthetic actor strings and synthetic SHA-256 values only. No real evidence is committed into the repository.
- External evidence should be collected into a separately controlled evidence store. Store only stable HTTPS references and SHA-256 hashes in the intake envelope—**never export/upload private keys, bearer tokens, real banking credentials, customer PII or production secrets into GitHub**. Credential-bearing URLs/query strings are rejected.

### Evidence envelope

Repository file: `docs/audit/wave34/Wave34_27_External_Evidence_Reference.json`

Required top-level fields: immutable `schema`, `bundle_id`, `source_repository`, `baseline_commit`, `primary_admin_domain`, `implementer_identity`, `purpose`, `gates`, `claims` and `release_disposition`. Only two purposes exist: `REFERENCE_TEMPLATE_NOT_EXTERNAL_EVIDENCE` or `EXTERNAL_SUBMISSION_FOR_INDEPENDENT_REVIEW`.

Every gate is **NOT_RUN**, **SUBMITTED**, or **FAILED**. There is intentionally **no APPROVED or PASS status** in this intake contract. A SUBMITTED or FAILED item must include a HTTPS artifact and attestation URI, SHA-256 hashes, attributed operator/reviewer identities and independently declared domains, an offset-aware collection timestamp and the immutable source commit under review. The checker screens obvious self-review declarations, but cannot verify the identities or domains.

Example local preflight of an externally assembled envelope:

```bash
python3 ci/wave34_27_external_evidence_preflight.py --validate /path/to/external-envelope.json
```

**The result cannot authorize production.** An independent reviewer must actually retrieve the bytes from the independently controlled store, verify its digests, signature, key chain, collection provenance, administrator identities and the adverse test transcripts, then record an attributed disposition outside the CI check. These operations are NOT RUN in Wave34.27.

## Operational proof obligations (11)

| ID | External evidence that must actually be supplied and separately verified |
|---|---|
| WIT-01 | Privileged primary-system operator denied witness-key export/sign/anchor rewrite under a *separate* admin domain, witnessed by independent operator |
| WIT-02 | Real non-exportable HSM/KMS witness key, administered externally; key creation, rotation, revocation and relying-party rejection of revoked signatures |
| WIT-03 | External append-only/WORM sequence and integrity anchoring; third-party read-back after primary DBA mutation |
| RCV-01 | Independently administered receiver CA, workload identity, mTLS authorizer, negative spoofing tests and access logs |
| RCV-02 | Receiver-owned private signing key, verifiable signed ACK linked to an independently reconciled durable **actual** effect, with provable commit semantics |
| RCV-03 | Primary administrator cannot alter receiver database, key policy or signing path; independent red-team test |
| RCV-04 | Real receiver crash/failover and idempotence, lost ACK, replay nonce, poison queue/DLQ, lease fencing, SLO/RTO/RPO |
| FIN-01 | Controlled bank/provider/GL evidence, PVA-01..16 reconciliation, Controller approval and negative mismatch decisions |
| QA-51 | Independent QA/AppSec reproduction of issue #51 original 23505; exact replay and cross-batch approval reuse verdict |
| QA-53 | Independent QA/AppSec reproduction of issue #53 original 23505; exact GL replay, sequence/provider collisions and deferred balanced rollback verdict |
| GOV-01 | Release authority for Stage27/Phase16 and all 12 Wave34.19 production gates, with named valid signoffs |

## Separation-of-duties handoff

The **Primary Operator** owns source and synthetic test reports but must not sign independent witness or receiver effects. The **Witness Custodian** administers KMS/HSM and immutable anchors outside the primary access domain. The **Receiver Operator** controls the service identity, actual durable effect and receiver key. **QA/AppSec reviewers** independently select evidence and author verdicts; they do not rely solely on implementer-written tests. The **Financial Controller/provider** confirms actual finance sources and PVA scope. **Release Authority** alone may change production status after verifying every prerequisite.

For each external proof: capture its collection time, exact source commit, operator and reviewer identity, their administrative domains, immutable object digest, URI and signed attestation. Verify externally and document any failed controls as FAILED, not merely "not tested". Store negative evidence append-only.

## Execution order and stop conditions

1. **Now:** freeze this draft PR and its exact SHA; keep all gates NOT_RUN. Validate the reference envelope and CI negative cases.
2. **Next:** designate real independently administered witness and receiver operators, and independent reviewers. Do not self-assign an external identity or key.
3. Have the named operators implement narrowly scoped nonproduction endpoint/identity, controlled signer and evidence archive. Do not use live funds or production secrets for a rehearsal.
4. Conduct primary-admin compromise rehearsal, real separate-key revocation, immutable anchor verification, receiver signed-effect validation and loss-of-ACK/failover. Record true/false outcomes and immutable evidence references.
5. Independent QA/AppSec reviewers adjudicate issue #51 and #53 using original failure runs and reviewer-authored negative reproductions. Keep issues OPEN until real signoff and owner acceptance.
6. Only after real external verification and required release governance may responsible humans decide on remediation/merge/promotion. **This wave does not execute or preapprove that decision.**

Source baseline: [PR #60](https://github.com/danwiz/Project0-Cardealership-Maven/pull/60) at `77bb51c3a8c7c78ca3a7c86ac4f5eac0a25c6f7f`. Protected `master` remains `a8dce295b9ab45ca6e896035bb81788bd4aff217` at the prior verified checkpoint. Historical Stage27/Phase16, twelve W34.19 gates, open issues #51 and #53, PVA-01..16 and independent operational credentials remain **NOT RUN / BLOCKED**.

**RELEASE NO-GO. No merge, deployment, payment processing, production key provisioning, issue closure or production approval is authorized by this document or its CI.**
