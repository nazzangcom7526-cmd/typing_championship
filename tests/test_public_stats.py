
import sqlite3
from championship.storage import Store, LEGACY_SCHEMA
from championship.backup import snapshot, restore


def test_stats_aggregate_and_legacy(tmp_path):
    now=[1000.0]
    path=tmp_path/'live.sqlite3'
    with sqlite3.connect(path) as c:
        c.executescript(LEGACY_SCHEMA)
    old=snapshot(path,tmp_path/'old.sqlite3')
    s=Store(path,clock=lambda: now[0])
    cid,vid=s.publish('Demo',['abc','abcdef'])
    for i in range(5):
        uid=s.register(f'person{i}',f'Synthetic {i}','demo-password-123')
        ticket,_=s.join()
        s.bind(ticket,uid)
        aid,_=s.start(ticket,uid,cid)
        now[0]+=3
        s.submit(ticket,uid,aid,1,'abc')
        now[0]+=3
        s.submit(ticket,uid,aid,2,'abcdef')
        s.release(ticket)
        if i==3:
            assert s.public_stats(vid)['avg_cpm'] is None
    result=s.public_stats(vid)
    assert result['participants']==5 and result['completions']==5
    assert result['avg_cpm']==90
    assert result['sentences'][0]['avg_cpm']==60
    assert result['sentences'][1]['avg_cpm']==120
    assert result['avg_accuracy']==100
    assert 'name' not in str(result) and 'user_id' not in str(result)
    assert len(s.leaderboard(vid))==5
    safety=restore(old,path)
    assert safety.is_file()
    Store(path)
    assert Store(safety).public_stats(vid)['participants']==5
