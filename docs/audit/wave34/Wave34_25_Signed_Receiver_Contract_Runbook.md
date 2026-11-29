# Wave 34.25 — Authenticated Delivery and Receiver-Signed ACK Contract

**29 November 2026 · DRAFT / REVIEW ONLY / NO-GO.** This is a synthetic protocol rehearsal, not deployment, independent custody, finance authorization or release approval.

**Parent:** Wave34.24 [draft PR #58](https://github.com/danwiz/Project0-Cardealership-Maven/pull/58) head \`522b4cbbbe59fc25d30dc9a4b2e935505edcb230\`. It found a decisive simulated flaw: the old primary outbox accepted a freely computable SHA-256 receipt for a message never delivered to its receiver. In this wave the new demonstration outbox offers **only a receiver-signature-checked ACK transition**; the frozen W34.23 lab and its vulnerable test-only ACK are preserved as negative-control evidence. Neither is production application logic.

## Protocol contract — disposable process boundary

The test harness uses a Python parent/outbox and separate Python receiver process connected by **loopback HTTP without mTLS**. Sender and receiver generate ephemeral **ECDSA P-256 / SHA-256** private keys via OpenSSL; their public keys are locally pinned. The primary operator/test runner still controls *both* private-key directories and all data stores. **This is NOT independent administration**, HSM/KMS, mTLS, trusted witness custody or external provider evidence.

- **Signed delivery request:** domain \`W3425_SIGNED_RECEIVER_V1:REQUEST\` and canonical JSON over \`message_id\`, \`claim_digest\`, \`effect_minor\`, \`sender_key_id\`, \`request_nonce\`. Receiver verifies the pinned sender public key before any SQLite business effect. No client-authenticated TLS channel exists.
- **Effect:** receiver runs \`BEGIN IMMEDIATE\` and creates exactly one synthetic effect record plus matching durable inbox row under message-ID uniqueness. A changed identical ID is rejected 409. Exact replay returns the same stored receipt.
- **Signed ACK:** receiver signs domain \`W3425_SIGNED_RECEIVER_V1:ACK\` with \`message_id\`, \`request_digest\`, \`effect_digest\`, \`receiver_key_id\`, local \`receipt_sequence\` (constant 1 per distinct message in this fixture), and \`recorded_at\` (observation timestamp created *before* the transaction commit, not an independently attested commit timestamp). ACK and effect are stored atomically in the same receiver SQLite transaction. The primary verifies the signature against a pinned test public key, matching request/effect digests and declared key policy before advancing its leased outbox.
- **Crash recovery:** a test-specific header deliberately drops the HTTP response *after* committing inbox/effect. Retried signed request returns the stored signed ACK. Lease fencing rejects an obsolete worker.
- **Trust policy:** a locally configured key ID revocation list blocks ACK even if the ECDSA signature mathematically verifies. This is not an external revocation authority. No global certificate rotation, time validity checks or KMS/HSM audit trail is present.
- **Threat model limitation:** the local test runner can read either private key and edit receiver SQLite/WAL directly. Therefore a compromised primary administrator under this shared UID can still counterfeit signed ACK evidence. Signed messages alone do not establish operator independence.

## Acceptance test cases (synthetic, test-only)

| Case | Exact oracle |
| --- | --- |
| W3425-01 | Missing/invalid sender signature returns HTTP 401 |
| W3425-02 | Initial authenticated delivery returns verifiable receiver-signed ACK |
| W3425-03 | Previously exploitable forged hash-only ACK for never-delivered message is **rejected**, outbox stays CLAIMED |
| W3425-04 | Changed signed ACK effect digest fails signature check |
| W3425-05 | ACK signed by unpinned attacker key is rejected |
| W3425-06 | Exact redelivery returns identical stored signed ACK with one effect |
| W3425-07 | Different amount under same message ID returns HTTP 409 |
| W3425-08 | Mutated delivery payload with reused signature returns HTTP 401 |
| W3425-09 | Simulated precommit outage has no effect; valid retry succeeds |
| W3425-10 | Receiver commits and ACK is lost; successor recovers persisted signed receipt and acknowledges |
| W3425-11 | Stale worker generation cannot acknowledge, current worker can |
| W3425-12 | Receiver process restart retains inbox, effect and original signed ACK |
| W3425-13 | Revoked test key ID cannot clear ACK, despite mathematically valid signature |
| W3425-14 | Correct signed ACK closes outbox once; subsequent ACK replay cannot advance state |

**Success means only fourteen verifiable synthetic protocol assertions and accurate source-bound evidence.** It is not independent endorsement, cryptographic proof of a *real* provider business effect, exactly-once network delivery, or finance approval.

## Release-gate delta and continuing restrictions

- W34.24 modeled hash-only ACK weakness: **mitigated in the new disposable W34.25 prototype path**, but the old fixture and real system are unchanged. This is not a production bug fix.
- **W3422-09 independently operated witness with distinct custody, HSM/KMS, immutable anchor, independent revocation-at-decision: NOT RUN / BLOCKED.**
- **W3422-10 independently controlled, TLS/mTLS-authenticated receiver with real durable business effect, independent signed ACK and provider reconciliation: NOT RUN / BLOCKED.**
- Independent QA and AppSec review of synthetic issues #51 and #53: not signed or closed by this wave.
- Inherited Java11/17 PostgreSQL16 450-method full and 151-method SECURITY rosters from Wave34.23 remain source-frozen, **not rerun by this separate Python-only workflow**. This wave adds no production Java, SQL schema, platform configuration, payment integration or protected-branch commits.
- No actual provider PVA-01..16, external signer/operator, trusted IdP, non-exportable keys, independently signed settlement, production HA/RTO/RPO or Owner/Controller/DBA/QA/AppSec/SRE/Legal approvals. Stage27, Phase16 and the 12 Wave34.19 production gates remain unresolved.

**Do not merge, deploy, connect payment credentials, close issues or authorize production from green CI. RELEASE NO-GO.**
