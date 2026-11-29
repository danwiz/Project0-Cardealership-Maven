# Wave 34.28 — Offline Dual-Signature Evidence Integrity Contract

**2026-11-29 | REVIEW ONLY | DRAFT | PRODUCTION NO-GO.**

## Engineering objective and trust boundary

[Wave34.27 PR #61](https://github.com/danwiz/Project0-Cardealership-Maven/pull/61) accepted 24/24 synthetic *metadata-only* evidence-intake checks at immutable source `42634bec08c88595d3d61073b9c9da5d310e21d4`. Its parser did **not** inspect artifact bytes or cryptographically verify operator/reviewer signatures. Wave34.28 adds an offline verifier for those technical checks without purporting to appoint an independent organization, provision a key, or receive a real attestation.

`ci/wave34_28_dual_signature_verifier.py` accepts original artifact bytes, exactly signed operator JSON, signed reviewer JSON and two **separately obtained pinned public keys/fingerprints**. It compares actual artifact SHA-256, verifies both detached OpenSSL ECDSA P-256/SHA-256 signatures against the exact signed bytes, and binds the reviewer's signed statement to the exact operator-statement SHA-256, matching gate, reviewed source commit and evidence SHA-256. It rejects obvious same-domain/self-review declarations.

**This is NOT an approval.** A valid signature does not establish whether the issuer truly belongs to a separate legal/administrative entity, whether the public keys were obtained through a valid root of trust, whether the signer has an HSM/KMS, or whether a claimed real-world effect occurred. No human identity or security authorization is authenticated by the script. Actual independent custody, finance and release gates remain **NOT RUN**.

## External artifact packaging

Each independently assembled gate evidence bundle contains:

- `evidence.bin` or another single safe basename: original bytes (not a placeholder digest or URL).
- `operator.json` and detached binary `operator.sig`, signed by the appointed external operator over the *exact operator.json bytes*.
- `reviewer.json` and detached binary `reviewer.sig`, signed by the appointed reviewer over the *exact reviewer.json bytes*.
- Public keys are **not trusted merely because they accompany the package**. Trusted copies and SHA-256 fingerprints are acquired through an independent, verified channel, outside the bundle.

Both statement schemas use `W3428-DUAL-ATTESTATION-v1` and frozen `source_commit = 42634bec08c88595d3d61073b9c9da5d310e21d4`.

Operator statement exact fields: `schema`, `gate_id`, `source_commit`, `artifact_file`, `artifact_sha256`, `operator_id`, `operator_domain`, `operator_key_id`, `collected_at`, `nonce`.

Reviewer statement exact fields: `schema`, `gate_id`, `source_commit`, `operator_statement_sha256`, `artifact_sha256`, `operator_id`, `operator_domain`, `reviewer_id`, `reviewer_domain`, `reviewer_key_id`, `reviewed_at`, `scope_verdict`.

Permitted gate IDs: WIT-01/02/03, RCV-01/02/03/04, FIN-01, QA-51, QA-53, GOV-01. Scoped reviewer verdict may only be `EVIDENCE_INTEGRITY_REVIEWED` or `CHANGES_REQUESTED`; **neither is a production approval**. Timestamps must have an explicit UTC offset.

## Offline verification command

Only after an authorized independent auditor obtains the keys and fingerprints out-of-band:

```bash
python3 ci/wave34_28_dual_signature_verifier.py \
  --bundle /external-custody/WIT-01 \
  --operator-key /externally-verified/witness.pub.pem \
  --operator-key-sha256 <64-hex-offline-verified-public-key-hash> \
  --operator-key-id WITNESS-AUTHORIZED-KEY \
  --reviewer-key /externally-verified/reviewer.pub.pem \
  --reviewer-key-sha256 <64-hex-offline-verified-public-key-hash> \
  --reviewer-key-id INDEPENDENT-REVIEWER-KEY \
  --primary-domain primary.example
```

This command has **no network calls** and never requests private keys. Successful output is `OFFLINE_BYTE_INTEGRITY_AND_DUAL_SIGNATURE_ONLY`, not `GO` or `APPROVED`. It explicitly retains `operator_admin_independence_verified=false`, `reviewer_authority_verified=false`, `external_real_business_effect_verified=false`, `operational_gate_cleared=false`, and `release_disposition=NO-GO`.

## Synthetic acceptance and falsifiable negative tests

The CI workflow creates temporary disposable **mock** operator/reviewer keys under one CI administrator and exercises 27 checks: correct dual signatures, changed evidence bytes, altered statements, forged signatures, altered/mismatched public-key pins, wrong source SHA/gate, path traversal, symlink private-file redirection, changed actor/key identities, declared primary-domain overlap or self-review, forbidden production verdict, non-offset timestamps, duplicate JSON fields and source/statement/effect hash mismatches.

A passing mock signature test proves the verifier's local function, **not** an independent reviewer signature. The CI generates no actual remote KMS evidence, receives zero real external submissions and cannot independently verify roles or business effects.

## Outstanding real-world gates and security stops

W3422-09 (externally administered witness signer, non-exportable key, immutable/WORM anchoring and revocation-at-decision) and W3422-10 (independently operated receiver, signed actual durable effect and provider reconciliation) remain **NOT RUN / BLOCKED**. No verified independent QA/AppSec decisions exist for open issues #51 and #53. Stage27, Phase16, the 12 Wave34.19 gates, provider PVA-01..16 and Controller/Owner/AppSec/QA/DBA/SRE/Legal signoffs remain incomplete.

Never publish private keys, KMS credentials, real banking data, bearer tokens, PII, sensitive customer evidence or production credentials in GitHub. No external credentials or trust roots were provisioned in this milestone. Protected master and production Java/SQL are unchanged.

**Release NO-GO. This is cryptographic verification tooling, NOT independent assurance acceptance.**