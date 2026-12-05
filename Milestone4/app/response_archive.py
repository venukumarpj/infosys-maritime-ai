"""M3 immutable per-answer CSV and feedback, adapted to V4 account/role/chat isolation."""
import csv,io,json,sqlite3,uuid,time
from contextlib import contextmanager
from config import DB_PATH
@contextmanager
def db():
    c=sqlite3.connect(DB_PATH,timeout=30);c.row_factory=sqlite3.Row
    try:
        c.execute('CREATE TABLE IF NOT EXISTS mira_answer_archive(id TEXT PRIMARY KEY,email TEXT NOT NULL,sid TEXT NOT NULL,role TEXT NOT NULL,scope TEXT NOT NULL,ts REAL,question TEXT,answer TEXT,route TEXT,sql TEXT,sources TEXT,ms INTEGER,csv TEXT,helpful INTEGER)')
        c.execute('CREATE INDEX IF NOT EXISTS mira_archive_scope ON mira_answer_archive(email,sid,role,scope,ts)');yield c;c.commit()
    finally:c.close()
def safe(v):
    if v is None:return ''
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r')):return "'"+v
    return v
def csv_text(q,answer,route,sql,df,sources,ms):
    b=io.StringIO();w=csv.writer(b);w.writerow(['question','answer','route','sql','sources','milliseconds']);w.writerow([safe(v) for v in [q,answer,route,sql,sources,ms]])
    if df is not None and len(df):
        w.writerow([]);w.writerow([safe(str(v)) for v in df.columns]);w.writerows([safe(v) for v in row] for row in df.itertuples(index=False,name=None))
    return '\ufeff'+b.getvalue()
def save(key,q,answer,route,sql,df,hits,ms):
    ident=uuid.uuid4().hex;src=json.dumps([{k:str(h.get(k,''))[:500] for k in ('title','source')} for h in hits],ensure_ascii=False);data=csv_text(q,answer,route,sql,df,src,ms)
    with db() as c:
        c.execute('INSERT INTO mira_answer_archive VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)',(ident,*key,time.time(),q,answer,route,sql,src,ms,data))
        c.execute('DELETE FROM mira_answer_archive WHERE email=? AND sid=? AND role=? AND scope=? AND id NOT IN (SELECT id FROM mira_answer_archive WHERE email=? AND sid=? AND role=? AND scope=? ORDER BY ts DESC LIMIT 120)',key+key)
    return ident
def _key(ident,u,c):return (ident,u['email'],str(u.get('role','')),str(c.get('scope') or ''))
def get(ident,u,c):
    with db() as db_:r=db_.execute('SELECT * FROM mira_answer_archive WHERE id=? AND email=? AND role=? AND scope=?',_key(ident,u,c)).fetchone();return dict(r) if r else None
def feedback(ident,u,c,value):
    with db() as db_:return db_.execute('UPDATE mira_answer_archive SET helpful=? WHERE id=? AND email=? AND role=? AND scope=? AND helpful IS NULL',(int(value),*_key(ident,u,c))).rowcount>0
def delete_chat(email,sid):
    with db() as c:c.execute('DELETE FROM mira_answer_archive WHERE email=? AND sid=?',(email,sid))
