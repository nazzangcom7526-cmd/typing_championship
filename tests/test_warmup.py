import io
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app import create_app
from championship.storage import Store
from championship.proverbs import PROVERBS
from championship.scoring import units

H={'X-Typing-Request':'1'}

class Clock:
    t=1000
    def __call__(self):return self.t

def test_warmup_lifecycle(tmp_path):
    clock=Clock();s=Store(tmp_path/'test.sqlite',clock=clock,timing_mode='active')
    p=TestClient(create_app('participant',s));a=TestClient(create_app('admin',s,'admin-test'))
    def post(c,path,data):
        r=c.post(path,json=data,headers=H)
        assert r.status_code==200,r.text
        return r.json()
    assert len(PROVERBS)==len(set(PROVERBS))==100
    assert p.get('/api/warmup/status').status_code==403
    assert p.get('/api/admin/warmup').status_code==404
    assert a.get('/api/admin/warmup').status_code==403
    assert a.get('/api/warmup/status').status_code==404
    post(a,'/api/admin/login',{'key':'admin-test'})
    assert len(a.get('/api/admin/warmup').json()['proverbs'])==100
    post(p,'/api/join',{})
    post(p,'/api/account',{'register':True,'login':'warmuser','name':'Warm user','password':'12345'})
    assert not p.get('/api/warmup/status').json()['open']
    assert p.post('/api/warmup/draw',headers=H,json={}).status_code==400
    post(a,'/api/admin/warmup/config',{'open':True,'minimum':95})
    r=post(p,'/api/warmup/draw',{})
    assert r['text'] in PROVERBS
    payload={'id':r['id'],'text':r['text']}
    assert p.post('/api/warmup/submit',headers=H,json=payload).status_code==400
    clock.t+=10
    post(p,'/api/warmup/start',{'id':r['id']})
    clock.t+=2
    post(p,'/api/warmup/start',{'id':r['id']})
    clock.t+=8
    result=post(p,'/api/warmup/submit',payload)
    assert result['elapsed']==10 and result['cpm']==6*len(units(r['text']))
    assert result['accuracy']==100 and result['review']=='accepted'
    assert result['personal_best'] and result['global_best'] and result['proverb_best']
    assert post(p,'/api/warmup/submit',payload)==result
    next_round=post(p,'/api/warmup/draw',{})
    assert next_round['text']!=r['text']
    assert next_round['personal']['cpm']==result['cpm']
    post(p,'/api/warmup/start',{'id':next_round['id']})
    clock.t+=10
    pending=post(p,'/api/warmup/submit',{'id':next_round['id'],'text':next_round['text'],'flagged':True})
    assert pending['review']=='pending' and not pending['personal_best']
    assert p.get('/api/history').json()==[]
    assert a.get('/api/admin/warmup').json()['rounds']==2
    assert a.post('/api/admin/warmup/reset',headers=H,json={'confirm':'RESET'}).status_code==400
    r3=post(p,'/api/warmup/draw',{})
    post(a,'/api/admin/warmup/config',{'open':False,'minimum':95})
    assert p.post('/api/warmup/start',headers=H,json={'id':r3['id']}).status_code==400
    post(a,'/api/admin/warmup/reset',{'confirm':'RESET'})
    status=a.get('/api/admin/warmup').json()
    assert status['season']==2 and status['rounds']==0
    assert p.get('/api/warmup/status').json()['personal'] is None
    export=a.get('/api/admin/warmup/export')
    assert export.status_code==200
    wb=load_workbook(io.BytesIO(export.content))
    assert wb.sheetnames==['손풀기 전체 기록','개인 최고 기록','속담별 최고 기록']
    assert wb.worksheets[0].max_row==3
    # Existing data survives another app init; seed never duplicates.
    a2=TestClient(create_app('admin',s,'admin-test'))
    post(a2,'/api/admin/login',{'key':'admin-test'})
    assert len(a2.get('/api/admin/warmup').json()['proverbs'])==100

def test_warmup_edit_and_official_isolation(tmp_path):
    clock=Clock();s=Store(tmp_path/'test.sqlite',clock=clock,timing_mode='active')
    p=TestClient(create_app('participant',s));a=TestClient(create_app('admin',s,'key'))
    def post(c,path,data):
        r=c.post(path,json=data,headers=H)
        assert r.status_code==200,r.text
        return r.json()
    post(a,'/api/admin/login',{'key':'key'})
    item=a.get('/api/admin/warmup').json()['proverbs'][0]
    post(a,'/api/admin/warmup/proverb',{'action':'edit','id':item['id'],'text':'새로운 도전은 새로운 시작이다.'})
    assert len(a.get('/api/admin/warmup').json()['proverbs'])==100
    post(a,'/api/admin/warmup/proverb',{'action':'add','text':'하나를 보면 열을 안다.'})
    assert len(a.get('/api/admin/warmup').json()['proverbs'])==101
    post(a,'/api/admin/warmup/config',{'open':True,'minimum':95})
    post(p,'/api/join',{})
    post(p,'/api/account',{'register':True,'login':'warmuser','name':'Test','password':'12345'})
    r=post(p,'/api/warmup/draw',{})
    cid,vid=s.publish('official',['abc'])
    game=post(p,'/api/start',{'contest_id':cid})
    assert p.post('/api/warmup/start',headers=H,json={'id':r['id']}).status_code==400
    assert p.post('/api/warmup/draw',headers=H,json={}).status_code==400
    post(p,'/api/sentence-start',{'id':game['id'],'ordinal':1});clock.t+=5
    result=post(p,'/api/submit',{'id':game['id'],'ordinal':1,'text':'abc'})
    assert result['cpm']==36 and len(s.leaderboard(vid))==1
    assert a.get('/api/admin/warmup').json()['rounds']==0
