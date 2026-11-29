#!/usr/bin/env python3
"""W34.25 disposable signed-request / signed-ACK contract rehearsal.

Only loopback child processes, temporary SQLite stores, local generated P-256 keys.
NOT independent operator custody, finance authorization, TLS/mTLS or production code.
"""
import base64
import datetime
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DOMAIN = 'W3425_SIGNED_RECEIVER_V1'
SENDER_ID = 'W3425_TEST_SENDER_1'
RECEIVER_ID = 'W3425_TEST_RECEIVER_1'
HEAD = os.environ.get('EXPECTED_HEAD','')


def sha(raw):
    if isinstance(raw,str):raw=raw.encode()
    return hashlib.sha256(raw).hexdigest()


def encode(domain, body):
    return json.dumps({'domain':DOMAIN+':'+domain,'body':body},sort_keys=True,separators=(',',':')).encode()


def keygen(root, name):
    Path(root).mkdir(parents=True,exist_ok=True)
    priv=Path(root)/(name+'.pem');pub=Path(root)/(name+'.pub.pem')
    subprocess.run(['openssl','ecparam','-name','prime256v1','-genkey','-noout','-out',str(priv)],check=True,capture_output=True)
    os.chmod(priv,0o600)
    subprocess.run(['openssl','pkey','-in',str(priv),'-pubout','-out',str(pub)],check=True,capture_output=True)
    return priv,pub


def sign(private, domain, body):
    raw=encode(domain,body)
    p=subprocess.run(['openssl','dgst','-sha256','-sign',str(private)],input=raw,capture_output=True,check=True)
    return {'body':json.loads(json.dumps(body)),'signature':base64.b64encode(p.stdout).decode()}


def verified(public, domain, envelope):
    if not isinstance(envelope,dict) or set(envelope)!={'body','signature'}:
        return False
    if not isinstance(envelope['body'],dict) or not isinstance(envelope['signature'],str):
        return False
    try:
        signature=base64.b64decode(envelope['signature'],validate=True)
        if len(signature)>512:return False
        with tempfile.NamedTemporaryFile() as tmp:
            tmp.write(signature);tmp.flush()
            p=subprocess.run(['openssl','dgst','-sha256','-verify',str(public),'-signature',tmp.name],input=encode(domain,envelope['body']),capture_output=True)
        return p.returncode==0
    except (OSError,ValueError,subprocess.SubprocessError):return False


