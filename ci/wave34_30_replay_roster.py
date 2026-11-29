#!/usr/bin/env python3
"""W34.30 exact-head JUnit XML receipts for reproducible *synthetic* QA review.

Does NOT prove independent QA, real financial effects, or production readiness.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

EXPECTED = {
    "targeted": {
        ("com.revature.repository.jdbc.Wave34PostgresqlSettlementBatchApprovalTest",
         "concurrentReplayIsIdempotentAndBankReferenceCannotBeReused"),
        ("com.revature.repository.jdbc.Wave34PostgresqlBalancedGlReconciliationTest",
         "concurrentReplayCommitsOnlyOneBalancedEventAndApprovalCannotBeReused"),
    },
    "full": None,
    "security": None,
}
COUNTS = {"targeted": (2, 2), "full": (450,126), "security": (151,64)}
MODES = ("targeted","full","security")
NO_GO = "NO-GO"

def fail(message):
    raise ValueError("W34.30 REVIEW HOLD: "+message)

def sha():
    env=os.environ.get("EXPECTED_HEAD","")
    head=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    if not re.fullmatch("[a-f0-9]{40}",env) or env!=head:
        fail("immutable head does not match checked-out source")
    if os.environ.get("CI")!="true" or os.environ.get("W34_DISPOSABLE_ONLY")!="true":
        fail("only disposable CI acceptance is permitted")
    return head

def read(path):
    try:return json.loads(Path(path).read_text())
    except (ValueError,OSError) as exc:fail("invalid evidence JSON: "+str(exc))

def inspect(mode,jdk,iteration,xml_dir,dest):
    head=sha()
    if mode not in MODES or jdk not in ("11","17"):
        fail("unsupported suite/JDK")
    if mode=="targeted":
        if not re.fullmatch(r"[1-4]",str(iteration)):
            fail("targeted iteration must be 1..4")
        n=int(iteration)
    else:
        if iteration!="1":
            fail("full and security each have one run")
        n=1
    directory=Path(xml_dir)
    xmls=sorted(directory.glob("TEST-*.xml"))
    if not xmls:
        fail("Surefire XML reports are absent")
    methods=set()
    by_file=[]
    for file in xmls:
        data=file.read_bytes()
        if len(data)>10_000_000:
            fail("unexpectedly large Surefire report")
        by_file.append({"name":file.name,"sha256":hashlib.sha256(data).hexdigest()})
        try:root=ET.fromstring(data)
        except ET.ParseError as e:fail("malformed Surefire XML "+str(e))
        for testcase in root.iter("testcase"):
            klass=testcase.attrib.get("classname","")
            name=testcase.attrib.get("name","")
            if not klass or not name:
                fail("unnamed test case in "+file.name)
            key=(klass,name)
            if key in methods:
                fail("duplicate testcase "+str(key))
            methods.add(key)
            if any(e.tag in ("failure","error","skipped") for e in testcase):
                fail("test was failed/errored/skipped "+str(key))
    n_methods,n_classes=COUNTS[mode]
    if len(methods)!=n_methods or len({k for k,n in methods})!=n_classes:
        fail("incorrect method/class roster for "+mode+": "+str(len(methods)))
    if EXPECTED[mode] is not None and methods!=EXPECTED[mode]:
        fail("two issue-specific named methods not reproduced")
    row={
        "source_head":head,
        "jdk":jdk,
        "suite":mode,
        "iteration":n,
        "method_count":len(methods),
        "class_count":len({c for c,_ in methods}),
        "method_roster":[{"class":c,"method":m} for c,m in sorted(methods)],
        "xml_reports":by_file,
        "xml_report_count":len(by_file),
        "status":"PASS_TEST_XML_ONLY",
        "actual_independent_review_performed":False,
        "external_financial_provider_tested":False,
        "release_disposition":NO_GO,
    }
    output=Path(dest)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(row,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"source_head":head,"jdk":jdk,"suite":mode,
                      "iteration":n,"passed_methods":n_methods,
                      "release_disposition":NO_GO},sort_keys=True))

def summary(jdk,root):
    h=sha()
    if jdk not in ("11","17"):fail("unexpected JDK")
    d=Path(root)
    expected=[("targeted",i,"targeted-%02d.json"%i) for i in range(1,5)]
    expected.extend([("full",1,"full.json"),("security",1,"security.json")])
    rows=[]
    for mode,iteration,filename in expected:
        x=read(d/filename)
        if (x.get("source_head")!=h or x.get("jdk")!=jdk
            or x.get("suite")!=mode or x.get("iteration")!=iteration
            or x.get("status")!="PASS_TEST_XML_ONLY"
            or x.get("release_disposition")!=NO_GO
            or x.get("actual_independent_review_performed") is not False
            or x.get("external_financial_provider_tested") is not False):
            fail("scope/identity mismatch in "+filename)
        count,classes=COUNTS[mode]
        roster=x.get("method_roster",[])
        if x.get("method_count")!=count or x.get("class_count")!=classes or len(roster)!=count:
            fail("roster count mismatch "+filename)
        keys=[(v.get("class"),v.get("method")) for v in roster]
        if len(set(keys))!=len(keys):
            fail("duplicate roster identities "+filename)
        if EXPECTED[mode] is not None and set(keys)!=EXPECTED[mode]:
            fail("issue method identities changed "+filename)
        for xml in x.get("xml_reports",[]):
            if not re.fullmatch("[0-9a-f]{64}",xml.get("sha256","")):
                fail("missing XML provenance digest "+filename)
        rows.append({"suite":mode,"iteration":iteration,"passed_methods":count,
                     "class_count":classes,"file":filename})
    out={
        "source_head":h,"jdk":jdk,"targeted_iterations_passed":4,
        "targeted_testcases_passed":8,
        "unique_replay_issue_test_methods":2,
        "full_methods_passed":450,"full_classes":126,
        "security_methods_passed":151,"security_classes":64,
        "records":rows,
        "reviewer_independent_verdict":"NOT_RUN",
        "independent_administrative_custody":"NOT_RUN",
        "external_provider_acceptance":"NOT_RUN",
        "source_recheck_only":True,
        "release_disposition":NO_GO,
    }
    (d/"jdk-summary.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print(json.dumps(out,sort_keys=True))

if __name__=="__main__":
    try:
        cmd=sys.argv[1]
        if cmd=="capture" and len(sys.argv)==7:
            inspect(sys.argv[2],sys.argv[3],sys.argv[4],sys.argv[5],sys.argv[6])
        elif cmd=="summary" and len(sys.argv)==4:
            summary(sys.argv[2],sys.argv[3])
        else:fail("usage: capture <targeted|full|security> <jdk> <iteration> <xml-dir> <output> | summary <jdk> <evidence-dir>")
    except (ValueError,OSError,IndexError,KeyError) as exc:
        print("W34.30 NO-GO: "+str(exc),file=sys.stderr)
        sys.exit(1)
