#!/usr/bin/env python3
"""Wave34.30 immutable parent/source and JDK re-baseline evidence control."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT="098721d654a278e0a9d099de12401472f5186ff7"
FILES={
    ".github/workflows/wave34-30-reviewer-reproduction-ci.yml",
    "ci/wave34_30_gate.py",
    "ci/wave34_30_replay_roster.py",
    "docs/audit/wave34/Wave34_30_Independent_Replay_Reviewer_Packet.md",
    "docs/audit/wave34/Wave34_30_Rebaseline_Release_Gate.md",
}
FROZEN=[
    "pom.xml",
    "ci/stage28_check_surefire.py",
    "ci/wave34_29_assurance_graph.py",
    "ci/wave34_29_gate.py",
    "ci/wave34_28_dual_signature_verifier.py",
    "ci/wave34_28_gate.py",
    "ci/wave34_27_external_evidence_preflight.py",
    "ci/wave34_27_ci_gate.py",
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
SELECTORS=[
    "concurrentReplayIsIdempotentAndBankReferenceCannotBeReused",
    "concurrentReplayCommitsOnlyOneBalancedEventAndApprovalCannotBeReused",
]

def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

def head():
    sha=git("rev-parse","HEAD")
    if not re.fullmatch("[a-f0-9]{40}",sha) or sha!=os.getenv("EXPECTED_HEAD"):
        raise ValueError("source SHA must equal immutable checked-out PR head")
    return sha

def custody():
    sha=head()
    subprocess.check_call(["git","merge-base","--is-ancestor",PARENT,sha])
    change=set(filter(None,git("diff","--name-only",PARENT,sha).splitlines()))
    if change!=FILES:
        raise ValueError("five-path scope discrepancy: "+repr(change^FILES))
    for p in FILES:
        if not Path(p).is_file():raise ValueError("missing new source file "+p)
    for p in FROZEN:
        if git("rev-parse",PARENT+":"+p)!=git("rev-parse",sha+":"+p):
            raise ValueError("frozen production/historical source modified: "+p)
    for p in ("ci/wave34_30_gate.py","ci/wave34_30_replay_roster.py"):
        subprocess.check_call([sys.executable,"-m","py_compile",p])
    roster=Path("ci/wave34_30_replay_roster.py").read_text()
    for selector in SELECTORS:
        if selector not in roster:raise ValueError("review issue method selector missing")
    for p in ("docs/audit/wave34/Wave34_30_Independent_Replay_Reviewer_Packet.md",
              "docs/audit/wave34/Wave34_30_Rebaseline_Release_Gate.md"):
        source=Path(p).read_text().casefold()
        for term in ("no-go","not run","independent","issue #51","issue #53"):
            if term not in source:raise ValueError("absent disclaimer "+term+" in "+p)
    print(json.dumps({"source_head":sha,"source_custody":"PASS",
                      "new_paths":sorted(change),"frozen_source_unchanged":True,
                      "production_code_modified":False,
                      "independent_qa_reviewer_present":False,
                      "release_disposition":"NO-GO"},sort_keys=True))

def evidence(jdk,folder):
    sha=head()
    if jdk not in ("11","17"):
        raise ValueError("unsupported Java runtime")
    x=json.loads((Path(folder)/"jdk-summary.json").read_text())
    if (x.get("source_head")!=sha or x.get("jdk")!=jdk
        or x.get("targeted_iterations_passed")!=4
        or x.get("targeted_testcases_passed")!=8
        or x.get("unique_replay_issue_test_methods")!=2
        or x.get("full_methods_passed")!=450 or x.get("full_classes")!=126
        or x.get("security_methods_passed")!=151 or x.get("security_classes")!=64
        or x.get("reviewer_independent_verdict")!="NOT_RUN"
        or x.get("independent_administrative_custody")!="NOT_RUN"
        or x.get("external_provider_acceptance")!="NOT_RUN"
        or x.get("source_recheck_only") is not True
        or x.get("release_disposition")!="NO-GO"):
        raise ValueError("evidence incomplete or external authority misrepresented")
    rows=x.get("records",[])
    if len(rows)!=6 or [r["suite"] for r in rows]!=["targeted"]*4+["full","security"]:
        raise ValueError("missing regression roster reports")
    print(json.dumps({"source_head":sha,"jdk":jdk,"targeted_issue_methods_executed":8,
                      "full":450,"security":151,"independent_reviews":0,
                      "release_disposition":"NO-GO"},sort_keys=True))

if __name__=="__main__":
    try:
        cmd=sys.argv[1]
        if cmd=="static" and len(sys.argv)==2:custody()
        elif cmd=="evidence" and len(sys.argv)==4:evidence(sys.argv[2],sys.argv[3])
        else:raise ValueError("usage: static | evidence <jdk> <evidence-dir>")
    except (IndexError,KeyError,TypeError,ValueError,OSError) as ex:
        print("W34.30 RELEASE HOLD: "+str(ex),file=sys.stderr)
        sys.exit(1)