def db(path):
    conn=sqlite3.connect(path,timeout=5,isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=5000')
    return conn


def request(port,route,payload=None,headers=None):
    url='http://127.0.0.1:%s%s'%(port,route)
    data=json.dumps(payload).encode() if payload is not None else None
    headers={'Content-Type':'application/json',**(headers or {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,data=data,headers=headers,method='POST' if data is not None else 'GET'),timeout=4) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as err:
        return err.code,json.load(err)


def validate_body(body):
    return (isinstance(body,dict) and set(body)=={'message_id','claim_digest','effect_minor','sender_key_id','request_nonce'}
        and isinstance(body['message_id'],str) and re.fullmatch('[A-Za-z0-9_-]{1,72}',body['message_id'])
        and isinstance(body['claim_digest'],str) and re.fullmatch('[0-9a-f]{64}',body['claim_digest'])
        and type(body['effect_minor']) is int and 0<body['effect_minor']<1000000
        and body['sender_key_id']==SENDER_ID
        and isinstance(body['request_nonce'],str) and re.fullmatch('[A-Za-z0-9_-]{1,72}',body['request_nonce']))


def effect_digest(body):
    return sha(encode('EFFECT',{'message_id':body['message_id'], 'claim_digest':body['claim_digest'], 'effect_minor':body['effect_minor']}))


class Receiver(BaseHTTPRequestHandler):
    def log_message(self,*_args):pass
    def respond(self,status,data):
        raw=json.dumps(data,sort_keys=True).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if not self.path.startswith('/status?message_id='):
            return self.respond(404,{'error':'unknown'})
        mid=self.path.split('=',1)[1]
        with db(str(self.server.storage/'receiver.db')) as conn:
            row=conn.execute('SELECT request_digest,effect_digest,receipt,signature FROM inbox WHERE message_id=?',(mid,)).fetchone()
            effect=conn.execute('SELECT effect_minor FROM effects WHERE message_id=?',(mid,)).fetchone()
            count=conn.execute('SELECT COUNT(*) FROM effects').fetchone()[0]
        return self.respond(200,{'has_inbox':row is not None,'has_effect':effect is not None,
                                'effect_minor':effect[0] if effect else None,'effect_count':count})
    def do_POST(self):
        if self.path!='/deliver':return self.respond(404,{'error':'unknown'})
        length=int(self.headers.get('Content-Length','0'))
        if length<=0 or length>8192:return self.respond(413,{'error':'invalid length'})
        try:env=json.loads(self.rfile.read(length))
        except (ValueError,UnicodeDecodeError):return self.respond(400,{'error':'bad json'})
        if not verified(self.server.storage/'sender.pub.pem','REQUEST',env):
            return self.respond(401,{'error':'invalid sender signature'})
        body=env['body']
        if not validate_body(body):return self.respond(422,{'error':'invalid request fields'})
        if self.headers.get('X-Test-Fail-Before-Commit')=='1':
            return self.respond(503,{'error':'test precommit failure'})
        mid=body['message_id'];req_hash=sha(encode('REQUEST',body)); eff=effect_digest(body)
        with db(str(self.server.storage/'receiver.db')) as conn:
            try:
                conn.execute('BEGIN IMMEDIATE')
                old=conn.execute('SELECT request_digest,effect_digest,receipt,signature FROM inbox WHERE message_id=?',(mid,)).fetchone()
                if old:
                    if old[0]!=req_hash or old[1]!=eff:
                        conn.rollback();return self.respond(409,{'error':'changed replay'})
                    receipt=json.loads(old[2]);ack={'body':receipt,'signature':old[3]};result=200
                else:
                    ack_body={'message_id':mid,'request_digest':req_hash,'effect_digest':eff,
                              'receiver_key_id':RECEIVER_ID,'receipt_sequence':1,
                              'recorded_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
                    ack=sign(self.server.storage/'receiver.private.pem','ACK',ack_body)
                    conn.execute('INSERT INTO inbox(message_id,request_digest,effect_digest,receipt,signature) VALUES(?,?,?,?,?)',
                                 (mid,req_hash,eff,json.dumps(ack_body,sort_keys=True),ack['signature']))
                    conn.execute('INSERT INTO effects(message_id,effect_minor) VALUES(?,?)',(mid,body['effect_minor']))
                    conn.commit();result=201
            except Exception:
                conn.rollback();raise
        if self.headers.get('X-Test-Drop-After-Commit')=='1':
            try:self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.connection.close();return
        return self.respond(result,ack)


def serve(storage,port):
    storage=Path(storage)
    with db(str(storage/'receiver.db')) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS inbox (message_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, effect_digest TEXT NOT NULL, receipt TEXT NOT NULL, signature TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS effects (message_id TEXT PRIMARY KEY, effect_minor INTEGER NOT NULL)')
    srv=ThreadingHTTPServer(('127.0.0.1',port),Receiver)
    srv.storage=storage
    srv.serve_forever(poll_interval=0.1)


class Outbox:
    def __init__(self,path,pinned_receiver_pub,revoked_keys=None):
        self.path=str(path);self.pub=Path(pinned_receiver_pub)
        self.revoked_keys=revoked_keys or set()
        with db(self.path) as c:
            c.execute('CREATE TABLE outbox (message_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL,effect_digest TEXT NOT NULL,state TEXT NOT NULL,owner TEXT,generation INTEGER NOT NULL DEFAULT 0,lease_until INTEGER NOT NULL DEFAULT 0,receipt TEXT)')
    def add(self,body):
        assert validate_body(body)
        with db(self.path) as c:
            c.execute("INSERT INTO outbox(message_id,request_digest,effect_digest,state) VALUES(?,?,?,'PENDING')",
                      (body['message_id'],sha(encode('REQUEST',body)),effect_digest(body)))
    def claim(self,mid,owner,now):
        with db(self.path) as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT state,lease_until,generation FROM outbox WHERE message_id=?',(mid,)).fetchone()
            if not row or row[0]=='ACKED' or (row[0]=='CLAIMED' and row[1]>now):
                c.rollback();return None
            gen=row[2]+1
            c.execute("UPDATE outbox SET state='CLAIMED',owner=?,generation=?,lease_until=? WHERE message_id=?",
                      (owner,gen,now+10,mid));c.commit();return gen
    def ack(self,mid,owner,gen,envelope):
        if not verified(self.pub,'ACK',envelope):return False
        body=envelope['body']
        if set(body)!={'message_id','request_digest','effect_digest','receiver_key_id','receipt_sequence','recorded_at'}:
            return False
        if body['receiver_key_id']!=RECEIVER_ID or body['receiver_key_id'] in self.revoked_keys or body['message_id']!=mid or body['receipt_sequence']!=1:
            return False
        with db(self.path) as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT request_digest,effect_digest,state,owner,generation FROM outbox WHERE message_id=?',(mid,)).fetchone()
            if not row or row[2]!='CLAIMED' or row[3]!=owner or row[4]!=gen or row[0]!=body['request_digest'] or row[1]!=body['effect_digest']:
                c.rollback();return False
            c.execute("UPDATE outbox SET state='ACKED',receipt=? WHERE message_id=?",(json.dumps(envelope,sort_keys=True),mid))
            c.commit();return True
    def state(self,mid):
        with db(self.path) as c:return c.execute('SELECT state,generation FROM outbox WHERE message_id=?',(mid,)).fetchone()


class Runner:
    def __init__(self,root):
        self.root=Path(root);self.storage=self.root/'receiver';self.storage.mkdir()
        self.sender_private,self.sender_pub=keygen(self.root/'sender','sender')
        self.receiver_private,self.receiver_pub=keygen(self.storage,'receiver')
        (self.storage/'receiver.private.pem').write_bytes(self.receiver_private.read_bytes())
        (self.storage/'sender.pub.pem').write_bytes(self.sender_pub.read_bytes())
        self.proc=None;self.port=None
    def start(self):
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.proc=subprocess.Popen([sys.executable,__file__,'server',str(self.storage),str(self.port)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            if self.proc.poll() is not None:raise AssertionError(self.proc.stderr.read().decode()[-1000:])
            try:request(self.port,'/status?message_id=health');return
            except (OSError,urllib.error.URLError):time.sleep(0.03)
        raise TimeoutError('receiver not ready')
    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
            self.proc=None
    def sender(self,body):return sign(self.sender_private,'REQUEST',body)
    def send(self,body,headers=None):return request(self.port,'/deliver',self.sender(body),headers)


def run_tests():
    assert os.environ.get('CI')=='true' and os.environ.get('W34_DISPOSABLE_ONLY')=='true','CI-only lab'
    assert re.fullmatch('[0-9a-f]{40}',HEAD),'exact head required'
    cases=[]
    def check(id,fun):
        fun()
        cases.append({'case_id':id,'status':'PASS','source_head':HEAD,'independent_admin_verified':False,'production_authorized':False})
    def body(mid,amount=21):
        return {'message_id':mid,'claim_digest':sha('claim|'+mid),'effect_minor':amount,'sender_key_id':SENDER_ID,'request_nonce':'nonce-'+mid}
    with tempfile.TemporaryDirectory(prefix='w3425_disposable_') as td:
        r=Runner(td);r.start()
        try:
            a=body('MSG-A');out=Outbox(Path(td)/'outbox.db',r.receiver_pub)
            out.add(a);assert out.claim(a['message_id'],'worker1',100)==1
            check('W3425-01',lambda:assert_status(request(r.port,'/deliver',{'body':a,'signature':'not-valid'}),401))
            status,ack=r.send(a);assert status==201
            check('W3425-02',lambda:assert_true(verified(r.receiver_pub,'ACK',ack)))
            def forged_ghost():
                ghost=body('MSG-GHOST');out.add(ghost);assert out.claim('MSG-GHOST','worker1',100)==1
                fake={'body':{'message_id':'MSG-GHOST','request_digest':sha(encode('REQUEST',ghost)),
                              'effect_digest':effect_digest(ghost),'receiver_key_id':RECEIVER_ID,
                              'receipt_sequence':1,'recorded_at':'2026-11-29T00:00:00+00:00'},
                      'signature':base64.b64encode(b'old-sha-receipt').decode()}
                assert not out.ack('MSG-GHOST','worker1',1,fake)
                assert out.state('MSG-GHOST')[0]=='CLAIMED'
                assert not request(r.port,'/status?message_id=MSG-GHOST')[1]['has_inbox']
            check('W3425-03',forged_ghost)
            def tamper_ack():
                bad=json.loads(json.dumps(ack));bad['body']['effect_digest']=sha('different')
                assert not out.ack('MSG-A','worker1',1,bad)
                assert out.state('MSG-A')[0]=='CLAIMED'
            check('W3425-04',tamper_ack)
            def unpinned_signer():
                evil_priv,_=keygen(Path(td)/'attacker','attacker')
                forged=sign(evil_priv,'ACK',ack['body'])
                assert not out.ack('MSG-A','worker1',1,forged)
            check('W3425-05',unpinned_signer)
            def replay():
                s,dup=r.send(a);assert s==200 and dup==ack
                state=request(r.port,'/status?message_id=MSG-A')[1]
                assert state['has_effect'] and state['effect_count']==1
            check('W3425-06',replay)
            check('W3425-07',lambda:assert_status(r.send(body('MSG-A',22)),409))
            def altered_request():
                signed=r.sender(a);signed['body']['effect_minor']=24
                assert_status(request(r.port,'/deliver',signed),401)
            check('W3425-08',altered_request)
            def precommit():
                p=body('MSG-PRE')
                assert_status(r.send(p,{'X-Test-Fail-Before-Commit':'1'}),503)
                assert not request(r.port,'/status?message_id=MSG-PRE')[1]['has_inbox']
                assert_status(r.send(p),201)
            check('W3425-09',precommit)
            def lost_ack():
                p=body('MSG-LOST',37);out.add(p);assert out.claim('MSG-LOST','workerA',100)==1
                try:r.send(p,{'X-Test-Drop-After-Commit':'1'})
                except (http.client.RemoteDisconnected,urllib.error.URLError,OSError):pass
                assert request(r.port,'/status?message_id=MSG-LOST')[1]['has_effect']
                assert out.claim('MSG-LOST','workerB',111)==2
                s,accepted=r.send(p);assert s==200
                assert out.ack('MSG-LOST','workerB',2,accepted)
            check('W3425-10',lost_ack)
            def fence():
                p=body('MSG-FENCE');out.add(p)
                assert out.claim('MSG-FENCE','old',100)==1
                assert out.claim('MSG-FENCE','new',111)==2
                _,signed=r.send(p)
                assert not out.ack('MSG-FENCE','old',1,signed)
                assert out.ack('MSG-FENCE','new',2,signed)
                assert not out.ack('MSG-FENCE','old',1,signed)
            check('W3425-11',fence)
            def restart():
                before=request(r.port,'/status?message_id=MSG-A')[1]
                r.stop();r.start()
                after=request(r.port,'/status?message_id=MSG-A')[1]
                s,again=r.send(a)
                assert before==after and s==200 and again==ack
            check('W3425-12',restart)
            def key_revocation():
                p=body('MSG-REV'); revoked=Outbox(Path(td)/'revoked_outbox.db',r.receiver_pub,{RECEIVER_ID})
                revoked.add(p);assert revoked.claim('MSG-REV','w',100)==1
                _,signed=r.send(p)
                assert verified(r.receiver_pub,'ACK',signed)
                assert not revoked.ack('MSG-REV','w',1,signed)
            check('W3425-13',key_revocation)
            def successful_ack():
                assert out.ack('MSG-A','worker1',1,ack)
                assert out.state('MSG-A')[0]=='ACKED'
                assert not out.ack('MSG-A','worker1',1,ack)
            check('W3425-14',successful_ack)
        finally:r.stop()
    assert [c['case_id'] for c in cases]==['W3425-%02d'%i for i in range(1,15)]
    record={'source_head':HEAD,'test_count':len(cases),'failed':0,'cases':cases,
            'signature_alg':'ECDSA-P256-SHA256','transport':'loopback HTTP no mTLS',
            'receiver_inbox_durable_in_test':True,'authenticated_sender_at_app_layer':True,
            'signed_ack_required_to_advance_outbox':True,'external_operator_independence':False,
            'production_funds_or_provider':False,'real_key_custody_verified':False,
            'production_authorized':False,'release_disposition':'NO-GO'}
    evidence=Path('wave34-25-evidence');evidence.mkdir(exist_ok=True)
    (evidence/'w3425-results.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':len(cases),'source_head':HEAD,'release_disposition':'NO-GO',
                      'independent_controls_cleared':0,'status':'TEST_ONLY_PASS'}))


def assert_status(result,expected):
    assert result[0]==expected,(expected,result)

def assert_true(value):
    assert value

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='server':
        assert os.environ.get('W34_DISPOSABLE_ONLY')=='true' and os.environ.get('CI')=='true'
        serve(sys.argv[2],int(sys.argv[3]))
    elif len(sys.argv)>1 and sys.argv[1]=='test':run_tests()
    else:raise SystemExit('usage: script server dir port | test')
