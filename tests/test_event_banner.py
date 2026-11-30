from fastapi.testclient import TestClient
from app import create_app
from championship.storage import Store
from championship.backup import snapshot, restore


def post(client,url,data):
    return client.post(url,json=data,headers={'X-Typing-Request':'1'})


def test_embedded_branding(tmp_path):
    path=tmp_path/'db.sqlite3'
    store=Store(path)
    player=TestClient(create_app('participant',store))
    admin=TestClient(create_app('admin',store,'test-key'))
    import hashlib
    image=player.get('/static/arena-background.jpg')
    assert image.status_code==200 and image.headers['content-type']=='image/jpeg'
    assert hashlib.sha256(image.content).hexdigest()=='dd20590610ab8adc535fa5218368ae87b5b250ca1ba3bc13e8664aec69955d6a'
    assert "url('/static/arena-background.jpg')" in player.get('/static/participant.css').text
    html=player.get('/').text
    assert 'Made by Famous' in html and 'arena-team' in html and 'Passion4Dream' in html
    assert player.get('/api/presentation').json()=={'team_name':'우리 팀'}
    assert post(player,'/api/admin/presentation',{'team_name':'Test'}).status_code==404
    assert post(admin,'/api/admin/presentation',{'team_name':'Test'}).status_code==403
    assert post(admin,'/api/admin/login',{'key':'test-key'}).status_code==200
    assert post(admin,'/api/admin/presentation',{'team_name':'Team / A'}).json()=={'team_name':'Team / A'}
    assert player.get('/api/presentation').json()=={'team_name':'Team / A'}
    assert Store(path).presentation()['team_name']=='Team / A'
    assert post(admin,'/api/admin/presentation',{'team_name':'bad\nname'}).status_code==400
    backup=snapshot(path,tmp_path/'backup.sqlite3')
    store.set_presentation('Changed')
    restore(backup,path)
    assert Store(path).presentation()['team_name']=='Team / A'
