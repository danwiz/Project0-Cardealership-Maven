#!/usr/bin/env python3
"""W34.31 source-fenced PG16 failure/rollback challenge gate (REVIEW ONLY)."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT="2e669c7893a86d8cac2908da99377ece1ed15ea3"
FILES={
  "ci/wave34_31_pg16_challenges.py",
  "ci/wave34_31_gate.py",
  ".github/workflows/wave34-31-pg16-adversarial-challenges.yml",
  "docs/audit/wave34/Wave34_31_Reviewer_Challenge_Rubric.md",
  "docs/audit/wave34/Wave34_31_Adversarial_Test_Gate_Register.md",
}
FROZEN=[
    "pom.xml",
    "ci/stage28_check_surefire.py",
    "ci/wave34_30_replay_roster.py",
    "ci/wave34_30_gate.py",
    "ci/wave34_29_assurance_graph.py",
    "ci/wave34_29_gate.py",
    "ci/wave34_28_dual_signature_verifier.py",
    "ci/wave34_28_gate.py",
    "ci/wave34_27_external_evidence_preflight.py",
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
]
CASES=["W3431-%02d"%i for i in range(1,21)]
SUCCESS=7
EXPECTED_ERRORS={"23505","23514","55000","P0001"}

def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

def head():
    h=git("rev-parse","HEAD")
    if re.fullmatch("[a-f0-9]{40}",h) is None or h!=os.getenv("EXPECTED_HEAD"):
        raise ValueError("immutable PR commit not checked out")
    return h

def static():
    h=head()
    subprocess.check_call(["git","merge-base","--is-ancestor",PARENT,h])
    changed=set(filter(None,git("diff","--name-only",PARENT,h).splitlines()))
    if changed!=FILES:
        raise ValueError("unexpected test-only source diff: "+repr(changed^FILES))
    for path in FILES:
        if not Path(path).is_file():raise ValueError("missing "+path)
    for path in FROZEN:
        if git("rev-parse",PARENT+":"+path)!=git("rev-parse",h+":"+path):
            raise ValueError("frozen Java/SQL/previous fixture changed: "+path)
    for path in ("ci/wave34_31_pg16_challenges.py","ci/wave34_31_gate.py"):
        subprocess.check_call([sys.executable,"-m","py_compile",path])
    docs=[
        Path("docs/audit/wave34/Wave34_31_Reviewer_Challenge_Rubric.md").read_text().lower(),
        Path("docs/audit/wave34/Wave34_31_Adversarial_Test_Gate_Register.md").read_text().lower(),
    ]
    for doc in docs:
        for marker in ("no-go","not run","independent","issue #51","issue #53"):
            if marker not in doc:raise ValueError("release disclaimer missing: "+marker)
    code=Path("ci/wave34_31_pg16_challenges.py").read_text()
    for source in ("wave34_15_DISPOSABLE_balanced_gl.sql",
                   "wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql",
                   "SHOW server_version_num",
                   "DROP SCHEMA IF EXISTS",
                   "VERBOSITY=verbose"):
        if source not in code:raise ValueError("challenge harness missing invariant "+source)
    print(json.dumps({"source_head":h,"custody":"PASS","changed_paths":sorted(changed),
                      "production_java_or_sql_changed":False,
                      "independent_reviewers_approved":0,"release_disposition":"NO-GO"},sort_keys=True))

def evidence():
    h=head()
    p=Path("wave34-31-evidence/w3431-pg16-challenges.json")
    x=json.loads(p.read_text())
    if x.get("source_head")!=h or x.get("schema")!="W3431-PG16-ADVERSARIAL-CHALLENGE-v1":
        raise ValueError("wrong head or unknown evidence schema")
    if (x.get("count")!=20 or x.get("passed")!=20 or x.get("failed")!=0
        or x.get("postgres_version_major")!=16
        or x.get("disposable_service_only") is not True
        or x.get("actual_reviewers_assigned")!=0
        or x.get("independent_review_signatures")!=0
        or x.get("external_witness_or_receiver_verified") is not False
        or x.get("production_authorized") is not False
        or x.get("release_disposition")!="NO-GO"):
        raise ValueError("incomplete or falsely authoritative challenge manifest")
    details=x.get("cases",[])
    if [r.get("case_id") for r in details]!=CASES:
        raise ValueError("missing/repeated challenge IDs")
    n_success=0;n_negative=0
    for result in details:
        if (result.get("status")!="PASS" or result.get("source_head")!=h
            or result.get("independent_reviewer_approved") is not False
            or result.get("real_money_or_provider_tested") is not False):
            raise ValueError("case failed or claims external approval")
        expected=result.get("expected_sqlstate")
        if expected!=result.get("observed_sqlstate"):
            raise ValueError("SQLSTATE mismatch")
        if expected=="SUCCESS":n_success+=1
        elif expected in EXPECTED_ERRORS:n_negative+=1
        else:raise ValueError("unsupported error oracle: "+str(expected))
        counts=result.get("durable_row_counts")
        if not isinstance(counts,list) or len(counts) not in (2,3) or any(type(c) is not int or c<0 for c in counts):
            raise ValueError("invalid durable state evidence")
    if n_success!=4 or n_negative!=16:
        raise ValueError("expected four successful SQL scenarios and 16 rejected adversarial cases")
    ddl=x.get("exact_original_ddl",[])
    if len(ddl)!=2 or any(not isinstance(v.get("sha256"),str)
                         or re.fullmatch("[a-f0-9]{64}",v["sha256"]) is None
                         or not Path(v.get("path","")).is_file()
                         or __import__("hashlib").sha256(Path(v["path"]).read_bytes()).hexdigest()!=v["sha256"]
                         for v in ddl):
        raise ValueError("original DDL SHA-256 provenance mismatch")
    print(json.dumps({"source_head":h,"passed":20,"positive_cases":n_success,
                      "negative_cases":n_negative,"independent_assurance":0,
                      "release_disposition":"NO-GO"},sort_keys=True))

if __name__=="__main__":
    try:
        {"static":static,"evidence":evidence}[sys.argv[1]]()
    except (OSError,IndexError,KeyError,ValueError,TypeError) as e:
        print("W34.31 REVIEW HOLD: "+str(e),file=sys.stderr)
        sys.exit(1)
