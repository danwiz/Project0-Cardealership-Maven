#!/usr/bin/env python3
"""Wave34.28 offline real-byte/hash and two-signature inspection; NOT authority.

Externally pinned public keys are mandatory. Local CI uses temporary mock keys;
a signature never establishes true operator independence or real financial effect.
"""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

BASELINE="42634bec08c88595d3d61073b9c9da5d310e21d4"
GATES={"WIT-01","WIT-02","WIT-03","RCV-01","RCV-02","RCV-03","RCV-04","FIN-01","QA-51","QA-53","GOV-01"}
SCHEMA="W3428-DUAL-ATTESTATION-v1"
OP_FIELDS={"schema","gate_id","source_commit","artifact_file","artifact_sha256","operator_id","operator_domain","operator_key_id","collected_at","nonce"}
REVIEW_FIELDS={"schema","gate_id","source_commit","operator_statement_sha256","artifact_sha256","operator_id","operator_domain","reviewer_id","reviewer_domain","reviewer_key_id","reviewed_at","scope_verdict"}
HEX64=re.compile("[0-9a-f]{64}\\Z")
IDENT=re.compile("[A-Za-z0-9_.:@/-]{3,128}\\Z")
FILENAME=re.compile("[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\\Z")

def digest(b):
    return hashlib.sha256(b).hexdigest()

def reject(message):
    raise ValueError("W34.28 HOLD: "+message)

def strict_pairs(items):
    d={}
    for k,v in items:
        if k in d:reject("duplicate JSON property: "+k)
        d[k]=v
    return d

def safe_read(path,limit):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size>limit:
        reject("missing, symlink or oversized evidence file: "+p.name)
    return p.read_bytes()

def json_read(raw):
    try:return json.loads(raw.decode("utf-8"),object_pairs_hook=strict_pairs)
    except (UnicodeDecodeError,json.JSONDecodeError) as ex:reject("invalid strict JSON: "+str(ex))

def name(s):
    return isinstance(s,str) and IDENT.fullmatch(s) is not None

def timestamp(s):
    if not isinstance(s,str):reject("timestamp not a string")
    try:dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError:reject("invalid timestamp")
    if dt.tzinfo is None or dt.utcoffset() is None:reject("timezone required")

def statement(s,role):
    fields=OP_FIELDS if role=="operator" else REVIEW_FIELDS
    if not isinstance(s,dict) or set(s)!=fields:reject(role+" statement shape mismatch")
    if s["schema"]!=SCHEMA or s["gate_id"] not in GATES or s["source_commit"]!=BASELINE:
        reject("unknown schema, gate or source baseline")
    for f in ("operator_id","operator_domain","operator_key_id","reviewer_id","reviewer_domain","reviewer_key_id"):
        if f in s and not name(s[f]):reject("invalid actor "+f)
    for f in ("collected_at","reviewed_at"):
        if f in s:timestamp(s[f])
    if not isinstance(s["artifact_sha256"],str) or not HEX64.fullmatch(s["artifact_sha256"]):
        reject("bad artifact digest")
    if role=="operator":
        if not isinstance(s["artifact_file"],str) or not FILENAME.fullmatch(s["artifact_file"]) or s["artifact_file"] in ("operator.json","reviewer.json","operator.sig","reviewer.sig"):
            reject("unsafe artifact filename")
        if not isinstance(s["nonce"],str) or not FILENAME.fullmatch(s["nonce"]):
            reject("invalid nonce")
    else:
        if not isinstance(s["operator_statement_sha256"],str) or not HEX64.fullmatch(s["operator_statement_sha256"]):
            reject("bad operator statement digest")
        if s["scope_verdict"] not in ("EVIDENCE_INTEGRITY_REVIEWED","CHANGES_REQUESTED"):
            reject("release-approval verdict forbidden")

def sig_verify(pub,sig,raw):
    with tempfile.NamedTemporaryFile() as tf:
        tf.write(sig);tf.flush()
        p=subprocess.run(["openssl","dgst","-sha256","-verify",str(pub),"-signature",tf.name],input=raw,capture_output=True)
        return p.returncode==0

