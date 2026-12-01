"""Independent one-sentence practice game; same admission and server scoring."""
import math,secrets,unicodedata
from .proverbs import PROVERBS
from .scoring import compare,aggregate,units

SCHEMA="""
CREATE TABLE IF NOT EXISTS warm_config(id INTEGER PRIMARY KEY CHECK(id=1), opened INTEGER NOT NULL DEFAULT 0, minimum REAL NOT NULL DEFAULT 95, season INTEGER NOT NULL DEFAULT 1);
INSERT OR IGNORE INTO warm_config(id) VALUES(1);
CREATE TABLE IF NOT EXISTS warm_proverbs(id INTEGER PRIMARY KEY, text TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS warm_proverb_active ON warm_proverbs(text) WHERE active=1;
CREATE TABLE IF NOT EXISTS warm_rounds(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),proverb_id INTEGER NOT NULL REFERENCES warm_proverbs(id),season INTEGER NOT NULL,minimum REAL NOT NULL,issued REAL NOT NULL,started REAL,ended REAL,state TEXT NOT NULL DEFAULT 'ready',cpm REAL,accuracy REAL,elapsed REAL,correct_units INTEGER,review TEXT,personal_best INTEGER DEFAULT 0,global_best INTEGER DEFAULT 0,proverb_best INTEGER DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS warm_one_live ON warm_rounds(user_id) WHERE state IN ('ready','running');
CREATE INDEX IF NOT EXISTS warm_scores ON warm_rounds(season,review,cpm DESC,accuracy DESC,elapsed);
CREATE INDEX IF NOT EXISTS warm_person ON warm_rounds(season,user_id,review,cpm DESC,accuracy DESC,elapsed);
CREATE INDEX IF NOT EXISTS warm_proverb_score ON warm_rounds(season,proverb_id,review,cpm DESC,accuracy DESC,elapsed);
CREATE INDEX IF NOT EXISTS warm_last ON warm_rounds(user_id,issued DESC);
"""
class Warmup:
    def __init__(self,store):
        self.store=store
        with store.connect() as c:c.executescript(SCHEMA)
        with store.connect(True) as c:
            if not c.execute("SELECT 1 FROM app_settings WHERE key='warm_seed_v1'").fetchone():
                c.executemany('INSERT OR IGNORE INTO warm_proverbs(text) VALUES(?)',[(x,) for x in PROVERBS])
                c.execute("INSERT INTO app_settings(key,value) VALUES('warm_seed_v1','1')")
    def _config(self,c):
        return c.execute('SELECT * FROM warm_config WHERE id=1').fetchone()
    def _best(self,c,season,where='',args=()):
        r=c.execute("SELECT cpm,accuracy,elapsed FROM warm_rounds WHERE season=? AND state='completed' AND review='accepted' "+where+" ORDER BY cpm DESC,accuracy DESC,elapsed,id LIMIT 1",(season,*args)).fetchone()
        return dict(r) if r else None
    def status(self,uid):
        with self.store.connect() as c:
            cfg=self._config(c)
            return {'open':bool(cfg['opened']),'count':c.execute('SELECT COUNT(*) FROM warm_proverbs WHERE active=1').fetchone()[0],'minimum':cfg['minimum'],'season':cfg['season'],'personal':self._best(c,cfg['season'],'AND user_id=?',(uid,)),'global':self._best(c,cfg['season'])}
    def _live(self,c,token,uid,rid):
        self.store._admitted(c,token,uid)
        cfg=self._config(c)
        if not cfg['opened']:raise ValueError('손풀기 게임이 종료되었습니다.')
        r=c.execute('SELECT r.*,p.text FROM warm_rounds r JOIN warm_proverbs p ON p.id=r.proverb_id WHERE r.id=? AND r.user_id=? AND r.season=?',(rid,uid,cfg['season'])).fetchone()
        if not r:raise ValueError('유효하지 않은 도전입니다.')
        return r
    def draw(self,token,uid):
        with self.store.connect(True) as c:
            self.store._admitted(c,token,uid)
            cfg=self._config(c)
            if not cfg['opened']:raise ValueError('손풀기 게임이 종료되었습니다.')
            if c.execute("SELECT 1 FROM attempts WHERE user_id=? AND state='running'",(uid,)).fetchone():raise ValueError('정식대회 도전을 먼저 종료하세요.')
            now=self.store.clock()
            last=c.execute('SELECT proverb_id FROM warm_rounds WHERE user_id=? ORDER BY issued DESC,rowid DESC LIMIT 1',(uid,)).fetchone()
            c.execute("UPDATE warm_rounds SET state='abandoned' WHERE user_id=? AND state IN ('ready','running')",(uid,))
            rows=c.execute('SELECT id,text FROM warm_proverbs WHERE active=1').fetchall()
            if not rows:raise ValueError('등록된 속담이 없습니다.')
            choices=[r for r in rows if not last or r['id']!=last[0]] or rows
            p=secrets.choice(choices);rid=secrets.token_urlsafe(24)
            c.execute('INSERT INTO warm_rounds(id,user_id,proverb_id,season,minimum,issued) VALUES(?,?,?,?,?,?)',(rid,uid,p['id'],cfg['season'],cfg['minimum'],now))
            return {'id':rid,'text':p['text'],'minimum':cfg['minimum'],'personal':self._best(c,cfg['season'],'AND user_id=?',(uid,)),'global':self._best(c,cfg['season']),'proverb':self._best(c,cfg['season'],'AND proverb_id=?',(p['id'],))}
    def start(self,token,uid,rid):
        with self.store.connect(True) as c:
            r=self._live(c,token,uid,rid)
            now=self.store.clock()
            if r['state'] not in ('ready','running') or now-r['issued']>7200:raise ValueError('도전을 다시 시작하세요.')
            c.execute("UPDATE warm_rounds SET started=COALESCE(started,?),state='running' WHERE id=?",(now,rid))
            return {'ok':True}
    def _result(self,c,r):
        return {'cpm':r['cpm'],'accuracy':r['accuracy'],'elapsed':r['elapsed'],'review':r['review'],'personal_best':bool(r['personal_best']),'global_best':bool(r['global_best']),'proverb_best':bool(r['proverb_best']),'personal':self._best(c,r['season'],'AND user_id=?',(r['user_id'],)),'global':self._best(c,r['season']),'proverb':self._best(c,r['season'],'AND proverb_id=?',(r['proverb_id'],))}
    def submit(self,token,uid,rid,typed,flagged=False):
        now=self.store.clock()
        if not typed or len(typed)>250 or '\n' in typed or '\r' in typed:raise ValueError('입력 길이를 확인하세요.')
        with self.store.connect(True) as c:
            r=self._live(c,token,uid,rid)
            if r['state']=='completed':return self._result(c,r)
            if r['state']!='running' or r['started'] is None:raise ValueError('먼저 입력을 시작하세요.')
            elapsed=now-r['started']
            if elapsed<=0 or now-r['issued']>7200:raise ValueError('측정 시간이 유효하지 않습니다.')
            score=compare(r['text'],typed);result=aggregate([score],elapsed)
            # Same review boundary as the official game. Short/fast inputs are reviewable, not automatic records.
            review='accepted' if not flagged and result['accuracy']>=r['minimum'] and result['cpm']<=1200 else 'pending'
            def better(prev):
                return review=='accepted' and (not prev or (result['cpm'],result['accuracy'],-elapsed)>(prev['cpm'],prev['accuracy'],-prev['elapsed']))
            pb=better(self._best(c,r['season'],'AND user_id=?',(uid,)))
            gb=better(self._best(c,r['season']))
            sb=better(self._best(c,r['season'],'AND proverb_id=?',(r['proverb_id'],)))
            c.execute("UPDATE warm_rounds SET state='completed',ended=?,cpm=?,accuracy=?,elapsed=?,correct_units=?,review=?,personal_best=?,global_best=?,proverb_best=? WHERE id=?",(now,result['cpm'],result['accuracy'],elapsed,result['correct_units'],review,int(pb),int(gb),int(sb),rid))
            return self._result(c,c.execute('SELECT * FROM warm_rounds WHERE id=?',(rid,)).fetchone())
    def abandon(self,token,uid):
        with self.store.connect(True) as c:
            self.store._admitted(c,token,uid)
            c.execute("UPDATE warm_rounds SET state='abandoned' WHERE user_id=? AND state IN ('ready','running')",(uid,))
        return {'ok':True}
    def admin_status(self):
        with self.store.connect() as c:
            cfg=self._config(c)
            counts=c.execute("SELECT COUNT(DISTINCT user_id) participants,COUNT(*) rounds FROM warm_rounds WHERE state='completed' AND season=?",(cfg['season'],)).fetchone()
            return {'open':bool(cfg['opened']),'minimum':cfg['minimum'],'season':cfg['season'],'participants':counts['participants'],'rounds':counts['rounds'],'global':self._best(c,cfg['season']),'proverbs':[dict(r) for r in c.execute('SELECT id,text FROM warm_proverbs WHERE active=1 ORDER BY id')]}
    def configure(self,opened,minimum):
        if not isinstance(opened,bool) or not math.isfinite(minimum) or not 0<=minimum<=100:raise ValueError('설정 오류')
        with self.store.connect(True) as c:
            if opened and not c.execute('SELECT 1 FROM warm_proverbs WHERE active=1').fetchone():raise ValueError('속담을 등록하세요.')
            c.execute('UPDATE warm_config SET opened=?,minimum=? WHERE id=1',(int(opened),minimum))
            if not opened:c.execute("UPDATE warm_rounds SET state='abandoned' WHERE state IN ('ready','running')")
        return self.admin_status()
    def edit(self,action,pid,text):
        text=unicodedata.normalize('NFC',text.strip())
        if action not in ('add','edit','delete'):raise ValueError('관리 작업 오류')
        if action!='delete' and (not 1<=len(text)<=200 or '\n' in text or '\r' in text):raise ValueError('한 줄 1~200자 속담을 입력하세요.')
        with self.store.connect(True) as c:
            if action in ('edit','delete'):
                old=c.execute('SELECT text FROM warm_proverbs WHERE id=? AND active=1',(pid,)).fetchone()
                if not old:raise ValueError('등록된 속담이 아닙니다.')
                if action=='edit' and old['text']==text:return {'ok':True}
                c.execute('UPDATE warm_proverbs SET active=0 WHERE id=?',(pid,))
            if action!='delete':
                if c.execute('SELECT COUNT(*) FROM warm_proverbs WHERE active=1').fetchone()[0]>=1000:raise ValueError('최대 1000개입니다.')
                c.execute('INSERT INTO warm_proverbs(text) VALUES(?)',(text,))
            if not c.execute('SELECT 1 FROM warm_proverbs WHERE active=1').fetchone():
                c.execute('UPDATE warm_config SET opened=0 WHERE id=1')
                c.execute("UPDATE warm_rounds SET state='abandoned' WHERE state IN ('ready','running')")
        return {'ok':True}
    def reset(self):
        with self.store.connect(True) as c:
            if self._config(c)['opened']:raise ValueError('게임 종료 후 기록을 초기화하세요.')
            c.execute('UPDATE warm_config SET season=season+1 WHERE id=1')
        return {'ok':True}
    def records(self,page=1):
        if not 1<=page<=1000000:raise ValueError('페이지 오류')
        with self.store.connect() as c:
            season=self._config(c)['season']
            total=c.execute("SELECT COUNT(*) FROM warm_rounds WHERE season=? AND state='completed'",(season,)).fetchone()[0]
            rows=c.execute("""SELECT r.id,u.login,u.name,p.text,r.cpm,r.accuracy,r.elapsed,r.review,r.ended FROM warm_rounds r JOIN users u ON u.id=r.user_id JOIN warm_proverbs p ON p.id=r.proverb_id WHERE r.season=? AND r.state='completed' ORDER BY r.ended DESC,r.id LIMIT 50 OFFSET ?""",(season,(page-1)*50))
            return {'total':total,'rows':[dict(r) for r in rows]}
    def review(self,rid,review):
        if review not in ('accepted','pending','rejected'):raise ValueError('검토 상태 오류')
        with self.store.connect(True) as c:
            c.execute("UPDATE warm_rounds SET review=? WHERE id=? AND state='completed'",(review,rid))
        return {'ok':True}
