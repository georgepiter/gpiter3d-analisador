"""One analyzer subprocess at a time, with wall time and RSS monitoring."""
import json
import logging
import queue
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
import psutil

LOG=logging.getLogger('piter.jobs')


class Jobs:
    def __init__(self,store,timeout=120,memory_mb=512):
        self.store=store;self.timeout=timeout;self.memory_mb=memory_mb
        self.queue=queue.Queue(maxsize=16)
        self.lock=threading.Lock();self.stopping=threading.Event();self.thread=None

    def start(self):
        self.thread=threading.Thread(target=self.loop,daemon=True)
        self.thread.start()

    def stop(self):
        self.stopping.set()
        if self.thread:self.thread.join(timeout=3)

    def submit(self,user_id,file_id,kind='analyze',plate=1,mode='full'):
        with self.lock:
            active=self.store.one("SELECT id FROM jobs WHERE user_id=? AND status IN ('queued','running')",(user_id,))
            if active:raise ValueError('Você já tem uma tarefa em andamento. Aguarde a conclusão.')
            if self.queue.full():raise ValueError('Fila ocupada. Tente novamente em instantes.')
            jid=uuid.uuid4().hex;now=time.time()
            self.store.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (jid,user_id,file_id,kind,plate,mode,'queued',None,now,now,None,None))
            self.queue.put_nowait(jid)
            return self.store.owned('jobs',jid,user_id)

    def loop(self):
        while not self.stopping.is_set():
            try:jid=self.queue.get(timeout=.2)
            except queue.Empty:continue
            try:self.process(jid)
            except Exception:
                LOG.exception('Falha interna no processamento da tarefa %s',jid)
                self.store.execute("UPDATE jobs SET status='error',error='Falha interna. Tente novamente.',updated_at=? WHERE id=?",(time.time(),jid))
                self.store.execute("UPDATE files SET status='error' WHERE id IN (SELECT file_id FROM jobs WHERE id=? AND kind='catalog')",(jid,))
            finally:self.queue.task_done()

    def process(self,jid):
        job=self.store.one('SELECT * FROM jobs WHERE id=?',(jid,))
        file=self.store.owned('files',job['file_id'],job['user_id'])
        if not file:return
        self.store.execute("UPDATE jobs SET status='running',updated_at=? WHERE id=?",(time.time(),jid))
        uid=job['user_id']
        inp=self.store.path(uid,'work',jid,'.json')
        out=self.store.path(uid,'work',uuid.uuid4().hex,'.json')
        source=self.store.path(uid,'files',file['id'],file['ext'])
        inp.write_text(json.dumps({'path':str(source),'name':file['name'],'kind':job['kind'],'mode':job['mode'],'plate':job['plate']}),encoding='utf-8')
        started=time.monotonic();peak=0;error=None
        flags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0
        process=subprocess.Popen([sys.executable,str(Path(__file__).parent/'worker.py'),str(inp),str(out)],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
        try:
            watched=psutil.Process(process.pid)
            while process.poll() is None:
                try:peak=max(peak,watched.memory_info().rss/1024**2)
                except psutil.NoSuchProcess:pass
                if peak>self.memory_mb:error='Análise interrompida para proteger a memória. Use só dados do fatiador.'
                if time.monotonic()-started>self.timeout:error='Análise excedeu o tempo do beta. Use um arquivo menor ou só dados do fatiador.'
                if self.stopping.is_set():error='Servidor encerrado. Inicie novamente.'
                if error:process.kill();break
                time.sleep(.1)
            process.wait(timeout=5)
            if error:raise ValueError(error)
            if process.returncode or not out.exists():raise ValueError('O motor não concluiu a análise deste arquivo.')
            if out.stat().st_size>32*1024**2:raise ValueError('Resultado excede o limite do beta.')
            payload=json.loads(out.read_text(encoding='utf-8'))
            if not payload['ok']:raise ValueError(payload['error'])
            if job['kind']=='catalog':
                self.store.execute("UPDATE files SET catalog=?,status='ready' WHERE id=? AND user_id=?",
                    (json.dumps(payload['data'],ensure_ascii=False),file['id'],uid))
            else:
                rid=uuid.uuid4().hex
                report=self.store.path(uid,'reports',rid,'.json')
                report.write_text(json.dumps(payload['data'],ensure_ascii=False,allow_nan=False),encoding='utf-8')
                self.store.execute('INSERT INTO reports VALUES(?,?,?,?,?,?,?)',
                    (rid,uid,file['id'],jid,job['plate'],job['mode'],time.time()))
            self.store.execute("UPDATE jobs SET status='done',updated_at=?,elapsed=?,peak_mb=? WHERE id=?",(time.time(),round(time.monotonic()-started,3),round(peak,1),jid))
        except ValueError as exc:
            self.store.execute("UPDATE jobs SET status='error',error=?,updated_at=? WHERE id=?",(str(exc),time.time(),jid))
            if job['kind']=='catalog':self.store.execute("UPDATE files SET status='error' WHERE id=? AND user_id=?",(file['id'],uid))
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            inp.unlink(missing_ok=True);out.unlink(missing_ok=True)