def verify_bundle(folder,op_key,op_fp,op_id,rv_key,rv_fp,rv_id,primary_domain):
    folder=Path(folder).resolve(strict=True)
    if not folder.is_dir() or not name(primary_domain):reject("invalid bundle or primary-domain")
    keys=[]
    for key,fingerprint in ((op_key,op_fp),(rv_key,rv_fp)):
        raw=safe_read(key,20480)
        if not isinstance(fingerprint,str) or not HEX64.fullmatch(fingerprint) or digest(raw)!=fingerprint:
            reject("trusted public-key pin does not match")
        if b"-----BEGIN PUBLIC KEY-----" not in raw:reject("expected public key PEM")
        test=subprocess.run(["openssl","pkey","-pubin","-in",str(key),"-noout"],capture_output=True)
        if test.returncode!=0:reject("invalid pinned public key")
        keys.append(raw)
    if keys[0]==keys[1]:reject("same operator and reviewer signer")
    op_raw=safe_read(folder/"operator.json",65536)
    rv_raw=safe_read(folder/"reviewer.json",65536)
    op=json_read(op_raw);rv=json_read(rv_raw)
    statement(op,"operator");statement(rv,"reviewer")
    if op["gate_id"]!=rv["gate_id"] or op["artifact_sha256"]!=rv["artifact_sha256"]:
        reject("gate/artifact mismatch")
    if rv["operator_statement_sha256"]!=digest(op_raw):
        reject("reviewer did not bind exact operator statement bytes")
    if rv["operator_id"]!=op["operator_id"] or rv["operator_domain"]!=op["operator_domain"]:
        reject("reviewer does not refer to same operator identity")
    if not name(op_id) or not name(rv_id) or op["operator_key_id"]!=op_id or rv["reviewer_key_id"]!=rv_id or op_id==rv_id:
        reject("key ID does not equal separately pinned key ID")
    if op["operator_domain"]==primary_domain or rv["reviewer_id"]==op["operator_id"] or rv["reviewer_domain"] in (op["operator_domain"],primary_domain):
        reject("declared self-review or common admin domain")
    evidence=safe_read(folder/op["artifact_file"],10_000_000)
    if digest(evidence)!=op["artifact_sha256"]:reject("evidence bytes do not match signed hash")
    op_sig=safe_read(folder/"operator.sig",2048)
    rv_sig=safe_read(folder/"reviewer.sig",2048)
    if not sig_verify(op_key,op_sig,op_raw):reject("invalid operator signature")
    if not sig_verify(rv_key,rv_sig,rv_raw):reject("invalid reviewer signature")
    return {"scope":"OFFLINE_BYTE_INTEGRITY_AND_DUAL_SIGNATURE_ONLY",
        "gate_id":op["gate_id"],"baseline_commit":BASELINE,
        "artifact_sha256":digest(evidence),"operator_statement_sha256":digest(op_raw),
        "reviewer_statement_sha256":digest(rv_raw),
        "operator_public_key_sha256":op_fp,"reviewer_public_key_sha256":rv_fp,
        "signatures_cryptographically_valid":True,"actual_artifact_bytes_hashed":True,
        "independent_identity_authenticated":False,
        "operator_admin_independence_verified":False,
        "reviewer_authority_verified":False,
        "external_real_business_effect_verified":False,
        "key_revocation_or_kms_verified":False,
        "operational_gate_cleared":False,"release_disposition":"NO-GO"}

def openssl(*args):
    x=subprocess.run(["openssl",*map(str,args)],capture_output=True)
    if x.returncode:raise RuntimeError(x.stderr.decode()[-500:])

