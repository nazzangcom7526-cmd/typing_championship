from concurrent.futures import ThreadPoolExecutor
import sqlite3
import pytest
from championship.scoring import units,compare,aggregate
from championship.storage import Store

class Clock:
    t=1000
    def __call__(self): return self.t

def test_scoring():
    assert units('한글')=='ㅎㅏㄴㄱㅡㄹ'
    assert units('과 값')=='ㄱㅗㅏ ㄱㅏㅂㅅ'
    assert compare('abc','axc')==(2,1,3)
    assert compare('abc','abxc')==(3,1,4)
    assert compare('abc','ac')==(2,1,3)
    assert aggregate([(3,0,3),(9,0,9)],12)['cpm']==60

def test_contests_and_persistence(tmp_path):
    clock=Clock(); path=tmp_path/'db.sqlite'; s=Store(path,clock=clock)
    u=s.register('user1','테스트','example-password-123'); assert s.authenticate('USER1','example-password-123')==u
    assert s.authenticate('user1','wrong') is None
    with pytest.raises(sqlite3.IntegrityError): s.register('user1','duplicate','example-password-123')
    token,st=s.join(); s.bind(token,u)
    c,v=s.publish('Three',['한글','abc','123']); c2,v2=s.publish('Ten',['abc']*10)
    a,first=s.start(token,u,c); assert first=='한글'
    clock.t+=2
    with pytest.raises(ValueError): s.submit(token,u,a,2,'abc')
    assert s.submit(token,u,a,1,'한글')['ordinal']==2
    with pytest.raises(ValueError): s.submit(token,u,a,1,'한글')
    _,newv=s.publish('Three revised',['new'],c)
    clock.t+=2; assert s.submit(token,u,a,2,'abc')['ordinal']==3
    clock.t+=2; result=s.submit(token,u,a,3,'123'); assert result['cpm']==120 and result['accuracy']==100
    assert len(s.leaderboard(v))==1 and not s.leaderboard(newv)
    a,_=s.start(token,u,c2)
    for i in range(1,11):
        clock.t+=1; result=s.submit(token,u,a,i,'abc')
    assert result['cpm']==180 and len(s.leaderboard(v2))==1
    s2=Store(path,clock=clock); assert len(s2.leaderboard(v))==1 and len(s2.leaderboard(v2))==1

def test_fifo_concurrent(tmp_path):
    clock=Clock(); s=Store(tmp_path/'q.sqlite',clock=clock)
    with ThreadPoolExecutor(max_workers=24) as ex: tickets=list(ex.map(lambda _:s.join(),range(150)))
    active=[(t,st) for t,st in tickets if st['state']=='admitted']; waiting=sorted([(t,st) for t,st in tickets if st['state']=='waiting'],key=lambda x:x[1]['number'])
    assert len(active)==100 and len(waiting)==50
    assert s.join(waiting[0][0])[1]['number']==waiting[0][1]['number']
    s.release(active[0][0]); assert s.heartbeat(waiting[0][0])['state']=='admitted'; assert s.heartbeat(waiting[1][0])['state']=='waiting'
    clock.t+=61; assert s.heartbeat(waiting[1][0])['state']=='expired'

def test_capacity_2000(tmp_path):
    clock=Clock(); s=Store(tmp_path/'large.sqlite',clock=clock)
    # Synthetic rows exercise DB scale, not password hashing throughput.
    with s.connect(True) as c: c.executemany('INSERT INTO users(login,name,password_hash,created) VALUES(?,?,?,?)',((f'u{i}',f'User {i}','synthetic-invalid-hash',clock()) for i in range(2000)))
    states=[s.join()[1]['state'] for _ in range(2000)]
    assert states.count('full')==1400
    with s.connect() as c:
        assert c.execute('SELECT COUNT(*) FROM users').fetchone()[0]==2000
        assert c.execute("SELECT COUNT(*) FROM tickets WHERE state='admitted'").fetchone()[0]==100
        assert c.execute("SELECT COUNT(*) FROM tickets WHERE state='waiting'").fetchone()[0]==500

def test_duplicate_account_and_release(tmp_path):
    clock=Clock(); s=Store(tmp_path/'dup.sqlite',clock=clock);u=s.register('user1','test','example-password-123')
    t1,_=s.join(); t2,_=s.join();s.bind(t1,u)
    with pytest.raises(sqlite3.IntegrityError): s.bind(t2,u)
    c,_=s.publish('test',['abc']); s.start(t1,u,c);s.release(t1);s.bind(t2,u);s.start(t2,u,c)


def test_queue_full_existing_ticket_and_no_wait(tmp_path):
    s=Store(tmp_path/'limit.sqlite',capacity=1,waiting_capacity=1)
    a,_=s.join(); b,waiting=s.join()
    assert waiting['state']=='waiting'
    assert s.join()==(None,dict(state='full',number=None,ahead=None))
    assert s.join(b)[1]['number']==waiting['number']
    s.release(a); assert s.heartbeat(b)['state']=='admitted'
    assert s.join()[1]['state']=='waiting'
    t=Store(tmp_path/'zero.sqlite',capacity=1,waiting_capacity=0)
    t.join(); assert t.join()[1]['state']=='full'


def test_personal_best_only_accepted_and_same_version(tmp_path):
    clock=Clock(); s=Store(tmp_path/'best.sqlite',clock=clock);u=s.register('bestuser','test','example-password-123');token,_=s.join();s.bind(token,u);cid,vid=s.publish('Best',['abc'])
    def attempt(seconds,flagged=False):
        aid,_=s.start(token,u,cid);clock.t+=seconds;return s.submit(token,u,aid,1,'abc',flagged=flagged)
    a=attempt(10);assert a['personal_best'] and a['first_record']
    a=attempt(12);assert not a['personal_best']
    a=attempt(3,True);assert a['review']=='pending' and not a['personal_best']
    a=attempt(5);assert a['personal_best'] and not a['first_record']
    s.publish('Best revised',['abc'],cid);assert attempt(10)['first_record']
