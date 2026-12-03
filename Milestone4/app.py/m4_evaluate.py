"""Repeatable authenticated SSE evaluation. No automatic accuracy claims."""
import argparse,csv,getpass,hashlib,json,os,re,time,uuid,statistics,tempfile
from pathlib import Path
import requests
import m4_policy as P
FIELDS=['question_id','topic','question','expected_answer','expected_route','observed_route','route_match','auto_status','reply','sql','sources','layers','seconds','tokens_per_second','chart','review','review_notes']
def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def write(path,rows,fields):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name,dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def digest(rows):
    return hashlib.sha256(json.dumps([(r.get('question_id',''),P.canonical(r['question']),r.get('answer') or r.get('expected_answer',''),r.get('expected_route',''),r.get('topic',''),r.get('conversation_group','')) for r in rows],ensure_ascii=False).encode()).hexdigest()
def login(base):
    if not re.match(r'^https://|^http://(?:localhost|127\.0\.0\.1)(?::\d+)?(?:/|$)',base): raise ValueError('Use HTTPS or loopback HTTP; credentials must not travel over plain remote HTTP.')
    session=requests.Session(); email=os.getenv('M4_LOGIN') or input('Admin login: '); password=getpass.getpass('Admin password: ')
    r=session.post(base+'/api/login',json={'login':email,'password':password},timeout=30); r.raise_for_status()
    if not r.json().get('ok'): raise RuntimeError('Login rejected')
    return session
def query(session,base,q,sid=None):
    start=time.monotonic(); sid=sid or 'm4-'+uuid.uuid4().hex
    for attempt in range(4):
        final={}; layers={}; cites=[]; chart=False; events=[]
        with session.post(base+'/api/copilot',json={'q':q,'lang':'English','sid':sid},stream=True,timeout=(15,240)) as r:
            if r.status_code==429 and attempt<3:
                try: wait=min(65,max(1,int(r.headers.get('Retry-After','5'))))
                except ValueError: wait=5
            else:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line.startswith(b'data: '): continue
                    event=json.loads(line[6:]); typ=event.get('ev'); events.append(typ)
                    if typ=='final': final=event
                    if typ=='layers': layers=event
                    if typ=='cites': cites=event.get('rows',[])
                    if typ=='chart': chart=True
                break
        time.sleep(wait)
    if not final: raise RuntimeError('No final SSE event')
    text=final.get('text',''); route=final.get('route') or ('exact' if final.get('sql') or layers.get('sql') else 'taught' if 'taught answer' in text.lower() else 'knowledge' if layers.get('kb_hit') else 'unknown')
    if route!='error' and P.missing(text): route='unanswered'
    return dict(observed_route=route,auto_status=P.probe_result(route,text),reply=text,sql=final.get('sql',''),sources=json.dumps(cites,ensure_ascii=False),layers=json.dumps(layers,ensure_ascii=False),seconds=round(time.monotonic()-start,3),tokens_per_second=final.get('tok_s',''),chart='yes' if chart else 'no')
