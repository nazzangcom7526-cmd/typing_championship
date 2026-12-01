"""Optional browser UI smoke test with real FastAPI TestClient via Playwright bridge.
No HTTP listener. Install playwright and Chromium separately for this development check.
"""
from pathlib import Path
import tempfile,json,re,sys,os
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app,WEB
from championship.storage import Store

def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp())
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p:
        s=Store(Path(tmp)/'smoke.sqlite',timing_mode='active'); a=TestClient(create_app('admin',s,'test')); client=TestClient(create_app('participant',s));
        samples=['함께 도전하고 새로운 기록을 만들어 갑니다.','정확한 타자는 집중력에서 시작됩니다.','마지막까지 나의 한계에 도전합니다.']
        cid,vid=s.publish('스피드 챌린지',samples);s.publish('정확도 마스터',samples*2);s.publish('챔피언스 리그',samples*3)
        # Seed valid official results for podium UI; no production data.
        for i,seconds in enumerate([15,20,25]):
            uid=s.register(f'podium{i}',f'테스트 선수 {i+1}','demo-password-123'); ticket,_=s.join();s.bind(ticket,uid);aid,_=s.start(ticket,uid,cid)
            with s.connect(True) as db:db.execute('UPDATE attempts SET started=started-? WHERE id=?',(seconds,aid))
            for ordinal,line in enumerate(samples,1):
                s.start_sentence(ticket,uid,aid,ordinal)
                with s.connect(True) as db:db.execute('UPDATE sentence_starts SET started=started-? WHERE attempt_id=? AND ordinal=?',(seconds,aid,ordinal))
                result=s.submit(ticket,uid,aid,ordinal,line)
            assert result['review']=='accepted',result
            s.release(ticket)
        b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,headless=True,args=['--no-sandbox']); page=b.new_page(viewport={'width':1440,'height':1100},device_scale_factor=1);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        def bridge(source,url,method,data):
            r=client.request(method,url,json=data if method=='POST' else None,headers={'X-Typing-Request':'1'});return {'ok':r.is_success,'json':r.json()}
        page.expose_binding('bridge',bridge)
        html=(WEB/'participant.html').read_text();html=re.sub(r'<link rel="stylesheet"[^>]*>','',html);html=re.sub(r'<script defer[^>]*></script>','',html)
        page.set_content(html);page.add_style_tag(content=(WEB/'participant.css').read_text());page.add_script_tag(content="window.fetch=async (url,options={})=>{const r=await window.bridge(url,options.method||'GET',options.body?JSON.parse(options.body):null);return {ok:r.ok,json:async()=>r.json}};");page.add_script_tag(content=(WEB/'participant.js').read_text())
        page.get_by_role('button',name='회원가입',exact=True).click();page.get_by_label('참가자 ID').fill('demo123');page.get_by_label('비밀번호 (5자 이상)').fill('12345');page.get_by_label('이름',exact=True).fill('테스트 참가자');page.get_by_role('button',name='회원가입 후 입장').click();page.get_by_role('heading',name='테스트 참가자님, 도전할 대회를 선택하세요.').wait_for();page.screenshot(path=str(out/'participant_lobby.png'),full_page=True,animations="disabled")
        page.get_by_role('button',name='도전하기').first.click();page.get_by_text('문장 1 / 3').wait_for();typing=page.get_by_role('textbox',name='타자 입력');typing.fill(samples[0][:12]);page.screenshot(path=str(out/'participant_game.png'),full_page=True,animations="disabled")
        # Test composing input prevents submitting during IME and paste is cancelled.
        typing.evaluate("e=>e.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))");assert page.get_by_role('button',name='다음 문장').is_disabled();typing.evaluate("e=>e.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}))")
        assert typing.evaluate("e=>!e.dispatchEvent(new Event('paste',{bubbles:true,cancelable:true}))")
        page.get_by_text('복사·붙여넣기 또는 드래그 입력',exact=False).wait_for()
        with s.connect(True) as db:db.execute("UPDATE attempts SET started=started-60 WHERE state='running'")
        for i,t in enumerate(samples,1):
            typing.fill(t);page.get_by_role('button',name='다음 문장' if i<3 else '기록 제출').click()
            if i<3:page.get_by_text(f'문장 {i+1} / 3').wait_for()
        page.get_by_role('heading',name='도전을 완료했습니다!').wait_for();page.get_by_text('관리자 검토가 필요합니다.',exact=False).wait_for();page.screenshot(path=str(out/'participant_result.png'),full_page=True,animations="disabled")
        page.get_by_role('button',name='대회 목록',exact=True).click();page.get_by_role('button',name='참여 통계',exact=True).first.click();page.get_by_role('heading',name='참여 통계').wait_for();assert page.get_by_text('공개 기준 미달',exact=True).count()>0;assert page.get_by_text('테스트 선수 1',exact=True).count()==0;page.screenshot(path=str(out/'participant_statistics.png'),full_page=True,animations="disabled");page.get_by_role('button',name='← 대회 목록').click();page.get_by_role('button',name='내 도전 기록').click();page.get_by_role('heading',name='내 도전 기록').wait_for();page.get_by_text('검토 중',exact=True).wait_for();page.get_by_role('button',name='← 대회 목록').click();page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(out/'participant_mobile.png'),full_page=True,animations="disabled");assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.get_by_role('button',name='퇴장').click();page.get_by_role('heading',name='퇴장했습니다.').wait_for();assert not errors,errors;print('Browser UI smoke passed: registration, lobby, game, IME guard, paste, submit, result, rank, history, mobile layout, leave.');b.close()
if __name__=='__main__':main()
