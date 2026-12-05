"""Run against YOUR running app. No direct database writes. Credentials are never saved.
python run_training.py baseline --url http://127.0.0.1:8000
python run_training.py train --limit 50
python run_training.py retest
python run_training.py train --limit 60  # idempotent: add the remaining ten
"""
import argparse,csv,getpass,json,pathlib,time,uuid
import requests
HERE=pathlib.Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=['baseline','train','retest']);ap.add_argument('--url',default='http://127.0.0.1:8000');ap.add_argument('--limit',type=int,default=60);ap.add_argument('--output',default='member2_live_evidence');a=ap.parse_args()
    if not 1<=a.limit<=60: ap.error('--limit must be 1..60')
    base=a.url.rstrip('/');out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
    with (HERE/'taught_questions.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))[:a.limit]
    s=requests.Session();login=input('Admin email or username: ').strip();pw=getpass.getpass('Password (not saved): ')
    r=s.post(base+'/api/login',json={'login':login,'password':pw},timeout=30);r.raise_for_status();del pw
    if not r.json().get('ok'): raise SystemExit('Login failed. Check credentials.')
    def call(path,**kw):
        for attempt in range(4):
            r=s.post(base+path,timeout=180,**kw)
            if r.status_code!=429: r.raise_for_status();return r
            time.sleep(min(65,max(1,int(r.headers.get('Retry-After','60')))))
        raise RuntimeError('Rate limit persisted. Wait, then retry.')
    stamp=time.strftime('%Y%m%d_%H%M%S');run=uuid.uuid4().hex[:10]
    (out/(a.mode+'_'+stamp+'_insights_before.json')).write_text(s.get(base+'/api/copilot/insights',timeout=30).text)
    if a.mode=='train':
        import io
        b=io.StringIO();w=csv.DictWriter(b,fieldnames=['question','answer','keywords']);w.writeheader();w.writerows(rows)
        r=call('/api/copilot/teach/import',files={'file':('taught_questions.csv',b.getvalue().encode('utf-8'),'text/csv')})
        if not r.json().get('ok'): raise RuntimeError(r.text)
        print(r.json().get('msg'));r=s.get(base+'/api/page/admin',params={'tab':'teach'},timeout=30);r.raise_for_status();(out/('teach_page_'+stamp+'.json')).write_text(r.text)
        print('Capture Admin > Teach Copilot now. Existing taught records may make the counter exceed the requested limit. Then run retest.');return
    evidence=[]
    for i,row in enumerate(rows,1):
        try:
            r=call('/api/copilot',json={'q':row['question'],'sid':f'm2-{run}-{i}','lang':'English'})
            events=[json.loads(x[6:]) for x in r.text.splitlines() if x.startswith('data: ')]
            final=next((x for x in reversed(events) if x.get('ev')=='final'),None)
            if not final: raise RuntimeError('No final SSE event received')
            match=row['answer'] in final.get('text','')
            evidence.append({'question':row['question'],'expected':row['answer'],'actual':final.get('text',''),'sql':final.get('sql',''),'cached':final.get('cached',False),'exact_expected_answer_present':match,'manual_verdict':'','error':''})
        except Exception as e: evidence.append({'question':row['question'],'expected':row['answer'],'actual':'','sql':'','cached':False,'exact_expected_answer_present':False,'manual_verdict':'error','error':str(e)})
        (out/(a.mode+'_'+stamp+'.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
        print(i,'/',len(rows),'expected-answer match:',evidence[-1]['exact_expected_answer_present'])
        time.sleep(1.6) # respect the normal 40/minute Copilot limit
    with (out/(a.mode+'_'+stamp+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(evidence[0]));w.writeheader();w.writerows(evidence)
    (out/(a.mode+'_'+stamp+'_insights_after.json')).write_text(s.get(base+'/api/copilot/insights',timeout=30).text)
    print('Exact expected-answer recall:',sum(x['exact_expected_answer_present'] for x in evidence),'/',len(evidence))
    print('Manually grade correct paraphrases, unrelated replies, abstentions and errors before reporting a semantic answer rate. Do not treat baseline string mismatch alone as failure.')
if __name__=='__main__': main()
