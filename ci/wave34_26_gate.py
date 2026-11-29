#!/usr/bin/env python3
"""Wave34.26 exact-head source and mTLS test-only acceptance gate, NEVER release."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT='07f2cf0516c4d24f6b202b8a5c20d1b2a241e41a'
ALLOWED={
    '.github/workflows/wave34-26-mtls-boundary-ci.yml',
    'ci/wave34_26_mtls_boundary_lab.py',
    'ci/wave34_26_gate.py',
    'docs/audit/wave34/Wave34_26_Transport_Trust_Runbook.md',
    'docs/audit/wave34/Wave34_26_Independent_Review_Matrix.md',
}
FROZEN=[
    'pom.xml',
    'ci/wave34_25_signed_ack_lab.py',
    'ci/wave34_25_gate.py',
    'ci/wave34_24_adversarial_boundary_probe.py',
    'ci/wave34_23_boundary_lab.py',
    'src/test/java/com/revature/repository/jdbc/Wave3422PgFixture.java',
    'src/test/java/com/revature/repository/jdbc/Wave3422DeterministicPgInterleavingTest.java',
    'src/test/java/com/revature/repository/jdbc/Wave34PostgresqlSettlementBatchApprovalTest.java',
    'src/test/java/com/revature/repository/jdbc/Wave34PostgresqlBalancedGlReconciliationTest.java',
    'docs/audit/wave34/wave34_15_DISPOSABLE_balanced_gl.sql',
    'docs/audit/wave34/wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql',
    'docs/audit/wave34/wave34_19_DISPOSABLE_witness_revocation_outbox.sql',
    'docs/audit/wave34/Wave34_25_Independent_Approval_Matrix.md',
]
CASES=['W3426-%02d'%i for i in range(1,15)]

def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()

def sha():
    head=git('rev-parse','HEAD')
    if not re.fullmatch('[0-9a-f]{40}',head) or os.getenv('EXPECTED_HEAD')!=head:
        raise ValueError('exact immutable PR SHA is required')
    return head

def static():
    h=sha()
    subprocess.check_call(['git','merge-base','--is-ancestor',PARENT,h])
    changed=set(filter(None,git('diff','--name-only',PARENT,h).splitlines()))
    if changed!=ALLOWED:raise ValueError('unexpected path additions/removals: '+repr(changed^ALLOWED))
    for p in ALLOWED:
        if not Path(p).is_file():raise ValueError('missing source artifact: '+p)
    for p in FROZEN:
        if git('rev-parse',PARENT+':'+p)!=git('rev-parse',h+':'+p):
            raise ValueError('frozen source changed: '+p)
    for p in ['ci/wave34_26_mtls_boundary_lab.py','ci/wave34_26_gate.py']:
        subprocess.check_call([sys.executable,'-m','py_compile',p])
    doc=Path('docs/audit/wave34/Wave34_26_Transport_Trust_Runbook.md').read_text()
    for term in ('mTLS','NO-GO','NOT RUN','W3422-09','W3422-10','shared administrator'):
        if term.casefold() not in doc.casefold():raise ValueError('missing limitation disclosure '+term)
    code=Path('ci/wave34_26_mtls_boundary_lab.py').read_text()
    for term in ('CERT_REQUIRED','client_role','TLSv1_2','legacy_ghost_ack_rejected'):
        if term not in code:raise ValueError('missing transport check '+term)
    print(json.dumps({'status':'PASS','source_head':h,'changed_paths':sorted(changed),
                      'production_code_modified':False,'independent_custody_verified':False,
                      'release_disposition':'NO-GO'},sort_keys=True))

def evidence():
    h=sha()
    x=json.loads(Path('wave34-26-evidence/w3426-results.json').read_text())
    if x.get('source_head')!=h or x.get('passed')!=14 or x.get('failed')!=0:
        raise ValueError('incorrect exact-head test manifest')
    cases=x.get('cases',[])
    if [c.get('case_id') for c in cases]!=CASES:
        raise ValueError('missing/repeated/extra case')
    if any(c.get('source_head')!=h or c.get('status')!='PASS'
           or c.get('independent_administration_proven') is not False
           or c.get('production_authorized') is not False for c in cases):
        raise ValueError('falsely accepted case')
    for p in ('external_admin_domain_tested','managed_nonexportable_keys_tested',
              'external_witness_worm_tested','production_provider_effect_tested',
              'independent_review_completed','production_authorized'):
        if x.get(p) is not False:raise ValueError('external trust claim prohibited: '+p)
    for p in ('sender_request_signature_required','receiver_signed_ack_required',
              'legacy_ghost_ack_rejected','receiver_inbox_transactional_in_test'):
        if x.get(p) is not True:raise ValueError('unproven required test control: '+p)
    if x.get('release_disposition')!='NO-GO':
        raise ValueError('release authorization must remain NO-GO')
    print(json.dumps({'source_head':h,'mtls_contract_cases_passed':14,
                      'independent_trust_gates_cleared':0,'release_disposition':'NO-GO'},sort_keys=True))

if __name__=='__main__':
    try:
        {'static':static,'evidence':evidence}[sys.argv[1]]()
    except Exception as exc:
        print('W34.26 RELEASE HOLD: '+str(exc),file=sys.stderr)
        sys.exit(1)
