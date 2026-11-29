#!/usr/bin/env python3
"""Wave34.29 exact-head custody and NO-GO blocker-report verification."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT="13a309c4dc1c7d5140ad78f6da800d9dbf773f10"
ADDITIONS={
    ".github/workflows/wave34-29-assurance-review.yml",
    "ci/wave34_29_assurance_graph.py",
    "ci/wave34_29_gate.py",
    "docs/audit/wave34/Wave34_29_Assurance_Dependency_Graph.json",
    "docs/audit/wave34/Wave34_29_Independent_QA_Review_Runbook.md",
}
FROZEN=[
    "pom.xml",
    "ci/wave34_28_dual_signature_verifier.py",
    "ci/wave34_28_gate.py",
    "ci/wave34_27_external_evidence_preflight.py",
    "ci/wave34_27_ci_gate.py",
    "docs/audit/wave34/Wave34_27_External_Evidence_Reference.json",
    "ci/wave34_26_mtls_boundary_lab.py",
    "ci/wave34_25_signed_ack_lab.py",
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

def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

def sha():
    h=git("rev-parse","HEAD")
    if re.fullmatch("[0-9a-f]{40}",h) is None or h!=os.getenv("EXPECTED_HEAD"):
        raise ValueError("immutable head SHA mismatch")
    return h

def static():
    h=sha()
    subprocess.check_call(["git","merge-base","--is-ancestor",PARENT,h])
    changed=set(filter(None,git("diff","--name-only",PARENT,h).splitlines()))
    if changed!=ADDITIONS:
        raise ValueError("expected exactly five additive source paths: "+repr(changed^ADDITIONS))
    for name in ADDITIONS:
        if not Path(name).is_file():raise ValueError("missing "+name)
    for frozen in FROZEN:
        if git("rev-parse",PARENT+":"+frozen)!=git("rev-parse",h+":"+frozen):
            raise ValueError("historical or production artifact changed: "+frozen)
    for name in ("ci/wave34_29_gate.py","ci/wave34_29_assurance_graph.py"):
        subprocess.check_call([sys.executable,"-m","py_compile",name])
    from wave34_29_assurance_graph import read_graph,readiness
    r=readiness(read_graph())
    if (r["gate_count"]!=11 or r["gate_status_not_run"]!=11 or r["assigned_gate_owners"]!=0
          or r["assigned_reviewers"]!=0 or r["verified_independent_assurance_gates"]!=0
          or r["release_status"]!="BLOCKED" or r["release_disposition"]!="NO-GO"):
        raise ValueError("snapshot misstates external gate completion")
    report=Path("docs/audit/wave34/Wave34_29_Independent_QA_Review_Runbook.md").read_text().casefold()
    for label in ("no-go","not run","issue #51","issue #53","independent","not an approval"):
        if label not in report:raise ValueError("reviewer runbook missing disclaimer: "+label)
    print(json.dumps({"source_head":h,"status":"PASS","changed_files":sorted(changed),
                      "assurance_gates_not_run":11,"external_proofs_verified":0,
                      "reviewer_signoffs":0,"protected_master_modified":False,
                      "release_disposition":"NO-GO"},sort_keys=True))

def evidence():
    h=sha()
    x=json.loads(Path("wave34-29-evidence/w3429-graph-tests.json").read_text())
    report=json.loads(Path("wave34-29-evidence/w3429-readiness-report.json").read_text())
    if (x.get("source_head")!=h or x.get("case_count")!=27 or x.get("passed")!=27
        or x.get("failed")!=0 or x.get("external_evidence_obtained")!=0
        or x.get("independent_reviewers_assigned")!=0
        or x.get("human_approval_signatures")!=0
        or x.get("real_release_gates_cleared")!=0
        or x.get("release_disposition")!="NO-GO"):
        raise ValueError("incorrect graph negative test manifest or release status")
    if [y.get("case_id") for y in x.get("cases",[])]!=["W3429-%02d"%i for i in range(1,28)]:
        raise ValueError("missing / duplicate graph negative scenario")
    if any(y.get("source_head")!=h or y.get("status")!="PASS"
           or y.get("independent_review_performed") is not False
           or y.get("production_authorized") is not False for y in x["cases"]):
        raise ValueError("unjustified positive external claim")
    if (report.get("source_head")!=h or report.get("gate_count")!=11
        or report.get("gate_status_not_run")!=11 or report.get("release_status")!="BLOCKED"
        or report.get("release_disposition")!="NO-GO"
        or report.get("snapshot_not_live_external_check") is not True
        or report.get("first_owner_assignment_candidates")!=["WIT-01","RCV-01","QA-51","QA-53"]
        or report.get("verified_independent_assurance_gates")!=0
        or report.get("human_approvals")!=0):
        raise ValueError("readiness report contradicts unverified owner state")
    print(json.dumps({"source_head":h,"graph_tests_passed":27,
                      "external_gate_count":11,"independent_proofs_verified":0,
                      "release_disposition":"NO-GO"},sort_keys=True))

if __name__=="__main__":
    try:{"static":static,"evidence":evidence}[sys.argv[1]]()
    except (IndexError,KeyError,OSError,TypeError,ValueError) as exc:
        print("W34.29 RELEASE HOLD: "+str(exc),file=sys.stderr)
        sys.exit(1)
