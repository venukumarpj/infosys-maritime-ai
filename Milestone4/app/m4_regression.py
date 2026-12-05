"""Offline regression tests: real SQLite, real Copilot/RAG modules, no model downloads."""
import csv, os, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TMP=tempfile.TemporaryDirectory(prefix='fq-m4-test-')
os.environ['APP_KIND']='Freight'; os.environ['APP_DATA_DIR']=TMP.name; os.environ.pop('PERSIST_DIR',None); os.environ.pop('DRIVE_DB_DIR',None)
import db, copilot_pro as CP, m4_policy as P, qa, rag, gpu
from config import DB_PATH
class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db(); c=db.get_conn()
        c.executemany('INSERT INTO shipments(shipment_id,status,predicted_delay_risk) VALUES(?,?,?)',[('SHP-0001','Delivered',.1),('SHP-0002','Port Congestion Delay',.8),('SHP-0003','In Transit',.9),('SHP-0004','Customs Hold',.3)])
        c.executemany('INSERT INTO freight_quotes(quote_id,carrier,margin_pct,status,created_at) VALUES(?,?,?,?,?)',[('QTE-0001','A',10,'Draft','2020-01-01'),('QTE-0002','B',20,'Accepted','2020-01-01')]); c.executemany('INSERT INTO ports(port_id,port_name,avg_dwell_days,congestion_index) VALUES(?,?,?,?)',[('PORT-001','Alpha',2,.3),('PORT-002','Beta',4,.7)]); c.commit()
    def test_01_live_routing(self):
        for q in ['How many shipments are delayed?','Which ports are most congested?','What is the current customs duty?','What is the average port dwell time?','QTE-0001','How much is the current freight rate?']:
            self.assertTrue(P.live_question(q),q)
    def test_02_definition_routing(self):
        for q in ['What is customs valuation?','What is marine cargo insurance?','What is a tariff-rate quota?','What is significant wave height?']:
            self.assertTrue(P.knowledge_question(q),q); self.assertIsNone(qa.answer('Freight',q)); self.assertIsNone(CP.prepare('Freight',q,'t',None,lambda:None,[])[2])
    def test_03_sql_counts(self):
        for q,expected in [('How many shipments are delivered?',1),('How many delayed shipments?',1),('How many shipments are in transit?',1),('Average port dwell time',3),('Average quote margin',15)]:
            r=CP.intent('Freight',q,[]); self.assertIsNotNone(r,q); self.assertEqual(r['df'].iloc[0,0],expected,q); self.assertTrue(r['sql'].startswith('SELECT'))
    def test_04_sql_group(self):
        for q,expected in [('Show shipments by status',4),('Show quotes by status',2),('Show margin by carrier',2)]:
            r=CP.intent('Freight',q,[]); self.assertEqual(len(r['df']),expected,q)
    def test_05_teaching_guard(self):
        self.assertIsNone(CP.teach('How many shipments are delayed?','There are 999 shipments delayed.','shipments','test')); self.assertIsNone(CP.taught_match('How many shipments are delayed?'))
    def test_06_dedupe_and_replace(self):
        q='What is demurrage?'; a=CP.teach(q,'A fee relating to time beyond agreed free time.','charge','test'); b=CP.teach('WHAT IS DEMURRAGE!','A charge for exceeding agreed free time.','charge','test'); self.assertEqual(a,b); self.assertIn('exceeding',CP.taught_match(q)['answer']); rows=[r for r in rag.docs('test') if r['title'].lower().startswith('taught: what is demurrage')]; self.assertEqual(len(rows),1)
    def test_07_private_rag(self):
        rag.add('Private test document','test','Zebracorn unique private shipping token.', 'owner-a'); self.assertTrue(any('Zebracorn' in h['text'] for h in rag.search('zebracorn','owner-a',3,'bm25',False))); self.assertFalse(any('Zebracorn' in h['text'] for h in rag.search('zebracorn','owner-b',3,'bm25',False)))
    def test_08_no_gpu_rag(self):
        self.assertFalse(gpu.llm_ready()); rag.add('Safety manual','test','Demurrage charges apply according to the contract and the agreed free time.',None); hits=rag.search('demurrage','test',3,'hybrid',False); self.assertTrue(hits); self.assertTrue(any('demurrage' in x['text'].lower() for x in hits))
    def test_09_citation_validation(self):
        self.assertTrue(P.valid_citations('Answer [1]',[{}])); self.assertFalse(P.valid_citations('Answer [2]',[{}])); self.assertFalse(P.valid_citations('Answer [0]',[{}])); self.assertIn('[1]',CP.kb_answer('What is demurrage?', [{'title':'Demurrage','text':'Demurrage is a charge that can apply beyond agreed free time.','source':'test'}]))
    def test_10_status(self):
        self.assertEqual(P.probe_result('unknown','Some text'),'UNANSWERED'); self.assertEqual(P.probe_result('exact','I do not know'),'UNANSWERED'); self.assertEqual(P.probe_result('weak','Unrelated content'),'Weak match: check'); self.assertEqual(P.probe_result('error','Error'),'Error')
    def test_11_candidates(self):
        path=Path(os.environ.get('M4_CANDIDATES', ROOT.parent/'data'/'member3_55_candidates.csv'))
        with path.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),55); self.assertEqual(len({P.canonical(x['question']) for x in rows}),55)
        for x in rows:
            self.assertFalse(P.live_question(x['question']),x['question']); self.assertIsNotNone(CP.teach(x['question'],x['answer'],x['keywords'],'test'),x['question'])
        for x in rows: self.assertEqual(CP.taught_match(x['question'])['answer'],x['answer'],x['question'])
        # This proves exact storage/retrieval only, not domain accuracy or full-app success.
    def test_12_live_after_teach(self):
        self.assertIsNone(CP.taught_match('How many shipments are currently delayed?')); self.assertIsNotNone(CP.intent('Freight','How many delayed shipments?',[]))
    def test_13_context(self):
        s=CP.session('context-test'); s['q']='How many quotes were created today?'; q,n=CP.contextualize('and last week?',s); self.assertIn('last week',q); self.assertNotIn('today',q)
    def test_14_help_and_greeting(self):
        self.assertIsNotNone(CP.prepare('Freight','What can you do?','help',None,lambda:None,[])[0]); self.assertIsNone(CP.prepare('Freight','Hi, how many shipments are delivered?','greet',None,lambda:None,[])[0])
    def test_15_historical_data_guard(self):
        self.assertIsNone(qa.answer('Freight','How many shipments were delivered last week?'))
    def test_16_null_aggregation(self):
        # All ship weights in this fixture are missing; no fabricated numeric total.
        r=qa.answer('Freight','Total shipment weight'); self.assertTrue(r is None or 'No ' in r['answer'],r)
if __name__=='__main__': unittest.main(verbosity=2)
