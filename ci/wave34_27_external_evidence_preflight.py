#!/usr/bin/env python3
"""Wave 34.27 external evidence *intake* validation, not external verification.

Structural screening only. Never verifies administrator separation, digital
signatures, actual financial effects, or reviewer authorization. Always NO-GO.
"""
import copy
from datetime import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

SCHEMA="W3427-EXTERNAL-ASSURANCE-INTAKE-v1"
REPO="danwiz/Project0-Cardealership-Maven"
BASELINE="77bb51c3a8c7c78ca3a7c86ac4f5eac0a25c6f7f"
GATES=["WIT-01","WIT-02","WIT-03","RCV-01","RCV-02",
       "RCV-03","RCV-04","FIN-01","QA-51","QA-53","GOV-01"]
TOP={"schema","bundle_id","source_repository","baseline_commit",
     "primary_admin_domain","implementer_identity","purpose",
     "gates","claims","release_disposition"}
CLAIMS={"independent_operation_verified","independent_review_complete",
        "production_authorized"}
ARTIFACT={"uri","sha256","operator_identity","operator_domain",
          "reviewer_identity","reviewer_domain","attestation_uri",
          "attestation_sha256","collected_at","target_commit"}
REFERENCE=Path("docs/audit/wave34/Wave34_27_External_Evidence_Reference.json")


def hold(message):
    raise ValueError("external-assurance intake hold: "+message)


def unique_object(pairs):
    d={}
    for key,val in pairs:
        if key in d:hold("duplicate JSON property "+key)
        d[key]=val
    return d


def read(path):
    data=Path(path).read_bytes()
    if len(data)>256_000:hold("overlarge evidence bundle")
    try:return json.loads(data.decode("utf-8"),object_pairs_hook=unique_object)
    except (UnicodeDecodeError,json.JSONDecodeError) as exc:hold("invalid UTF8/JSON "+str(exc))


def is_name(s):
    return isinstance(s,str) and re.fullmatch(r"[A-Za-z0-9_.:@/-]{3,128}",s) is not None


def sha(s):
    return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None


def safe_uri(s):
    if not isinstance(s,str) or len(s)>1500:return False
    try:
        u=urlsplit(s)
        if u.scheme!="https" or u.username or u.password or not u.hostname or u.query or u.fragment:
            return False
        host=u.hostname.lower().rstrip(".")
        if host=="localhost" or host.endswith(".localhost") or host.endswith(".local"):
            return False
        try:
            ip=ipaddress.ip_address(host)
            return ip.is_global
        except ValueError:
            return "." in host and all(bool(part) for part in host.split("."))
    except ValueError:return False


def datetime_utc(s):
    if not isinstance(s,str):hold("missing collected_at date")
    try:dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError:hold("invalid collected_at format")
    if dt.tzinfo is None or dt.utcoffset() is None:hold("timestamp must contain UTC offset")
    return dt


