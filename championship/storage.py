"""SQLite domain layer, development only. No HTTP authentication implied."""
import sqlite3, secrets, hashlib, hmac, time, unicodedata
from contextlib import contextmanager
from .scoring import compare,aggregate,units

SCHEMA='''
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password_hash TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS contests(id INTEGER PRIMARY KEY, title TEXT NOT NULL, active_version INTEGER, state TEXT NOT NULL DEFAULT 'draft');
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, contest_id INTEGER NOT NULL REFERENCES contests(id), number INTEGER NOT NULL, min_accuracy REAL NOT NULL, UNIQUE(contest_id,number));
CREATE TABLE IF NOT EXISTS sentences(version_id INTEGER NOT NULL REFERENCES versions(id), ordinal INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY(version_id,ordinal));
CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), version_id INTEGER NOT NULL REFERENCES versions(id), started REAL NOT NULL, ended REAL, state TEXT NOT NULL, cpm REAL, accuracy REAL, correct_units INTEGER, elapsed REAL, review TEXT NOT NULL DEFAULT 'pending');
CREATE UNIQUE INDEX IF NOT EXISTS one_open_attempt ON attempts(user_id) WHERE state='running';
CREATE TABLE IF NOT EXISTS answers(attempt_id TEXT NOT NULL REFERENCES attempts(id), ordinal INTEGER NOT NULL, submitted TEXT NOT NULL, correct INTEGER NOT NULL, errors INTEGER NOT NULL, denominator INTEGER NOT NULL, PRIMARY KEY(attempt_id,ordinal));
CREATE TABLE IF NOT EXISTS tickets(seq INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, user_id INTEGER REFERENCES users(id), state TEXT NOT NULL, heartbeat REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ticket_state ON tickets(state,seq);
CREATE UNIQUE INDEX IF NOT EXISTS one_ticket_per_user ON tickets(user_id) WHERE state IN ('waiting','admitted');
CREATE INDEX IF NOT EXISTS attempts_rank ON attempts(version_id,state,review,user_id,cpm);
'''

# Preserve the original schema for restoring backups created before sentence timing.
LEGACY_SCHEMA=SCHEMA
SCHEMA += """
CREATE TABLE IF NOT EXISTS answer_timing(attempt_id TEXT NOT NULL, ordinal INTEGER NOT NULL, submitted_at REAL NOT NULL, elapsed REAL NOT NULL CHECK(elapsed>0), PRIMARY KEY(attempt_id,ordinal), FOREIGN KEY(attempt_id,ordinal) REFERENCES answers(attempt_id,ordinal));
"""

# V0.7 presentation settings, independent from contest records.
TIMING_SCHEMA=SCHEMA
SCHEMA += """
CREATE TABLE IF NOT EXISTS presentation_settings(id INTEGER PRIMARY KEY CHECK(id=1), team_name TEXT NOT NULL);
"""

def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def password_hash(password):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def verify_password(password, stored):
    salt,expected=stored.split(':')
    actual=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
    return hmac.compare_digest(actual,expected)

