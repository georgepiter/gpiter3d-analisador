"""Free, single-host beta. Authentication and object authorization on every API."""
import hashlib
import asyncio
import hmac
import json
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool

from jobs import Jobs
from store import AuthError, Store, SESSION_SECONDS

ROOT=Path(__file__).resolve().parent
COOKIE='piter_session'


@dataclass
class Settings:
    data_dir: Path
    origin: str='http://127.0.0.1:8769'
    production: bool=False
    max_upload: int=160*1024**2
    quota_bytes: int=500*1024**2
    max_files: int=10
    max_reports: int=30
    worker_timeout: int=120
    worker_memory_mb: int=512

    @classmethod
    def env(cls):
        production=os.getenv('PITER_ENV','development')=='production'
        origin=os.getenv('PITER_ORIGIN','http://127.0.0.1:8769').rstrip('/')
        if production and not origin.startswith('https://'):
            raise RuntimeError('Produção exige PITER_ORIGIN com HTTPS.')
        return cls(Path(os.getenv('PITER_DATA_DIR',str(ROOT/'runtime'))),origin,production)


def create_app(settings=None):
    config=settings or Settings.env()
    if config.production and not config.origin.startswith('https://'):
        raise RuntimeError('Produção exige HTTPS.')
    store=Store(config.data_dir)
    jobs=Jobs(store,timeout=config.worker_timeout,memory_mb=config.worker_memory_mb)
    upload_lock=threading.Lock()
    auth_slots=asyncio.Semaphore(2)
    parsed=urlsplit(config.origin)
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.path not in ('','/'):
        raise RuntimeError('PITER_ORIGIN inválido.')
    allowed_origins={config.origin}
    if not config.production:allowed_origins|={'http://127.0.0.1:8769','http://localhost:8769'}

    @asynccontextmanager
    async def lifespan(app):
        jobs.start()
        yield
        await run_in_threadpool(jobs.stop)

    app=FastAPI(title='GPiter3D Beta',version='2.0.0-beta',lifespan=lifespan,
                docs_url=None,redoc_url=None,openapi_url=None)
    app.state.store=store;app.state.jobs=jobs;app.state.config=config
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=list({parsed.hostname,'127.0.0.1','localhost'} if not config.production else {parsed.hostname}))

    @app.middleware('http')
    async def boundary(request,call_next):
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin=request.headers.get('origin')
            if (origin and origin not in allowed_origins) or request.headers.get('x-piter-client')!='beta':
                return JSONResponse({'detail':'Origem de requisição inválida.'},403)
            try:n=int(request.headers.get('content-length','0'))
            except ValueError:return JSONResponse({'detail':'Tamanho inválido.'},400)
            cap=config.max_upload if request.url.path=='/api/files' else 4096
            if n<0 or n>cap:return JSONResponse({'detail':'Arquivo ou pedido excede o limite.'},413)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        if config.production:response.headers['Strict-Transport-Security']='max-age=31536000'
        return response

    def identity(request,mutate=False):
        token=request.cookies.get(COOKIE,'')
        user=store.session(token)
        if not user:raise HTTPException(401,'Entre na sua conta para continuar.')
        if mutate and not hmac.compare_digest(request.headers.get('x-csrf-token',''),store.csrf(token)):
            raise HTTPException(403,'Sessão de segurança inválida. Atualize a página.')
        return user,token

    def owned(request,table,rid,mutate=False):
        user,token=identity(request,mutate)
        resource=store.owned(table,rid,user['id'])
        if not resource:raise HTTPException(404,'Recurso não encontrado.')
        return user,resource

    async def body(request):
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>4096:raise HTTPException(413,'Pedido muito grande.')
            raw.extend(chunk)
        try:data=json.loads(raw)
        except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Pedido inválido.') from None
        if not isinstance(data,dict):raise HTTPException(400,'Pedido inválido.')
        return data

    def auth_limit(request,category,email=''):
        ip=request.client.host if request.client else 'unknown'
        if not store.rate_limit(category+':'+ip,10 if category=='register' else 20):
            raise HTTPException(429,'Muitas tentativas. Aguarde alguns minutos.')
        if email and not store.rate_limit('credentials:'+ip+':'+str(email).casefold(),8):
            raise HTTPException(429,'Muitas tentativas. Aguarde alguns minutos.')

    def signed_in(response,user):
        token=store.new_session(user['id'])
        response.set_cookie(COOKIE,token,httponly=True,secure=config.production,
            samesite='lax',max_age=SESSION_SECONDS,path='/')
        return token

    @app.get('/')
    def index():return FileResponse(ROOT/'index.html',media_type='text/html')

    @app.get('/{asset}')
    def asset(asset):
        media={'app.js':'text/javascript','beta.js':'text/javascript','style.css':'text/css','beta.css':'text/css'}
        if asset not in media:raise HTTPException(404,'Não encontrado.')
        return FileResponse(ROOT/asset,media_type=media[asset])

    @app.get('/api/health')
    def health():return {'application':'GPiter3D','version':'2.0-beta','billing_enabled':False}

    @app.post('/api/auth/register',status_code=201)
    async def register(request:Request):
        data=await body(request)
        auth_limit(request,'register')
        try:
            async with auth_slots:user=await run_in_threadpool(store.register,data.get('email'),data.get('password'),data.get('name'))
        except AuthError as exc:raise HTTPException(400,str(exc)) from None
        response=JSONResponse({},status_code=201)
        token=signed_in(response,user)
        response.body=json.dumps({'user':user,'csrf':store.csrf(token),'plan':'beta_free','email_verified':False}).encode()
        response.headers['content-length']=str(len(response.body))
        return response

    @app.post('/api/auth/login')
    async def login(request:Request):
        data=await body(request)
        auth_limit(request,'login',data.get('email',''))
        try:
            async with auth_slots:user=await run_in_threadpool(store.login,data.get('email'),data.get('password'))
        except AuthError as exc:raise HTTPException(401,str(exc)) from None
        store.logout(request.cookies.get(COOKIE,''))
        response=JSONResponse({})
        token=signed_in(response,user)
        response.body=json.dumps({'user':user,'csrf':store.csrf(token),'plan':'beta_free','email_verified':False}).encode()
        response.headers['content-length']=str(len(response.body))
        return response

    @app.get('/api/auth/me')
    def me(request:Request):
        user,token=identity(request)
        return {'user':user,'csrf':store.csrf(token),'plan':'beta_free','email_verified':False}

    @app.post('/api/auth/logout')
    def logout(request:Request):
        user,token=identity(request,True)
        store.logout(token)
        response=JSONResponse({'ok':True})
        response.delete_cookie(COOKIE,path='/',httponly=True,secure=config.production,samesite='lax')
        return response

    @app.get('/api/files')
    def files(request:Request):
        user,_=identity(request)
        rows=store.all('SELECT id,name,bytes,sha256,status,created_at FROM files WHERE user_id=? ORDER BY created_at DESC',(user['id'],))
        return {'files':rows,'usage_bytes':sum(f['bytes'] for f in rows),'quota_bytes':config.quota_bytes,'max_files':config.max_files,'max_upload':config.max_upload}

    @app.get('/api/example')
    def example(request:Request):
        identity(request)
        return FileResponse(ROOT/'exemplo.3mf',filename='Amostra-GPiter3D.3mf',media_type='application/octet-stream')

    @app.get('/api/jobs')
    def activity(request:Request):
        user,_=identity(request)
        return {'jobs':store.all('SELECT id,file_id,kind,status,error,created_at FROM jobs WHERE user_id=? ORDER BY created_at DESC LIMIT 20',(user['id'],))}

    @app.post('/api/files',status_code=202)
    async def upload(request:Request):
        user,_=identity(request,True)
        if not upload_lock.acquire(False):raise HTTPException(409,'Há outro envio em andamento. Tente novamente em instantes.')
        target=None;created=None
        try:
            try:size=int(request.headers.get('content-length','0'))
            except ValueError:raise HTTPException(400,'Tamanho inválido.') from None
            if not 0<size<=config.max_upload:raise HTTPException(413,'Importação até 160 MB.')
            name=Path(unquote(request.headers.get('x-file-name','')).replace('\\','/')).name.strip()
            if not name or len(name)>180 or any(ord(c)<32 for c in name):raise HTTPException(400,'Nome de arquivo inválido.')
            ext=Path(name).suffix.lower()
            if ext not in ('.3mf','.gcode'):raise HTTPException(400,'Use .3mf ou .gcode.')
            usage=store.one('SELECT COUNT(*) n,COALESCE(SUM(bytes),0) total FROM files WHERE user_id=?',(user['id'],))
            if usage['n']>=config.max_files or usage['total']+size>config.quota_bytes:
                raise HTTPException(413,'Limite de armazenamento do beta atingido. Exclua um arquivo seu para liberar espaço.')
            if store.one("SELECT id FROM jobs WHERE user_id=? AND status IN ('queued','running')",(user['id'],)):
                raise HTTPException(409,'Aguarde sua tarefa em andamento.')
            fid=uuid.uuid4().hex
            target=store.path(user['id'],'files',fid,ext)
            h=hashlib.sha256();received=0
            with target.open('xb') as f:
                async for chunk in request.stream():
                    received+=len(chunk)
                    if received>size:raise HTTPException(413,'Tamanho do arquivo inconsistente.')
                    f.write(chunk);h.update(chunk)
            if received!=size:raise HTTPException(400,'Envio incompleto.')
            store.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?)',(fid,user['id'],name,ext,received,h.hexdigest(),'processing',None,time.time()))
            created=fid
            try:job=jobs.submit(user['id'],fid,'catalog')
            except ValueError as exc:raise HTTPException(409,str(exc)) from None
            return {'file_id':fid,'job':job}
        except BaseException:
            if created:store.execute('DELETE FROM files WHERE id=? AND user_id=?',(created,user['id']))
            if target:target.unlink(missing_ok=True)
            raise
        finally:upload_lock.release()

    @app.get('/api/files/{fid}')
    def file_detail(fid:str,request:Request):
        user,file=owned(request,'files',fid)
        file.pop('user_id',None)
        file['catalog']=json.loads(file['catalog']) if file['catalog'] else None
        return file

    @app.get('/api/files/{fid}/download')
    def download_file(fid:str,request:Request):
        user,file=owned(request,'files',fid)
        path=store.path(user['id'],'files',fid,file['ext'])
        if not path.exists():raise HTTPException(404,'Arquivo não encontrado.')
        return FileResponse(path,filename=file['name'],media_type='application/octet-stream')

    @app.delete('/api/files/{fid}')
    def delete_file(fid:str,request:Request):
        user,file=owned(request,'files',fid,True)
        if store.one("SELECT id FROM jobs WHERE file_id=? AND status IN ('queued','running')",(fid,)):
            raise HTTPException(409,'Aguarde o processamento deste arquivo.')
        reports=store.all('SELECT id FROM reports WHERE file_id=? AND user_id=?',(fid,user['id']))
        store.execute('DELETE FROM files WHERE id=? AND user_id=?',(fid,user['id']))
        store.path(user['id'],'files',fid,file['ext']).unlink(missing_ok=True)
        for report in reports:store.path(user['id'],'reports',report['id'],'.json').unlink(missing_ok=True)
        return {'ok':True}

    @app.post('/api/files/{fid}/analyses',status_code=202)
    async def analyze(fid:str,request:Request):
        user,file=owned(request,'files',fid,True)
        if file['status']!='ready':raise HTTPException(409,'O arquivo ainda não foi importado corretamente.')
        data=await body(request)
        mode=data.get('mode','full')
        if mode not in ('full','slicer'):raise HTTPException(400,'Modo inválido.')
        try:plate=int(data.get('plate',1))
        except (ValueError,TypeError):raise HTTPException(400,'Bandeja inválida.') from None
        catalog=json.loads(file['catalog'])
        if not any(p['id']==plate for p in catalog['plates']):raise HTTPException(400,'Bandeja inexistente.')
        n=store.one('SELECT COUNT(*) n FROM reports WHERE user_id=?',(user['id'],))['n']
        if n>=config.max_reports:raise HTTPException(413,'Limite de relatórios do beta atingido. Exclua um arquivo antigo para liberar seus relatórios.')
        try:job=jobs.submit(user['id'],fid,plate=plate,mode=mode)
        except ValueError as exc:raise HTTPException(409,str(exc)) from None
        return {'job':job}

    @app.get('/api/jobs/{jid}')
    def job(jid:str,request:Request):
        user,row=owned(request,'jobs',jid)
        row.pop('user_id',None)
        report=store.one('SELECT id FROM reports WHERE job_id=? AND user_id=?',(jid,user['id']))
        row['report_id']=report['id'] if report else None
        return row

    @app.get('/api/reports')
    def reports(request:Request):
        user,_=identity(request)
        rows=store.all('SELECT r.id,r.file_id,r.plate,r.mode,r.created_at,f.name AS file_name FROM reports r JOIN files f ON r.file_id=f.id WHERE r.user_id=? ORDER BY r.created_at DESC',(user['id'],))
        return {'reports':rows}

    def report_payload(rid,request):
        user,row=owned(request,'reports',rid)
        path=store.path(user['id'],'reports',rid,'.json')
        if not path.exists():raise HTTPException(404,'Relatório não encontrado.')
        return json.loads(path.read_text(encoding='utf-8'))

    @app.get('/api/reports/{rid}')
    def report(rid:str,request:Request):return report_payload(rid,request)

    @app.get('/api/reports/{rid}/download')
    def report_download(rid:str,request:Request):
        data=report_payload(rid,request)
        r=data['analysis'];r.pop('triangles',None)
        if r.get('contact'):r['contact'].pop('image',None)
        if r.get('gcode'):r['gcode'].pop('segments',None)
        return Response(json.dumps(data,ensure_ascii=False,indent=2),media_type='application/json',
            headers={'Content-Disposition':f'attachment; filename="GPiter3D-relatorio-{rid}.json"'})

    return app


if __name__=='__main__':
    import uvicorn
    uvicorn.run(create_app(),host='127.0.0.1',port=8769,proxy_headers=False)