def validate(data):
    if not isinstance(data,dict) or set(data)!=TOP:hold("top-level properties not exact")
    if data["schema"]!=SCHEMA or data["source_repository"]!=REPO:
        hold("unknown evidence schema/repository")
    if data["baseline_commit"]!=BASELINE:hold("unexpected immutable baseline SHA")
    if not isinstance(data["bundle_id"],str) or not re.fullmatch("[A-Z0-9_-]{6,100}",data["bundle_id"]):
        hold("invalid bundle ID")
    if data["release_disposition"]!="NO-GO":hold("release cannot be authorized by intake")
    if not isinstance(data["claims"],dict) or set(data["claims"])!=CLAIMS or \
       any(data["claims"][k] is not False for k in CLAIMS):
        hold("CI-intake cannot assert independence, review or production approval")
    if data["purpose"] not in ("REFERENCE_TEMPLATE_NOT_EXTERNAL_EVIDENCE",
                              "EXTERNAL_SUBMISSION_FOR_INDEPENDENT_REVIEW"):
        hold("unsupported purpose")
    records=data["gates"]
    if not isinstance(records,list) or [r.get("gate_id") if isinstance(r,dict) else None for r in records]!=GATES:
        hold("missing, unordered, duplicated or extra gate")
    if not is_name(data["primary_admin_domain"]) and data["primary_admin_domain"]!="UNASSIGNED":
        hold("invalid primary administrator domain")
    if not is_name(data["implementer_identity"]) and data["implementer_identity"]!="UNASSIGNED":
        hold("invalid implementer identity")
    submitted=0;failed=0
    for record in records:
        if set(record)!={"gate_id","status","artifact"}:
            hold("unexpected gate properties")
        gid=record["gate_id"]
        status=record["status"]
        if status not in ("NOT_RUN","SUBMITTED","FAILED"):
            hold(gid+" uses forbidden status "+str(status))
        a=record["artifact"]
        if status=="NOT_RUN":
            if a is not None:hold(gid+" must not have phantom evidence")
            continue
        if not isinstance(a,dict) or set(a)!=ARTIFACT:
            hold(gid+" evidence metadata missing/extra fields")
        if data["purpose"]!="EXTERNAL_SUBMISSION_FOR_INDEPENDENT_REVIEW":
            hold("reference template cannot claim supplied evidence")
        if data["primary_admin_domain"]=="UNASSIGNED" or data["implementer_identity"]=="UNASSIGNED":
            hold("submitted evidence requires explicit actor provenance")
        if not safe_uri(a["uri"]) or not safe_uri(a["attestation_uri"]):
            hold(gid+" requires HTTPS externally addressable evidence URLs without tokens")
        if not sha(a["sha256"]) or not sha(a["attestation_sha256"]):
            hold(gid+" lacks artifact/attestation digest")
        for field in ("operator_identity","operator_domain","reviewer_identity","reviewer_domain"):
            if not is_name(a[field]) or a[field]=="UNASSIGNED":
                hold(gid+" has missing attributed external actor "+field)
        if a["operator_domain"]==data["primary_admin_domain"]:
            hold(gid+" repeats primary administrator domain")
        if a["reviewer_identity"]==data["implementer_identity"] or \
           a["reviewer_identity"]==a["operator_identity"]:
            hold(gid+" reviewer not distinct from implementer/operator")
        if a["reviewer_domain"]==a["operator_domain"]:
            hold(gid+" reviewer authority not separately declared")
        if a["target_commit"]!=BASELINE:
            hold(gid+" evidence target SHA does not match frozen baseline")
        datetime_utc(a["collected_at"])
        if status=="SUBMITTED":submitted+=1
        else:failed+=1
    return {
        "schema":SCHEMA,
        "bundle_id":data["bundle_id"],
        "gate_count":len(GATES),
        "not_run_count":len(GATES)-submitted-failed,
        "submitted_count":submitted,
        "failed_count":failed,
        "intake_status":"STRUCTURALLY_ACCEPTED_ONLY",
        "independent_administration_verified":False,
        "signatures_cryptographically_verified":False,
        "artifact_bytes_hash_verified":False,
        "reviewer_identity_authenticated":False,
        "real_effect_verified":False,
        "release_disposition":"NO-GO",
    }


def example_submitted():
    obj=read(REFERENCE)
    obj["purpose"]="EXTERNAL_SUBMISSION_FOR_INDEPENDENT_REVIEW"
    obj["primary_admin_domain"]="primary.example"
    obj["implementer_identity"]="implementer.example"
    obj["bundle_id"]="W3427-SYNTHETIC-NOT-EVIDENCE"
    obj["gates"][0]["status"]="SUBMITTED"
    obj["gates"][0]["artifact"]={
        "uri":"https://proof.example.org/custody/record-001",
        "sha256":"a"*64,
        "operator_identity":"witness.operator.example",
        "operator_domain":"witness.example",
        "reviewer_identity":"qa.reviewer.example",
        "reviewer_domain":"review.example",
        "attestation_uri":"https://proof.example.org/attestations/record-001",
        "attestation_sha256":"b"*64,
        "collected_at":"2026-11-29T21:00:00+00:00",
        "target_commit":BASELINE,
    }
    return obj