def run(a):
    rows=read(a.questions); seen=set(); ids=set()
    for i,row in enumerate(rows,1):
        q=row.get('question','').strip(); k=P.canonical(q); row['question_id']=row.get('question_id') or str(i)
        if not k or k in seen or row['question_id'] in ids: raise ValueError('Empty or duplicate question/ID: '+q)
        seen.add(k);ids.add(row['question_id'])
    output=Path(a.output); meta=output.with_suffix(output.suffix+'.meta.json'); sha=digest(rows); out=[]
    if output.exists():
        if not getattr(a,'resume',False): raise FileExistsError('Use --resume or a new output filename.')
        old=json.loads(meta.read_text()); out=read(output)
        if old['cohort_sha256']!=sha or old.get('base')!=a.base.rstrip('/') or old.get('mode')!=getattr(a,'mode','unspecified'): raise ValueError('Resume requires same cohort, server and declared mode.')
        if len(out)>len(rows) or any(P.canonical(x['question'])!=P.canonical(y['question']) or x['question_id']!=y['question_id'] for x,y in zip(out,rows)): raise ValueError('Existing output does not match cohort prefix.')
        if len(out)==len(rows): print('Already complete.'); return
        if out and (rows[len(out)].get('conversation_group') or rows[len(out)]['question_id']=='SC-12'): raise ValueError('Resume would lose the preceding conversation. Use a new output for the spot-check suite.')
    elif meta.exists(): raise FileExistsError('Metadata exists without output; choose a new filename.')
    s=login(a.base.rstrip('/'));base=a.base.rstrip('/')
    if not out:
        output.parent.mkdir(parents=True,exist_ok=True)
        health=s.get(base+'/api/health',timeout=30);health.raise_for_status();state=health.json().get('gpu',{}); model_states={k:{x:v.get(x) for x in ('state','name','device') if x in v} for k,v in state.get('models',{}).items() if isinstance(v,dict)}
        meta.write_text(json.dumps({'cohort_sha256':sha,'base':base,'mode':getattr(a,'mode','unspecified'),'snapshot':getattr(a,'snapshot','unspecified'),'models':model_states,'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'total':len(rows)},indent=2))
    groups={}
    for i,row in enumerate(rows[len(out):],len(out)+1):
        q=row['question']; record=dict(question_id=row['question_id'],topic=row.get('topic',''),question=q,expected_answer=row.get('answer') or row.get('expected_answer',''),expected_route=row.get('expected_route',''),review='',review_notes='')
        group=row.get('conversation_group',''); sid=groups.setdefault(group,'m4-'+uuid.uuid4().hex) if group else None
        # SC-11/12 are the mentor's adjacent date follow-up spot checks.
        if row['question_id'] in ('SC-11','SC-12'): sid=groups.setdefault('date-followup','m4-'+uuid.uuid4().hex)
        try:
            record.update(query(s,base,q,sid)); rm=P.route_matches(record['expected_route'],record['observed_route']);record['route_match']='' if rm is None else ('yes' if rm else 'no')
            if rm is False and record['auto_status']=='Answered': record['auto_status']='Weak match: check'
        except Exception as e: record.update(observed_route='error',auto_status='Error',reply=type(e).__name__)
        out.append(record);write(output,out,FIELDS);print(f'{i}/{len(rows)} {record["auto_status"]}: {q}',flush=True)
    print('Review all rows, set review pass/fail and record supporting evidence. Heuristic status is not verified accuracy.')
def metrics(rows):
    n=len(rows);reviewed=sum(x.get('review','').strip().lower() in ('pass','fail') for x in rows)
    passed=sum(x.get('review','').strip().lower()=='pass' and x.get('auto_status')!='Error' for x in rows)
    def values(field):
        out=[]
        for x in rows:
            try: v=float(x.get(field,''));out.append(v) if v>=0 else None
            except (TypeError,ValueError): pass
        return out
    t=values('seconds'); tok=values('tokens_per_second'); t.sort()
    return {'total':n,'answered_heuristic':sum(x.get('auto_status')=='Answered' for x in rows),'unanswered':sum(x.get('auto_status')=='UNANSWERED' for x in rows),'weak':sum(x.get('auto_status')=='Weak match: check' for x in rows),'errors':sum(x.get('auto_status')=='Error' for x in rows),'reviewed':reviewed,'verified_passes':passed,'verified_accuracy_pct':round(100*passed/n,2) if n and reviewed==n else None,'median_seconds':round(statistics.median(t),3) if t else None,'p95_seconds':round(t[min(len(t)-1,max(0,__import__('math').ceil(.95*len(t))-1))],3) if t else None,'median_tokens_per_second':round(statistics.median(tok),3) if tok else None}
def compare(a):
    b=read(a.before);c=read(a.after);bk={P.canonical(x['question']):x for x in b};ck={P.canonical(x['question']):x for x in c}
    if not b or len(bk)!=len(b) or len(ck)!=len(c) or set(bk)!=set(ck): raise ValueError('Before and after must contain same unique questions')
    for k in bk:
        for field in ('question_id','topic','expected_answer','expected_route'):
            if bk[k].get(field,'')!=ck[k].get(field,''): raise ValueError('Review cohort drift: '+field+' '+k)
    result={'before':metrics(b),'after':metrics(c),'by_topic':{t:{'before':metrics([x for x in b if x.get('topic','')==t]),'after':metrics([x for x in c if x.get('topic','')==t])} for t in sorted({x.get('topic','') for x in b})}};x=result['after']['verified_accuracy_pct']; result['target_met']=None if x is None else x>=90;result['full_220_cohort']=len(b)>=220
    result['verified_delta_pp']=round(x-result['before']['verified_accuracy_pct'],2) if x is not None and result['before']['verified_accuracy_pct'] is not None else None
    result['regressions']=[bk[k]['question_id'] for k in bk if bk[k].get('review','').lower()=='pass' and ck[k].get('review','').lower()=='fail']
    result['fixed']=[bk[k]['question_id'] for k in bk if bk[k].get('review','').lower()=='fail' and ck[k].get('review','').lower()=='pass']
    result['metadata']={}
    for key,path in [('before',a.before),('after',a.after)]:
        m=Path(path).with_suffix(Path(path).suffix+'.meta.json');result['metadata'][key]=json.loads(m.read_text()) if m.exists() else None
    bm,am=result['metadata']['before'],result['metadata']['after']
    if bm and am and any(bm.get(k)!=am.get(k) for k in ('cohort_sha256','snapshot','mode')): raise ValueError('Before/after metadata differ: use the same cohort, declared mode and starting snapshot.')
    result['milestone_accuracy_gate']=bool(result['full_220_cohort'] and result['target_met'] is True)
    Path(a.output).write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k not in ('by_topic','metadata')},indent=2))
    if a.tuning:
        rows=[{'question_id':bk[k]['question_id'],'question':bk[k]['question'],'before_reply':bk[k]['reply'],'before_status':bk[k]['auto_status'],'change':'','after_reply':ck[k]['reply'],'after_status':ck[k]['auto_status'],'review':ck[k].get('review',''),'review_notes':ck[k].get('review_notes','')} for k in bk];write(a.tuning,rows,['question_id','question','before_reply','before_status','change','after_reply','after_status','review','review_notes'])
