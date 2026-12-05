"""Offline integration checks: real local API and SQLite; no model downloads, no CUDA."""
import os,tempfile,unittest,io,json,asyncio,uuid
from pathlib import Path
from unittest.mock import patch
TMP=tempfile.TemporaryDirectory(prefix='fq-integration-')
os.environ.update(APP_KIND='Freight',APP_DATA_DIR=TMP.name,AI_MODE='OFF',NO_WORKER='1',DEMO_MODE='0',ADMIN_PASSWORD='TestOnly-'+uuid.uuid4().hex,RATE_LIMIT_OFF='1')
for k in ('PERSIST_DIR','DRIVE_DB_DIR','KB_DRIVE_DIR'):os.environ.pop(k,None)
import server,db,authx,config,gpu,profile_photo,response_archive,hardware_mode,sim_fq,sim_fq_v2
from fastapi.testclient import TestClient
from PIL import Image
class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.startup();cls.admin=TestClient(server.app);cls.customer=TestClient(server.app)
        assert cls.admin.post('/api/login',json={'login':config.ADMIN_EMAIL_ID,'password':config.ADMIN_PASSWORD}).status_code==200
        assert authx.register('fixtureuser','fixture@example.invalid','FixturePassword123','Customer',authx.QUESTIONS[0],'answer')[0]
        assert cls.customer.post('/api/login',json={'login':'fixture@example.invalid','password':'FixturePassword123'}).status_code==200
    @classmethod
    def tearDownClass(cls):server.shutdown()
    def png(self,color='blue'):
        f=io.BytesIO();Image.new('RGB',(640,480),color).save(f,'PNG');return f.getvalue()
    def ask(self,q,sid='archive-test'):
        r=self.admin.post('/api/copilot',json={'q':q,'sid':sid,'lang':'English'});self.assertEqual(r.status_code,200)
        return next(e for e in (json.loads(x[6:]) for x in r.text.splitlines() if x.startswith('data: ')) if e['ev']=='final')
    def test_01_startup_and_assets(self):
        self.assertTrue(self.admin.get('/api/health').json()['ok']);self.assertEqual(self.admin.get('/api/health').json()['gpu']['mode'],'OFF');self.assertEqual(self.admin.get('/api/health').json()['gpu']['models']['llm']['state'],'off')
        self.assertEqual(self.admin.get('/').status_code,200);self.assertEqual(self.admin.get('/welcome').status_code,200);self.assertEqual(self.admin.get('/static/vendor/world.topo.json').json()['type'],'Topology');self.assertEqual(self.admin.get('/static/ship.svg').status_code,200);self.assertEqual(self.admin.get('/copilot-plus',follow_redirects=False).status_code,303)
    def test_00_workspace_and_cover(self):
        for kind in ('background','cover'):
            url='/api/profile/'+kind
            self.assertEqual(TestClient(server.app).get(url).status_code,401)
            self.assertEqual(self.admin.get(url).status_code,404)
            self.assertEqual(self.admin.post(url,content=self.png(),headers={'content-type':'image/png'}).status_code,200)
            self.assertEqual(self.customer.get(url).status_code,404)
            result=self.admin.get(url);self.assertEqual(result.status_code,200)
            self.assertEqual(result.headers['content-type'],'image/jpeg')
            self.assertIn('no-store',result.headers['cache-control'])
            self.assertEqual(self.admin.post(url,content=b'bad',headers={'content-type':'image/png'}).status_code,400)
            self.assertEqual(self.admin.get(url).content,result.content)
            self.assertEqual(self.customer.post(url,content=self.png('red'),headers={'content-type':'image/png'}).status_code,200)
            self.assertNotEqual(self.customer.get(url).content,result.content)
            self.assertEqual(self.admin.get(url).content,result.content)
            if kind=='background':
                self.assertTrue(self.admin.get('/api/me').json()['has_background'])
                server._boot()
                self.assertEqual(self.admin.get(url).content,result.content)
                fresh=TestClient(server.app)
                self.assertEqual(fresh.post('/api/login',json={'login':config.ADMIN_EMAIL_ID,'password':config.ADMIN_PASSWORD}).status_code,200)
                self.assertTrue(fresh.get('/api/me').json()['has_background'])
                self.assertEqual(self.admin.get('/api/page/profile?tab=appearance').json()['blocks'][0]['t'],'workspace_appearance')
            else:
                self.assertTrue(self.admin.get('/api/page/profile').json()['blocks'][0]['has_cover'])
            self.assertEqual(self.admin.delete(url).status_code,200)
            self.assertEqual(self.admin.get(url).status_code,404)
            self.assertEqual(self.customer.get(url).status_code,200)
            self.assertEqual(self.customer.delete(url).status_code,200)
        self.assertFalse(self.admin.get('/api/me').json()['has_background'])
    def test_02_photo_lifecycle_and_account_isolation(self):
        self.assertEqual(self.admin.get('/api/profile/photo').status_code,404)
        self.assertEqual(TestClient(server.app).post('/api/profile/photo',content=self.png(),headers={'content-type':'image/png'}).status_code,401)
        self.assertEqual(self.admin.post('/api/profile/photo',content=self.png(),headers={'content-type':'image/png'}).status_code,200)
        a=self.admin.get('/api/profile/photo');self.assertEqual(a.status_code,200);self.assertEqual(a.headers['content-type'],'image/jpeg');self.assertLessEqual(max(Image.open(io.BytesIO(a.content)).size),512)
        self.assertEqual(self.customer.get('/api/profile/photo').status_code,404)
        self.assertEqual(self.admin.post('/api/profile/photo',content=self.png('red'),headers={'content-type':'image/png'}).status_code,200);self.assertNotEqual(a.content,self.admin.get('/api/profile/photo').content)
        p=self.admin.get('/api/page/profile').json();self.assertTrue(p['blocks'][0]['has_photo']);self.assertEqual(p['blocks'][0]['t'],'profile_photo')
        self.assertEqual(self.admin.delete('/api/profile/photo').status_code,200);self.assertEqual(self.admin.get('/api/profile/photo').status_code,404)
    def test_03_invalid_photo(self):
        for typ,content in [('image/svg+xml',b'<svg/>'),('image/png',b'not a photo'),('image/png',b'X'*(5*1024*1024+1))]:self.assertEqual(self.admin.post('/api/profile/photo',content=content,headers={'content-type':typ}).status_code,400)
    def test_04_per_answer_csv_immutable_and_scoped(self):
        a=self.ask('How many shipments are delivered?');ident=a['response_id'];p='/api/copilot/responses/'+ident+'/csv';before=self.admin.get(p)
        self.assertEqual(before.status_code,200);self.assertIn('How many shipments are delivered?',before.text)
        b=self.ask('How many shipments are on customs hold?');self.assertNotEqual(ident,b['response_id']);self.assertEqual(before.content,self.admin.get(p).content)
        self.assertEqual(self.customer.get(p).status_code,404);self.assertEqual(self.customer.post(p[:-3]+'feedback',json={'helpful':True}).status_code,404)
        self.assertEqual(self.admin.post(p[:-3]+'feedback',json={'helpful':True}).status_code,200)
        self.assertEqual(self.admin.delete('/api/chats/archive-test').status_code,200);self.assertEqual(self.admin.get(p).status_code,404)
    def test_05_live_stream_async(self):
        class Req:
            async def is_disconnected(self):return False
        async def read():
            with patch.object(server,'user_of',return_value={'email':config.ADMIN_EMAIL_ID,'role':'Admin'}):
                r=await server.stream(Req());it=r.body_iterator
                try:line=await anext(it);self.assertTrue(line.startswith('data: '));self.assertIn('gpu',json.loads(line[6:]))
                finally:await it.aclose()
        asyncio.run(read())
    def test_06_hardware_modes(self):
        self.assertEqual(hardware_mode.choose(12,8,False),'FULL');self.assertEqual(hardware_mode.choose(6,8,False),'LITE');self.assertEqual(hardware_mode.choose(0,16,True),'LITE');self.assertEqual(hardware_mode.choose(0,8,True),'OFF');self.assertEqual(hardware_mode.choose(0,16,False),'OFF')
    def test_07_m3_simulator_wiring_and_read_only(self):
        self.assertIs(sim_fq.RUN['quotes'],sim_fq_v2.run_quote_v2);self.assertIs(sim_fq.RUN['route'],sim_fq_v2.run_route_v2)
        with db.get_conn() as c:before=c.execute('SELECT COUNT(*),SUM(final_price) FROM freight_quotes').fetchone()
        r=self.admin.post('/api/sim/run',json={'page':'quotes','pct':15,'carrier':2,'fx':0,'price':0,'agents':'no'});self.assertEqual(r.status_code,200,r.text[:400]);self.assertIn('P10',r.text);self.assertIn('P90',r.text)
        with db.get_conn() as c:self.assertEqual(before,c.execute('SELECT COUNT(*),SUM(final_price) FROM freight_quotes').fetchone())
        self.assertEqual(self.customer.post('/api/sim/run',json={'page':'quotes'}).status_code,403)
    def test_08_data_survives_boot(self):
        with db.get_conn() as c:c.execute("UPDATE shipments SET status='Delivered' WHERE shipment_id=(SELECT shipment_id FROM shipments LIMIT 1)");sid=c.execute('SELECT shipment_id FROM shipments LIMIT 1').fetchone()[0]
        server._boot()
        with db.get_conn() as c:self.assertEqual(c.execute('SELECT status FROM shipments WHERE shipment_id=?',(sid,)).fetchone()[0],'Delivered')
    def test_09_profile_rename(self):
        self.assertEqual(self.admin.post('/api/profile',json={'username':'NewFixtureAdmin','lang':'English'}).status_code,200);self.assertEqual(self.admin.get('/api/me').json()['user']['username'],'NewFixtureAdmin')
if __name__=='__main__':unittest.main(verbosity=2)
