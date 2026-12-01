"""SQLite persistence. Every customer resource query is scoped by owner."""
import contextlib
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

PH = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
DUMMY_HASH = PH.hash(secrets.token_urlsafe(32))
SESSION_SECONDS = 12 * 3600
ID_RE = re.compile(r'^[0-9a-f]{32}$')


class AuthError(ValueError): pass


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root/'beta.sqlite3'
        secret_file = self.root/'session.key'
        try:
            with secret_file.open('xb') as f: f.write(secrets.token_bytes(32))
            if os.name != 'nt': secret_file.chmod(0o600)
        except FileExistsError: pass
        self.secret = secret_file.read_bytes()
        if len(self.secret)!=32: raise RuntimeError('Chave de sessão inválida.')
        with self.connect() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS users (
              id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
              password_hash TEXT NOT NULL, created_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions (
              token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
              expires_at REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires_at);
            CREATE TABLE IF NOT EXISTS files (
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
              name TEXT NOT NULL, ext TEXT NOT NULL, bytes INTEGER NOT NULL,
              sha256 TEXT NOT NULL, status TEXT NOT NULL, catalog TEXT,
              created_at REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS file_owner ON files(user_id,created_at);
            CREATE TABLE IF NOT EXISTS jobs (
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
              file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
              kind TEXT NOT NULL, plate INTEGER, mode TEXT NOT NULL,
              status TEXT NOT NULL, error TEXT, created_at REAL NOT NULL,
              updated_at REAL NOT NULL, elapsed REAL, peak_mb REAL);
            CREATE INDEX IF NOT EXISTS job_owner ON jobs(user_id,created_at);
            CREATE TABLE IF NOT EXISTS reports (
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
              file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
              job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
              plate INTEGER NOT NULL, mode TEXT NOT NULL, created_at REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS report_owner ON reports(user_id,created_at);
            CREATE TABLE IF NOT EXISTS attempts (
              key TEXT PRIMARY KEY, started REAL NOT NULL, count INTEGER NOT NULL);
            ''')
            db.execute("UPDATE jobs SET status='error',error='Servidor reiniciado. Inicie a análise novamente.' WHERE status IN ('queued','running')")
            db.execute("UPDATE files SET status='error' WHERE status='processing'")

    @contextlib.contextmanager
    def connect(self):
        db=sqlite3.connect(self.db,timeout=15)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db: yield db
        finally:db.close()

    def one(self, sql, params=()):
        with self.connect() as db:
            row=db.execute(sql,params).fetchone()
            return dict(row) if row else None

    def all(self, sql, params=()):
        with self.connect() as db:return [dict(r) for r in db.execute(sql,params).fetchall()]

    def execute(self,sql,params=()):
        with self.connect() as db:db.execute(sql,params)

    @staticmethod
    def email(value):
        email=str(value or '').strip().casefold()
        if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
            raise AuthError('Informe um e-mail válido.')
        return email

    @staticmethod
    def password(value):
        if not isinstance(value,str) or not 12<=len(value)<=128 or len(value.encode('utf-8'))>512:
            raise AuthError('Use uma senha de 12 a 128 caracteres.')
        return value

    def register(self,email,password,name):
        email=self.email(email);password=self.password(password)
        name=str(name or '').strip()
        if not 2<=len(name)<=60:raise AuthError('Informe um nome de 2 a 60 caracteres.')
        uid=uuid.uuid4().hex
        encoded=PH.hash(password)
        try:
            self.execute('INSERT INTO users VALUES(?,?,?,?,?)',(uid,email,name,encoded,time.time()))
        except sqlite3.IntegrityError:
            raise AuthError('Não foi possível cadastrar este e-mail. Tente entrar com sua conta.') from None
        return {'id':uid,'email':email,'name':name}

    def login(self,email,password):
        try:email=self.email(email)
        except AuthError:email='invalid'
        if not isinstance(password,str) or len(password.encode('utf-8'))>512:password='invalid'
        user=self.one('SELECT * FROM users WHERE email=?',(email,))
        try:valid=PH.verify(user['password_hash'] if user else DUMMY_HASH,password)
        except (VerificationError,InvalidHashError):valid=False
        if not user or not valid:raise AuthError('E-mail ou senha incorretos.')
        if PH.check_needs_rehash(user['password_hash']):
            self.execute('UPDATE users SET password_hash=? WHERE id=?',(PH.hash(password),user['id']))
        return {k:user[k] for k in ('id','email','name')}

    def new_session(self,user_id):
        token=secrets.token_urlsafe(32)
        self.execute('DELETE FROM sessions WHERE expires_at<?',(time.time(),))
        self.execute('INSERT INTO sessions VALUES(?,?,?)',(self.token_hash(token),user_id,time.time()+SESSION_SECONDS))
        return token

    @staticmethod
    def token_hash(token):return hashlib.sha256(token.encode()).hexdigest()

    def csrf(self,token):return hmac.new(self.secret,token.encode(),hashlib.sha256).hexdigest()

    def session(self,token):
        if not token or len(token)>128:return None
        return self.one('SELECT u.id,u.email,u.name FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?',(self.token_hash(token),time.time()))

    def logout(self,token):
        if token:self.execute('DELETE FROM sessions WHERE token_hash=?',(self.token_hash(token),))

    def rate_limit(self,key,limit=20,window=600):
        # Persisted counters survive restarts. Store only a keyed digest, not raw IP/e-mail.
        key=hmac.new(self.secret,key.encode(),hashlib.sha256).hexdigest()
        now=time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM attempts WHERE started<?',(now-86400,))
            row=db.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone()
            if not row or row['started']<now-window:
                db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(key,now,1))
                return True
            if row['count']>=limit:return False
            db.execute('UPDATE attempts SET count=count+1 WHERE key=?',(key,))
            return True

    def owned(self,table,resource_id,user_id):
        if table not in ('files','reports','jobs') or not ID_RE.fullmatch(str(resource_id)):
            return None
        return self.one(f'SELECT * FROM {table} WHERE id=? AND user_id=?',(resource_id,user_id))

    def path(self,user_id,kind,resource_id,extension):
        if not ID_RE.fullmatch(user_id) or not ID_RE.fullmatch(resource_id):raise ValueError('Identificador inválido.')
        if kind not in ('files','reports','work') or extension not in ('.3mf','.gcode','.json','.tmp'):
            raise ValueError('Caminho inválido.')
        base=self.root/'users'/user_id/kind
        base.mkdir(parents=True,exist_ok=True)
        path=(base/(resource_id+extension)).resolve()
        if not path.is_relative_to(self.root):raise ValueError('Caminho fora do armazenamento.')
        return path
