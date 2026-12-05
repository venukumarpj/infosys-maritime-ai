"""Isolated capacity smoke test, NOT mentor evaluation or verified accuracy. Tests draft import/export at 220 and exact response delivery."""
import csv,io,json,os,tempfile,uuid,collections,time
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix='fq-capacity-')
os.environ.update(APP_KIND='Freight',APP_DATA_DIR=TMP.name,DEMO_MODE='0',ADMIN_PASSWORD='TestOnly-'+uuid.uuid4().hex,NO_WORKER='1',RATE_LIMIT_OFF='1')
for k in ('PERSIST_DIR','DRIVE_DB_DIR','KB_DRIVE_DIR'):os.environ.pop(k,None)
import db,authx,config,live_engine as LE,server,rag,copilot_pro as CP
from fastapi.testclient import TestClient
from m4_policy import canonical,live_question

def main():
    path=Path(os.environ.get('M4_BANK',str(Path(__file__).resolve().parents[1].joinpath('data','candidate_bank_220.csv'))))
    with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==220 and len({canonical(r['question']) for r in rows})==220 and not any(live_question(r['question']) for r in rows)
    db.init_db();LE.init_live_tables();authx.init();client=TestClient(server.app);r=client.post('/api/login',json={'login':config.ADMIN_EMAIL_ID,'password':config.ADMIN_PASSWORD});assert r.status_code==200
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=['question','answer','keywords','source'],extrasaction='ignore');w.writeheader();w.writerows(rows)
    start=time.monotonic();r=client.post('/api/copilot/teach/import',files={'file':('synthetic_capacity_drafts.csv',f.getvalue(),'text/csv')});assert r.status_code==200,r.text;assert CP.teach_stats()['taught']==220
    actual=list(csv.DictReader(io.StringIO(client.get('/api/copilot/teach/export').text)));assert len(actual)==220
    assert {canonical(r['question']):r['answer'] for r in actual}=={canonical(r['question']):r['answer'] for r in rows}
    errors=[];routes=collections.Counter()
    for r in rows:
        a=client.post('/api/copilot',json={'q':r['question'],'sid':uuid.uuid4().hex});events=[json.loads(x[6:]) for x in a.text.splitlines() if x.startswith('data: ')];final=[x for x in events if x['ev']=='final'];route=final[0].get('route') if len(final)==1 else 'error';routes[route]+=1
        if route!='taught' or r['answer'] not in final[0].get('text',''):errors.append(r['question_id'])
    print(json.dumps({'purpose':'Isolated capacity/transport smoke test using unapproved drafts; no factual accuracy or baseline claim','candidate_count':len(rows),'topic_counts':dict(collections.Counter(x['topic'] for x in rows)),'stored':CP.teach_stats()['taught'],'exported':len(actual),'exact_taught_responses':routes['taught'],'route_counts':dict(routes),'failures':errors,'elapsed_local_test_seconds':round(time.monotonic()-start,3)},indent=2));assert not errors
if __name__=='__main__':main()
