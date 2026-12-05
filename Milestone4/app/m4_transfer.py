"""Portable transfer of reviewed shared knowledge only. Run locally with APP_KIND=Freight and APP_DATA_DIR pointing at the intended DB. Never export credentials, private docs, chats, or full database."""
import argparse,csv,json,hashlib,os,sys
from pathlib import Path

def canonical_json(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def checksum(x):return hashlib.sha256(canonical_json(x).encode()).hexdigest()
def export_data(out,include_titles=()):
    import copilot_pro as CP,rag
    target=Path(out)
    if target.exists():raise FileExistsError(target)
    taught=[{k:r.get(k,'') for k in ('question','answer','keywords','source')} for r in CP.taught_rows()]
    docs=[]
    if include_titles:
        rag._seed()
        c=rag._db()
        try:
            for title in dict.fromkeys(include_titles):
                if title.startswith('Taught:'):raise ValueError('Taught entries already exported separately')
                rows=c.execute('SELECT title,source,text FROM kb_chunks WHERE owner IS NULL AND builtin=0 AND title=? ORDER BY id',(title,)).fetchall()
                if not rows:raise ValueError('No shared custom document: '+title)
                docs.extend({'title':t,'source':s,'text':x} for t,s,x in rows)
        finally:c.close()
    body={'format':'freightquote-member3-v2','taught':taught,'shared_chunks':docs}
    target.write_text(json.dumps({'payload':body,'sha256':checksum(body)},indent=2,ensure_ascii=False));return {'taught':len(taught),'shared_chunks':len(docs)}
def validate(path):
    d=json.loads(Path(path).read_text()); body=d['payload']
    if body.get('format')!='freightquote-member3-v2' or checksum(body)!=d['sha256']:raise ValueError('Invalid transfer format/checksum')
    import m4_policy as P
    seen=set()
    for r in body['taught']:
        key=P.canonical(r['question']);
        if not key or key in seen or P.live_question(r['question']) or P.prompt_override(r['question']) or P.prompt_override(r['answer']) or not (4<=len(r['question'])<=300 and 10<=len(r['answer'])<=3000):raise ValueError('Invalid taught row: '+key)
        seen.add(key)
    for r in body['shared_chunks']:
        if not r['title'] or r['title'].startswith('Taught:') or not r['text'] or len(r['text'])>50000 or P.prompt_override(r['text']):raise ValueError('Invalid shared chunk')
    return body

def import_data(path,apply=False,replace=False):
    import copilot_pro as CP,rag,m4_policy as P
    body=validate(path); existing={P.canonical(r['question']):r for r in CP.taught_rows()}; current={(r['title'],r['source'],r['text']) for r in rag.docs(None) if r['owner'] is None};added=updated=skipped=conflicts=docs=0
    for r in body['taught']:
        e=existing.get(P.canonical(r['question']))
        if e and all(e.get(k,'')==r.get(k,'') for k in ('answer','keywords','source')):skipped+=1;continue
        if e and not replace:conflicts+=1;continue
        if apply and not CP.teach(r['question'],r['answer'],r.get('keywords',''),'member3-transfer',r.get('source','')):raise RuntimeError('Teaching row rejected')
        if e:updated+=1
        else:added+=1
    for r in body['shared_chunks']:
        key=(r['title'],r['source'],r['text'])
        if key in current:continue
        if apply:
            # Preserve exact chunk boundaries, with no private owner or stale vectors.
            with rag._LOCK:
                c=rag._db()
                try:c.execute('INSERT INTO kb_chunks(title,source,owner,text,builtin) VALUES(?,?,NULL,?,0)',key);c.commit()
                finally:c.close()
                rag._VER[0]+=1
        current.add(key);docs+=1
    return {'applied':apply,'new_taught':added,'updated_taught':updated,'identical_skipped':skipped,'conflicts_skipped':conflicts,'new_shared_chunks':docs}
def add_reviewed_project_kb(path,apply=False):
    import rag,m4_policy as P
    text=Path(path).read_text();title='FreightQuote AI – mentor project overview';source='Mentor-provided FreightQuote_AI_Project_Explained (reviewed project reference)'
    if P.prompt_override(text):raise ValueError('Instruction-like content: review manually')
    parts=[x for x in rag._chunks(text) if len(x)>=20]
    if apply:
        with rag._LOCK:
            rag._seed(); c=rag._db()
            try:
                c.execute('DELETE FROM kb_chunks WHERE title=? AND source=? AND owner IS NULL AND builtin=0',(title,source));c.executemany('INSERT INTO kb_chunks(title,source,owner,text,builtin) VALUES(?,?,NULL,?,0)',[(title,source,x) for x in parts]);c.commit()
            finally:c.close()
            rag._VER[0]+=1
    return {'applied':apply,'title':title,'chunks':len(parts)}
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest='cmd',required=True)
    x=sp.add_parser('export');x.add_argument('--output',required=True);x.add_argument('--include-title',action='append',default=[])
    x=sp.add_parser('import');x.add_argument('--input',required=True);x.add_argument('--apply',action='store_true');x.add_argument('--replace',action='store_true')
    x=sp.add_parser('project-kb');x.add_argument('--input',required=True);x.add_argument('--apply',action='store_true')
    a=p.parse_args();print(json.dumps(export_data(a.output,a.include_title) if a.cmd=='export' else import_data(a.input,a.apply,a.replace) if a.cmd=='import' else add_reviewed_project_kb(a.input,a.apply),indent=2))
if __name__=='__main__':main()
