#!/usr/bin/env python3
"""W34.27 five? six-file scope and all-NO-GO exact-head evidence checking."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT="77bb51c3a8c7c78ca3a7c86ac4f5eac0a25c6f7f"
ADDITIONS={
    ".github/workflows/wave34-27-external-assurance-intake.yml",
    "ci/wave34_27_external_evidence_preflight.py",
    "ci/wave34_27_ci_gate.py",
    "docs/audit/wave34/Wave34_27_External_Evidence_Reference.json",
    "docs/audit/wave34/Wave34_27_External_Assurance_Handoff.md",
    "docs/audit/wave34/Wave34_27_Independent_Review_Decision_Register.md",
}
FROZEN=[
    "pom.xml",
    "ci/wave34_26_mtls_boundary_lab.py",
    "ci/wave34_26_gate.py",
    "ci/wave34_25_signed_ack_lab.py",
    "ci/wave34_25_gate.py",
    "ci/wave34_24_adversarial_boundary_probe.py",
    "ci/wave34_23_boundary_lab.py",
    "src/test/java/com/revature/repository/jdbc/Wave3422PgFixture.java",
    "src/test/java/com/revature/repository/jdbc/Wave3422DeterministicPgInterleavingTest.java",
    "src/test/java/com/revature/repository/jdbc/Wave34PostgresqlSettlementBatchApprovalTest.java",
    "src/test/java/com/revature/repository/jdbc/Wave34PostgresqlBalancedGlReconciliationTest.java",
    "docs/audit/wave34/wave34_15_DISPOSABLE_balanced_gl.sql",
    "docs/audit/wave34/wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql",
    "docs/audit/wave34/wave34_19_DISPOSABLE_witness_revocation_outbox.sql",
]
GATES=["WIT-01","WIT-02","WIT-03","RCV-01","RCV-02","RCV-03","RCV-04","FIN-01","QA-51","QA-53","GOV-01"]


def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()


def exact_sha():
    h=git("rev-parse","HEAD")
    if not re.fullmatch("[0-9a-f]{40}",h) or h!=os.getenv("EXPECTED_HEAD"):
        raise ValueError("immutable head mismatch")
    return h


def static():
    h=exact_sha()
    subprocess.check_call(["git","merge-base","--is-ancestor",PARENT,h])
    changed=set(filter(None,git("diff","--name-only",PARENT,h).splitlines()))
    if changed!=ADDITIONS:
        raise ValueError("expected exactly six additive test/doc/CI paths: "+repr(changed^ADDITIONS))
    for path in ADDITIONS:
        if not Path(path).is_file():raise ValueError("missing review-only artifact "+path)
    for path in FROZEN:
        if git("rev-parse",PARENT+":"+path)!=git("rev-parse",h+":"+path):
            raise ValueError("inherited/production code changed "+path)
    for path in ("ci/wave34_27_ci_gate.py","ci/wave34_27_external_evidence_preflight.py"):
        subprocess.check_call([sys.executable,"-m","py_compile",path])
    record=json.loads(Path("docs/audit/wave34/Wave34_27_External_Evidence_Reference.json").read_text())
    if [x["gate_id"] for x in record["gates"]]!=GATES or \
       any(r["status"]!="NOT_RUN" or r["artifact"] is not None for r in record["gates"]):
        raise ValueError("reference template must remain all-NOT-RUN")
    if record["release_disposition"]!="NO-GO" or any(record["claims"].values()):
        raise ValueError("reference template has unsupported approval claim")
    docs=[
        Path("docs/audit/wave34/Wave34_27_External_Assurance_Handoff.md").read_text(),
        Path("docs/audit/wave34/Wave34_27_Independent_Review_Decision_Register.md").read_text(),
    ]
    for d in docs:
        for item in ("NO-GO","NOT RUN","independent"):
            if item.casefold() not in d.casefold():
                raise ValueError("mandatory explicit release disclaimer missing "+item)
    print(json.dumps({"source_head":h,"status":"PASS","files":sorted(changed),
                      "external_evidence_received":0,"reviewer_signoffs_received":0,
                      "independent_trust_cleared":False,"production_authorized":False,
                      "release_disposition":"NO-GO"},sort_keys=True))


def evidence():
    h=exact_sha()
    report=json.loads(Path("wave34-27-evidence/w3427-preflight-tests.json").read_text())
    if (report.get("source_head")!=h or report.get("total_cases")!=24
        or report.get("passed")!=24 or report.get("failed")!=0
        or report.get("reference_gates")!=11
        or report.get("external_submissions_received")!=0
        or report.get("independent_verifications_performed")!=0
        or report.get("real_operational_gates_cleared")!=0
        or report.get("no_real_evidence_in_ci") is not True
        or report.get("release_disposition")!="NO-GO"):
        raise ValueError("invalid preflight evidence / release scope")
    ids=["W3427-%02d"%i for i in range(1,25)]
    if [c.get("case_id") for c in report["cases"]]!=ids:
        raise ValueError("missing / extra / repeated negative scenarios")
    if any(c.get("status")!="PASS" or c.get("source_head")!=h
           or c.get("external_approval_proven") is not False for c in report["cases"]):
        raise ValueError("false independent approval assertion in CI")
    print(json.dumps({"source_head":h,"preflight_tests_passed":24,
                      "independent_verifications_performed":0,
                      "reviewer_signoffs":0,"release_disposition":"NO-GO"},sort_keys=True))


if __name__=="__main__":
    try:{"static":static,"evidence":evidence}[sys.argv[1]]()
    except (IndexError,KeyError,OSError,ValueError,AssertionError) as exc:
        print("W34.27 EXACT-HEAD RELEASE HOLD: "+str(exc),file=sys.stderr)
        sys.exit(1)