def teach_csv(a):
    rows=read(a.questions);seen=set();accepted=[]
    baseline=read(a.baseline) if getattr(a,'baseline',None) else None
    verified_gaps={P.canonical(x['question']) for x in baseline if x.get('review','').strip().lower()=='fail'} if baseline is not None else None
    for x in rows:
        q=x.get('question','');k=P.canonical(q)
        if not k or k in seen: raise ValueError('Empty or duplicate question: '+q)
        seen.add(k)
        if x.get('approved','').strip().lower() in ('yes','true','1') and (verified_gaps is None or k in verified_gaps) and not P.live_question(q) and not P.prompt_override(q) and not P.prompt_override(x.get('answer','')) and 10<=len(x.get('answer',''))<=3000 and 4<=len(q)<=300: accepted.append(x)
    write(a.output,accepted,['question','answer','keywords','source']);print(f'{len(accepted)} approved stable answers exported. Live questions require SQL fixes.')
def import_approved(a):
    """Import only explicitly approved, baseline-failed stable answers through the real admin endpoint."""
    rows=read(a.questions);baseline=read(a.baseline);gaps={P.canonical(r['question']) for r in baseline if r.get('review','').strip().lower()=='fail'}
    import io
    eligible=[];seen=set()
    for x in rows:
        q=x.get('question','');k=P.canonical(q)
        if not k or k in seen:raise ValueError('Empty or duplicate question: '+q)
        seen.add(k)
        if x.get('approved','').strip().lower() in ('yes','true','1') and k in gaps and not P.live_question(q) and not P.prompt_override(q) and not P.prompt_override(x.get('answer','')) and 4<=len(q)<=300 and 10<=len(x.get('answer',''))<=3000:eligible.append(x)
    if not eligible:raise ValueError('No explicitly approved baseline-failed stable answers. Review before importing.')
    if len(eligible)>500:raise ValueError('Use batches of at most 500.')
    stream=io.StringIO();w=csv.DictWriter(stream,fieldnames=['question','answer','keywords','source'],extrasaction='ignore');w.writeheader();w.writerows(eligible)
    print(f'{len(eligible)} approved stable answers are ready; no live numbers will be imported.')
    if not a.apply: print('Dry run only. Add --apply to import.');return
    session=login(a.base.rstrip('/'));r=session.post(a.base.rstrip('/')+'/api/copilot/teach/import',files={'file':('reviewed_questions.csv',stream.getvalue(),'text/csv')},timeout=240);r.raise_for_status();print(r.json().get('msg','Import completed.'));print('Export and retest the actual answers to verify the import.')
def export_actual(a):
    s=login(a.base.rstrip('/'));r=s.get(a.base.rstrip('/')+'/api/copilot/teach/export',timeout=60);r.raise_for_status();rows=list(csv.DictReader(r.text.splitlines(keepends=True)))
    if not rows or not {'question','answer','keywords'}<=set(rows[0]):raise ValueError('No valid actual taught rows returned')
    write(a.output,rows,['question','answer','keywords','source']);print(f'Exported {len(rows)} actual taught rows (admin identities omitted).')
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    r=sub.add_parser('run');r.add_argument('--questions',required=True);r.add_argument('--output',required=True);r.add_argument('--base',default='http://127.0.0.1:8000');r.add_argument('--mode',default='unspecified');r.add_argument('--snapshot',default='unspecified');r.add_argument('--resume',action='store_true');r.set_defaults(fn=run)
    r=sub.add_parser('compare');r.add_argument('--before',required=True);r.add_argument('--after',required=True);r.add_argument('--output',required=True);r.add_argument('--tuning');r.set_defaults(fn=compare)
    r=sub.add_parser('prepare-import');r.add_argument('--questions',required=True);r.add_argument('--output',required=True);r.add_argument('--baseline',help='Reviewed baseline CSV; only failed questions qualify');r.set_defaults(fn=teach_csv)
    r=sub.add_parser('import-approved');r.add_argument('--questions',required=True);r.add_argument('--baseline',required=True);r.add_argument('--base',default='http://127.0.0.1:8000');r.add_argument('--apply',action='store_true');r.set_defaults(fn=import_approved)
    r=sub.add_parser('export-actual');r.add_argument('--base',default='http://127.0.0.1:8000');r.add_argument('--output',required=True);r.set_defaults(fn=export_actual)
    a=p.parse_args();a.fn(a)
if __name__=='__main__':main()