def fixture(root):
    root=Path(root);k=root/"mock_trust";k.mkdir()
    directory=root/"synthetic_bundle";directory.mkdir()
    def pair(prefix):
        priv=k/(prefix+".private.pem");pub=k/(prefix+".pub.pem")
        openssl("ecparam","-name","prime256v1","-genkey","-noout","-out",priv)
        openssl("pkey","-in",priv,"-pubout","-out",pub)
        os.chmod(priv,0o600)
        return priv,pub
    priv_op,pub_op=pair("operator")
    priv_rv,pub_rv=pair("reviewer")
    _,pub_wrong=pair("wrong")
    value=b"W3428 TEMPORARY SYNTHETIC EVIDENCE; NOT AN INDEPENDENT WITNESS\n"
    (directory/"evidence.bin").write_bytes(value)
    op={"schema":SCHEMA,"gate_id":"WIT-01","source_commit":BASELINE,
        "artifact_file":"evidence.bin","artifact_sha256":digest(value),
        "operator_id":"test_external_operator","operator_domain":"witness.mock.example",
        "operator_key_id":"OP-MOCK-KEY-1","collected_at":"2026-11-29T20:00:00+00:00","nonce":"nonce-mock-001"}
    rv={"schema":SCHEMA,"gate_id":"WIT-01","source_commit":BASELINE,
        "operator_statement_sha256":"","artifact_sha256":digest(value),
        "operator_id":op["operator_id"],"operator_domain":op["operator_domain"],
        "reviewer_id":"test_independent_reviewer","reviewer_domain":"review.mock.example",
        "reviewer_key_id":"RV-MOCK-KEY-1","reviewed_at":"2026-11-29T20:30:00+00:00",
        "scope_verdict":"EVIDENCE_INTEGRITY_REVIEWED"}
    def resign():
        op_bytes=json.dumps(op,sort_keys=True,separators=(",",":")).encode()
        (directory/"operator.json").write_bytes(op_bytes)
        rv["operator_statement_sha256"]=digest(op_bytes)
        rv["artifact_sha256"]=op["artifact_sha256"]
        rv["operator_id"]=op["operator_id"]
        rv["operator_domain"]=op["operator_domain"]
        rv_bytes=json.dumps(rv,sort_keys=True,separators=(",",":")).encode()
        (directory/"reviewer.json").write_bytes(rv_bytes)
        for who,private in (("operator",priv_op),("reviewer",priv_rv)):
            openssl("dgst","-sha256","-sign",private,"-out",directory/(who+".sig"),directory/(who+".json"))
    resign()
    args=(directory,pub_op,digest(pub_op.read_bytes()),"OP-MOCK-KEY-1",
          pub_rv,digest(pub_rv.read_bytes()),"RV-MOCK-KEY-1","primary.mock.example")
    return {"dir":directory,"operator":op,"reviewer":rv,"resign":resign,
            "args":args,"wrong_key":pub_wrong,"op_priv":priv_op}

