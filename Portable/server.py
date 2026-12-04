# -*- coding: utf-8 -*-
import socketserver, sqlite3, json, sys, hashlib, secrets, hmac, threading, time, re, os
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def init(path):
    with closing(sqlite3.connect(path, timeout=10)) as c, c:
        c.executescript((ROOT/'Database/schema.sql').read_text(encoding='utf-8'))
        c.executescript('BEGIN;\n'+(ROOT/'Database/seed.sql').read_text(encoding='utf-8')+'\nCOMMIT;')
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('BEGIN IMMEDIATE')
        if not c.execute("SELECT 1 FROM Users WHERE Role='admin'").fetchone():
            salt=secrets.token_hex(16)
            c.execute("INSERT INTO Users(Login,Salt,PasswordHash,Role) VALUES(?,?,?,'admin')",('admin',salt,password_hash(os.environ.get('DORM_ADMIN_PASSWORD','Admin123!'),salt)))
def legacy_handle(path,r):
    def reply(ok,msg,data=None): return dict(Ok=ok,Message=msg,Data=data)
    try:
        with closing(sqlite3.connect(path, timeout=10)) as c, c:
            c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
            cmd=r.get('Command'); tables={'ROOMS':('RoomSummary','Number'),'STUDENTS':('Students','Id'),'SETTLEMENTS':('SettlementSummary','Id DESC')}
            if cmd=='PING': return reply(True,'\u0421\u0435\u0440\u0432\u0435\u0440 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0438\u0439.')
            if cmd=='STUDENTS':
                rows=c.execute("""SELECT s.*,u.Login,COALESCE(st.Blocked,0) AS Blocked,
                    CASE WHEN u.Id IS NULL THEN 'none' WHEN st.Blocked=1 THEN 'blocked' ELSE 'enabled' END AS AccountStatus
                    FROM Students s LEFT JOIN Users u ON u.StudentId=s.Id
                    LEFT JOIN StudentState st ON st.StudentId=s.Id
                    WHERE COALESCE(st.Archived,0)=0 ORDER BY s.Id""")
                return reply(True,cmd,[dict(x) for x in rows])
            if cmd in tables:
                t,o=tables[cmd]; return reply(True,cmd,[dict(x) for x in c.execute(f'SELECT * FROM {t} ORDER BY {o}')])
            if cmd=='ADD_STUDENT':
                vals=[str(r.get(k) or '').strip() for k in ('FullName','GroupName','Card')]
                if not all(vals): return reply(False,'\u0417\u0430\u043f\u043e\u0432\u043d\u0456\u0442\u044c \u0443\u0441\u0456 \u043f\u043e\u043b\u044f.')
                vals[2]=vals[2].upper(); c.execute('INSERT INTO Students(FullName,GroupName,Card) VALUES(?,?,?)',vals); return reply(True,'\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0434\u043e\u0434\u0430\u043d\u043e.')
            if cmd in ('ADD_ROOM','UPDATE_ROOM','DELETE_ROOM'):
                c.execute('BEGIN IMMEDIATE')
                room_id=r.get('RoomId',0)
                if cmd!='ADD_ROOM':
                    if type(room_id) is not int or room_id<=0: return reply(False,'\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u043a\u0456\u043c\u043d\u0430\u0442\u0443.')
                    room=c.execute('SELECT * FROM RoomSummary WHERE Id=?',(room_id,)).fetchone()
                    if room is None: return reply(False,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e.')
                if cmd=='DELETE_ROOM':
                    if room['Occupied']: return reply(False,'\u041d\u0435 \u043c\u043e\u0436\u043d\u0430 \u0432\u0438\u0434\u0430\u043b\u0438\u0442\u0438 \u0437\u0430\u0439\u043d\u044f\u0442\u0443 \u043a\u0456\u043c\u043d\u0430\u0442\u0443.')
                    if c.execute('SELECT 1 FROM Settlements WHERE RoomId=?',(room_id,)).fetchone():
                        c.execute('INSERT INTO ArchivedRooms(RoomId) VALUES(?)',(room_id,))
                        return reply(True,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u0430\u0440\u0445\u0456\u0432\u043e\u0432\u0430\u043d\u043e. \u0406\u0441\u0442\u043e\u0440\u0456\u044e \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e.')
                    c.execute('DELETE FROM Rooms WHERE Id=?',(room_id,))
                    return reply(True,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u0432\u0438\u0434\u0430\u043b\u0435\u043d\u043e.')
                number=r.get('Number'); capacity=r.get('Capacity')
                if not isinstance(number,str) or not number.strip(): return reply(False,'\u0412\u0432\u0435\u0434\u0456\u0442\u044c \u043d\u043e\u043c\u0435\u0440 \u043a\u0456\u043c\u043d\u0430\u0442\u0438.')
                if type(capacity) is not int or not 1<=capacity<=2147483647: return reply(False,'\u041c\u0456\u0441\u0442\u043a\u0456\u0441\u0442\u044c \u043c\u0430\u0454 \u0431\u0443\u0442\u0438 \u0434\u043e\u0434\u0430\u0442\u043d\u0438\u043c \u0446\u0456\u043b\u0438\u043c \u0447\u0438\u0441\u043b\u043e\u043c.')
                if cmd=='ADD_ROOM':
                    c.execute('INSERT INTO Rooms(Number,Capacity) VALUES(?,?)',(number.strip(),capacity))
                    return reply(True,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u0434\u043e\u0434\u0430\u043d\u043e.')
                if capacity<room['Occupied']: return reply(False,'\u041c\u0456\u0441\u0442\u043a\u0456\u0441\u0442\u044c \u043c\u0435\u043d\u0448\u0430 \u0437\u0430 \u043a\u0456\u043b\u044c\u043a\u0456\u0441\u0442\u044c \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u0438\u0445 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0456\u0432.')
                c.execute('UPDATE Rooms SET Number=?,Capacity=? WHERE Id=?',(number.strip(),capacity,room_id))
                return reply(True,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u043e\u043d\u043e\u0432\u043b\u0435\u043d\u043e.')
            if cmd=='CHECK_IN':
                s,room=r.get('StudentId',0),r.get('RoomId',0)
                if s<=0 or room<=0: return reply(False,'\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0442\u0430 \u043a\u0456\u043c\u043d\u0430\u0442\u0443.')
                c.execute('INSERT INTO Settlements(StudentId,RoomId) VALUES(?,?)',(s,room)); return reply(True,'\u041f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u043e.')
            if cmd=='CHECK_OUT':
                n=c.execute("UPDATE Settlements SET CheckOut=datetime('now','localtime') WHERE Id=? AND CheckOut IS NULL",(r.get('SettlementId',0),)).rowcount
                return reply(bool(n),'\u0412\u0438\u0441\u0435\u043b\u0435\u043d\u043d\u044f \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u043e.' if n else '\u0410\u043a\u0442\u0438\u0432\u043d\u0435 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e.')
            return reply(False,'\u041d\u0435\u0432\u0456\u0434\u043e\u043c\u0430 \u043a\u043e\u043c\u0430\u043d\u0434\u0430.')
    except sqlite3.IntegrityError as e:
        messages={'Rooms.Number':'\u0422\u0430\u043a\u0438\u0439 \u043d\u043e\u043c\u0435\u0440 \u043a\u0456\u043c\u043d\u0430\u0442\u0438 \u0432\u0436\u0435 \u0456\u0441\u043d\u0443\u0454 (\u043c\u043e\u0436\u043b\u0438\u0432\u043e, \u0432 \u0430\u0440\u0445\u0456\u0432\u0456).','ROOM_ARCHIVED':'\u041a\u0456\u043c\u043d\u0430\u0442\u0430 \u0430\u0440\u0445\u0456\u0432\u043e\u0432\u0430\u043d\u0430.','ROOM_OCCUPIED':'\u041d\u0435 \u043c\u043e\u0436\u043d\u0430 \u0432\u0438\u0434\u0430\u043b\u0438\u0442\u0438 \u0437\u0430\u0439\u043d\u044f\u0442\u0443 \u043a\u0456\u043c\u043d\u0430\u0442\u0443.','CAPACITY_BELOW_OCCUPIED':'\u041c\u0456\u0441\u0442\u043a\u0456\u0441\u0442\u044c \u043c\u0435\u043d\u0448\u0430 \u0437\u0430 \u043a\u0456\u043b\u044c\u043a\u0456\u0441\u0442\u044c \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u0438\u0445 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0456\u0432.','ROOM_FULL':'\u0423 \u043a\u0456\u043c\u043d\u0430\u0442\u0456 \u043d\u0435\u043c\u0430\u0454 \u0432\u0456\u043b\u044c\u043d\u0438\u0445 \u043c\u0456\u0441\u0446\u044c.','Settlements.StudentId':'\u0421\u0442\u0443\u0434\u0435\u043d\u0442 \u0443\u0436\u0435 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u0438\u0439.','Students.Card':'\u0422\u0430\u043a\u0438\u0439 \u043d\u043e\u043c\u0435\u0440 \u043a\u0432\u0438\u0442\u043a\u0430 \u0432\u0436\u0435 \u0456\u0441\u043d\u0443\u0454.','FOREIGN KEY':'\u0421\u0442\u0443\u0434\u0435\u043d\u0442 \u0430\u0431\u043e \u043a\u0456\u043c\u043d\u0430\u0442\u0430 \u043d\u0435 \u0456\u0441\u043d\u0443\u0454.'}
        return reply(False,next((v for k,v in messages.items() if k in str(e)),'\u041f\u043e\u043c\u0438\u043b\u043a\u0430 \u0431\u0430\u0437\u0438 \u0434\u0430\u043d\u0438\u0445.'))
    except Exception: return reply(False,'\u041d\u0435\u043a\u043e\u0440\u0435\u043a\u0442\u043d\u0438\u0439 \u0437\u0430\u043f\u0438\u0442 \u0430\u0431\u043e \u043f\u043e\u043c\u0438\u043b\u043a\u0430 \u0441\u0435\u0440\u0432\u0435\u0440\u0430.')

SESSIONS = {}
ACCOUNT_LOCK = threading.Lock()
LOCK = threading.Lock()
ITERATIONS = 210000

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), ITERATIONS).hex()

def reply(ok,msg,data=None):
    return dict(Ok=ok,Message=msg,Data=data)

def handle(path,r,audit=None):
    cmd=r.get('Command')
    token=r.get('Token')
    with LOCK:
        entry=SESSIONS.get(token) if isinstance(token,str) else None
    if cmd in ('LOGIN','UPDATE_STUDENT','DELETE_STUDENT','BLOCK_STUDENT','UNBLOCK_STUDENT') or (entry and entry[0]['Role']=='student'):
        with ACCOUNT_LOCK:
            return _handle(path,r,audit)
    return _handle(path,r,audit)

def manage_student(path,r,user):
    cmd=r['Command']; sid=r.get('StudentId')
    if type(sid) is not int or sid<=0: return reply(False,'\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430.')
    revoke=False
    with closing(sqlite3.connect(path,timeout=10)) as c,c:
        c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('BEGIN IMMEDIATE')
        row=c.execute("""SELECT s.*,u.Id AS UserId,COALESCE(st.Blocked,0) AS Blocked
            FROM Students s LEFT JOIN Users u ON u.StudentId=s.Id
            LEFT JOIN StudentState st ON st.StudentId=s.Id
            WHERE s.Id=? AND COALESCE(st.Archived,0)=0""",(sid,)).fetchone()
        if not row: return reply(False,'\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e.')
        if cmd=='UPDATE_STUDENT':
            vals=[str(r.get(k) or '').strip() for k in ('FullName','GroupName','Card')]
            if not all(vals) or any(len(x)>120 for x in vals): return reply(False,'\u0417\u0430\u043f\u043e\u0432\u043d\u0456\u0442\u044c \u0443\u0441\u0456 \u043f\u043e\u043b\u044f (\u0434\u043e 120 \u0441\u0438\u043c\u0432\u043e\u043b\u0456\u0432).')
            c.execute('UPDATE Students SET FullName=?,GroupName=?,Card=? WHERE Id=?',(vals[0],vals[1],vals[2].upper(),sid))
            return reply(True,'\u0414\u0430\u043d\u0456 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u043e\u043d\u043e\u0432\u043b\u0435\u043d\u043e.')
        if cmd in ('BLOCK_STUDENT','UNBLOCK_STUDENT'):
            if row['UserId'] is None: return reply(False,'\u0421\u0442\u0443\u0434\u0435\u043d\u0442 \u043d\u0435 \u043c\u0430\u0454 \u043e\u0431\u043b\u0456\u043a\u043e\u0432\u043e\u0433\u043e \u0437\u0430\u043f\u0438\u0441\u0443.')
            blocked=int(cmd=='BLOCK_STUDENT')
            c.execute('INSERT INTO StudentState(StudentId,Blocked) VALUES(?,?) ON CONFLICT(StudentId) DO UPDATE SET Blocked=excluded.Blocked',(sid,blocked))
            revoke=bool(blocked); msg='\u041e\u0431\u043b\u0456\u043a\u043e\u0432\u0438\u0439 \u0437\u0430\u043f\u0438\u0441 \u0437\u0430\u0431\u043b\u043e\u043a\u043e\u0432\u0430\u043d\u043e.' if blocked else '\u041e\u0431\u043b\u0456\u043a\u043e\u0432\u0438\u0439 \u0437\u0430\u043f\u0438\u0441 \u0440\u043e\u0437\u0431\u043b\u043e\u043a\u043e\u0432\u0430\u043d\u043e.'
        else:
            if c.execute('SELECT 1 FROM Settlements WHERE StudentId=? AND CheckOut IS NULL',(sid,)).fetchone():
                return reply(False,'\u0421\u043f\u043e\u0447\u0430\u0442\u043a\u0443 \u0432\u0438\u0441\u0435\u043b\u0456\u0442\u044c \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0437 \u0433\u0443\u0440\u0442\u043e\u0436\u0438\u0442\u043a\u0443.')
            history=c.execute('SELECT 1 FROM Settlements WHERE StudentId=? UNION ALL SELECT 1 FROM Applications WHERE StudentId=? LIMIT 1',(sid,sid)).fetchone()
            if history:
                c.execute('INSERT INTO StudentState(StudentId,Blocked,Archived) VALUES(?,1,1) ON CONFLICT(StudentId) DO UPDATE SET Blocked=1,Archived=1',(sid,))
                c.execute("UPDATE Applications SET Status='rejected',DecidedAt=datetime('now','localtime'),DecidedBy=? WHERE StudentId=? AND Status='pending'",(user['Id'],sid))
                msg='\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0430\u0440\u0445\u0456\u0432\u043e\u0432\u0430\u043d\u043e. \u0406\u0441\u0442\u043e\u0440\u0456\u044e \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e, \u0432\u0445\u0456\u0434 \u0437\u0430\u0431\u043e\u0440\u043e\u043d\u0435\u043d\u043e.'
            else:
                c.execute('DELETE FROM Users WHERE StudentId=?',(sid,))
                c.execute('DELETE FROM Students WHERE Id=?',(sid,))
                msg='\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0432\u0438\u0434\u0430\u043b\u0435\u043d\u043e.'
            revoke=True
    if revoke:
        with LOCK:
            for key in list(SESSIONS):
                if SESSIONS[key][0]['StudentId']==sid: del SESSIONS[key]
    return reply(True,msg)

def _handle(path,r,audit=None):
    if audit is None: audit={}
    cmd=r.get('Command')
    if cmd=='PING': return reply(True,'\u0421\u0435\u0440\u0432\u0435\u0440 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0438\u0439.')
    try:
        if cmd in ('LOGIN','REGISTER'):
            login=str(r.get('Login') or '').strip().lower(); password=r.get('Password')
            if not re.fullmatch(r'[a-z0-9_.-]{3,40}',login) or not isinstance(password,str) or not 8<=len(password)<=128:
                return reply(False,'\u041b\u043e\u0433\u0456\u043d: 3\u201340 \u043b\u0430\u0442\u0438\u043d\u0441\u044c\u043a\u0438\u0445 \u0441\u0438\u043c\u0432\u043e\u043b\u0456\u0432/\u0446\u0438\u0444\u0440. \u041f\u0430\u0440\u043e\u043b\u044c: 8\u2013128 \u0441\u0438\u043c\u0432\u043e\u043b\u0456\u0432.')
            with closing(sqlite3.connect(path,timeout=10)) as c,c:
                c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
                if cmd=='REGISTER':
                    vals=[str(r.get(k) or '').strip() for k in ('FullName','GroupName','Card')]
                    if not all(vals) or any(len(x)>120 for x in vals): return reply(False,'\u0417\u0430\u043f\u043e\u0432\u043d\u0456\u0442\u044c \u041f\u0406\u0411, \u0433\u0440\u0443\u043f\u0443 \u0442\u0430 \u043a\u0432\u0438\u0442\u043e\u043a.')
                    salt=secrets.token_hex(16); digest=password_hash(password,salt)
                    c.execute('BEGIN IMMEDIATE')
                    student=c.execute('INSERT INTO Students(FullName,GroupName,Card) VALUES(?,?,?)',(vals[0],vals[1],vals[2].upper())).lastrowid
                    c.execute("INSERT INTO Users(Login,Salt,PasswordHash,Role,StudentId) VALUES(?,?,?,'student',?)",(login,salt,digest,student))
                    audit.update(Login=login,Role='student')
                    return reply(True,'\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0437\u0430\u0440\u0435\u0454\u0441\u0442\u0440\u043e\u0432\u0430\u043d\u043e. \u0422\u0435\u043f\u0435\u0440 \u0443\u0432\u0456\u0439\u0434\u0456\u0442\u044c.')
                u=c.execute('SELECT * FROM Users WHERE Login=?',(login,)).fetchone()
                if not u or not hmac.compare_digest(password_hash(password,u['Salt']),u['PasswordHash']): return reply(False,'\u041d\u0435\u0432\u0456\u0440\u043d\u0438\u0439 \u043b\u043e\u0433\u0456\u043d \u0430\u0431\u043e \u043f\u0430\u0440\u043e\u043b\u044c.')
                state=c.execute('SELECT Blocked,Archived FROM StudentState WHERE StudentId=?',(u['StudentId'],)).fetchone()
                if state and (state['Blocked'] or state['Archived']):
                    audit.update(Login=u['Login'],Role=u['Role'])
                    return reply(False,'\u041e\u0431\u043b\u0456\u043a\u043e\u0432\u0438\u0439 \u0437\u0430\u043f\u0438\u0441 \u0437\u0430\u0431\u043b\u043e\u043a\u043e\u0432\u0430\u043d\u043e.')
                token=secrets.token_hex(32); user=dict(Id=u['Id'],Login=u['Login'],Role=u['Role'],StudentId=u['StudentId'])
                with LOCK:
                    now=time.monotonic()
                    for k in list(SESSIONS):
                        if SESSIONS[k][1]<now: del SESSIONS[k]
                    SESSIONS[token]=(user,now+28800)
                    audit.update(Login=user['Login'],Role=user['Role'],Session=session_label(token))
                return reply(True,'\u0412\u0445\u0456\u0434 \u0432\u0438\u043a\u043e\u043d\u0430\u043d\u043e.',dict(user,Token=token))
        token=r.get('Token')
        with LOCK:
            entry=SESSIONS.get(token) if isinstance(token,str) else None
            if entry and entry[1]<time.monotonic(): SESSIONS.pop(token,None); entry=None
            if entry:
                audit.update(Login=entry[0]['Login'],Role=entry[0]['Role'],Session=session_label(token))
            if entry and cmd=='LOGOUT': SESSIONS.pop(token,None); return reply(True,'\u0412\u0438\u0445\u0456\u0434 \u0432\u0438\u043a\u043e\u043d\u0430\u043d\u043e.')
        if not entry: return reply(False,'\u041f\u043e\u0442\u0440\u0456\u0431\u043d\u043e \u0443\u0432\u0456\u0439\u0442\u0438 \u0432 \u0441\u0438\u0441\u0442\u0435\u043c\u0443.')
        user=entry[0]; admin=user['Role']=='admin'; student=user['StudentId']
        if cmd in ('UPDATE_STUDENT','DELETE_STUDENT','BLOCK_STUDENT','UNBLOCK_STUDENT'):
            if not admin: return reply(False,'\u0414\u043e\u0441\u0442\u0443\u043f \u0437\u0430\u0431\u043e\u0440\u043e\u043d\u0435\u043d\u043e.')
            return manage_student(path,r,user)
        if cmd=='ROOMS' or admin and cmd in ('STUDENTS','SETTLEMENTS','ADD_STUDENT','ADD_ROOM','UPDATE_ROOM','DELETE_ROOM','CHECK_IN','CHECK_OUT'):
            return legacy_handle(path,r)
        if cmd not in ('APPLICATIONS','MY_SETTLEMENTS','APPLY','APPROVE','REJECT'): return reply(False,'\u0414\u043e\u0441\u0442\u0443\u043f \u0437\u0430\u0431\u043e\u0440\u043e\u043d\u0435\u043d\u043e \u0430\u0431\u043e \u043d\u0435\u0432\u0456\u0434\u043e\u043c\u0430 \u043a\u043e\u043c\u0430\u043d\u0434\u0430.')
        with closing(sqlite3.connect(path,timeout=10)) as c,c:
            c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
            if cmd=='APPLICATIONS':
                rows=c.execute('SELECT * FROM ApplicationSummary ORDER BY Id DESC') if admin else c.execute('SELECT * FROM ApplicationSummary WHERE StudentId=? ORDER BY Id DESC',(student,))
                return reply(True,'APPLICATIONS',[dict(x) for x in rows])
            if cmd=='MY_SETTLEMENTS' and not admin:
                return reply(True,cmd,[dict(x) for x in c.execute('SELECT * FROM SettlementSummary WHERE StudentId=? ORDER BY Id DESC',(student,))])
            c.execute('BEGIN IMMEDIATE')
            if cmd=='APPLY' and not admin:
                room=c.execute('SELECT * FROM RoomSummary WHERE Id=?',(r.get('RoomId'),)).fetchone()
                if not room or room['Free']<=0: return reply(False,'\u041a\u0456\u043c\u043d\u0430\u0442\u0430 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0430 \u0430\u0431\u043e \u0437\u0430\u043f\u043e\u0432\u043d\u0435\u043d\u0430.')
                if c.execute('SELECT 1 FROM Settlements WHERE StudentId=? AND CheckOut IS NULL',(student,)).fetchone(): return reply(False,'\u0412\u0438 \u0432\u0436\u0435 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u0456.')
                c.execute('INSERT INTO Applications(StudentId,RoomId,RoomNumber) VALUES(?,?,?)',(student,room['Id'],room['Number']))
                return reply(True,'\u0417\u0430\u044f\u0432\u043a\u0443 \u043f\u043e\u0434\u0430\u043d\u043e.')
            if cmd in ('APPROVE','REJECT') and admin:
                a=c.execute("SELECT * FROM Applications WHERE Id=? AND Status='pending'",(r.get('ApplicationId'),)).fetchone()
                if not a: return reply(False,'\u0410\u043a\u0442\u0438\u0432\u043d\u0443 \u0437\u0430\u044f\u0432\u043a\u0443 \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e.')
                if cmd=='APPROVE':
                    if not a['RoomId']: return reply(False,'\u041a\u0456\u043c\u043d\u0430\u0442\u0443 \u0432\u0438\u0434\u0430\u043b\u0435\u043d\u043e. \u0412\u0456\u0434\u0445\u0438\u043b\u0456\u0442\u044c \u0437\u0430\u044f\u0432\u043a\u0443.')
                    c.execute('INSERT INTO Settlements(StudentId,RoomId) VALUES(?,?)',(a['StudentId'],a['RoomId']))
                c.execute("UPDATE Applications SET Status=?,DecidedAt=datetime('now','localtime'),DecidedBy=? WHERE Id=?",('approved' if cmd=='APPROVE' else 'rejected',user['Id'],a['Id']))
                return reply(True,'\u0417\u0430\u044f\u0432\u043a\u0443 \u043f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043e.' if cmd=='APPROVE' else '\u0417\u0430\u044f\u0432\u043a\u0443 \u0432\u0456\u0434\u0445\u0438\u043b\u0435\u043d\u043e.')
            return reply(False,'\u0414\u043e\u0441\u0442\u0443\u043f \u0437\u0430\u0431\u043e\u0440\u043e\u043d\u0435\u043d\u043e.')
    except sqlite3.IntegrityError as e:
        msg=str(e)
        for key,value in [('Users.Login','\u041b\u043e\u0433\u0456\u043d \u0432\u0436\u0435 \u0437\u0430\u0439\u043d\u044f\u0442\u0438\u0439.'),('Students.Card','\u041a\u0432\u0438\u0442\u043e\u043a \u0432\u0436\u0435 \u0437\u0430\u0440\u0435\u0454\u0441\u0442\u0440\u043e\u0432\u0430\u043d\u043e.'),('Applications.StudentId','\u0412\u0436\u0435 \u0454 \u0437\u0430\u044f\u0432\u043a\u0430 \u043d\u0430 \u0440\u043e\u0437\u0433\u043b\u044f\u0434\u0456.'),('ROOM_FULL','\u041a\u0456\u043c\u043d\u0430\u0442\u0430 \u0437\u0430\u043f\u043e\u0432\u043d\u0435\u043d\u0430.'),('ROOM_ARCHIVED','\u041a\u0456\u043c\u043d\u0430\u0442\u0430 \u0430\u0440\u0445\u0456\u0432\u043e\u0432\u0430\u043d\u0430.'),('Settlements.StudentId','\u0421\u0442\u0443\u0434\u0435\u043d\u0442 \u0443\u0436\u0435 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u0438\u0439.')]:
            if key in msg: return reply(False,value)
        return reply(False,'\u041e\u043f\u0435\u0440\u0430\u0446\u0456\u044e \u0432\u0456\u0434\u0445\u0438\u043b\u0435\u043d\u043e \u0431\u0430\u0437\u043e\u044e \u0434\u0430\u043d\u0438\u0445.')
    except Exception:
        return reply(False,'\u041d\u0435\u043a\u043e\u0440\u0435\u043a\u0442\u043d\u0438\u0439 \u0437\u0430\u043f\u0438\u0442 \u0430\u0431\u043e \u043f\u043e\u043c\u0438\u043b\u043a\u0430 \u0441\u0435\u0440\u0432\u0435\u0440\u0430.')

def session_label(token):
    # Non-secret label for distinguishing sessions; never print bearer tokens.
    return hashlib.sha256(token.encode('ascii')).hexdigest()[:12]

def log_request(r,result,audit):
    command=r.get('Command')
    if not isinstance(command,str) or not re.fullmatch(r'[A-Z_]{1,40}',command):
        command='INVALID'
    actor=audit.get('Login','anonymous')
    role=audit.get('Role','guest')
    session=audit.get('Session','-')
    line=f"[{time.strftime('%H:%M:%S')}] [{actor} | {role} | session={session}] {command} -> {result['Ok']}: {result['Message']}"
    if command in ('UPDATE_STUDENT','DELETE_STUDENT','BLOCK_STUDENT','UNBLOCK_STUDENT') and type(r.get('StudentId')) is int:
        line+=f" | StudentId={r['StudentId']}"
    if command in ('LOGIN','LOGOUT','BLOCK_STUDENT','DELETE_STUDENT') and result['Ok']:
        with LOCK:
            now=time.monotonic()
            active=[(v[0]['Login'],v[0]['Role'],session_label(k)) for k,v in SESSIONS.items() if v[1]>now]
        line+=f"\n  Active sessions: {len(active)} | "+(', '.join(f'{login} ({role}, {sid})' for login,role,sid in active) or '-')
    try:
        print(line,flush=True)
    except UnicodeEncodeError:
        print(line.encode('ascii','backslashreplace').decode('ascii'),flush=True)

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(10)
        try:
            r=json.loads(self.rfile.readline(65536)); audit={}
            result=handle(self.server.db,r,audit)
        except Exception:
            result=dict(Ok=False,Message='\u041d\u0435\u043a\u043e\u0440\u0435\u043a\u0442\u043d\u0438\u0439 \u0437\u0430\u043f\u0438\u0442.',Data=None)
        else:
            log_request(r,result,audit)
        self.wfile.write((json.dumps(result,ensure_ascii=False)+'\n').encode())
class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True
def serve(path,port):
    init(path)
    with Server(('127.0.0.1',port),Handler) as server:
        server.db=path; print(f'Dormitory server: 127.0.0.1:{port}\nDatabase: {path}',flush=True); server.serve_forever()
if __name__=='__main__': serve(sys.argv[1] if len(sys.argv)>1 else str(ROOT/'Database/dormitory.db'),int(sys.argv[2]) if len(sys.argv)>2 else 5050)
