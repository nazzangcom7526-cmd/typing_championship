import io
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app import create_app
from championship.storage import Store

H={'X-Typing-Request':'1'}
KEY='test-admin-code'
@pytest.fixture
def apps(tmp_path):
    s=Store(tmp_path/'db.sqlite')
    return s,TestClient(create_app('participant',s)),TestClient(create_app('admin',s,KEY))

def test_health_and_separation(apps):
    _,p,a=apps
    for client,role in [(p,'participant'),(a,'admin')]:
        assert client.get('/health').json()=={'role':role,'status':'ok'}
        assert client.get('/').status_code==200
    assert p.get('/api/admin/summary').status_code==404
    assert a.get('/api/contests').status_code==404
    assert a.get('/api/admin/export').status_code==403
    assert p.post('/api/join',json={}).status_code==403

def test_end_to_end(apps):
    s,p,a=apps
    def post(client,path,data):
        r=client.post(path,json=data,headers=H);assert r.status_code==200,r.text;return r.json()
    post(a,'/api/admin/login',{'key':KEY})
    c=post(a,'/api/admin/publish',{'title':'Test competition','sentences':['한글','abc','xyz']})
    assert post(p,'/api/join',{})['state']=='admitted'
    post(p,'/api/account',{'register':True,'login':'test123','name':'=1+1','password':'test-password-123'})
    assert len(p.get('/api/contests').json())==1
    game=post(p,'/api/start',{'contest_id':c['id']});assert game['count']==3
    # Advance server clock to avoid an unrealistic high speed in the automated test.
    with s.connect(True) as db:db.execute('UPDATE attempts SET started=started-60 WHERE id=?',(game['id'],))
    for i,t in enumerate(['한글','abc','xyz'],1):
        result=post(p,'/api/submit',{'id':game['id'],'ordinal':i,'text':t})
    assert result['accuracy']==100 and result['review']=='accepted'
    assert len(p.get('/api/history').json())==1
    assert p.get('/api/rank/'+str(c['version'])).status_code==404
    stats=p.get('/api/statistics/'+str(c['version'])).json()
    assert stats['participants']==1 and stats['completions']==1
    assert stats['overall']['cpm'] is None and stats['overall']['accuracy'] is None
    assert all(row['cpm'] is None and row['accuracy'] is None for row in stats['sentences'])
    assert a.get('/api/admin/summary').json()['attempts']==1
    response=a.get('/api/admin/export');assert response.status_code==200
    wb=load_workbook(io.BytesIO(response.content));assert wb.sheetnames==['회원','전체 기록','최고 기록','문장별 기록'];assert wb['회원']['B2'].data_type=='s'
    assert wb['전체 기록'].max_row==2
    post(p,'/api/leave',{});assert p.get('/api/history').status_code==403

def test_full_endpoint(tmp_path):
    s=Store(tmp_path/'full.sqlite',capacity=1,waiting_capacity=1);app=create_app('participant',s)
    a,b,c=[TestClient(app) for _ in range(3)]
    def join(client):return client.post('/api/join',json={},headers=H).json()
    assert join(a)['state']=='admitted'; first=join(b);assert first['state']=='waiting';assert join(b)==first
    assert join(c)['state']=='full';assert 'typing_ticket' not in c.cookies
    a.post('/api/leave',json={},headers=H)
    assert b.post('/api/heartbeat',json={},headers=H).json()['state']=='admitted'
    assert join(c)['state']=='waiting'

def test_invalid_role():
    with pytest.raises(ValueError):create_app('unknown')

def test_admin_navigation_api(apps):
    s,p,a=apps
    def post(client,path,data):
        r=client.post(path,json=data,headers=H);assert r.status_code==200,r.text;return r.json()
    endpoints=['members','sessions','record-search','versions/1','ranking/1']
    for e in endpoints:
        assert a.get('/api/admin/'+e).status_code==403
        assert p.get('/api/admin/'+e).status_code==404
    post(a,'/api/admin/login',{'key':KEY})
    c=post(a,'/api/admin/publish',{'title':'테스트','sentences':['한글','abc','xyz']})
    assert a.get('/api/admin/contests').json()[0]['sentence_count']==3
    post(p,'/api/join',{})
    post(p,'/api/account',{'register':True,'login':'member123','name':'테스트회원','password':'test-password-123'})
    assert a.get('/api/admin/members?q=member').json()['total']==1
    assert a.get('/api/admin/members?q=none').json()['total']==0
    assert 'password_hash' not in a.get('/api/admin/members').json()['rows'][0]
    game=post(p,'/api/start',{'contest_id':c['id']})
    with s.connect(True) as db:db.execute('UPDATE attempts SET started=started-60 WHERE id=?',(game['id'],))
    for i,t in enumerate(['한글','abc','xyz'],1):post(p,'/api/submit',{'id':game['id'],'ordinal':i,'text':t})
    assert a.get('/api/admin/record-search',params={'contest':c['id'],'review':'accepted','q':'member'}).json()['total']==1
    assert len(a.get('/api/admin/ranking/'+str(c['version'])).json())==1
    assert a.get('/api/admin/versions/'+str(c['id'])).json()[0]['sentence_count']==3
    post(a,'/api/admin/review',{'id':game['id'],'review':'rejected'})
    assert a.get('/api/admin/ranking/'+str(c['version'])).json()==[]
    assert a.get('/api/admin/record-search?review=rejected').json()['total']==1
    session=a.get('/api/admin/sessions').json()[0]
    assert 'token_hash' not in session
    post(a,'/api/admin/release',{'seq':session['seq']})
    assert p.get('/api/history').status_code==403
    assert a.get('/api/admin/sessions').json()==[]
    post(a,'/api/admin/logout',{})
    assert a.get('/api/admin/members').status_code==403

