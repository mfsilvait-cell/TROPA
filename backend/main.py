import os, sqlite3, secrets, hashlib, hmac, time
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from pathlib import Path
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
DB=os.getenv('DB_PATH','tropa.db'); ORIGIN=os.getenv('APP_ORIGIN','http://localhost:5173'); SECURE=os.getenv('COOKIE_SECURE','true').lower()=='true'
@contextmanager
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    try:
        with c: yield c
    finally: c.close()
with db() as c:
    c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,name TEXT,password TEXT); CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER,expires INTEGER); CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY,uid INTEGER,kind TEXT,amount INTEGER,description TEXT,day TEXT); CREATE TABLE IF NOT EXISTS goals(uid INTEGER PRIMARY KEY,amount INTEGER); CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,n INTEGER,until INTEGER);')
@app.middleware('http')
async def protect(r:Request,call_next):
    if r.method not in ('GET','HEAD','OPTIONS') and r.headers.get('origin')!=ORIGIN: return Response(status_code=403)
    res=await call_next(r)
    for k,v in {'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",'Permissions-Policy':'camera=(), microphone=(), geolocation=()'}.items(): res.headers[k]=v
    if r.url.path.startswith('/api'): res.headers['Cache-Control']='no-store'
    if SECURE: res.headers['Strict-Transport-Security']='max-age=31536000'
    return res
class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=254); password:str=Field(min_length=12,max_length=128)
class Registration(Credentials): name:str=Field(min_length=2,max_length=80)
class Entry(BaseModel):
    kind:Literal['income','expense']; amount:int=Field(gt=0,le=100000000); description:str=Field(min_length=1,max_length=120); day:__import__('datetime').date
class Goal(BaseModel): amount:int=Field(gt=0,le=100000000)
def digest(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
def tokenhash(t): return hashlib.sha256(t.encode()).hexdigest()
def limit(r,email):
    now=int(time.time()); key=tokenhash((r.client.host if r.client else '')+':'+email.lower())
    with db() as c:
        c.execute('DELETE FROM attempts WHERE until<?',(now,)); c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1',(key,now+900)); n=c.execute('SELECT n FROM attempts WHERE key=?',(key,)).fetchone()[0]
    if n>8: raise HTTPException(429,'Tente novamente em 15 minutos')
def user(r:Request):
    with db() as c: u=c.execute('SELECT users.id,name,email FROM users JOIN sessions ON users.id=sessions.uid WHERE token=? AND expires>?',(tokenhash(r.cookies.get('session','')),int(time.time()))).fetchone()
    if not u: raise HTTPException(401,'Faça login')
    return dict(u)
@app.post('/api/register')
def register(x:Registration,r:Request):
    limit(r,x.email); email=x.email.strip().lower()
    if '@' not in email: raise HTTPException(400,'E-mail inválido')
    s=secrets.token_hex(16)
    try:
        with db() as c: c.execute('INSERT INTO users(email,name,password) VALUES(?,?,?)',(email,x.name.strip(),s+':'+digest(x.password,s)))
    except sqlite3.IntegrityError: raise HTTPException(400,'Não foi possível cadastrar')
    return {'ok':True}
@app.post('/api/login')
def login(x:Credentials,r:Request,res:Response):
    limit(r,x.email)
    with db() as c:
        u=c.execute('SELECT * FROM users WHERE email=?',(x.email.strip().lower(),)).fetchone(); s,h=u['password'].split(':') if u else ('0'*32,'0'*64)
        if not hmac.compare_digest(digest(x.password,s),h) or not u: raise HTTPException(401,'Credenciais inválidas')
        t=secrets.token_urlsafe(32); c.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),)); c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],int(time.time())+43200))
    res.set_cookie('session',t,httponly=True,secure=SECURE,samesite='strict',max_age=43200); return {'ok':True}
@app.post('/api/logout')
def logout(r:Request,res:Response):
    with db() as c: c.execute('DELETE FROM sessions WHERE token=?',(tokenhash(r.cookies.get('session','')),))
    res.delete_cookie('session',secure=SECURE,httponly=True,samesite='strict'); return {'ok':True}