def self_test():
    assert os.getenv("CI")=="true" and os.getenv("W34_DISPOSABLE_ONLY")=="true"
    head=os.getenv("EXPECTED_HEAD","")
    if re.fullmatch("[0-9a-f]{40}",head) is None:reject("exact head required")
    cases=[]
    def test(description,change=None,should_accept=False):
        with tempfile.TemporaryDirectory(prefix="w3428_synthetic_") as tmp:
            f=fixture(tmp)
            if change:change(f)
            try:out=verify_bundle(*f["args"])
            except (ValueError,OSError):
                if should_accept:raise AssertionError("valid mock rejected: "+description)
            else:
                if not should_accept:raise AssertionError("bad mock accepted: "+description)
                if out["operational_gate_cleared"] or out["release_disposition"]!="NO-GO":
                    raise AssertionError("synthetic case falsely cleared release")
            cases.append({"case_id":"W3428-%02d"%(len(cases)+1),"description":description,
                          "source_head":head,"status":"PASS",
                          "independent_operator_approved":False,"production_authorized":False})
    def mutate(callback):
        def apply(f):callback(f);f["resign"]()
        return apply
    def bad_key(f,position):
        args=list(f["args"]);args[position]=f["wrong_key"];args[position+1]=digest(f["wrong_key"].read_bytes());f["args"]=tuple(args)
    def bad_fp(f,pos):
        a=list(f["args"]);a[pos]="0"*64;f["args"]=tuple(a)
    def edit_bytes(f,filename,content):
        (f["dir"]/filename).write_bytes(content)
    test("valid_mock_two_signatures_only",should_accept=True)
    test("evidence_bytes_modified",lambda f:edit_bytes(f,"evidence.bin",b"changed"))
    test("operator_json_modified",lambda f:edit_bytes(f,"operator.json",(f["dir"]/"operator.json").read_bytes()+b" "))
    test("operator_signature_modified",lambda f:edit_bytes(f,"operator.sig",b"invalid"))
    test("reviewer_json_modified",lambda f:edit_bytes(f,"reviewer.json",(f["dir"]/"reviewer.json").read_bytes()+b" "))
    test("reviewer_signature_modified",lambda f:edit_bytes(f,"reviewer.sig",b"invalid"))
    test("operator_fingerprint_unpinned",lambda f:bad_fp(f,2))
    test("reviewer_fingerprint_unpinned",lambda f:bad_fp(f,5))
    test("wrong_operator_public_key",lambda f:bad_key(f,1))
    test("wrong_reviewer_public_key",lambda f:bad_key(f,4))
    test("wrong_source_commit",mutate(lambda f:f["operator"].__setitem__("source_commit","0"*40)))
    test("unknown_gate",mutate(lambda f:f["operator"].__setitem__("gate_id","WIT-99")))
    test("path_traversal",mutate(lambda f:f["operator"].__setitem__("artifact_file","../evidence.bin")))
    test("reviewer_is_operator",mutate(lambda f:f["reviewer"].__setitem__("reviewer_id",f["operator"]["operator_id"])))
    test("reviewer_domain_is_operator",mutate(lambda f:f["reviewer"].__setitem__("reviewer_domain",f["operator"]["operator_domain"])))
    test("operator_domain_is_primary",mutate(lambda f:f["operator"].__setitem__("operator_domain","primary.mock.example")))
    test("reviewer_domain_is_primary",mutate(lambda f:f["reviewer"].__setitem__("reviewer_domain","primary.mock.example")))
    test("operator_key_id_wrong",mutate(lambda f:f["operator"].__setitem__("operator_key_id","BAD-OP-KEY")))
    test("reviewer_key_id_wrong",mutate(lambda f:f["reviewer"].__setitem__("reviewer_key_id","BAD-RV-KEY")))
    test("reviewer_production_verdict_forbidden",mutate(lambda f:f["reviewer"].__setitem__("scope_verdict","APPROVE_PRODUCTION")))
    test("naive_timestamp",mutate(lambda f:f["operator"].__setitem__("collected_at","2026-11-29T20:00:00")))
    test("extra_production_claim",mutate(lambda f:f["operator"].__setitem__("production_authorized",True)))
    def link(f):
        p=f["dir"]/"evidence.bin";p.unlink();p.symlink_to(f["op_priv"])
    test("evidence_symlink_to_private_key",link)
    test("missing_reviewer_sig",lambda f:(f["dir"]/"reviewer.sig").unlink())
    test("duplicate_JSON_property",lambda f:edit_bytes(f,"operator.json",(f["dir"]/"operator.json").read_bytes().replace(b'"schema":',b'"schema":"wrong","schema":',1)))
    test("signed_digest_mismatch",mutate(lambda f:f["operator"].__setitem__("artifact_sha256","a"*64)))
    test("reviewer_wrong_statement_hash",lambda f:edit_bytes(f,"reviewer.json",(f["dir"]/"reviewer.json").read_bytes().replace(b'"operator_statement_sha256":"',b'"operator_statement_sha256":"0',1)))
    assert len(cases)==27
    out={"source_head":head,"cases":cases,"total":27,"passed":27,"failed":0,
         "actual_external_bundles_received":0,"real_independent_keys_verified":0,
         "operational_gates_cleared":0,"synthetic_mock_keys_only":True,
         "independent_review_signature_verified":False,"release_disposition":"NO-GO"}
    directory=Path("wave34-28-evidence");directory.mkdir(exist_ok=True)
    (directory/"w3428-selftest.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"source_head":head,"synthetic_cases_passed":27,
                      "real_external_evidence":0,"release_disposition":"NO-GO"},sort_keys=True))

def main():
    p=argparse.ArgumentParser(description="Offline signed evidence inspection, no approval or network calls")
    p.add_argument("--self-test",action="store_true")
    for arg in ("bundle","operator-key","operator-key-sha256","operator-key-id",
                "reviewer-key","reviewer-key-sha256","reviewer-key-id","primary-domain"):
        p.add_argument("--"+arg)
    a=p.parse_args()
    if a.self_test:self_test();return
    vals=[getattr(a,x.replace("-","_")) for x in ("bundle","operator-key","operator-key-sha256",
          "operator-key-id","reviewer-key","reviewer-key-sha256","reviewer-key-id","primary-domain")]
    if any(not x for x in vals):reject("bundle, both independently pinned keys/IDs and primary-domain required")
    print(json.dumps(verify_bundle(*vals),sort_keys=True,indent=2))

if __name__=="__main__":
    try:main()
    except (ValueError,OSError,AssertionError,subprocess.SubprocessError) as e:
        print(str(e),file=sys.stderr);sys.exit(1)
