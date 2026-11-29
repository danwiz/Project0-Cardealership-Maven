#!/usr/bin/env python3
"""Wave34.29: deterministic external assurance blocker DAG, not release approval.

This program validates an explicitly unverified snapshot. It MUST NOT infer
human assignment, external verification, or production authority from CI.
"""
import copy
from datetime import date
import json
import os
from pathlib import Path
import re
import sys

PARENT="13a309c4dc1c7d5140ad78f6da800d9dbf773f10"
SCHEMA="W3429-ASSURANCE-DEPENDENCY-SNAPSHOT-v1"
REPO="danwiz/Project0-Cardealership-Maven"
FILE=Path("docs/audit/wave34/Wave34_29_Assurance_Dependency_Graph.json")
ROOT_URL="https://github.com/danwiz/Project0-Cardealership-Maven/issues/"
DEPS={
    "WIT-01":[],
    "WIT-02":["WIT-01"],
    "WIT-03":["WIT-01","WIT-02"],
    "RCV-01":[],
    "RCV-02":["RCV-01","WIT-02"],
    "RCV-03":["RCV-01","RCV-02"],
    "RCV-04":["RCV-02","RCV-03"],
    "FIN-01":["WIT-03","RCV-02","RCV-04"],
    "QA-51":[],
    "QA-53":[],
    "GOV-01":["WIT-01","WIT-02","WIT-03","RCV-01","RCV-02",
              "RCV-03","RCV-04","FIN-01","QA-51","QA-53"],
}
TOP={"schema","source_repository","baseline_commit","as_of_date","scope","gates","release","release_disposition"}
NODE={"id","required_role","dependencies","status","owner_assigned",
      "reviewer_assigned","evidence_received","independent_verification_done",
      "external_evidence_url","tracking_url"}
RELEASE={"id","status","dependencies","authority_assigned","approval_received"}
CASES=27

def hold(message):
    raise ValueError("W34.29 NO-GO: "+message)

def strict_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:hold("duplicate JSON key: "+key)
        result[key]=value
    return result

def read_graph():
    content=FILE.read_bytes()
    if len(content)>64_000:hold("oversized dependency snapshot")
    try:return json.loads(content.decode("utf-8"),object_pairs_hook=strict_pairs)
    except (ValueError,UnicodeDecodeError) as exc:hold("invalid dependency JSON: "+str(exc))

def validated_graph(g):
    if not isinstance(g,dict) or set(g)!=TOP:hold("unexpected snapshot top-level fields")
    if g["schema"]!=SCHEMA or g["source_repository"]!=REPO or g["baseline_commit"]!=PARENT:
        hold("snapshot schema/source/parent was altered")
    if g["as_of_date"]!="2026-11-29" or g["scope"]!="REVIEW_ONLY_UNVERIFIED_SNAPSHOT":
        hold("unverified snapshot provenance changed")
    if g["release_disposition"]!="NO-GO":hold("release promotion forbidden")
    gates=g["gates"]
    if not isinstance(gates,list) or len(gates)!=len(DEPS):
        hold("must contain exactly eleven gates")
    ids=[r.get("id") if isinstance(r,dict) else None for r in gates]
    if ids!=list(DEPS):
        hold("gate missing, reordered, duplicated or unknown")
    for n in gates:
        if set(n)!=NODE:hold("missing or extra gate fields")
        gid=n["id"]
        if not isinstance(n["required_role"],str) or len(n["required_role"].strip())<5:
            hold("missing accountable role: "+gid)
        if n["dependencies"]!=DEPS[gid]:
            hold("unauthorized dependency change: "+gid)
        if n["status"]!="NOT_RUN":
            hold("snapshot cannot assert evidence completion: "+gid)
        for flag in ("owner_assigned","reviewer_assigned","evidence_received","independent_verification_done"):
            if n[flag] is not False:
                hold("unverified human/evidence claim: "+gid+"/"+flag)
        if n["external_evidence_url"] is not None:
            hold("no real external evidence URLs received: "+gid)
        issue="51" if gid=="QA-51" else "53" if gid=="QA-53" else "63"
        if n["tracking_url"]!=ROOT_URL+issue:
            hold("tracking issue linkage changed: "+gid)
    release=g["release"]
    if not isinstance(release,dict) or set(release)!=RELEASE:
        hold("release record malformed")
    if (release["id"]!="REL-01" or release["status"]!="BLOCKED"
            or release["dependencies"]!=["GOV-01"]
            or release["authority_assigned"] is not False
            or release["approval_received"] is not False):
        hold("release authority or dependency bypass detected")
    seen=set()
    order=[]
    visiting=set()
    def visit(gate):
        if gate in visiting:hold("cycle in assurance dependencies")
        if gate in seen:return
        visiting.add(gate)
        for upstream in DEPS[gate]:
            if upstream not in DEPS:hold("undefined upstream: "+upstream)
            visit(upstream)
        visiting.remove(gate)
        seen.add(gate)
        order.append(gate)
    for gate in DEPS:visit(gate)
    return order

