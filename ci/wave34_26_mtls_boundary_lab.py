#!/usr/bin/env python3
"""Wave34.26 disposable mutual-TLS + signed-ACK boundary proof.

Imports the unchanged W34.25 signed request/ACK implementation. Runs an HTTPS
receiver in a child process with client certificate verification and role checks.
All CAs, private keys, processes and stores remain under ONE CI administrator.
This is NOT independent operational custody or production use.
"""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import wave34_25_signed_ack_lab as prior

SOURCE = os.environ.get('EXPECTED_HEAD', '')
EXPECTED_CASES = ['W3426-%02d' % n for n in range(1, 15)]
PRIMARY_ROLE = 'W3426-TEST-PRIMARY'
OTHER_ROLE = 'W3426-TEST-UNAUTHORIZED'


def openssl(*args):
    p = subprocess.run(['openssl', *map(str, args)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError('disposable openssl fixture failure: ' + p.stderr[-600:])


def create_ca(base, name):
    path = Path(base)/name
    path.mkdir(parents=True, exist_ok=True)
    key, crt = path/'ca.key', path/'ca.pem'
    openssl('req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
            '-nodes','-sha256','-days','1','-subj','/CN=W3426-TEST-CA-'+name,
            '-addext','basicConstraints=critical,CA:TRUE',
            '-addext','keyUsage=critical,keyCertSign,cRLSign',
            '-keyout',key,'-out',crt)
    os.chmod(key, 0o600)
    return key,crt


def create_identity(base,ca_key,ca_crt,name,role,server=False):
    directory=Path(base)/name
    directory.mkdir(parents=True, exist_ok=True)
    key=directory/'tls.key'; csr=directory/'tls.csr';crt=directory/'tls.pem'
    subject='/CN=localhost' if server else '/CN='+role
    openssl('req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
            '-nodes','-subj',subject,'-keyout',key,'-out',csr)
    os.chmod(key,0o600)
    ext=directory/'extensions.cnf'
    ext.write_text(
        'basicConstraints=critical,CA:FALSE\n'
        'keyUsage=critical,digitalSignature\n'
        'extendedKeyUsage='+('serverAuth' if server else 'clientAuth')+'\n'
        'subjectAltName='+('DNS:localhost,IP:127.0.0.1' if server
                            else 'URI:spiffe://test.invalid/w3426/'+name)+'\n')
    openssl('x509','-req','-in',csr,'-CA',ca_crt,'-CAkey',ca_key,
            '-CAcreateserial','-out',crt,'-days','1','-sha256','-extfile',ext)
    return key,crt


def client_context(cafile,crt=None,key=None):
    ctx=ssl.create_default_context(ssl.Purpose.SERVER_AUTH,cafile=str(cafile))
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.check_hostname=True
    if crt and key:ctx.load_cert_chain(certfile=str(crt),keyfile=str(key))
    return ctx


def https(port, context, route, body=None, headers=None):
    payload=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request('https://127.0.0.1:%d%s'%(port,route),
                               data=payload,method='POST' if payload is not None else 'GET',
                               headers={'Content-Type':'application/json',**(headers or {})})
    try:
        with urllib.request.urlopen(req,context=context,timeout=4) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as failure:
        return failure.code,json.load(failure)


class CertificateBoundReceiver(prior.Receiver):
    def client_role(self):
        peer=self.connection.getpeercert()
        for rdn in peer.get('subject',()):
            for k,v in rdn:
                if k=='commonName':return v
        return None
    def do_GET(self):
        if self.client_role()!=PRIMARY_ROLE:
            return self.respond(403,{'error':'client role not authorized'})
        return super().do_GET()
    def do_POST(self):
        if self.client_role()!=PRIMARY_ROLE:
            return self.respond(403,{'error':'client role not authorized'})
        return super().do_POST()


def serve(storage,port,server_crt,server_key,ca_crt):
    storage=Path(storage)
    with prior.db(str(storage/'receiver.db')) as c:
        c.execute('CREATE TABLE IF NOT EXISTS inbox (message_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, effect_digest TEXT NOT NULL, receipt TEXT NOT NULL, signature TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS effects (message_id TEXT PRIMARY KEY, effect_minor INTEGER NOT NULL)')
    srv=ThreadingHTTPServer(('127.0.0.1',int(port)),CertificateBoundReceiver)
    srv.storage=storage
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.verify_mode=ssl.CERT_REQUIRED
    context.load_verify_locations(cafile=str(ca_crt))
    context.load_cert_chain(certfile=str(server_crt),keyfile=str(server_key))
    srv.socket=context.wrap_socket(srv.socket,server_side=True)
    srv.serve_forever(poll_interval=0.1)


class Lab:
    def __init__(self,root):
        self.root=Path(root)
        self.storage=self.root/'receiver';self.storage.mkdir()
        self.sender_key,self.sender_public=prior.keygen(self.root/'primary-signer','sender')
        self.receiver_key,self.receiver_public=prior.keygen(self.storage,'receiver')
        shutil.copyfile(self.receiver_key,self.storage/'receiver.private.pem')
        shutil.copyfile(self.sender_public,self.storage/'sender.pub.pem')
        ca_key,self.ca_crt=create_ca(self.root/'certs','trusted')
        _,self.rogue_ca=create_ca(self.root/'certs','rogue')
        rogue_key=self.root/'certs'/'rogue'/'ca.key'
        self.server_key,self.server_crt=create_identity(
            self.root/'certs',ca_key,self.ca_crt,'server','localhost',server=True)
        self.primary_key,self.primary_crt=create_identity(
            self.root/'certs',ca_key,self.ca_crt,'primary',PRIMARY_ROLE)
        self.other_key,self.other_crt=create_identity(
            self.root/'certs',ca_key,self.ca_crt,'other',OTHER_ROLE)
        self.rogue_key,self.rogue_crt=create_identity(
            self.root/'certs',rogue_key,self.rogue_ca,'untrusted','W3426-ROGUE')
        self.good=client_context(self.ca_crt,self.primary_crt,self.primary_key)
        self.no_cert=client_context(self.ca_crt)
        self.other=client_context(self.ca_crt,self.other_crt,self.other_key)
        self.rogue=client_context(self.ca_crt,self.rogue_crt,self.rogue_key)
        self.bad_server=client_context(self.rogue_ca,self.primary_crt,self.primary_key)
        self.port=None;self.process=None
        self.start()

    def start(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));self.port=sock.getsockname()[1]
        self.process=subprocess.Popen(
            [sys.executable,__file__,'server',str(self.storage),str(self.port),
             str(self.server_crt),str(self.server_key),str(self.ca_crt)],
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            if self.process.poll() is not None:
                raise RuntimeError('receiver server exited: '+self.process.stderr.read().decode()[-800:])
            try:
                https(self.port,self.good,'/status?message_id=health')
                return
            except (OSError,urllib.error.URLError):time.sleep(0.04)
        raise TimeoutError('mTLS receiver did not start')

    def stop(self):
        if self.process:
            self.process.terminate()
            try:self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
            self.process=None

    def signed(self,body):
        return prior.sign(self.sender_key,'REQUEST',body)

    def deliver(self,body,headers=None):
        return https(self.port,self.good,'/deliver',self.signed(body),headers)

    def status(self,message_id):
        return https(self.port,self.good,'/status?message_id='+message_id)[1]


def tassert(result,expected):
    assert result[0]==expected, (result,expected)


def tls_blocked(fn):
    try:fn()
    except (OSError,ssl.SSLError,urllib.error.URLError):
        return
    raise AssertionError('TLS connection should have been refused')


def run():
    assert os.environ.get('CI')=='true' and os.environ.get('W34_DISPOSABLE_ONLY')=='true'
    assert re.fullmatch('[0-9a-f]{40}',SOURCE),'exact GitHub SHA required'
    cases=[]
    def check(number,fun):
        fun()
        cases.append({'case_id':'W3426-%02d'%number,'status':'PASS',
                      'source_head':SOURCE,'independent_administration_proven':False,
                      'production_authorized':False})

    def message(mid,amount=19):
        return {'message_id':mid,'claim_digest':prior.sha('claim|'+mid),
                'effect_minor':amount,'sender_key_id':prior.SENDER_ID,
                'request_nonce':'nonce-'+mid}

    with tempfile.TemporaryDirectory(prefix='w3426_disposable_') as root:
        lab=Lab(root)
        out=prior.Outbox(Path(root)/'outbox.db',lab.receiver_public)
        try:
            check(1,lambda:tls_blocked(
                lambda:https(lab.port,lab.no_cert,'/status?message_id=none')))
            check(2,lambda:tls_blocked(
                lambda:https(lab.port,lab.rogue,'/status?message_id=none')))
            check(3,lambda:tassert(
                https(lab.port,lab.other,'/status?message_id=none'),403))
            check(4,lambda:tls_blocked(
                lambda:https(lab.port,lab.bad_server,'/status?message_id=none')))
            first=message('MSG-TLS-PRIMARY')
            out.add(first)
            assert out.claim(first['message_id'],'worker-A',100)==1
            status,ack=lab.deliver(first)
            def accepted():
                assert status==201 and prior.verified(lab.receiver_public,'ACK',ack)
                assert lab.status(first['message_id'])['has_effect']
            check(5,accepted)
            check(6,lambda:tassert(https(lab.port,lab.good,'/deliver',{'body':first,'signature':'bad'}),401))
            def signed_request_tamper():
                env=lab.signed(first);env['body']['effect_minor']+=1
                tassert(https(lab.port,lab.good,'/deliver',env),401)
            check(7,signed_request_tamper)
            def old_hash_forgery():
                ghost=message('MSG-NEVER-DELIVERED')
                out.add(ghost);assert out.claim(ghost['message_id'],'worker-B',100)==1
                forged={'body':{'message_id':ghost['message_id'],
                                'request_digest':prior.sha(prior.encode('REQUEST',ghost)),
                                'effect_digest':prior.effect_digest(ghost),
                                'receiver_key_id':prior.RECEIVER_ID,
                                'receipt_sequence':1,'recorded_at':'2026-11-29T00:00:00Z'},
                        'signature':base64.b64encode(b'legacy-hash').decode()}
                assert not out.ack(ghost['message_id'],'worker-B',1,forged)
                assert out.state(ghost['message_id'])[0]=='CLAIMED'
                assert not lab.status(ghost['message_id'])['has_inbox']
            check(8,old_hash_forgery)
            def exact_replay():
                status,dup=lab.deliver(first)
                assert status==200 and dup==ack
                assert lab.status(first['message_id'])['effect_count']==1
            check(9,exact_replay)
            check(10,lambda:tassert(lab.deliver(message(first['message_id'],21)),409))
            def lost_ack():
                second=message('MSG-LOST-ACK',37)
                out.add(second);assert out.claim(second['message_id'],'worker-A',100)==1
                try:lab.deliver(second,{'X-Test-Drop-After-Commit':'1'})
                except (OSError,urllib.error.URLError):pass
                assert lab.status(second['message_id'])['has_effect']
                assert out.claim(second['message_id'],'worker-B',111)==2
                status,signed=lab.deliver(second)
                assert status==200 and out.ack(second['message_id'],'worker-B',2,signed)
            check(11,lost_ack)
            def signature_tamper():
                changed=json.loads(json.dumps(ack))
                changed['body']['effect_digest']=prior.sha('tampered')
                assert not out.ack(first['message_id'],'worker-A',1,changed)
            check(12,signature_tamper)
            def accepted_ack():
                assert out.ack(first['message_id'],'worker-A',1,ack)
                assert out.state(first['message_id'])[0]=='ACKED'
            check(13,accepted_ack)
            def restart_durable():
                before=lab.status(first['message_id'])
                lab.stop();lab.start()
                after=lab.status(first['message_id'])
                status,same=lab.deliver(first)
                assert before==after and status==200 and same==ack
            check(14,restart_durable)
        finally:lab.stop()

    assert [c['case_id'] for c in cases]==EXPECTED_CASES
    evidence={
        'source_head':SOURCE,'cases':cases,'passed':len(cases),'failed':0,
        'transport':'TLS client certificate required and verified against ephemeral test CA',
        'role_policy':'test_client_certificate_CN_allowlist',
        'sender_request_signature_required':True,
        'receiver_signed_ack_required':True,
        'legacy_ghost_ack_rejected':True,
        'receiver_inbox_transactional_in_test':True,
        'external_admin_domain_tested':False,
        'managed_nonexportable_keys_tested':False,
        'external_witness_worm_tested':False,
        'production_provider_effect_tested':False,
        'independent_review_completed':False,
        'production_authorized':False,
        'release_disposition':'NO-GO',
    }
    outdir=Path('wave34-26-evidence')
    outdir.mkdir(exist_ok=True)
    (outdir/'w3426-results.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'source_head':SOURCE,'passed':len(cases),
                      'real_independent_trust_gates_cleared':0,
                      'release_disposition':'NO-GO','status':'TEST_ONLY_PASS'},sort_keys=True))


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='server':
        assert os.environ.get('CI')=='true' and os.environ.get('W34_DISPOSABLE_ONLY')=='true'
        serve(sys.argv[2],int(sys.argv[3]),sys.argv[4],sys.argv[5],sys.argv[6])
    elif len(sys.argv)>1 and sys.argv[1]=='test':run()
    else:raise SystemExit('usage: script server storage port crt key ca | test')
