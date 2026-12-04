"""Integration tests of student administration over TCP (Python implementation)."""
import json, os, socket, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PASS='Student123!'
with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'test.db'
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    log=Path(tmp)/'server.log'; out=log.open('w',encoding='utf-8')
    env=dict(os.environ,DORM_ADMIN_PASSWORD='Admin123!')
    def start(): return subprocess.Popen([sys.executable,str(ROOT/'Portable/server.py'),str(db),str(port)],stdout=out,stderr=subprocess.STDOUT,env=env)
    def req(command,token=None,**kw):
        with socket.create_connection(('127.0.0.1',port),timeout=5) as s:
            s.sendall((json.dumps(dict(Command=command,Token=token,**kw))+'\n').encode()); return json.loads(s.makefile('rb').readline())
    def wait():
        for _ in range(100):
            try:
                if req('PING')['Ok']: return
            except (OSError,ValueError): time.sleep(.1)
        raise RuntimeError('Server did not start')
    def login(name,password=PASS): return req('LOGIN',Login=name,Password=password)
    def register(name,card): return req('REGISTER',Login=name,Password=PASS,FullName=name,GroupName='KI-302',Card=card)
    results=[]
    def test(label,ok):
        results.append(bool(ok)); print(('PASS' if ok else 'FAIL')+' | '+label)
    p=start()
    try:
        wait(); a=login('admin','Admin123!')['Data']['Token']
        def admin(cmd,**kw): return req(cmd,a,**kw)
        def student(sid): return next((x for x in admin('STUDENTS')['Data'] if x['Id']==sid),None)
        test('Register student',register('studenttest','TST01')['Ok']); u=login('studenttest')['Data']; t=u['Token']; sid=u['StudentId']; t2=login('studenttest')['Data']['Token']
        test('Account details returned',student(sid)['Login']=='studenttest' and student(sid)['AccountStatus']=='enabled')
        test('Student cannot edit',not req('UPDATE_STUDENT',t,StudentId=sid,FullName='x',GroupName='x',Card='x')['Ok'])
        test('Student cannot delete',not req('DELETE_STUDENT',t,StudentId=sid)['Ok'])
        test('Student cannot block',not req('BLOCK_STUDENT',t,StudentId=sid)['Ok'])
        test('Admin edits student',admin('UPDATE_STUDENT',StudentId=sid,FullName='Updated Student',GroupName='KI-303',Card='tst02')['Ok'])
        test('Updated record',student(sid)['FullName']=='Updated Student' and student(sid)['Card']=='TST02')
        test('Duplicate card rejected',not admin('UPDATE_STUDENT',StudentId=sid,FullName='x',GroupName='x',Card='ST001')['Ok'])
        test('Empty name rejected',not admin('UPDATE_STUDENT',StudentId=sid,FullName='',GroupName='x',Card='TST02')['Ok'])
        test('Cannot block a student without account',not admin('BLOCK_STUDENT',StudentId=1)['Ok'])
        test('Block student',admin('BLOCK_STUDENT',StudentId=sid)['Ok'])
        test('Status blocked',student(sid)['AccountStatus']=='blocked')
        test('Both existing sessions revoked',not req('ROOMS',t)['Ok'] and not req('APPLICATIONS',t2)['Ok'])
        test('New login rejected',not login('studenttest')['Ok'])
        # Persistence across server restart, same database.
        p.terminate(); p.wait(timeout=10); p=start(); wait(); a=login('admin','Admin123!')['Data']['Token']
        test('Block persists after restart',not login('studenttest')['Ok'] and student(sid)['AccountStatus']=='blocked')
        test('Unblock',admin('UNBLOCK_STUDENT',StudentId=sid)['Ok']); t=login('studenttest')['Data']['Token']
        test('Login after unblock',bool(t) and student(sid)['AccountStatus']=='enabled')
        test('Delete student without history',admin('DELETE_STUDENT',StudentId=sid)['Ok'])
        test('Deleted student and account absent',student(sid) is None and not login('studenttest')['Ok'] and not req('ROOMS',t)['Ok'])
        with sqlite3.connect(db) as c: test('Physical deletion',not c.execute('SELECT 1 FROM Students WHERE Id=?',(sid,)).fetchone() and not c.execute('SELECT 1 FROM Users WHERE Login=?',('studenttest',)).fetchone())
        test('Cannot delete housed student',not admin('DELETE_STUDENT',StudentId=1)['Ok'])
        test('Register student with history',register('historytest','HIST1')['Ok']); u=login('historytest')['Data']; t=u['Token']; sid=u['StudentId']
        test('Apply',req('APPLY',t,RoomId=2)['Ok']); aid=req('APPLICATIONS',t)['Data'][0]['Id']
        test('Approve',admin('APPROVE',ApplicationId=aid)['Ok']); settlement=req('MY_SETTLEMENTS',t)['Data'][0]['Id']
        test('Delete active settlement rejected',not admin('DELETE_STUDENT',StudentId=sid)['Ok'])
        test('Checkout',admin('CHECK_OUT',SettlementId=settlement)['Ok'])
        test('New pending application',req('APPLY',t,RoomId=2)['Ok']); pending=next(x['Id'] for x in req('APPLICATIONS',t)['Data'] if x['Status']=='pending')
        test('Archive student with history',admin('DELETE_STUDENT',StudentId=sid)['Ok'])
        test('Archived hidden from active list',student(sid) is None)
        test('History preserved',any(x['Id']==settlement for x in admin('SETTLEMENTS')['Data']))
        test('Pending rejected',next(x for x in admin('APPLICATIONS')['Data'] if x['Id']==pending)['Status']=='rejected')
        test('Cannot log in or use old token',not login('historytest')['Ok'] and not req('ROOMS',t)['Ok'])
        test('Archived student cannot be settled',not admin('CHECK_IN',StudentId=sid,RoomId=2)['Ok'])
        test('Archived student cannot be unblocked',not admin('UNBLOCK_STUDENT',StudentId=sid)['Ok'])
        with sqlite3.connect(db) as c: test('Database integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok' and not c.execute('PRAGMA foreign_key_check').fetchall())
        print(f'Result: {sum(results)}/{len(results)}')
        if not all(results): sys.exit(1)
    finally:
        p.terminate(); p.wait(timeout=10); out.close()