def readiness(g):
    order=validated_graph(g)
    memo={}
    def longest(node):
        if node in memo:return memo[node]
        deps=DEPS[node]
        path=max((longest(dep) for dep in deps),key=len) if deps else []
        memo[node]=path+[node]
        return memo[node]
    longest_route=longest("GOV-01")+["REL-01"]
    actions=[id for id,upstream in DEPS.items() if not upstream]
    report={
        "baseline_commit":PARENT,
        "gate_count":len(DEPS),
        "gate_status_not_run":len(DEPS),
        "external_evidence_received":0,
        "verified_independent_assurance_gates":0,
        "assigned_gate_owners":0,
        "assigned_reviewers":0,
        "human_approvals":0,
        "release_gate":"REL-01",
        "release_status":"BLOCKED",
        "release_disposition":"NO-GO",
        "topological_order":order,
        "dependency_edge_count":sum(len(v) for v in DEPS.values())+1,
        "longest_dependency_chain":longest_route,
        "longest_dependency_chain_length":len(longest_route),
        "first_owner_assignment_candidates":actions,
        "first_owner_action_tracking_url":ROOT_URL+"63",
        "assessment":"GRAPH_STRUCTURE_VALID__EXTERNAL_ASSURANCE_NOT_PERFORMED",
        "snapshot_not_live_external_check":True,
    }
    return report