@app.get('/api/me')
def me(u=Depends(user)): return u
@app.get('/api/entries')
def entries(u=Depends(user)):
    with db() as c: return [dict(x) for x in c.execute('SELECT id,kind,amount,description,day FROM entries WHERE uid=? ORDER BY day DESC,id DESC',(u['id'],))]
@app.post('/api/entries')
def add(x:Entry,u=Depends(user)):
    with db() as c: c.execute('INSERT INTO entries(uid,kind,amount,description,day) VALUES(?,?,?,?,?)',(u['id'],x.kind,x.amount,x.description,str(x.day)))
    return {'ok':True}
@app.delete('/api/entries/{id}')
def delete(id:int,u=Depends(user)):
    with db() as c: c.execute('DELETE FROM entries WHERE id=? AND uid=?',(id,u['id']))
    return {'ok':True}
@app.get('/api/goal')
def goal(u=Depends(user)):
    with db() as c: x=c.execute('SELECT amount FROM goals WHERE uid=?',(u['id'],)).fetchone()
    return {'amount':x[0] if x else 300000}
@app.put('/api/goal')
def setgoal(x:Goal,u=Depends(user)):
    with db() as c: c.execute('INSERT INTO goals VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET amount=excluded.amount',(u['id'],x.amount))
    return {'ok':True}
# V2: recurring budget and voluntary leaderboard
with db() as c:
    c.executescript('CREATE TABLE IF NOT EXISTS fixed_costs(id INTEGER PRIMARY KEY,uid INTEGER,description TEXT,amount INTEGER); CREATE TABLE IF NOT EXISTS ranking_members(uid INTEGER PRIMARY KEY);')
class FixedCost(BaseModel):
    description:str=Field(min_length=1,max_length=120)
    amount:int=Field(gt=0,le=100000000)
class RankingConsent(BaseModel):
    enabled:bool
@app.get('/api/fixed')
def fixed(u=Depends(user)):
    with db() as c: return [dict(x) for x in c.execute('SELECT id,description,amount FROM fixed_costs WHERE uid=? ORDER BY id',(u['id'],))]
@app.post('/api/fixed')
def add_fixed(x:FixedCost,u=Depends(user)):
    with db() as c: c.execute('INSERT INTO fixed_costs(uid,description,amount) VALUES(?,?,?)',(u['id'],x.description,x.amount))
    return {'ok':True}
@app.delete('/api/fixed/{id}')
def remove_fixed(id:int,u=Depends(user)):
    with db() as c: c.execute('DELETE FROM fixed_costs WHERE id=? AND uid=?',(id,u['id']))
    return {'ok':True}
@app.put('/api/ranking')
def consent(x:RankingConsent,u=Depends(user)):
    with db() as c:
        if x.enabled: c.execute('INSERT OR IGNORE INTO ranking_members VALUES(?)',(u['id'],))
        else: c.execute('DELETE FROM ranking_members WHERE uid=?',(u['id'],))
    return {'ok':True}
@app.get('/api/ranking')
def ranking(u=Depends(user)):
    from datetime import datetime, timezone, timedelta
    now=datetime.now(timezone(timedelta(hours=-3))).date()
    with db() as c:
        enabled=bool(c.execute('SELECT 1 FROM ranking_members WHERE uid=?',(u['id'],)).fetchone())
        rows=c.execute("SELECT e.uid,SUM(e.amount) AS amount FROM entries e JOIN ranking_members m ON m.uid=e.uid WHERE e.kind='income' AND e.day>=? AND e.day<=? GROUP BY e.uid ORDER BY amount DESC,e.uid ASC LIMIT 100",(now.replace(day=1).isoformat(),now.isoformat())).fetchall()
    return {'enabled':enabled,'month':now.strftime('%Y-%m'),'rows':[{'alias':'Motorista '+str(x['uid']),'amount':x['amount'],'me':x['uid']==u['id']} for x in rows]}
if Path('static').exists(): app.mount('/',StaticFiles(directory='static',html=True),name='web')