def selftest():
    assert os.environ.get("CI")=="true" and os.environ.get("W34_DISPOSABLE_ONLY")=="true"
    head=os.environ.get("EXPECTED_HEAD","")
    if not re.fullmatch("[0-9a-f]{40}",head):hold("exact GitHub SHA required")
    results=[]
    def passed(name,action,accepted):
        if accepted:
            result=validate(action())
            if result["release_disposition"]!="NO-GO" or \
               result["independent_administration_verified"] is not False:
                raise AssertionError("intake incorrectly cleared trust gate: "+name)
        else:
            try:validate(action())
            except ValueError:pass
            else:raise AssertionError("invalid evidence was accepted: "+name)
        results.append({"case_id":"W3427-%02d"%(len(results)+1),"name":name,"status":"PASS",
                        "source_head":head,"external_approval_proven":False})
    def edit(mutate):
        o=example_submitted()
        mutate(o)
        return o
    def update(mutator):
        return lambda:edit(mutator)
    passed("reference_NOT_RUN_all_11",lambda:read(REFERENCE),True)
    passed("synthetic_SUBMITTED_is_intake_not_approval",example_submitted,True)
    passed("schema_mismatch",update(lambda x:x.__setitem__("schema","NOT_REAL")),False)
    passed("baseline_SHA_mismatch",update(lambda x:x.__setitem__("baseline_commit","0"*40)),False)
    passed("production_claim_forbidden",update(lambda x:x["claims"].__setitem__("production_authorized",True)),False)
    passed("independent_claim_forbidden",update(lambda x:x["claims"].__setitem__("independent_operation_verified",True)),False)
    passed("release_GO_forbidden",update(lambda x:x.__setitem__("release_disposition","GO")),False)
    passed("approved_gate_forbidden",update(lambda x:x["gates"][0].__setitem__("status","APPROVED")),False)
    passed("missing_gate_rejected",update(lambda x:x["gates"].pop()),False)
    passed("duplicate_gate_rejected",update(lambda x:x["gates"].append(copy.deepcopy(x["gates"][0]))),False)
    passed("NOT_RUN_with_phantom_evidence",update(lambda x:(x["gates"][0].__setitem__("status","NOT_RUN"))),False)
    passed("SUBMITTED_without_artifact",update(lambda x:x["gates"][0].__setitem__("artifact",None)),False)
    passed("same_primary_admin_domain",update(lambda x:x["gates"][0]["artifact"].__setitem__("operator_domain","primary.example")),False)
    passed("same_reviewer_and_implementer",update(lambda x:x["gates"][0]["artifact"].__setitem__("reviewer_identity","implementer.example")),False)
    passed("same_reviewer_and_operator",update(lambda x:x["gates"][0]["artifact"].__setitem__("reviewer_identity","witness.operator.example")),False)
    passed("same_reviewer_and_operator_domain",update(lambda x:x["gates"][0]["artifact"].__setitem__("reviewer_domain","witness.example")),False)
    passed("HTTP_evidence_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("uri","http://proof.example.org/a")),False)
    passed("loopback_evidence_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("uri","https://127.0.0.1/a")),False)
    passed("token_in_URL_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("uri","https://proof.example.org/a?token=abc")),False)
    passed("invalid_digest_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("sha256","bad")),False)
    passed("wrong_artifact_target_sha",update(lambda x:x["gates"][0]["artifact"].__setitem__("target_commit","f"*40)),False)
    passed("naive_timestamp_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("collected_at","2026-11-29T20:00:00")),False)
    passed("secret_extra_field_rejected",update(lambda x:x["gates"][0]["artifact"].__setitem__("private_key","DONOTSTORE")),False)
    def duplicate_json():
        unique_object([("schema","a"),("schema","b")])
        return example_submitted()
    # Unique JSON keys tested through the strict loader's object-pairs callback.
    try:duplicate_json()
    except ValueError:results.append({"case_id":"W3427-%02d"%(len(results)+1),
                                     "name":"duplicate_JSON_key_rejected","status":"PASS",
                                     "source_head":head,"external_approval_proven":False})
    else:raise AssertionError("duplicate JSON key not refused")
    assert len(results)==24
    output={
        "source_head":head,"total_cases":len(results),"passed":len(results),
        "failed":0,"cases":results,"reference_gates":len(GATES),
        "external_submissions_received":0,
        "independent_verifications_performed":0,
        "real_operational_gates_cleared":0,
        "no_real_evidence_in_ci":True,
        "release_disposition":"NO-GO",
    }
    folder=Path("wave34-27-evidence")
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"w3427-preflight-tests.json").write_text(json.dumps(output,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"tests_passed":len(results),"gate_count":len(GATES),
                      "external_evidence_verified":0,"source_head":head,
                      "release_disposition":"NO-GO"},sort_keys=True))


if __name__=="__main__":
    try:
        if sys.argv[1]=="--self-test":selftest()
        elif sys.argv[1]=="--validate":
            report=validate(read(sys.argv[2]))
            print(json.dumps(report,indent=2,sort_keys=True))
        else:hold("usage: --self-test or --validate <json>")
    except (IndexError,OSError,ValueError,AssertionError) as exc:
        print("W34.27 INTAKE HOLD: "+str(exc),file=sys.stderr)
        sys.exit(1)
