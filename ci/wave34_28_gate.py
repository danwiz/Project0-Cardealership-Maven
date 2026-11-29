#!/usr/bin/env python3
"""W34.28 exact-head five-file audit gate; synthetic integrity only, NO-GO."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT="42634bec08c88595d3d61073b9c9da5d310e21d4"
FILES={
    "ci/wave34_28_dual_signature_verifier.py",
    "ci/wave34_28_gate.py",
    ".github/workflows/wave34-28-dual-signature-evidence.yml",
    "docs/audit/wave34/Wave34_28_Signed_Evidence_Offline_Contract.md",
    "docs/audit/wave34/Wave34_28_Independent_Operator_Action_Register.md",
}
FROZEN=[
    "pom.xml",
    "ci/wave34_27_external_evidence_preflight.py",
    "ci/wave34_27_ci_gate.py",
    "docs/audit/wave34/Wave34_27_External_Evidence_Reference.json",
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

def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

def head():
    h=git("rev-parse","HEAD")
    if re.fullmatch("[0-9a-f]{40}",h) is None or h!=os.environ.get("EXPECTED_HEAD"):
        raise ValueError("source SHA must equal immutable PR head")
    return h

def static():
    h=head()
    subprocess.check_call(["git","merge-base","--is-ancestor",PARENT,h])
    changed=set(filter(None,git("diff","--name-only",PARENT,h).splitlines()))
    if changed!=FILES:raise ValueError("five-file scope mismatch: "+repr(changed^FILES))
    for p in FILES:
        if not Path(p).is_file():raise ValueError("missing "+p)
    for p in FROZEN:
        if git("rev-parse",PARENT+":"+p)!=git("rev-parse",h+":"+p):
            raise ValueError("frozen production/historical source changed: "+p)
    for p in ("ci/wave34_28_gate.py","ci/wave34_28_dual_signature_verifier.py"):
        subprocess.check_call([sys.executable,"-m","py_compile",p])
    for p in ("docs/audit/wave34/Wave34_28_Signed_Evidence_Offline_Contract.md",
              "docs/audit/wave34/Wave34_28_Independent_Operator_Action_Register.md"):
        content=Path(p).read_text().lower()
        for marker in ("no-go","not run","independent","not an approval"):
            if marker not in content:raise ValueError("missing caveat "+marker+" in "+p)
    print(json.dumps({"source_head":h,"source_custody":"PASS","changed_files":sorted(changed),
                      "independent_operator_verified":False,"external_evidence_collected":False,
                      "production_code_modified":False,"release_disposition":"NO-GO"},sort_keys=True))

def evidence():
    h=head()
    x=json.loads(Path("wave34-28-evidence/w3428-selftest.json").read_text())
    if (x.get("source_head")!=h or x.get("total")!=27 or x.get("passed")!=27 or
        x.get("failed")!=0 or x.get("actual_external_bundles_received")!=0 or
        x.get("real_independent_keys_verified")!=0 or x.get("operational_gates_cleared")!=0 or
        x.get("synthetic_mock_keys_only") is not True or
        x.get("independent_review_signature_verified") is not False or
        x.get("release_disposition")!="NO-GO"):
        raise ValueError("invalid exact-head synthetic evidence/release status")
    cases=x.get("cases",[])
    if [c.get("case_id") for c in cases]!=["W3428-%02d"%i for i in range(1,28)]:
        raise ValueError("expected 27 exact ordered cases")
    if any(c.get("source_head")!=h or c.get("status")!="PASS" or
           c.get("independent_operator_approved") is not False or
           c.get("production_authorized") is not False for c in cases):
        raise ValueError("case asserts false independent acceptance")
    print(json.dumps({"source_head":h,"synthetic_crypto_test_cases_passed":27,
                      "actual_independent_proofs_verified":0,"release_disposition":"NO-GO"},sort_keys=True))

if __name__=="__main__":
    try:{"static":static,"evidence":evidence}[sys.argv[1]]()
    except (IndexError,OSError,ValueError,KeyError,AssertionError) as err:
        print("W34.28 RELEASE HOLD: "+str(err),file=sys.stderr)
        sys.exit(1)
