# Wave 34.31 — Adversarial Reviewer Challenge Pack (PostgreSQL 16)

**2026-11-29 · DRAFT / UNMERGED / REVIEW ONLY · PRODUCTION NO-GO.**

## Scope and immutable source

This milestone extends [Wave34.30 draft PR #65](https://github.com/danwiz/Project0-Cardealership-Maven/pull/65) exact parent `2e669c7893a86d8cac2908da99377ece1ed15ea3`. Wave34.30's successful [CI run #46317963050](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/46317963050) ran each of the two open-issue replay methods four times per JDK11/17 and reverified 450 full/151 SECURITY methods per JDK against disposable PostgreSQL16. Those are **implementer-operated positive replay tests**, not independent assurance or authorization to close issues.

Wave34.31 uses **the exact existing, unmodified source-controlled SQL DDL**:
- `docs/audit/wave34/wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql`
- `docs/audit/wave34/wave34_15_DISPOSABLE_balanced_gl.sql`

The only new executable is `ci/wave34_31_pg16_challenges.py`, which creates a randomly named throwaway `w3431_*` schema inside the dedicated `postgres:16` GitHub Actions container for **each** individual scenario, loads one original DDL file unchanged except replacing the required `__SCHEMA__` placeholder, exercises isolated SQL, then forcibly drops the entire schema. No production schema, real bank, GL, payment or third-party provider is accessed.

## Case families and expected measurable results

The suite requires **20 exact scenarios: five valid/expected-success and fifteen negative/fail-closed outcomes**, identified W3431-01..20. The negative tests make use of PostgreSQL verbose error reporting to verify actual SQLSTATE codes, not merely broad assertion errors. Every case separately queries the committed table cardinalities after success/failure.

| Cases | Source and oracles | Required |
| --- | --- | --- |
| 01, 02, 10 | W34.16 valid 3-source batch + audit; exact same-ID header replay; distinct independently valid second batch | Success; review/source/audit cardinality 1/3/1 or 2/6/2 |
| 03 | Different batch reusing maker approval UUID, direct insert | PostgreSQL `23505`, prior rows preserved |
| 04–05 | Generic `ON CONFLICT DO NOTHING` masks different-batch maker/checker UUID collisions | Explicit exact-ID readback MUST reject with **test-generated `P0001`**, prior rows preserved |
| 06 | Different batch reuses BANK reference | PostgreSQL `23505`, no extra rows |
| 07–08 | Commit without corresponding audit or with GL-net variance | Deferred commit check `23514`; all attempted rows rolled back |
| 09 | Attempted UPDATE of committed settlement review | Append-only trigger `55000`, rows unchanged |
| 11, 20 | W34.15 balanced event and separate valid second balanced event | Success; event/line counts 1/2 or 2/4 |
| 12 | Different GL event reuses provider-event ID through direct insert | PostgreSQL `23505`, no duplicate |
| 13–14 | Generic conflict skips different event reusing provider event ID or sequence number | Explicit exact-ID readback MUST reject with **test-generated `P0001`** |
| 15 | Same event ID requested again with a changed amount | Test-generated `P0001` on exact amount readback |
| 16–17 | Wrong credit amount or missing credit line at commit | Deferred balanced-event trigger `23514`; zero events/lines committed |
| 18 | Attempt to UPDATE committed GL event | Append-only trigger `55000`, no rewrite |
| 19 | Different GL reversal event reuses existing approval UUID | Test-generated `P0001` on exact event readback |

**SQLSTATE distinction:** `P0001` is intentionally raised by a **test-specific application-style exact readback guard** after a broad `ON CONFLICT DO NOTHING`. It is not a PostgreSQL built-in uniqueness error and does not prove the Java implementation independently enforces that guard. The inherited Java tests and fixture source are separately frozen and were exercised in Wave34.30; external QA/AppSec must inspect those code paths as well.

## Independent QA and AppSec reviewers' acceptance obligations

**[Issue #51](https://github.com/danwiz/Project0-Cardealership-Maven/issues/51)**: Independently reproduce simultaneous same-batch and cross-batch maker/checker UUID replay under PostgreSQL16 using reviewer-authored test transactions; verify the exact conflict target, durable batch/source/audit rows, source signature and digest ties, failure rollback and denial of phantom posting. Compare this pack's SQLSTATEs with original [failing run #42709465166](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42709465166) and the corrected code.

**[Issue #53](https://github.com/danwiz/Project0-Cardealership-Maven/issues/53)**: Independently exercise provider-event ID, sequence and approval reuse under simultaneous event submissions, tampered replay identities, deferred debit/credit rollback and deadlock-victim handling (`40P01` is a reviewer follow-up case, **NOT exercised in W34.31's SQL-only suite**). Compare with original [failing run #42714152238](https://github.com/danwiz/Project0-Cardealership-Maven/actions/runs/42714152238).

These **remain review requests, not review results**. Each reviewer must supply separately collected test source, exact Git SHA, signed attribution and independently held data/SQL logs with immutable SHA-256, a scoped decision and any corrective requirements. A green test authored and executed by the same GitHub account does not constitute a distinct organization or administrator.

## Safety and continuity

All twenty cases run in a disposable, container-identified PostgreSQL16 CI environment; script requires `CI=true`, `GITHUB_ACTIONS=true`, `W34_DISPOSABLE_ONLY=true` and exact source SHA. SQL includes only fabricated USD amounts, UUIDs and labels. Source DDL SHA-256 and each case's expected/observed SQLSTATE and durable row counts are retained in the GitHub Actions artifact.

Independent witness W3422-09 and independently operated receiver W3422-10: **NOT RUN**. External PVA-01..16, eleven assurance gates, Stage27/Phase16, twelve Wave34.19 release gates, Owner/Controller/DBA/AppSec/QA/SRE/Legal signatures: **NOT CLEARED**. [Owner-action #63](https://github.com/danwiz/Project0-Cardealership-Maven/issues/63) remains open and unassigned.

**Release NO-GO. This packet is not an independent approval, original-issue closure, production schema migration or financial permission.**
