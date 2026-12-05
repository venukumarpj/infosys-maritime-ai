"""Merge the four members' CSVs; validate exact duplicates and mentor topic minima."""
import argparse, csv, collections, json, difflib
from pathlib import Path
from m4_policy import canonical, live_question, evidence_terms, distinctions
MINIMUMS={'Incoterms':25,'Customs and HS codes':25,'Shipping documents':20,'Container and cargo types':20,'Freight rates and surcharges':25,'Demurrage and detention':15,'Ports and congestion':20,'Weather and route risk':20,'Marine insurance':15,'Trade finance':15,'App and KPI definitions':20}
FIELDS=['question_id','member','topic','question','answer','keywords','expected_route','approved','source','reference_to_review','status']
def merge(paths,output,report=None):
    rows=[]; seen={}; duplicates=[]; unknown=[]
    for member,path in enumerate(paths,1):
        with open(path,encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                q=(r.get('question') or '').strip(); key=canonical(q)
                if not key: continue
                if key in seen: duplicates.append((q,str(path),seen[key])); continue
                seen[key]=str(path); topic=(r.get('topic') or '').strip(); row={k:(r.get(k) or '').strip() for k in FIELDS}; row['question']=q; row['member']=row['member'] or Path(path).stem; row['expected_route']=row['expected_route'] or ('sql_or_agent' if live_question(q) else 'taught_or_knowledge'); row['question_id']=f'FQ-{len(rows)+1:03d}'; rows.append(row)
                if topic not in MINIMUMS: unknown.append(topic)
    counts=collections.Counter(r['topic'] for r in rows); print(f'{len(rows)} distinct normalized questions'); print('Contribution counts:',dict(collections.Counter(r['member'] for r in rows)))
    missing={k:v-counts[k] for k,v in MINIMUMS.items() if counts[k]<v}
    for k,v in MINIMUMS.items(): print(f'{k}: {counts[k]}/{v}')
    print('Exact normalized duplicates:',len(duplicates)); [print('Duplicate:',q,p,old) for q,p,old in duplicates]
    if unknown: print('Unrecognized topics:',sorted(set(unknown)))
    if missing: print('Topic shortages:',missing)
    if len(rows)<220: print('Need at least',220-len(rows),'more distinct questions.')
    possible=[]
    for i,x in enumerate(rows):
        for y in rows[i+1:]:
            if x['topic']!=y['topic'] or distinctions(x['question'])!=distinctions(y['question']): continue
            a,b=evidence_terms(x['question']),evidence_terms(y['question'])
            if len(a&b)>=2 and len(a&b)/max(1,len(a|b))>=.72 or difflib.SequenceMatcher(None,canonical(x['question']),canonical(y['question'])).ratio()>=.88:
                possible.append({'a':x['question_id'],'b':y['question_id'],'question_a':x['question'],'question_b':y['question']})
    print('Possible paraphrases for manual review:',len(possible))
    if report: Path(report).write_text(json.dumps({'total':len(rows),'topic_counts':dict(counts),'member_counts':dict(collections.Counter(r['member'] for r in rows)),'topic_shortages':missing,'exact_duplicates':duplicates,'unknown_topics':unknown,'possible_paraphrases':possible},indent=2,ensure_ascii=False))
    print('Manual review required for semantic duplicates, baseline gaps and correctness. No teaching performed.')
    with open(output,'w',encoding='utf-8',newline='') as f: w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    return not missing and not duplicates and not unknown and len(rows)>=220
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('inputs',nargs='+');ap.add_argument('--output',required=True);ap.add_argument('--report');a=ap.parse_args();ok=merge(a.inputs,a.output,a.report);raise SystemExit(0 if ok else 2)
