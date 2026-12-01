"""Integration tests use disposable accounts/files and the real subprocess engine."""
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from server import create_app,Settings,COOKIE
from fixtures import make_fixture

PASSWORD='Beta-test-only-unique-2026!'
HEADERS={'X-Piter-Client':'beta'}


class BetaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.fixture=make_fixture(self.root/'fixture.3mf').read_bytes()
        self.app=create_app(Settings(self.root/'data',origin='http://testserver'))
        self.a=TestClient(self.app,base_url='http://testserver')
        self.a.__enter__()
        self.b=TestClient(self.app,base_url='http://testserver')

    def tearDown(self):
        self.b.close();self.a.__exit__(None,None,None);self.tmp.cleanup()

    def register(self,client,email='alice@example.test',name='Alice'):
        r=client.post('/api/auth/register',json={'email':email,'password':PASSWORD,'name':name},headers=HEADERS)
        self.assertEqual(r.status_code,201,r.text)
        data=r.json();return data['csrf'],data['user']

    def wait(self,client,jid):
        limit=time.monotonic()+15
        while time.monotonic()<limit:
            r=client.get('/api/jobs/'+jid)
            self.assertEqual(r.status_code,200,r.text)
            data=r.json()
            if data['status'] in ('done','error'):return data
            time.sleep(.03)
        self.fail('Job timeout in test')

    def upload(self,client,csrf,name='sample.3mf',content=None,expect='done'):
        r=client.post('/api/files',content=self.fixture if content is None else content,
            headers={**HEADERS,'X-CSRF-Token':csrf,'X-File-Name':name})
        self.assertEqual(r.status_code,202,r.text)
        data=r.json();job=self.wait(client,data['job']['id'])
        self.assertEqual(job['status'],expect,job)
        return data['file_id'],job

    def analyze(self,client,csrf,fid):
        r=client.post(f'/api/files/{fid}/analyses',json={'plate':1,'mode':'full'},headers={**HEADERS,'X-CSRF-Token':csrf})
        self.assertEqual(r.status_code,202,r.text)
        job=self.wait(client,r.json()['job']['id'])
        self.assertEqual(job['status'],'done',job)
        return job['report_id'],job

    def test_registration_hash_cookie_login_and_logout(self):
        csrf,user=self.register(self.a)
        row=self.app.state.store.one('SELECT * FROM users WHERE id=?',(user['id'],))
        self.assertTrue(row['password_hash'].startswith('$argon2id$'))
        self.assertNotEqual(row['password_hash'],PASSWORD)
        token=self.a.cookies.get(COOKIE)
        stored=self.app.state.store.one('SELECT * FROM sessions WHERE user_id=?',(user['id'],))
        self.assertEqual(stored['token_hash'],hashlib.sha256(token.encode()).hexdigest())
        self.assertEqual(self.a.get('/api/auth/me').json()['plan'],'beta_free')
        self.assertEqual(self.a.post('/api/auth/logout',headers={**HEADERS,'X-CSRF-Token':csrf}).status_code,200)
        self.assertEqual(self.a.get('/api/auth/me').status_code,401)
        r=self.a.post('/api/auth/login',json={'email':'ALICE@example.test','password':PASSWORD},headers=HEADERS)
        self.assertEqual(r.status_code,200,r.text)
        self.assertNotEqual(token,self.a.cookies.get(COOKIE))
        self.assertIn('HttpOnly',r.headers['set-cookie'])
        self.assertIn('SameSite=lax',r.headers['set-cookie'])

    def test_unauthenticated_requests_blocked(self):
        for path in ('/api/files','/api/reports','/api/jobs','/api/auth/me','/api/example','/api/files/'+'a'*32,'/api/reports/'+'a'*32+'/download'):
            self.assertEqual(self.a.get(path).status_code,401,path)
        self.assertEqual(self.a.post('/api/files',content=self.fixture,headers={**HEADERS,'X-File-Name':'a.3mf'}).status_code,401)

    def test_two_user_file_report_job_and_download_isolation(self):
        ac,au=self.register(self.a)
        bc,bu=self.register(self.b,'bob@example.test','Bob')
        af,aj=self.upload(self.a,ac,'Alice-private.3mf')
        bf,bj=self.upload(self.b,bc,'Bob-private.3mf')
        rid,analysis_job=self.analyze(self.a,ac,af)
        self.assertEqual([f['name'] for f in self.b.get('/api/files').json()['files']],['Bob-private.3mf'])
        self.assertEqual(self.b.get('/api/reports').json()['reports'],[])
        for path in (f'/api/files/{af}',f'/api/files/{af}/download',f'/api/reports/{rid}',f'/api/reports/{rid}/download',f'/api/jobs/{aj["id"]}'):
            self.assertEqual(self.b.get(path,headers={'X-User-Id':au['id']}).status_code,404,path)
        forged={**HEADERS,'X-CSRF-Token':bc,'X-User-Id':au['id']}
        self.assertEqual(self.b.post(f'/api/files/{af}/analyses',json={'plate':1,'user_id':au['id']},headers=forged).status_code,404)
        self.assertEqual(self.b.delete(f'/api/files/{af}',headers=forged).status_code,404)
        self.assertEqual(self.a.get(f'/api/files/{af}/download').content,self.fixture)
        payload=self.a.get('/api/reports/'+rid).json()
        self.assertEqual(payload['analysis']['faces'],24)
        downloaded=self.a.get('/api/reports/'+rid+'/download')
        self.assertEqual(downloaded.status_code,200)
        self.assertNotIn('triangles',downloaded.json()['analysis'])
        self.assertEqual(payload['file'],'Alice-private.3mf')
        self.assertEqual(payload['sha256'],hashlib.sha256(self.fixture).hexdigest())

    def test_csrf_origin_and_host_protection(self):
        csrf,_=self.register(self.a)
        self.assertEqual(self.a.post('/api/auth/logout',headers=HEADERS).status_code,403)
        self.assertEqual(self.a.post('/api/auth/logout',headers={**HEADERS,'X-CSRF-Token':'wrong'}).status_code,403)
        self.assertEqual(self.a.post('/api/auth/logout',headers={**HEADERS,'X-CSRF-Token':csrf,'Origin':'https://evil.example'}).status_code,403)
        self.assertEqual(self.a.post('/api/auth/login',json={}).status_code,403)
        self.assertEqual(self.a.get('/api/health',headers={'Host':'evil.example'}).status_code,400)
        self.assertEqual(self.a.get('/api/auth/me').status_code,200)

    def test_csrf_from_other_user_cannot_be_used(self):
        ac,_=self.register(self.a)
        bc,_=self.register(self.b,'bob@example.test','Bob')
        self.assertEqual(self.a.post('/api/auth/logout',headers={**HEADERS,'X-CSRF-Token':bc}).status_code,403)

    def test_expired_and_revoked_sessions(self):
        csrf,u=self.register(self.a)
        self.app.state.store.execute('UPDATE sessions SET expires_at=0 WHERE user_id=?',(u['id'],))
        self.assertEqual(self.a.get('/api/files').status_code,401)
        self.assertEqual(self.a.get('/api/reports').status_code,401)

    def test_invalid_signup_duplicate_and_invalid_login(self):
        for data in ({'email':'bad','password':PASSWORD,'name':'Test'},{'email':'t@example.test','password':'short','name':'Test'}):
            self.assertEqual(self.a.post('/api/auth/register',json=data,headers=HEADERS).status_code,400)
        self.register(self.a)
        self.assertEqual(self.b.post('/api/auth/register',json={'email':'ALICE@example.test','password':PASSWORD,'name':'Other'},headers=HEADERS).status_code,400)
        for email in ('alice@example.test','unknown@example.test'):
            r=self.b.post('/api/auth/login',json={'email':email,'password':'invalid'},headers=HEADERS)
            self.assertEqual(r.status_code,401)
            self.assertEqual(r.json()['detail'],'E-mail ou senha incorretos.')

    def test_login_rate_limit(self):
        statuses=[]
        for _ in range(10):statuses.append(self.a.post('/api/auth/login',json={'email':'not-found@example.test','password':PASSWORD},headers=HEADERS).status_code)
        self.assertIn(429,statuses)

    def test_upload_validation_quota_and_error_recovery(self):
        csrf,_=self.register(self.a)
        headers={**HEADERS,'X-CSRF-Token':csrf,'X-File-Name':'bad.exe'}
        self.assertEqual(self.a.post('/api/files',content=b'bad',headers=headers).status_code,400)
        fid,job=self.upload(self.a,csrf,'bad.3mf',b'bad zip','error')
        self.assertEqual(self.a.get('/api/files/'+fid).json()['status'],'error')
        valid,_=self.upload(self.a,csrf)
        self.app.state.config.max_files=2
        self.assertEqual(self.a.post('/api/files',content=self.fixture,headers={**headers,'X-File-Name':'next.3mf'}).status_code,413)

    def test_payload_size_and_invalid_identifiers(self):
        csrf,_=self.register(self.a)
        self.app.state.config.max_upload=2
        self.assertEqual(self.a.post('/api/files',content=b'123',headers={**HEADERS,'X-CSRF-Token':csrf,'X-File-Name':'x.3mf'}).status_code,413)
        self.assertEqual(self.a.get('/api/files/not-a-uuid').status_code,404)
        self.assertEqual(self.a.post('/api/auth/login',content=b'x'*4097,headers=HEADERS).status_code,413)

    def test_chunked_auth_body_limit(self):
        def pieces():
            yield b'x'*3000
            yield b'y'*3000
        self.assertEqual(self.a.post('/api/auth/login',content=pieces(),headers=HEADERS).status_code,413)

    def test_restart_preserves_own_session_files_and_reports(self):
        csrf,user=self.register(self.a)
        fid,_=self.upload(self.a,csrf)
        rid,_=self.analyze(self.a,csrf,fid)
        cookies=dict(self.a.cookies)
        self.app.state.jobs.stop()
        restarted=create_app(Settings(self.root/'data',origin='http://testserver'))
        with TestClient(restarted,base_url='http://testserver') as c:
            c.cookies.update(cookies)
            self.assertEqual(c.get('/api/auth/me').json()['user']['id'],user['id'])
            self.assertEqual(c.get('/api/files/'+fid).status_code,200)
            self.assertEqual(c.get('/api/reports/'+rid).status_code,200)

    def test_delete_own_file_cascades_only_own_resources(self):
        ac,au=self.register(self.a)
        bc,bu=self.register(self.b,'bob@example.test','Bob')
        af,_=self.upload(self.a,ac)
        bf,_=self.upload(self.b,bc)
        rid,_=self.analyze(self.a,ac,af)
        report_path=self.app.state.store.path(au['id'],'reports',rid,'.json')
        self.assertTrue(report_path.exists())
        self.assertEqual(self.a.delete('/api/files/'+af,headers={**HEADERS,'X-CSRF-Token':ac}).status_code,200)
        self.assertFalse(report_path.exists())
        self.assertEqual(self.a.get('/api/reports').json()['reports'],[])
        self.assertEqual(self.b.get('/api/files/'+bf).status_code,200)

    def test_invalid_plate_mode_and_duplicate_active_job(self):
        csrf,u=self.register(self.a)
        fid,_=self.upload(self.a,csrf)
        headers={**HEADERS,'X-CSRF-Token':csrf}
        for data in ({'plate':99},{'plate':'bad'},{'mode':'unknown'}):
            self.assertEqual(self.a.post(f'/api/files/{fid}/analyses',json=data,headers=headers).status_code,400)
        first=self.a.post(f'/api/files/{fid}/analyses',json={'plate':1},headers=headers)
        self.assertEqual(first.status_code,202)
        second=self.a.post(f'/api/files/{fid}/analyses',json={'plate':1},headers=headers)
        self.assertEqual(second.status_code,409)
        self.assertEqual(self.wait(self.a,first.json()['job']['id'])['status'],'done')

    def test_worker_memory_limit_and_recovery(self):
        csrf,_=self.register(self.a)
        self.app.state.jobs.memory_mb=1
        fid,job=self.upload(self.a,csrf,expect='error')
        self.assertIn('memória',job['error'])
        self.app.state.jobs.memory_mb=512
        self.upload(self.a,csrf,'retry.3mf')

    def test_worker_timeout(self):
        csrf,_=self.register(self.a)
        self.app.state.jobs.timeout=.001
        fid,job=self.upload(self.a,csrf,expect='error')
        self.assertIn('tempo',job['error'])

    def test_production_secure_cookie_and_https_requirement(self):
        with self.assertRaises(RuntimeError):create_app(Settings(self.root/'bad',origin='http://example.test',production=True))
        prod=create_app(Settings(self.root/'prod',origin='https://example.test',production=True))
        with TestClient(prod,base_url='https://example.test') as client:
            r=client.post('/api/auth/register',json={'email':'p@example.test','password':PASSWORD,'name':'Prod'},headers={**HEADERS,'Origin':'https://example.test'})
            self.assertEqual(r.status_code,201,r.text)
            self.assertIn('Secure',r.headers['set-cookie'])
            self.assertIn('Strict-Transport-Security',r.headers)

    def test_no_secret_or_runtime_static_routes(self):
        for path in ('/runtime/beta.sqlite3','/.env','/store.py','/worker.py'):
            self.assertEqual(self.a.get(path).status_code,404,path)
        self.assertFalse(self.a.get('/api/health').json()['billing_enabled'])


if __name__=='__main__':unittest.main()
