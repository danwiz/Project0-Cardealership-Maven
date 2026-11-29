#!/usr/bin/env python3
"""W34.25 source-custody and synthetic signed-ACK QA gate; NOT release approval."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PARENT = '522b4cbbbe59fc25d30dc9a4b2e935505edcb230'
FILES = {
    'ci/wave34_25_signed_ack_lab.py',
    'ci/wave34_25_gate.py',
    '.github/workflows/wave34-25-signed-ack-ci.yml',
    'docs/audit/wave34/Wave34_25_Signed_Receiver_Contract_Runbook.md',
    'docs/audit/wave34/Wave34_25_Independent_Approval_Matrix.md',
}
FROZEN = [
    'pom.xml',
    'ci/wave34_23_boundary_lab.py',
    'ci/wave34_24_adversarial_boundary_probe.py',
    'ci/wave34_24_gate.py',
    'src/test/java/com/revature/repository/jdbc/Wave3422PgFixture.java',
    'src/test/java/com/revature/repository/jdbc/Wave3422DeterministicPgInterleavingTest.java',
    'src/test/java/com/revature/repository/jdbc/Wave34PostgresqlSettlementBatchApprovalTest.java',
    'src/test/java/com/revature/repository/jdbc/Wave34PostgresqlBalancedGlReconciliationTest.java',
    'docs/audit/wave34/wave34_15_DISPOSABLE_balanced_gl.sql',
    'docs/audit/wave34/wave34_16_DISPOSABLE_settlement_batch_reconciliation.sql',
    'docs/audit/wave34/wave34_19_DISPOSABLE_witness_revocation_outbox.sql',
    'docs/audit/wave34/Wave34_24_Independent_Trust_Gate_Register.md',
]
CASES = ['W3425-%02d'%n for n in range(1,15)]

def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()

def head():
    h=git('rev-parse','HEAD')
    if not re.fullmatch('[a-f0-9]{40}',h) or h!=os.getenv('EXPECTED_HEAD'):
        raise ValueError('immutable exact head required')
    return h

def static():
    h=head()
    subprocess.check_call(['git','merge-base','--is-ancestor',PARENT,h])
    changed=set(filter(None,git('diff','--name-only',PARENT,h).splitlines()))
    if changed != FILES:
        raise ValueError('unexpected path changes: '+repr(changed^FILES))
    for name in FILES:
        if not Path(name).is_file():raise ValueError('missing '+name)
    for path in FROZEN:
        if git('rev-parse',PARENT+':'+path)!=git('rev-parse',h+':'+path):
            raise ValueError('frozen artifact changed: '+path)
    for name in ('ci/wave34_25_signed_ack_lab.py','ci/wave34_25_gate.py'):
        subprocess.check_call([sys.executable,'-m','py_compile',name])
    doc=Path('docs/audit/wave34/Wave34_25_Signed_Receiver_Contract_Runbook.md').read_text()
    for marker in ('NO-GO','NOT RUN','ECDSA','W3422-09','W3422-10','mTLS'):
        if marker not in doc:raise ValueError('runbook misses release limitation '+marker)
    code=Path('ci/wave34_25_signed_ack_lab.py').read_text()
    if any(case not in code for case in CASES):
        raise ValueError('expected 14 exact case identifiers')
    print(json.dumps({'source_sha':h,'custody':'PASS','changed_paths':sorted(changed),
                      'production_code_changed':False,'release_disposition':'NO-GO'},sort_keys=True))

def evidence():
    h=head()
    report=json.loads(Path('wave34-25-evidence/w3425-results.json').read_text())
    if report.get('source_head')!=h or report.get('test_count')!=14 or report.get('failed')!=0:
        raise ValueError('incomplete or wrong-SHA signed-ACK report')
    cases=report.get('cases',[])
    if [c.get('case_id') for c in cases]!=CASES:
        raise ValueError('missing/repeated receipt scenarios')
    if any(c.get('status')!='PASS' or c.get('source_head')!=h or
            c.get('production_authorized') is not False or
            c.get('independent_admin_verified') is not False for c in cases):
        raise ValueError('case did not pass or falsely claims independent authority')
    for flag in ('external_operator_independence','production_funds_or_provider',
                 'real_key_custody_verified','production_authorized'):
        if report.get(flag) is not False:
            raise ValueError('false operational independence claim: '+flag)
    if report.get('receiver_inbox_durable_in_test') is not True or \
       report.get('authenticated_sender_at_app_layer') is not True or \
       report.get('signed_ack_required_to_advance_outbox') is not True or \
       report.get('release_disposition')!='NO-GO':
        raise ValueError('protocol contract not demonstrated or release gate mislabeled')
    print(json.dumps({'source_sha':h,'signed_ack_cases_passed':14,
                      'real_independent_controls_cleared':0,'release_disposition':'NO-GO'},sort_keys=True))

if __name__=='__main__':
    try:
        {'static':static,'evidence':evidence}[sys.argv[1]]()
    except Exception as e:
        print('W34.25 RELEASE HOLD: '+str(e),file=sys.stderr)
        sys.exit(1)