def selftest():
    if os.getenv("CI")!="true" or os.getenv("W34_DISPOSABLE_ONLY")!="true":
        hold("synthetic test requires CI/disposable safeguards")
    head=os.getenv("EXPECTED_HEAD","")
    if re.fullmatch("[0-9a-f]{40}",head) is None:
        hold("immutable source SHA required")
    base=read_graph()
    rows=[]
    def case(name,mutate=None,accept=False):
        data=copy.deepcopy(base)
        if mutate:mutate(data)
        try:result=readiness(data)
        except (ValueError,KeyError,TypeError,RecursionError):
            if accept:raise AssertionError("valid graph rejected: "+name)
        else:
            if not accept:raise AssertionError("false assurance graph accepted: "+name)
            if (result["verified_independent_assurance_gates"]!=0 or result["human_approvals"]!=0
                    or result["release_disposition"]!="NO-GO"):
                raise AssertionError("synthetic result granted trust: "+name)
        rows.append({"case_id":"W3429-%02d"%len_plus_one(rows),
                     "description":name,"status":"PASS","source_head":head,
                     "independent_review_performed":False,
                     "production_authorized":False})
    def change(fn):
        return fn
    case("all_NOT_RUN_reference_valid",accept=True)
    case("wrong_schema",change(lambda x:x.__setitem__("schema","bad")))
    case("wrong_repository",change(lambda x:x.__setitem__("source_repository","different/repo")))
    case("wrong_parent_sha",change(lambda x:x.__setitem__("baseline_commit","0"*40)))
    case("snapshot_claims_reverified",change(lambda x:x.__setitem__("scope","REAL_VERIFIED")))
    case("snapshot_date_modified",change(lambda x:x.__setitem__("as_of_date","2026-12-01")))
    case("release_GO_forbidden",change(lambda x:x.__setitem__("release_disposition","GO")))
    case("missing_gate",change(lambda x:x["gates"].pop()))
    case("duplicate_gate",change(lambda x:x["gates"].append(copy.deepcopy(x["gates"][0]))))
    case("gate_order_modified",change(lambda x:x["gates"].reverse()))
    case("gate_APPROVED_forbidden",change(lambda x:x["gates"][0].__setitem__("status","APPROVED")))
    case("gate_SUBMITTED_forbidden",change(lambda x:x["gates"][0].__setitem__("status","SUBMITTED")))
    case("owner_impersonation",change(lambda x:x["gates"][0].__setitem__("owner_assigned",True)))
    case("reviewer_impersonation",change(lambda x:x["gates"][0].__setitem__("reviewer_assigned",True)))
    case("fake_evidence_received",change(lambda x:x["gates"][0].__setitem__("evidence_received",True)))
    case("fake_independent_verification",change(lambda x:x["gates"][0].__setitem__("independent_verification_done",True)))
    case("fabricated_external_link",change(lambda x:x["gates"][0].__setitem__("external_evidence_url","https://example.org/fake")))
    case("remove_WIT_dependency",change(lambda x:x["gates"][1].__setitem__("dependencies",[])))
    case("new_dependency_cycle",change(lambda x:x["gates"][0].__setitem__("dependencies",["GOV-01"])))
    case("strip_release_prerequisite",change(lambda x:x["release"].__setitem__("dependencies",[])))
    case("release_marked_APPROVED",change(lambda x:x["release"].__setitem__("status","APPROVED")))
    case("unassigned_release_authority_forged",change(lambda x:x["release"].__setitem__("authority_assigned",True)))
    case("release_approval_forged",change(lambda x:x["release"].__setitem__("approval_received",True)))
    case("false_qa_issue_link",change(lambda x:x["gates"][8].__setitem__("tracking_url",ROOT_URL+"99")))
    case("missing_accountable_role",change(lambda x:x["gates"][3].__setitem__("required_role","")))
    case("unexpected_gate_field",change(lambda x:x["gates"][0].__setitem__("secret","DO-NOT-ACCEPT")))
    case("extra_top_level_approval",change(lambda x:x.__setitem__("approved",True)))
    if len(rows)!=CASES:raise AssertionError("incorrect number of negative scenarios")
    evidence=Path("wave34-29-evidence")
    evidence.mkdir(parents=True,exist_ok=True)
    manifest={
        "source_head":head,"case_count":len(rows),"passed":len(rows),"failed":0,
        "cases":rows,
        "external_evidence_obtained":0,
        "independent_reviewers_assigned":0,
        "human_approval_signatures":0,
        "real_release_gates_cleared":0,
        "release_disposition":"NO-GO",
    }
    (evidence/"w3429-graph-tests.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    graph=readiness(base);graph["source_head"]=head
    (evidence/"w3429-readiness-report.json").write_text(json.dumps(graph,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"source_head":head,"tests_passed":len(rows),
                      "independent_gates_cleared":0,"critical_chain":graph["longest_dependency_chain"],
                      "release_disposition":"NO-GO"},sort_keys=True))

def len_plus_one(items):
    return len(items)+1

if __name__=="__main__":
    try:
        if sys.argv[1]=="--self-test":selftest()
        elif sys.argv[1]=="--report":
            report=readiness(read_graph())
            print(json.dumps(report,indent=2,sort_keys=True))
        else:hold("usage --report or --self-test")
    except (IndexError,OSError,ValueError,KeyError,TypeError,AssertionError) as e:
        print("W3429 HOLD: "+str(e),file=sys.stderr);sys.exit(1)
