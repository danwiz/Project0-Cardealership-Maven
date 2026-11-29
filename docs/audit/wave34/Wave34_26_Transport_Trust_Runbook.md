# Wave 34.26 — Test-only mTLS Transport and Signed Receiver ACK

**2026-11-29 | DRAFT / REVIEW ONLY / NO-GO.**

Based on Wave34.25 draft PR #59 at immutable SHA `07f2cf0516c4d24f6b202b8a5c20d1b2a241e41a`. Its separate-process signed receiver ACK prototype passed 14/14 synthetic test cases in Actions #46275716534. This wave extends that **unchanged** Python prototype into a local mutual-TLS test boundary, with newly added CI-only code. No production application code, schema v5, payment logic, historical Java/SQL fixtures, or protected master changes.

## Architecture and threat boundary

A test orchestrator creates a disposable CA, an OpenSSL-signed server certificate for 127.0.0.1/localhost, a client certificate for `W3426-TEST-PRIMARY`, an alternate **same CA** unauthorized client certificate, and a different CA with a rogue client certificate. It also creates a separate sender-signing key, receiver-signing key and SQLite receiver inbox. A child Python HTTPS server, using the **frozen** Wave34.25 receiver implementation, requires `ssl.CERT_REQUIRED`, test-CA verification, a minimum TLS version of 1.2 and a checked client common-name role. Only the test-specific client role accesses the service; signed application-layer delivery requests and signed ACKs are still required.

**Shared administrator:** the same CI runner owns ALL CA private keys, application signing keys, OS processes and SQLite databases. Even with successful mTLS handshakes, a privileged runner can forge certificates, access signers, change effect rows or manipulate trust. **This is NOT actual independent administration.** The test client's CN allowlist is a narrow lab control; it is not production-grade authorization, SPIFFE/SPIRE identity attestation, independent identity-provider policy, certificate-revocation enforcement or zero-trust workload authorization. CA self-signature trust is only local to the disposable test.

The signed ACK covers message identity, request digest, effect digest, local receiver key identifier and receipt sequence, with a stored, test-local `recorded_at` **created before commit**. It is not a certified commit timestamp or evidence of a real bank/ledger posting. Network delivery is at-least-once by replay; duplicate effects are suppressed only under the disposable SQLite inbox/transaction assumptions. mTLS + signature tests are two different verification layers and neither replaces external financial authorization.

## Exact synthetic test oracles

| ID | Controlled observation |
| --- | --- |
| W3426-01 | TLS client without certificate denied |
| W3426-02 | Client signed by untrusted rogue CA denied |
| W3426-03 | Client with valid CA chain but unauthorized role denied (HTTP 403) |
| W3426-04 | Client rejecting untrusted server CA before request |
| W3426-05 | Valid client certificate + signed application request causes one receiver effect and returns valid signed ACK |
| W3426-06 | Valid TLS identity but invalid application request signature denied HTTP 401 |
| W3426-07 | Mutated signed request payload denied HTTP 401 |
| W3426-08 | Legacy hash-only ACK for a message never received still denied, leaving claimed state |
| W3426-09 | Exact redelivery retains identical signed ACK and one effect |
| W3426-10 | Same message ID, changed amount rejected HTTP 409 |
| W3426-11 | Crash-after-commit-before-ACK test redelivery preserves receiver effect and permits successor leased ACK |
| W3426-12 | Changed signed ACK digest rejected |
| W3426-13 | Pinned test receiver signature allows a single valid outbox acknowledgment |
| W3426-14 | Receiver process restart preserves signed ACK and effect |

A green Actions result means **only** these fourteen test-case oracles and five-path frozen-source checks passed. It is not an independent penetration test, production security certification, or approval for merge or deployment.

## Explicitly unexecuted external gates

**W3422-09 — independently administered witness / non-exportable HSM or KMS / immutable anchoring: NOT RUN / BLOCKED.** Requires actual independent identities, real key lifecycle, separate administrative ownership and third-party verifiable evidence.

**W3422-10 — independently operated receiver, production-grade mTLS, signed real effect ACK, real provider/bank/GL reconciliation: NOT RUN / BLOCKED.** Local disposable mTLS does not establish outside operator custody, actual signed provider traffic, external effect persistence or financial authority.

Independent QA/AppSec verdicts on open issues #51 and #53 remain pending. The inherited 450/full and 151/SECURITY per JDK PG16 suites are **source-frozen historical evidence and not rerun by this Python-only workflow**. All earlier Stage27, Phase16, 12 Wave34.19 gates and PVA-01..16 remain unapproved.

**No provider credentials, real bank/GL effects, payments, schema promotion, external resource provisioning or production merges. RELEASE NO-GO.**