def test_admin_member_pagination(apps):
    s,_,a=apps
    with s.connect(True) as db:
        db.executemany('INSERT INTO users(login,name,password_hash,created) VALUES(?,?,?,?)',[(f'fake{i:04}',f'가상{i}','not-a-real-hash',0) for i in range(120)])
    assert a.post('/api/admin/login',headers=H,json={'key':KEY}).status_code==200
    p1=a.get('/api/admin/members?page=1').json();p3=a.get('/api/admin/members?page=3').json()
    assert p1['total']==120 and len(p1['rows'])==50 and len(p3['rows'])==20
    assert not {r['id'] for r in p1['rows']} & {r['id'] for r in p3['rows']}

def test_restored_brand_and_statistics(apps):
    s,p,a=apps
    assert p.get('/api/brand').json()['team_name']=='TYPE / ARENA'
    assert p.post('/api/admin/brand',headers=H,json={'team_name':'test'}).status_code==404
    assert a.post('/api/admin/brand',headers=H,json={'team_name':'test'}).status_code==403
    assert a.post('/api/admin/login',headers=H,json={'key':KEY}).status_code==200
    assert a.post('/api/admin/brand',headers=H,json={'team_name':'TEST TEAM'}).json()['team_name']=='TEST TEAM'
    assert p.get('/api/brand').json()['team_name']=='TEST TEAM'
    assert Store(s.path).brand()=='TEST TEAM'
    cid,vid=s.publish('test',['abc'])
    assert p.get('/api/statistics/'+str(vid)).status_code==403
    for i in range(5):
        uid=s.register('person'+str(i),'Synthetic'+str(i),'test-password-123')
        token,_=s.join();s.bind(token,uid)
        aid,_=s.start(token,uid,cid)
        with s.connect(True) as db: db.execute('UPDATE attempts SET started=started-10 WHERE id=?',(aid,))
        assert s.submit(token,uid,aid,1,'abc')['review']=='accepted'
        result=s.statistics(vid)
        assert result['participants']==i+1
        assert (result['overall']['accuracy'] is not None)==(i==4)
        assert (result['sentences'][0]['cpm'] is not None)==(i==4)
        s.release(token)
    assert result['overall']['accuracy']==100
    assert result['sentences'][0]['accuracy']==100
    assert 'Synthetic' not in str(result) and 'user_id' not in str(result)
    assert len(a.get('/api/admin/ranking/'+str(vid)).json())==5

def test_v09_active_timing_and_migration(tmp_path):
    class Clock:
        t=1000
        def __call__(self):return self.t
    clock=Clock()
    path=tmp_path/'migration.sqlite'
    old=Store(path,clock=clock)
    uid=old.register('test01','Tester','12345')
    assert old.authenticate('test01','12345')==uid
    with pytest.raises(ValueError):old.register('test02','Tester','1234')
    cid,legacy=old.publish('Test',['abc','abcdef'])
    token,_=old.join();old.bind(token,uid)
    aid,_=old.start(token,uid,cid)
    clock.t+=5;old.submit(token,uid,aid,1,'abc')
    clock.t+=5;old.submit(token,uid,aid,2,'abcdef')
    old.release(token)
    s=Store(path,clock=clock,timing_mode='active')
    with s.connect() as db:
        vid=db.execute('SELECT active_version FROM contests WHERE id=?',(cid,)).fetchone()[0]
    assert vid!=legacy and len(s.leaderboard(legacy))==1 and not s.leaderboard(vid)
    assert Store(path,clock=clock,timing_mode='active').timing_mode=='active'
    with s.connect() as db:assert db.execute('SELECT active_version FROM contests WHERE id=?',(cid,)).fetchone()[0]==vid
    p=TestClient(create_app('participant',s))
    def post(url,data):
        r=p.post(url,json=data,headers=H);assert r.status_code==200,r.text;return r.json()
    post('/api/join',{});post('/api/account',{'login':'test01','password':'12345'})
    game=post('/api/start',{'contest_id':cid})
    assert game['timing_mode']=='active'
    clock.t+=7
    assert p.post('/api/submit',headers=H,json={'id':game['id'],'ordinal':1,'text':'abc'}).status_code==400
    payload={'id':game['id'],'ordinal':1}
    post('/api/sentence-start',payload);clock.t+=2;post('/api/sentence-start',payload);clock.t+=3
    partial=post('/api/submit',dict(payload,text='abc'))
    assert partial['sentence']['elapsed']==5
    clock.t+=20
    payload['ordinal']=2
    post('/api/sentence-start',payload);clock.t+=10
    result=post('/api/submit',dict(payload,text='abcdef'))
    assert result['elapsed']==15 and result['cpm']==36 and result['accuracy']==100
    assert [r['elapsed'] for r in result['sentences']]==[5,10]
    assert len(s.leaderboard(legacy))==len(s.leaderboard(vid))==1