class Store:
    def __init__(self,path,capacity=100,clock=time.time,waiting_capacity=500):
        if not 1<=capacity<=100: raise ValueError('capacity must be 1–100')
        if not 0<=waiting_capacity<=500: raise ValueError("waiting capacity must be 0–500")
        self.path=str(path); self.capacity=capacity; self.clock=clock; self.waiting_capacity=waiting_capacity
        with self.connect() as c:
            c.execute('PRAGMA journal_mode=WAL'); c.executescript(SCHEMA)
    @contextmanager
    def connect(self,write=False):
        c=sqlite3.connect(self.path,timeout=15,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=15000')
        try:
            if write: c.execute('BEGIN IMMEDIATE')
            yield c
            if write: c.commit()
        except BaseException:
            if write: c.rollback()
            raise
        finally: c.close()
    def register(self,login,name,password):
        login=login.strip().casefold(); name=name.strip()
        if not 3<=len(login)<=64 or not 1<=len(name)<=100 or not 10<=len(password)<=128: raise ValueError('invalid account fields')
        hashed=password_hash(password)
        with self.connect(True) as c:
            return c.execute('INSERT INTO users(login,name,password_hash,created) VALUES(?,?,?,?)',(login,name,hashed,self.clock())).lastrowid
    def authenticate(self,login,password):
        if len(password)>128: return None
        with self.connect() as c: row=c.execute('SELECT id,password_hash FROM users WHERE login=?',(login.strip().casefold(),)).fetchone()
        return row['id'] if row and verify_password(password,row['password_hash']) else None
    def publish(self,title,sentences,contest_id=None,min_accuracy=95):
        title=title.strip(); sentences=[unicodedata.normalize('NFC',s) for s in sentences]
        if not 1<=len(title)<=150 or not 1<=len(sentences)<=200 or any(not s.strip() or len(s)>2000 or '\n' in s or '\r' in s for s in sentences) or sum(map(len,sentences))>50000 or not 0<=min_accuracy<=100: raise ValueError('invalid contest')
        with self.connect(True) as c:
            if contest_id is None: contest_id=c.execute('INSERT INTO contests(title) VALUES(?)',(title,)).lastrowid
            elif not c.execute('SELECT 1 FROM contests WHERE id=?',(contest_id,)).fetchone(): raise ValueError('unknown contest')
            num=c.execute('SELECT COALESCE(MAX(number),0)+1 FROM versions WHERE contest_id=?',(contest_id,)).fetchone()[0]
            v=c.execute('INSERT INTO versions(contest_id,number,min_accuracy) VALUES(?,?,?)',(contest_id,num,min_accuracy)).lastrowid
            c.executemany('INSERT INTO sentences VALUES(?,?,?)',((v,i,s) for i,s in enumerate(sentences,1)))
            c.execute("UPDATE contests SET title=?,active_version=?,state='open' WHERE id=?",(title,v,contest_id))
            return contest_id,v
    def _advance(self,c,now):
        c.execute("UPDATE tickets SET state='expired' WHERE state IN ('waiting','admitted') AND heartbeat<?",(now-60,))
        c.execute("UPDATE attempts SET state='abandoned' WHERE state='running' AND NOT EXISTS (SELECT 1 FROM tickets WHERE tickets.user_id=attempts.user_id AND tickets.state='admitted')")
        slots=self.capacity-c.execute("SELECT COUNT(*) FROM tickets WHERE state='admitted'").fetchone()[0]
        if slots>0: c.execute("UPDATE tickets SET state='admitted' WHERE seq IN (SELECT seq FROM tickets WHERE state='waiting' ORDER BY seq LIMIT ?)",(slots,))
    def join(self,token=None):
        token=token or secrets.token_urlsafe(32); key=digest(token); now=self.clock()
        with self.connect(True) as c:
            self._advance(c,now)
            row=c.execute('SELECT state FROM tickets WHERE token_hash=?',(key,)).fetchone()
            if row and row['state'] in ('waiting','admitted'):
                c.execute('UPDATE tickets SET heartbeat=? WHERE token_hash=?',(now,key))
            else:
                active=c.execute("SELECT COUNT(*) FROM tickets WHERE state='admitted'").fetchone()[0]
                waiting=c.execute("SELECT COUNT(*) FROM tickets WHERE state='waiting'").fetchone()[0]
                if active>=self.capacity and waiting>=self.waiting_capacity:
                    return None,dict(state='full',number=None,ahead=None)
                token=secrets.token_urlsafe(32);key=digest(token)
                c.execute("INSERT INTO tickets(token_hash,state,heartbeat) VALUES(?,'waiting',?)",(key,now))
            self._advance(c,now)
            return token,self._status(c,key)
    def _status(self,c,key):
        r=c.execute('SELECT seq,state,user_id FROM tickets WHERE token_hash=?',(key,)).fetchone()
        if not r: raise ValueError('unknown ticket')
        ahead=c.execute("SELECT COUNT(*) FROM tickets WHERE state='waiting' AND seq<?",(r['seq'],)).fetchone()[0] if r['state']=='waiting' else 0
        return dict(number=r['seq'],state=r['state'],ahead=ahead)
    def heartbeat(self,token):
        with self.connect(True) as c:
            now=self.clock();self._advance(c,now)
            c.execute("UPDATE tickets SET heartbeat=? WHERE token_hash=? AND state IN ('waiting','admitted')",(now,digest(token)))
            return self._status(c,digest(token))
    def bind(self,token,user_id):
        """Call only after successful authentication in HTTP layer."""
        with self.connect(True) as c:
            self._advance(c,self.clock())
            r=c.execute("SELECT user_id FROM tickets WHERE token_hash=? AND state='admitted'",(digest(token),)).fetchone()
            if not r or r['user_id'] not in (None,user_id): raise ValueError('invalid admission')
            c.execute('UPDATE tickets SET user_id=? WHERE token_hash=?',(user_id,digest(token)))
    def release(self,token):
        with self.connect(True) as c:
            c.execute("UPDATE tickets SET state='released' WHERE token_hash=? AND state IN ('admitted','waiting')",(digest(token),));self._advance(c,self.clock())
    def _admitted(self,c,token,user_id):
        now=self.clock();self._advance(c,now)
        if not c.execute("SELECT 1 FROM tickets WHERE token_hash=? AND state='admitted' AND user_id=?",(digest(token),user_id)).fetchone(): raise ValueError('admission required')
        c.execute('UPDATE tickets SET heartbeat=? WHERE token_hash=?',(now,digest(token)))
    def start(self,token,user_id,contest_id):
        with self.connect(True) as c:
            self._admitted(c,token,user_id)
            r=c.execute("SELECT active_version FROM contests WHERE id=? AND state='open'",(contest_id,)).fetchone()
            if not r: raise ValueError('contest not open')
            v=r[0]; aid=secrets.token_urlsafe(24)
            c.execute("INSERT INTO attempts(id,user_id,version_id,started,state) VALUES(?,?,?,?,'running')",(aid,user_id,v,self.clock()))
            text=c.execute('SELECT text FROM sentences WHERE version_id=? AND ordinal=1',(v,)).fetchone()[0]
            return aid,text
    def submit(self,token,user_id,aid,ordinal,submitted,flagged=False):
        if len(submitted)>2100 or '\n' in submitted or '\r' in submitted: raise ValueError('invalid input')
        # Expensive scoring outside write lock; revalidate all state before commit.
        with self.connect() as c:
            a=c.execute("SELECT * FROM attempts WHERE id=? AND user_id=? AND state='running'",(aid,user_id)).fetchone()
            if not a: raise ValueError('invalid attempt')
            s=c.execute('SELECT text FROM sentences WHERE version_id=? AND ordinal=?',(a['version_id'],ordinal)).fetchone()
            if not s: raise ValueError('invalid ordinal')
        now=self.clock()
        if len(units(s[0]))*len(units(submitted))>4_000_000 and units(s[0])!=units(submitted):
            raise ValueError('prototype scoring work limit; split long sentences')
        score=compare(s[0],submitted)
        with self.connect(True) as c:
            self._admitted(c,token,user_id)
            a=c.execute("SELECT * FROM attempts WHERE id=? AND user_id=? AND state='running'",(aid,user_id)).fetchone()
            if not a or ordinal!=c.execute('SELECT COUNT(*)+1 FROM answers WHERE attempt_id=?',(aid,)).fetchone()[0]: raise ValueError('out of order or duplicate')
            elapsed=now-a['started']
            if elapsed<=0 or elapsed>7200: raise ValueError('invalid elapsed time')
            previous_time = c.execute("SELECT submitted_at FROM answer_timing WHERE attempt_id=? AND ordinal=?",(aid,ordinal-1)).fetchone()
            duration = now - (previous_time[0] if previous_time else a['started'])
            c.execute('INSERT INTO answers VALUES(?,?,?,?,?,?)',(aid,ordinal,submitted,*score))
            # Never infer a missing previous timestamp for an existing legacy attempt.
            if duration > 0 and (ordinal == 1 or previous_time is not None):
                c.execute('INSERT INTO answer_timing VALUES(?,?,?,?)',(aid,ordinal,now,duration))
            if flagged: c.execute("UPDATE attempts SET review='flagged' WHERE id=?",(aid,))
            nxt=c.execute('SELECT text FROM sentences WHERE version_id=? AND ordinal=?',(a['version_id'],ordinal+1)).fetchone()
            if nxt: return {'next':nxt[0],'ordinal':ordinal+1}
            rows=c.execute('SELECT correct,errors,denominator FROM answers WHERE attempt_id=?',(aid,)).fetchall()
            result=aggregate(rows,elapsed)
            minimum=c.execute('SELECT min_accuracy FROM versions WHERE id=?',(a['version_id'],)).fetchone()[0]
            review='accepted' if a['review']!='flagged' and not flagged and result['accuracy']>=minimum and result['cpm']<=1200 else 'pending'
            c.execute("UPDATE attempts SET state='completed',ended=?,elapsed=?,cpm=?,accuracy=?,correct_units=?,review=? WHERE id=?",(now,elapsed,result['cpm'],result['accuracy'],result['correct_units'],review,aid))
            previous=c.execute("SELECT cpm,accuracy,elapsed FROM attempts WHERE user_id=? AND version_id=? AND state='completed' AND review='accepted' AND id<>? ORDER BY cpm DESC,accuracy DESC,elapsed LIMIT 1",(user_id,a['version_id'],aid)).fetchone()
            # Only accepted results can establish an official personal best.
            best=review=='accepted' and (previous is None or (result['cpm'],result['accuracy'],-elapsed)>(previous['cpm'],previous['accuracy'],-previous['elapsed']))
            return dict(result,review=review,elapsed=elapsed,personal_best=best,first_record=best and previous is None)
    def abandon(self,token,user_id):
        with self.connect(True) as c:
            self._admitted(c,token,user_id)
            c.execute("UPDATE attempts SET state='abandoned' WHERE user_id=? AND state='running'",(user_id,))
    def leaderboard(self,version_id):
        with self.connect() as c:
            return [dict(r) for r in c.execute('''WITH ranked AS (SELECT a.*,u.name,ROW_NUMBER() OVER(PARTITION BY a.user_id ORDER BY cpm DESC,accuracy DESC,elapsed,ended,a.id) AS rn FROM attempts a JOIN users u ON a.user_id=u.id WHERE version_id=? AND state='completed' AND review='accepted') SELECT name,user_id,cpm,accuracy,elapsed,ended FROM ranked WHERE rn=1 ORDER BY cpm DESC,accuracy DESC,elapsed,ended,user_id''',(version_id,))]

    def public_stats(self,version_id):
        """Anonymous aggregates only. One average per person, then across people."""
        with self.connect() as c:
            c.execute('BEGIN')
            v=c.execute("SELECT id FROM versions WHERE id=?",(version_id,)).fetchone()
            if not v: raise ValueError('unknown version')
            participation=dict(c.execute("""SELECT COUNT(DISTINCT user_id) participants, COUNT(*) completions
                FROM attempts WHERE version_id=? AND state='completed' AND review!='rejected'""",(version_id,)).fetchone())
            totals=dict(c.execute("""WITH per_person AS (
                SELECT user_id,AVG(cpm) cpm,AVG(accuracy) accuracy,AVG(elapsed) elapsed
                FROM attempts WHERE version_id=? AND state='completed' AND review='accepted' GROUP BY user_id)
                SELECT COUNT(*) n,AVG(cpm) avg_cpm,AVG(accuracy) avg_accuracy,AVG(elapsed) avg_elapsed FROM per_person""",(version_id,)).fetchone())
            if totals['n'] < 5:
                for key in ('avg_cpm','avg_accuracy','avg_elapsed'): totals[key]=None
            rows=c.execute("""WITH per_person AS (
                SELECT a.user_id,b.ordinal,AVG(60.0*b.correct/t.elapsed) cpm,
                AVG(CASE WHEN b.denominator>0 THEN 100.0*(1.0-b.errors*1.0/b.denominator) ELSE 0 END) accuracy,
                AVG(t.elapsed) elapsed
                FROM attempts a JOIN answers b ON b.attempt_id=a.id
                JOIN answer_timing t ON t.attempt_id=b.attempt_id AND t.ordinal=b.ordinal
                WHERE a.version_id=? AND a.state='completed' AND a.review='accepted'
                GROUP BY a.user_id,b.ordinal),
                metrics AS (SELECT ordinal,COUNT(*) n,AVG(cpm) avg_cpm,AVG(accuracy) avg_accuracy,AVG(elapsed) avg_elapsed
                FROM per_person GROUP BY ordinal)
                SELECT s.ordinal,CASE WHEN m.n>=5 THEN m.avg_cpm END avg_cpm,
                CASE WHEN m.n>=5 THEN m.avg_accuracy END avg_accuracy,
                CASE WHEN m.n>=5 THEN m.avg_elapsed END avg_elapsed
                FROM sentences s LEFT JOIN metrics m ON s.ordinal=m.ordinal
                WHERE s.version_id=? ORDER BY s.ordinal""",(version_id,version_id)).fetchall()
            totals.pop('n')
            return {**participation,**totals,'sentences':[dict(r) for r in rows],'min_sample':5}

    def presentation(self):
        with self.connect() as c:
            row=c.execute("SELECT team_name FROM presentation_settings WHERE id=1").fetchone()
            return {"team_name":row[0] if row else "우리 팀"}

    def set_presentation(self,team_name):
        if not isinstance(team_name,str):
            raise ValueError("팀명을 입력하세요.")
        team_name=unicodedata.normalize("NFC",team_name).strip()
        if not 1<=len(team_name)<=40 or any(unicodedata.category(x).startswith("C") for x in team_name):
            raise ValueError("팀명은 1~40자이며 줄바꿈과 제어 문자를 사용할 수 없습니다.")
        with self.connect(True) as c:
            c.execute("INSERT INTO presentation_settings(id,team_name) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET team_name=excluded.team_name",(team_name,))
        return {"team_name":team_name}
