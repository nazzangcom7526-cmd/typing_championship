"""Local development server. LAN mode is opt-in and needs approved network/TLS."""
import argparse, io, os, secrets, socket, sqlite3, sys, threading, time, webbrowser
from pathlib import Path
from collections import defaultdict, deque
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from championship.storage import Store
from championship.warmup import Warmup
from championship.scoring import units

WEB=Path(__file__).resolve().parent/'championship'/'web'
COOKIE='typing_ticket'
ADMIN='typing_admin'

def create_app(role, store=None, admin_key=None):
    if role not in ('participant','admin'): raise ValueError('unknown role')
    store=store or Store(Path(os.environ.get('TEMP','/tmp'))/'typing_dev.sqlite',timing_mode='active')
    warm=Warmup(store)
    admin_key=admin_key or secrets.token_urlsafe(24)
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.mount('/static',StaticFiles(directory=WEB),name='static')
    rate_lock=threading.Lock(); rate={}; hash_slots=threading.BoundedSemaphore(4)
    @app.middleware('http')
    async def guard(request,call_next):
        # Cross-site POST cannot supply this header without an allowed CORS preflight.
        if request.method not in ('GET','HEAD','OPTIONS'):
            if request.headers.get('x-typing-request')!='1': return JSONResponse({'error':'허용되지 않은 요청'},403)
            try: size=int(request.headers.get('content-length','0'))
            except ValueError: return JSONResponse({'error':'잘못된 요청'},400)
            if size>300000 or request.headers.get('transfer-encoding'): return JSONResponse({'error':'요청이 너무 큽니다'},413)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        return response
    @app.exception_handler(ValueError)
    async def invalid(_,exc): return JSONResponse({'error':str(exc)},400)
    @app.exception_handler(sqlite3.IntegrityError)
    async def conflict(_,exc): return JSONResponse({'error':'중복 ID, 활성 도전 또는 접속 정보가 있습니다.'},409)
    @app.get('/',response_class=HTMLResponse)
    def index(): return (WEB/f'{role}.html').read_text(encoding='utf-8')
    @app.get('/health')
    def health(): return {'role':role,'status':'ok'}
    def cookie(request): return request.cookies.get(COOKIE,'')
    def authorized(request,require_user=True):
        token=cookie(request)
        if not token: raise HTTPException(403,'입장이 필요합니다.')
        with store.connect() as c:
            from championship.storage import digest
            row=c.execute("SELECT user_id,heartbeat FROM tickets WHERE token_hash=? AND state='admitted'",(digest(token),)).fetchone()
            if not row or row['heartbeat']<store.clock()-60 or (require_user and row['user_id'] is None): raise HTTPException(403,'입장 또는 로그인이 필요합니다.')
        return token,row['user_id']
    def admin_auth(request):
        if not secrets.compare_digest(request.cookies.get(ADMIN,''),admin_key): raise HTTPException(403,'관리자 로그인이 필요합니다.')
    def auth_rate(request):
        now=time.monotonic(); ip=request.client.host if request.client else 'unknown'
        with rate_lock:
            if len(rate)>2000:
                for k in list(rate):
                    if rate[k][-1]<now-60: del rate[k]
            if ip not in rate and len(rate)>=2000: raise HTTPException(429,'잠시 후 다시 시도하세요.')
            q=rate.setdefault(ip,deque())
            while q and q[0]<now-60:q.popleft()
            if len(q)>=20: raise HTTPException(429,'잠시 후 다시 시도하세요.')
            q.append(now)
    if role=='participant':
        @app.get('/api/warmup/status')
        def warm_status(request:Request):
            _,uid=authorized(request);return warm.status(uid)
        @app.post('/api/warmup/draw')
        def warm_draw(request:Request):
            token,uid=authorized(request);return warm.draw(token,uid)
        @app.post('/api/warmup/start')
        def warm_start(request:Request,data:dict):
            token,uid=authorized(request);return warm.start(token,uid,str(data['id']))
        @app.post('/api/warmup/submit')
        def warm_submit(request:Request,data:dict):
            token,uid=authorized(request);return warm.submit(token,uid,str(data['id']),str(data['text']),bool(data.get('flagged')))
        @app.post('/api/warmup/abandon')
        def warm_abandon(request:Request):
            token,uid=authorized(request);return warm.abandon(token,uid)
        @app.get('/api/brand')
        def brand():
            return {'team_name':store.brand()}
        @app.post('/api/join')
        def join(request:Request,response:Response):
            token,status=store.join(cookie(request) or None)
            if token: response.set_cookie(COOKIE,token,httponly=True,samesite='strict',path='/')
            else: response.delete_cookie(COOKIE)
            return status
        @app.post('/api/heartbeat')
        def heartbeat(request:Request):
            if not cookie(request): raise HTTPException(403,'입장이 필요합니다.')
            return store.heartbeat(cookie(request))
        @app.post('/api/account')
        def account(request:Request, data:dict):
            token,existing=authorized(request,False)
            if existing is not None: raise HTTPException(409,'이미 로그인되었습니다.')
            auth_rate(request)
            login,password,name=(str(data.get(k,'')) for k in ('login','password','name'))
            if not hash_slots.acquire(False): raise HTTPException(429,'잠시 후 다시 시도하세요.')
            try:
                if data.get('register'): uid=store.register(login,name,password)
                else: uid=store.authenticate(login,password)
            finally: hash_slots.release()
            if uid is None: raise HTTPException(401,'ID 또는 비밀번호가 올바르지 않습니다.')
            store.bind(token,uid)
            return {'ok':True}
        @app.get('/api/me')
        def me(request:Request):
            _,uid=authorized(request,False)
            if uid is None:return {'user':None}
            with store.connect() as c:
                row=c.execute('SELECT id,login,name FROM users WHERE id=?',(uid,)).fetchone()
            return {'user':dict(row)}
        @app.post('/api/leave')
        def leave(request:Request,response:Response):
            if cookie(request):store.release(cookie(request))
            response.delete_cookie(COOKIE);return {'ok':True}
        @app.get('/api/contests')
        def contests(request:Request):
            authorized(request)
            with store.connect() as c:
                return [dict(r) for r in c.execute("SELECT c.id,c.title,c.active_version,v.number,(SELECT COUNT(*) FROM sentences s WHERE s.version_id=v.id) AS count FROM contests c JOIN versions v ON v.id=c.active_version WHERE c.state='open' ORDER BY c.id")]
        @app.post('/api/start')
        def start(request:Request,data:dict):
            token,uid=authorized(request)
            aid,first=store.start(token,uid,int(data['contest_id']))
            with store.connect() as c:
                info=c.execute('SELECT a.version_id,v.number,v.timing_mode,c.title,(SELECT COUNT(*) FROM sentences WHERE version_id=a.version_id) AS count FROM attempts a JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id WHERE a.id=?',(aid,)).fetchone()
            return {'id':aid,'text':first,'ordinal':1,'count':info['count'],'version_id':info['version_id'],'number':info['number'],'title':info['title'],'timing_mode':info['timing_mode']}
        @app.post('/api/sentence-start')
        def sentence_start(request:Request,data:dict):
            token,uid=authorized(request)
            return store.start_sentence(token,uid,str(data['id']),int(data['ordinal']))
        @app.post('/api/submit')
        def submit(request:Request,data:dict):
            token,uid=authorized(request)
            return store.submit(token,uid,str(data['id']),int(data['ordinal']),str(data['text']),flagged=bool(data.get('flagged')))
        @app.post('/api/abandon')
        def abandon(request:Request):
            token,uid=authorized(request);store.abandon(token,uid);return {'ok':True}
        @app.get('/api/history')
        def history(request:Request):
            _,uid=authorized(request)
            with store.connect() as c:return [dict(r) for r in c.execute("SELECT c.title,v.number,v.timing_mode,a.cpm,a.accuracy,a.elapsed,a.review,a.ended FROM attempts a JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id WHERE a.user_id=? AND a.state='completed' ORDER BY a.ended DESC LIMIT 200",(uid,))]
        @app.get('/api/statistics/{version_id}')
        def statistics(request:Request,version_id:int):
            authorized(request);return store.statistics(version_id)
    else:
        @app.get('/api/admin/warmup')
        def warm_admin(request:Request):
            admin_auth(request);return warm.admin_status()
        @app.post('/api/admin/warmup/config')
        def warm_config(request:Request,data:dict):
            admin_auth(request);return warm.configure(data.get('open'),float(data.get('minimum',95)))
        @app.post('/api/admin/warmup/proverb')
        def warm_proverb(request:Request,data:dict):
            admin_auth(request);return warm.edit(str(data.get('action','')),int(data.get('id',0)),str(data.get('text','')))
        @app.post('/api/admin/warmup/reset')
        def warm_reset(request:Request,data:dict):
            admin_auth(request)
            if data.get('confirm')!='RESET':raise ValueError('초기화 확인이 필요합니다.')
            return warm.reset()
        @app.get('/api/admin/warmup/records')
        def warm_records(request:Request,page:int=1):
            admin_auth(request);return warm.records(page)
        @app.post('/api/admin/warmup/review')
        def warm_review(request:Request,data:dict):
            admin_auth(request);return warm.review(str(data['id']),str(data['review']))
        @app.get('/api/admin/warmup/export')
        def warm_export(request:Request):
            admin_auth(request)
            from openpyxl.cell import WriteOnlyCell
            wb=Workbook(write_only=True)
            queries=[
                ('손풀기 전체 기록',['시즌','ID','이름','속담','타수','정확도','입력 시간(초)','검토','완료시각'],"SELECT r.season,u.login,u.name,p.text,r.cpm,r.accuracy,r.elapsed,r.review,r.ended FROM warm_rounds r JOIN users u ON u.id=r.user_id JOIN warm_proverbs p ON p.id=r.proverb_id WHERE r.state='completed' ORDER BY r.season,r.ended"),
                ('개인 최고 기록',['시즌','ID','이름','속담','타수','정확도','입력 시간(초)'],"WITH ranked AS (SELECT r.*,ROW_NUMBER() OVER(PARTITION BY season,user_id ORDER BY cpm DESC,accuracy DESC,elapsed,id) n FROM warm_rounds r WHERE state='completed' AND review='accepted') SELECT r.season,u.login,u.name,p.text,r.cpm,r.accuracy,r.elapsed FROM ranked r JOIN users u ON u.id=r.user_id JOIN warm_proverbs p ON p.id=r.proverb_id WHERE n=1 ORDER BY r.season,r.cpm DESC,r.accuracy DESC,r.elapsed"),
                ('속담별 최고 기록',['시즌','속담','ID','이름','타수','정확도','입력 시간(초)'],"WITH ranked AS (SELECT r.*,ROW_NUMBER() OVER(PARTITION BY season,proverb_id ORDER BY cpm DESC,accuracy DESC,elapsed,id) n FROM warm_rounds r WHERE state='completed' AND review='accepted') SELECT r.season,p.text,u.login,u.name,r.cpm,r.accuracy,r.elapsed FROM ranked r JOIN users u ON u.id=r.user_id JOIN warm_proverbs p ON p.id=r.proverb_id WHERE n=1 ORDER BY r.season,p.id")]
            with store.connect() as c:
                c.execute('BEGIN')
                for title,headers,query in queries:
                    ws=wb.create_sheet(title);ws.append(headers)
                    for row in c.execute(query):
                        cells=[]
                        for value in row:
                            cell=WriteOnlyCell(ws,value=value)
                            if isinstance(value,str):cell.data_type='s'
                            cells.append(cell)
                        ws.append(cells)
            buf=io.BytesIO();wb.save(buf);buf.seek(0)
            return StreamingResponse(buf,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="warmup_results.xlsx"'})
        @app.get('/api/admin/brand')
        def admin_brand(request:Request):
            admin_auth(request);return {'team_name':store.brand()}
        @app.post('/api/admin/brand')
        def update_brand(request:Request,data:dict):
            admin_auth(request);return {'team_name':store.set_brand(str(data.get('team_name','')))}
        @app.post('/api/admin/login')
        def login(request:Request,response:Response,data:dict):
            auth_rate(request)
            if not secrets.compare_digest(str(data.get('key','')),admin_key):raise HTTPException(403,'관리자 코드가 올바르지 않습니다.')
            response.set_cookie(ADMIN,admin_key,httponly=True,samesite='strict');return {'ok':True}
        @app.get('/api/admin/summary')
        def summary(request:Request):
            admin_auth(request)
            with store.connect(True) as c:
                store._advance(c,store.clock())
                return {'open_contests':c.execute("SELECT COUNT(*) FROM contests WHERE state='open'").fetchone()[0], 'pending':c.execute("SELECT COUNT(*) FROM attempts WHERE state='completed' AND review='pending'").fetchone()[0], 'users':c.execute('SELECT COUNT(*) FROM users').fetchone()[0], 'admitted':c.execute("SELECT COUNT(*) FROM tickets WHERE state='admitted'").fetchone()[0], 'waiting':c.execute("SELECT COUNT(*) FROM tickets WHERE state='waiting'").fetchone()[0], 'attempts':c.execute("SELECT COUNT(*) FROM attempts WHERE state='completed'").fetchone()[0], 'capacity':store.capacity,'waiting_capacity':store.waiting_capacity}
        @app.get('/api/admin/contests')
        def admin_contests(request:Request):
            admin_auth(request)
            with store.connect() as c:return [dict(r) for r in c.execute("SELECT c.*,v.number,v.min_accuracy,(SELECT COUNT(*) FROM sentences s WHERE s.version_id=v.id) AS sentence_count,(SELECT COUNT(DISTINCT a.user_id) FROM attempts a WHERE a.version_id=v.id AND a.state='completed') AS participants FROM contests c LEFT JOIN versions v ON v.id=c.active_version ORDER BY c.id")]
        @app.get('/api/admin/contest/{cid}')
        def detail(request:Request,cid:int):
            admin_auth(request)
            with store.connect() as c:
                row=c.execute('SELECT c.*,v.min_accuracy FROM contests c JOIN versions v ON v.id=c.active_version WHERE c.id=?',(cid,)).fetchone()
                if not row:raise HTTPException(404,'대회를 찾을 수 없습니다.')
                return dict(row,sentences=[r[0] for r in c.execute('SELECT text FROM sentences WHERE version_id=? ORDER BY ordinal',(row['active_version'],))])
        @app.post('/api/admin/publish')
        def publish(request:Request,data:dict):
            admin_auth(request);sentences=data.get('sentences',[])
            if not isinstance(sentences,list) or not all(isinstance(x,str) for x in sentences):raise ValueError('문장 목록 오류')
            cid,vid=store.publish(str(data['title']),sentences,data.get('id'),float(data.get('min_accuracy',95)));return {'id':cid,'version':vid}
        @app.post('/api/admin/state')
        def state(request:Request,data:dict):
            admin_auth(request)
            if data.get('state') not in ('open','closed'):raise ValueError('상태 오류')
            with store.connect(True) as c:c.execute('UPDATE contests SET state=? WHERE id=?',(data['state'],int(data['id'])))
            return {'ok':True}
        @app.get('/api/admin/records')
        def records(request:Request):
            admin_auth(request)
            with store.connect() as c:return [dict(r) for r in c.execute("SELECT a.id,u.login,u.name,c.title,v.number,a.cpm,a.accuracy,a.elapsed,a.review,a.ended FROM attempts a JOIN users u ON u.id=a.user_id JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id WHERE a.state='completed' ORDER BY a.ended DESC LIMIT 500")]
        @app.post('/api/admin/logout')
        def admin_logout(request:Request,response:Response):
            admin_auth(request);response.delete_cookie(ADMIN,path='/');return {'ok':True}
        @app.get('/api/admin/members')
        def members(request:Request,q:str='',page:int=1):
            admin_auth(request)
            if not 1<=page<=1000000 or len(q)>150:raise ValueError('검색 조건 오류')
            with store.connect() as c:
                pattern='%'+q+'%'; args=(pattern,pattern)
                where=' WHERE (u.login LIKE ? OR u.name LIKE ?)'
                total=c.execute('SELECT COUNT(*) FROM users u'+where,args).fetchone()[0]
                rows=c.execute("SELECT u.id,u.login,u.name,u.created,(SELECT COUNT(*) FROM attempts a WHERE a.user_id=u.id AND a.state='completed') AS attempts, EXISTS(SELECT 1 FROM tickets t WHERE t.user_id=u.id AND t.state='admitted' AND t.heartbeat>=?) AS online FROM users u"+where+' ORDER BY u.id DESC LIMIT 50 OFFSET ?',(store.clock()-60,*args,(page-1)*50))
                return {'total':total,'rows':[dict(r) for r in rows]}
        @app.get('/api/admin/record-search')
        def record_search(request:Request,q:str='',contest:int=0,review:str='',page:int=1):
            admin_auth(request)
            if not 1<=page<=1000000 or len(q)>150 or review not in ('','accepted','rejected','pending'):raise ValueError('검색 조건 오류')
            source=' FROM attempts a JOIN users u ON u.id=a.user_id JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id'
            where=" WHERE a.state='completed' AND (u.login LIKE ? OR u.name LIKE ?)";args=['%'+q+'%','%'+q+'%']
            if contest:where+=' AND c.id=?';args.append(contest)
            if review:where+=' AND a.review=?';args.append(review)
            with store.connect() as c:
                total=c.execute('SELECT COUNT(*)'+source+where,args).fetchone()[0]
                rows=c.execute('SELECT a.id,u.login,u.name,c.title,v.number,a.cpm,a.accuracy,a.elapsed,a.review,a.ended'+source+where+' ORDER BY a.ended DESC,a.id LIMIT 50 OFFSET ?',(*args,(page-1)*50))
                return {'total':total,'rows':[dict(r) for r in rows]}
        @app.get('/api/admin/versions/{cid}')
        def versions(request:Request,cid:int):
            admin_auth(request)
            with store.connect() as c:
                return [dict(r) for r in c.execute('SELECT id,number,min_accuracy,timing_mode,(SELECT COUNT(*) FROM sentences WHERE version_id=v.id) AS sentence_count FROM versions v WHERE contest_id=? ORDER BY number DESC',(cid,))]
        @app.get('/api/admin/ranking/{vid}')
        def admin_ranking(request:Request,vid:int):
            admin_auth(request);return store.leaderboard(vid)
        @app.get('/api/admin/sessions')
        def sessions(request:Request):
            admin_auth(request)
            with store.connect(True) as c:
                store._advance(c,store.clock())
                return [dict(r) for r in c.execute("SELECT t.seq,t.state,t.heartbeat,u.login,u.name FROM tickets t LEFT JOIN users u ON u.id=t.user_id WHERE t.state IN ('admitted','waiting') ORDER BY CASE t.state WHEN 'admitted' THEN 0 ELSE 1 END,t.seq")]
        @app.post('/api/admin/release')
        def admin_release(request:Request,data:dict):
            admin_auth(request)
            with store.connect(True) as c:
                c.execute("UPDATE tickets SET state='released' WHERE seq=? AND state IN ('admitted','waiting')",(int(data['seq']),));store._advance(c,store.clock())
            return {'ok':True}
        @app.post('/api/admin/review')
        def review(request:Request,data:dict):
            admin_auth(request)
            if data.get('review') not in ('accepted','rejected','pending'):raise ValueError('상태 오류')
            with store.connect(True) as c:c.execute("UPDATE attempts SET review=? WHERE id=? AND state='completed'",(data['review'],str(data['id'])))
            return {'ok':True}
        @app.get('/api/admin/export')
        def export(request:Request):
            admin_auth(request)
            wb=Workbook(write_only=True)
            queries=[('회원',['ID','이름','가입시각'], 'SELECT login,name,created FROM users ORDER BY id'),('전체 기록',['기록ID','ID','이름','대회','버전','측정 방식','타수','정확도','시간(초)','검토','완료시각'],"SELECT a.id,u.login,u.name,c.title,v.number,v.timing_mode,a.cpm,a.accuracy,a.elapsed,a.review,a.ended FROM attempts a JOIN users u ON u.id=a.user_id JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id WHERE a.state='completed' ORDER BY a.ended"),('최고 기록',['대회','버전','측정 방식','ID','이름','타수','정확도','시간(초)'],"WITH best AS (SELECT a.*,ROW_NUMBER() OVER(PARTITION BY a.version_id,a.user_id ORDER BY cpm DESC,accuracy DESC,elapsed,ended,id) n FROM attempts a WHERE state='completed' AND review='accepted') SELECT c.title,v.number,v.timing_mode,u.login,u.name,b.cpm,b.accuracy,b.elapsed FROM best b JOIN users u ON u.id=b.user_id JOIN versions v ON v.id=b.version_id JOIN contests c ON c.id=v.contest_id WHERE n=1 ORDER BY c.id,v.number,b.cpm DESC,b.accuracy DESC,b.elapsed")]
            queries.append(('문장별 기록',['기록ID','ID','이름','대회','버전','측정 방식','문장 번호','유효 타수','정확도(%)','시간(초)','타수/분','검토'],"SELECT a.id,u.login,u.name,c.title,v.number,v.timing_mode,b.ordinal,b.correct,100.0*(1.0-b.errors*1.0/MAX(1,b.denominator)),t.elapsed,60.0*b.correct/t.elapsed,a.review FROM answers b JOIN attempts a ON a.id=b.attempt_id JOIN users u ON u.id=a.user_id JOIN versions v ON v.id=a.version_id JOIN contests c ON c.id=v.contest_id LEFT JOIN answer_times t ON t.attempt_id=b.attempt_id AND t.ordinal=b.ordinal WHERE a.state='completed' ORDER BY a.ended,b.ordinal"))
            # Treat all strings as literals, never spreadsheet formulas.
            from openpyxl.cell import WriteOnlyCell
            with store.connect() as c:
                c.execute('BEGIN')
                for title,headers,query in queries:
                    ws=wb.create_sheet(title);ws.append(headers)
                    for row in c.execute(query):
                        cells=[]
                        for value in row:
                            cell=WriteOnlyCell(ws,value=value)
                            if isinstance(value,str):cell.data_type='s'
                            cells.append(cell)
                        ws.append(cells)
            buf=io.BytesIO();wb.save(buf);buf.seek(0)
            return StreamingResponse(buf,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="typing_results.xlsx"'})
    return app

def main():
    import uvicorn
    parser=argparse.ArgumentParser();parser.add_argument('--lan',action='store_true',help='approved LAN test only; HTTP is not encrypted');parser.add_argument('--data-dir');parser.add_argument('--port',type=int,default=8080);parser.add_argument('--admin-port',type=int,default=8081);parser.add_argument('--no-browser',action='store_true');parser.add_argument('--bind-ip');parser.add_argument('--stop-file');args=parser.parse_args()
    data=Path(args.data_dir or Path(os.environ.get('LOCALAPPDATA',Path.home()))/'TypingChampionship');data.mkdir(parents=True,exist_ok=True)
    host=(args.bind_ip or '0.0.0.0') if args.lan else '127.0.0.1'
    # Bind both before starting either; failure exits rather than showing a false ready message.
    def listen(address,port):
        s=socket.socket();s.bind((address,port));s.listen(256);return s
    player_sock=listen(host,args.port)
    try:admin_sock=listen('127.0.0.1',args.admin_port)
    except BaseException:player_sock.close();raise
    try:
        store=Store(data/'championship.sqlite3',timing_mode='active');key=secrets.token_urlsafe(18)
        with store.connect(True) as c:
            c.execute("UPDATE tickets SET state='expired' WHERE state IN ('waiting','admitted')")
            c.execute("UPDATE attempts SET state='abandoned' WHERE state='running'")
    except BaseException:
        player_sock.close();admin_sock.close();raise
    player=uvicorn.Server(uvicorn.Config(create_app('participant',store),log_level='warning',access_log=False))
    admin=uvicorn.Server(uvicorn.Config(create_app('admin',store,key),log_level='warning',access_log=False))
    worker=threading.Thread(target=player.run,kwargs={'sockets':[player_sock]},daemon=True);worker.start()
    if args.stop_file:
        def monitor_stop():
            while not admin.should_exit:
                if Path(args.stop_file).exists():
                    admin.should_exit=True;player.should_exit=True;return
                time.sleep(.2)
        threading.Thread(target=monitor_stop,daemon=True).start()
    addresses={'127.0.0.1'} if host=='127.0.0.1' else {host}
    if args.lan:
        if host=='0.0.0.0':
            from championship.network import addresses as detect_addresses
            addresses=set(detect_addresses()) or {'127.0.0.1'}
        print('WARNING: HTTP LAN test only. Use approved TLS/network before real accounts.')
    print('Participant:',', '.join(f'http://{a}:{args.port}' for a in sorted(addresses)),flush=True)
    url=f'http://127.0.0.1:{args.admin_port}';print('Admin:',url,'\nAdmin code:',key,'\nData:',data,flush=True)
    if not args.no_browser:threading.Timer(1,lambda:webbrowser.open(url)).start()
    try:admin.run(sockets=[admin_sock])
    finally:player.should_exit=True;worker.join(timeout=10);player_sock.close();admin_sock.close()

if __name__=='__main__':
    if getattr(sys,'frozen',False) and not sys.argv[1:]:
        from championship.launcher import launch
        launch()
    else:
        main()
