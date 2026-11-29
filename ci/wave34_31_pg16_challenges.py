#!/usr/bin/env python3
"""Wave34.31 adversarial PostgreSQL 16 SQL constraints on frozen W34.15/16 DDL.

The SQL files are read from this source tree unchanged and applied only to
random disposable schemas inside the dedicated GitHub Actions postgres:16
service. No real provider, payment, accounting, independent signoff or WORM.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

DDL={
    "batch":Path("docs/audit/wave34/wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql"),
    "gl":Path("docs/audit/wave34/wave34_15_DISPOSABLE_balanced_gl.sql"),
}
ERROR_STATES={"23505","23514","55000","P0001"}
NO_GO="NO-GO"
MAKER1="11111111-1111-4111-8111-111111111111"
CHECKER1="22222222-2222-4222-8222-222222222222"
MAKER2="33333333-3333-4333-8333-333333333333"
CHECKER2="44444444-4444-4444-8444-444444444444"
AUDIT1="55555555-5555-4555-8555-555555555555"
AUDIT2="66666666-6666-4666-8666-666666666666"
APPROVAL="77777777-7777-4777-8777-777777777777"


def require_env():
    if any(os.getenv(k)!="true" for k in ("CI","GITHUB_ACTIONS","W34_DISPOSABLE_ONLY")):
        raise ValueError("CI-only disposable PostgreSQL fixture is mandatory")
    head=os.getenv("EXPECTED_HEAD","")
    if not re.fullmatch("[a-f0-9]{40}",head):
        raise ValueError("exact SHA required")
    container=os.getenv("PG_CONTAINER","")
    if not re.fullmatch("[a-f0-9]{12,64}",container):
        raise ValueError("dedicated postgres service container id required")
    image=subprocess.check_output(["docker","inspect","--format","{{.Config.Image}}",container],text=True).strip()
    if image!="postgres:16":
        raise ValueError("wrong PostgreSQL container image: "+image)
    return head,container


def psql(container,sql,timeout=35):
    command=["docker","exec","-i",container,"psql",
             "-X","-A","-t","-F","|","-v","ON_ERROR_STOP=1",
             "-v","VERBOSITY=verbose",
             "-U","dealership_ci_owner","-d","dealership_ci"]
    return subprocess.run(command,input=sql.encode(),capture_output=True,timeout=timeout)


def assert_ok(result,name):
    if result.returncode!=0:
        raise AssertionError(name+" failed: "+result.stderr.decode(errors="replace")[-1100:])


def sqlstate(result):
    if result.returncode==0:
        return None
    stderr=result.stderr.decode(errors="replace")
    hits=re.findall(r"\b([0-9A-Z]{5}):\s",stderr)
    if len(hits)<1:
        raise AssertionError("missing PostgreSQL verbose SQLSTATE: "+stderr[-1000:])
    return hits[-1]


def make_batch(batch,bank_ref,maker,checker,audit,bank_net=97,gl_net=97,include_audit=True):
    q="'"  # all values are authored constants, not external user inputs
    if not re.fullmatch(r"BATCH-[0-9]{2}",batch):
        raise ValueError("unsafe batch test ID")
    if not re.fullmatch(r"BANK-REF-[0-9]{2}",bank_ref):
        raise ValueError("unsafe bank ref")
    insert_header=(
        "INSERT INTO w3416_batch_reviews(batch_id,currency,provider_gross_minor,"
        "provider_fee_minor,expected_net_minor,maker_id,checker_id,maker_approval_id,"
        "checker_approval_id,review_digest) VALUES("
        f"'{batch}','USD',100,3,97,'maker','checker','{maker}','{checker}','{'a'*64}');")
    insert_sources=(
        "INSERT INTO w3416_batch_sources(batch_id,source_kind,reference_id,currency,"
        "gross_minor,fee_minor,net_minor,signed_digest) VALUES "
        f"('{batch}','PROVIDER','PROV-{batch}','USD',100,3,97,'{'b'*64}'),"
        f"('{batch}','BANK','{bank_ref}','USD',0,0,{bank_net},'{'c'*64}'),"
        f"('{batch}','GL','GL-{batch}','USD',0,0,{gl_net},'{'d'*64}');")
    audit_row=(
        "INSERT INTO w3416_batch_audit(audit_id,batch_id,reconciliation_digest)"
        f" VALUES('{audit}','{batch}','{'e'*64}');")
    return insert_header+"\n"+insert_sources+"\n"+(audit_row if include_audit else "")


def batch_header(batch,maker,checker,on_conflict=False):
    suffix=" ON CONFLICT DO NOTHING" if on_conflict else ""
    return (
        "INSERT INTO w3416_batch_reviews(batch_id,currency,provider_gross_minor,"
        "provider_fee_minor,expected_net_minor,maker_id,checker_id,maker_approval_id,"
        "checker_approval_id,review_digest) VALUES("
        f"'{batch}','USD',100,3,97,'maker','checker','{maker}','{checker}','{'a'*64}')"
        +suffix+";")


def gl_event(event,provider,seq,kind="CAPTURED",amount=100,approval=None,on_conflict=False):
    for name,value in (("event",event),("provider",provider)):
        if not re.fullmatch("[A-Z0-9_-]{2,30}",value):
            raise ValueError("unsafe "+name)
    approval_sql="NULL" if approval is None else f"'{approval}'"
    suffix=" ON CONFLICT DO NOTHING" if on_conflict else ""
    return (
        "INSERT INTO w3415_gl_events(event_id,provider_event_id,sequence_no,"
        "event_kind,amount_minor,currency,canonical_digest,approval_id)"
        f" VALUES('{event}','{provider}',{seq},'{kind}',{amount},'USD','{'f'*64}',{approval_sql})"
        +suffix+";")


def gl_lines(event,amount=100,credit=None,complete=True):
    if credit is None:credit=amount
    debit=(f"INSERT INTO w3415_gl_lines(event_id,line_no,account_code,side,amount_minor,currency)"
           f" VALUES('{event}',1,'1000','D',{amount},'USD');")
    credit_row=(f"INSERT INTO w3415_gl_lines(event_id,line_no,account_code,side,amount_minor,currency)"
                f" VALUES('{event}',2,'1100','C',{credit},'USD');")
    return debit+"\n"+(credit_row if complete else "")


def fail_exact_lookup(table,key_col,key,extra=""):
    if not re.fullmatch(r"w341[56]_[a-z_]+",table):raise ValueError("table not test allowlisted")
    if key_col not in ("batch_id","event_id"):raise ValueError("unsafe key column")
    return (f"DO $test_guard$ BEGIN IF NOT EXISTS (SELECT 1 FROM {table} "
            f"WHERE {key_col}='{key}' {extra}) THEN "
            f"RAISE EXCEPTION 'W3431 must reject inexact replay' USING ERRCODE='P0001'; "
            f"END IF; END $test_guard$;")


def state_sql(kind,schema):
    if kind=="batch":
        return (f"SET search_path TO {schema}; SELECT "
                "(SELECT COUNT(*) FROM w3416_batch_reviews),"
                "(SELECT COUNT(*) FROM w3416_batch_sources),"
                "(SELECT COUNT(*) FROM w3416_batch_audit);")
    return (f"SET search_path TO {schema}; SELECT "
            "(SELECT COUNT(*) FROM w3415_gl_events),"
            "(SELECT COUNT(*) FROM w3415_gl_lines);")


def get_state(container,kind,schema):
    response=psql(container,state_sql(kind,schema))
    assert_ok(response,"durable state readback")
    parts=[x.strip() for x in response.stdout.decode().splitlines() if re.fullmatch(r"[0-9]+(?:\|[0-9]+){1,2}",x.strip())]
    if len(parts)!=1:raise AssertionError("unexpected state result: "+repr(response.stdout[-500:]))
    return tuple(int(x) for x in parts[0].split("|"))


def tests():
    cases=[]
    B1=make_batch("BATCH-01","BANK-REF-01",MAKER1,CHECKER1,AUDIT1)
    B2=make_batch("BATCH-02","BANK-REF-02",MAKER2,CHECKER2,AUDIT2)
    G1=gl_event("EVT-01","PROV-EVT-01",1)+"\n"+gl_lines("EVT-01")
    G2=gl_event("EVT-02","PROV-EVT-02",2,kind="SETTLED")+"\n"+gl_lines("EVT-02")
    # Each case runs in its own fresh random schema with exact checked-in DDL.
    def case(name,kind,baseline,action,expected_sqlstate,expected_counts):
        cases.append((name,kind,baseline,action,expected_sqlstate,expected_counts))
    case("batch_valid_three_source_and_audit_commit","batch","",B1,None,(1,3,1))
    case("batch_exact_idempotent_header_readback","batch",B1,
         batch_header("BATCH-01",MAKER1,CHECKER1,True)+
         "\n"+fail_exact_lookup("w3416_batch_reviews","batch_id","BATCH-01",
                                "AND maker_approval_id='"+MAKER1+"' AND expected_net_minor=97"),
         None,(1,3,1))
    case("batch_duplicate_maker_unique_violation","batch",B1,
         batch_header("BATCH-02",MAKER1,CHECKER2), "23505",(1,3,1))
    case("batch_maker_non_target_conflict_must_fail_readback","batch",B1,
         batch_header("BATCH-02",MAKER1,CHECKER2,True)+
         "\n"+fail_exact_lookup("w3416_batch_reviews","batch_id","BATCH-02"),
         "P0001",(1,3,1))
    case("batch_checker_non_target_conflict_must_fail_readback","batch",B1,
         batch_header("BATCH-02",MAKER2,CHECKER1,True)+
         "\n"+fail_exact_lookup("w3416_batch_reviews","batch_id","BATCH-02"),
         "P0001",(1,3,1))
    case("batch_bank_reference_unique_violation","batch",B1,
         make_batch("BATCH-02","BANK-REF-01",MAKER2,CHECKER2,AUDIT2),
         "23505",(1,3,1))
    case("batch_missing_audit_deferred_rejection","batch","",
         make_batch("BATCH-01","BANK-REF-01",MAKER1,CHECKER1,AUDIT1,include_audit=False),
         "23514",(0,0,0))
    case("batch_wrong_GL_net_deferred_rejection","batch","",
         make_batch("BATCH-01","BANK-REF-01",MAKER1,CHECKER1,AUDIT1,gl_net=96),
         "23514",(0,0,0))
    case("batch_append_only_rewrite_rejected","batch",B1,
         "UPDATE w3416_batch_reviews SET expected_net_minor=96 WHERE batch_id='BATCH-01';",
         "55000",(1,3,1))
    case("batch_second_independent_valid_commit","batch",B1,B2,None,(2,6,2))
    case("gl_valid_balanced_event_commit","gl","",G1,None,(1,2))
    case("gl_duplicate_provider_unique_violation","gl",G1,
         gl_event("EVT-02","PROV-EVT-01",2), "23505",(1,2))
    case("gl_non_target_provider_conflict_must_fail_readback","gl",G1,
         gl_event("EVT-02","PROV-EVT-01",2,on_conflict=True)+
         "\n"+fail_exact_lookup("w3415_gl_events","event_id","EVT-02"),
         "P0001",(1,2))
    case("gl_non_target_sequence_conflict_must_fail_readback","gl",G1,
         gl_event("EVT-02","PROV-EVT-02",1,on_conflict=True)+
         "\n"+fail_exact_lookup("w3415_gl_events","event_id","EVT-02"),
         "P0001",(1,2))
    case("gl_same_id_changed_amount_must_fail_readback","gl",G1,
         gl_event("EVT-01","PROV-EVT-01",1,amount=200,on_conflict=True)+
         "\n"+fail_exact_lookup("w3415_gl_events","event_id","EVT-01",
                                "AND amount_minor=200"),
         "P0001",(1,2))
    case("gl_unbalanced_credit_deferred_rejection","gl","",
         gl_event("EVT-01","PROV-EVT-01",1)+"\n"+gl_lines("EVT-01",credit=99),
         "23514",(0,0))
    case("gl_missing_credit_deferred_rejection","gl","",
         gl_event("EVT-01","PROV-EVT-01",1)+"\n"+gl_lines("EVT-01",complete=False),
         "23514",(0,0))
    case("gl_append_only_rewrite_rejected","gl",G1,
         "UPDATE w3415_gl_events SET amount_minor=90 WHERE event_id='EVT-01';",
         "55000",(1,2))
    refund=gl_event("EVT-01","PROV-EVT-01",1,kind="REFUNDED",approval=APPROVAL)+"\n"+gl_lines("EVT-01")
    case("gl_approval_reuse_must_fail_readback","gl",refund,
         gl_event("EVT-02","PROV-EVT-02",2,kind="REFUNDED",approval=APPROVAL,on_conflict=True)+
         "\n"+fail_exact_lookup("w3415_gl_events","event_id","EVT-02"),
         "P0001",(1,2))
    case("gl_second_independent_valid_commit","gl",G1,G2,None,(2,4))
    return cases


def execute():
    head,container=require_env()
    version=psql(container,"SHOW server_version_num;")
    assert_ok(version,"PG version query")
    number_candidates=re.findall(r"(?m)^([0-9]{5,6})$",version.stdout.decode())
    if len(number_candidates)!=1 or not 160000<=int(number_candidates[0])<170000:
        raise AssertionError("requires confirmed PostgreSQL 16")
    dtypes={}
    for kind,path in DDL.items():
        text=path.read_text()
        if "__SCHEMA__" not in text or "NOT" not in text.upper():
            raise AssertionError("bad/frozen DDL missing schema token")
        dtypes[kind]={"path":str(path),"sha256":hashlib.sha256(text.encode()).hexdigest(),"raw_sql":text}
    results=[]
    cases=tests()
    if len(cases)!=20 or len({x[0] for x in cases})!=20:
        raise AssertionError("must run exactly twenty distinct SQL adversarial oracles")
    for index,(name,kind,baseline,action,expected_sqlstate,expected_counts) in enumerate(cases,1):
        schema="w3431_"+uuid.uuid4().hex
        if not re.fullmatch("w3431_[a-f0-9]{32}",schema):
            raise AssertionError("invalid disposable schema")
        try:
            setup=f"CREATE SCHEMA {schema}; SET search_path TO {schema};\n"
            setup+=dtypes[kind]["raw_sql"].replace("__SCHEMA__",schema)
            assert_ok(psql(container,setup),"frozen "+kind+" DDL setup")
            if baseline:
                assert_ok(psql(container,f"SET search_path TO {schema}; BEGIN;\n"+baseline+"\nCOMMIT;"),"committed baseline")
            statement=f"SET search_path TO {schema}; BEGIN;\n"+action+"\nCOMMIT;"
            attempt=psql(container,statement)
            observed=sqlstate(attempt)
            if expected_sqlstate is None:
                if observed is not None:raise AssertionError(name+" unexpected SQLSTATE "+observed)
                assert_ok(attempt,name)
            elif observed!=expected_sqlstate:
                raise AssertionError(name+" expected SQLSTATE "+expected_sqlstate+
                                     " observed "+repr(observed)+" "+attempt.stderr.decode(errors="replace")[-700:])
            state=get_state(container,kind,schema)
            if state!=expected_counts:
                raise AssertionError(name+" durable row count mismatch: "+str(state)+
                                     " vs "+str(expected_counts))
            results.append({
                "case_id":"W3431-%02d"%index,"scenario":name,"type":kind,
                "expected_sqlstate":expected_sqlstate or "SUCCESS",
                "observed_sqlstate":observed or "SUCCESS",
                "durable_row_counts":list(state),
                "status":"PASS",
                "source_head":head,
                "independent_reviewer_approved":False,
                "real_money_or_provider_tested":False,
            })
            print(json.dumps({"scenario":name,"case":"W3431-%02d"%index,
                              "sqlstate":observed or "SUCCESS","state":state,"result":"PASS"}),flush=True)
        finally:
            assert_ok(psql(container,f"DROP SCHEMA IF EXISTS {schema} CASCADE;"),"dispose challenge schema")
    evidence={
        "source_head":head,"schema":"W3431-PG16-ADVERSARIAL-CHALLENGE-v1",
        "cases":results,"count":len(results),"passed":len(results),"failed":0,
        "postgres_version_major":16,
        "exact_original_ddl":[{k:v for k,v in item.items() if k!="raw_sql"} for item in dtypes.values()],
        "disposable_service_only":True,
        "actual_reviewers_assigned":0,
        "independent_review_signatures":0,
        "external_witness_or_receiver_verified":False,
        "production_authorized":False,"release_disposition":NO_GO,
    }
    dest=Path("wave34-31-evidence")
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"w3431-pg16-challenges.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"source_head":head,"pg16_adversarial_cases_passed":len(results),
                      "independent_gates_cleared":0,"release_disposition":NO_GO},sort_keys=True))


if __name__=="__main__":
    try:execute()
    except (AssertionError,OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print("W34.31 REVIEW HOLD: "+str(exc),file=sys.stderr)
        sys.exit(1)
