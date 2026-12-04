import sys,subprocess,tempfile,time,socket,json,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
portable='--portable' in sys.argv
with tempfile.TemporaryDirectory() as temp:
    db=Path(temp)/'test.db'; port=5051
    cmd=[sys.executable,str(ROOT/'Portable/server.py'),str(db),str(port)] if portable else ['dotnet','run','--project',str(ROOT/'Dormitory.Server'),'--',str(db),str(port)]
    log=open(Path(temp)/'server.log','w+',encoding='utf-8');p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
    token=None
    def req(command,**fields):
        if token: fields.setdefault("Token",token)
        with socket.create_connection(('127.0.0.1',port),timeout=5) as s:
            s.sendall((json.dumps(dict(Command=command,**fields),ensure_ascii=False)+'\n').encode());return json.loads(s.makefile('rb').readline())
    results=[]
    def test(name,condition):
        results.append(condition); print(('PASS' if condition else 'FAIL')+' | '+name)
    try:
        for _ in range(150):
            try: req('PING');break
            except (OSError,ValueError): time.sleep(.2)
        else: raise RuntimeError('Server not ready')
        test('AUTH01 Без токена доступ заборонено',not req('ROOMS')['Ok'])
        test('AUTH02 Хибний пароль',not req('LOGIN',Login='admin',Password='Wrong123!')['Ok'])
        a=req('LOGIN',Login='admin',Password='Admin123!');test('AUTH03 Вхід адміністратора',a['Ok']);token=a['Data']['Token']
        test('01 Сервер відповідає PING',req('PING')['Ok'])
        test('02 Початковий список кімнат',len(req('ROOMS')['Data'])==3)
        test('03 Початковий список студентів',len(req('STUDENTS')['Data'])==3)
        test('04 Додавання студента',req('ADD_STUDENT',FullName='Тест Студент',GroupName='КІ-302',Card='TEST1')['Ok'])
        test('05 Повтор номера квитка',not req('ADD_STUDENT',FullName='Інший',GroupName='КІ-302',Card='TEST1')['Ok'])
        test('06 Порожні поля',not req('ADD_STUDENT',FullName='',GroupName='КІ-302',Card='X')['Ok'])
        test('07 Поселення студента 2 у кімнату 101',req('CHECK_IN',StudentId=2,RoomId=1)['Ok'])
        test('08 Переповнена кімната',not req('CHECK_IN',StudentId=3,RoomId=1)['Ok'])
        test('09 Повторне активне поселення',not req('CHECK_IN',StudentId=2,RoomId=2)['Ok'])
        test('10 Неіснуюча кімната',not req('CHECK_IN',StudentId=3,RoomId=999)['Ok'])
        x=next(x for x in req('SETTLEMENTS')['Data'] if x['StudentId']==2)
        test('11 Виселення',req('CHECK_OUT',SettlementId=x['Id'])['Ok'])
        test('12 Повторне виселення',not req('CHECK_OUT',SettlementId=x['Id'])['Ok'])
        test('13 Вільне місце після виселення',req('ROOMS')['Data'][0]['Free']==1)
        test('14 Невідома команда',not req('UNKNOWN')['Ok'])
        with sqlite3.connect(db) as c:
            rows=c.execute('SELECT * FROM SettlementSummary ORDER BY Id').fetchall();test('15 Дані записані у фізичну SQLite БД',len(rows)==2 and rows[1][-1] is not None)
            print('SQL SettlementSummary:',json.dumps(rows,ensure_ascii=False))
        test('16 Додавання кімнати',req('ADD_ROOM',Number='202',Capacity=4)['Ok'])
        room=next(r for r in req('ROOMS')['Data'] if r['Number']=='202');rid=room['Id']
        test('17 Нова кімната доступна',room['Capacity']==4 and room['Free']==4)
        test('18 Дублікат номера',not req('ADD_ROOM',Number='202',Capacity=2)['Ok'])
        test('19 Нульова місткість',not req('ADD_ROOM',Number='203',Capacity=0)['Ok'])
        test('20 Порожній номер',not req('ADD_ROOM',Number='  ',Capacity=2)['Ok'])
        test('21 Редагування номера та місткості',req('UPDATE_ROOM',RoomId=rid,Number='204',Capacity=2)['Ok'])
        room=next(r for r in req('ROOMS')['Data'] if r['Id']==rid)
        test('22 Змінені значення',room['Number']=='204' and room['Capacity']==2)
        test('23 Видалення порожньої кімнати',req('DELETE_ROOM',RoomId=rid)['Ok'] and all(r['Id']!=rid for r in req('ROOMS')['Data']))
        test('24 Повторне видалення',not req('DELETE_ROOM',RoomId=rid)['Ok'])
        test('25 Видалення зайнятої кімнати',not req('DELETE_ROOM',RoomId=1)['Ok'])
        test('26 Поселення другого студента',req('CHECK_IN',StudentId=2,RoomId=1)['Ok'])
        test('27 Зменшення місткості нижче зайнятості',not req('UPDATE_ROOM',RoomId=1,Number='101',Capacity=1)['Ok'])
        test('28 Додавання кімнати для архівування',req('ADD_ROOM',Number='301',Capacity=2)['Ok'])
        rid=next(r['Id'] for r in req('ROOMS')['Data'] if r['Number']=='301')
        test('29 Поселення у нову кімнату',req('CHECK_IN',StudentId=3,RoomId=rid)['Ok'])
        sid=next(x['Id'] for x in req('SETTLEMENTS')['Data'] if x['RoomId']==rid)
        test('30 Виселення з нової кімнати',req('CHECK_OUT',SettlementId=sid)['Ok'])
        test('31 Архівування порожньої кімнати з історією',req('DELETE_ROOM',RoomId=rid)['Ok'] and all(r['Id']!=rid for r in req('ROOMS')['Data']))
        test('32 Історія архівованої кімнати збережена',any(x['Id']==sid and x['RoomNumber']=='301' for x in req('SETTLEMENTS')['Data']))
        test('33 Поселення в архівовану кімнату заборонено',not req('CHECK_IN',StudentId=3,RoomId=rid)['Ok'])
        test('34 Редагування архівованої кімнати заборонено',not req('UPDATE_ROOM',RoomId=rid,Number='303',Capacity=5)['Ok'])
        test('35 Номер архівованої кімнати зарезервовано',not req('ADD_ROOM',Number='301',Capacity=3)['Ok'])
        with sqlite3.connect(db) as c:
            test('36 Фізична БД зберігає архів та історію',c.execute('SELECT COUNT(*) FROM ArchivedRooms WHERE RoomId=?',(rid,)).fetchone()[0]==1 and c.execute('SELECT COUNT(*) FROM Settlements WHERE RoomId=?',(rid,)).fetchone()[0]==1)
        from concurrent.futures import ThreadPoolExecutor
        admin=token
        def register(login,card): return req('REGISTER',Login=login,Password='Student123!',FullName='Тест '+login,GroupName='КІ-302',Card=card,Role='admin')
        test('AUTH04 Реєстрація студента',register('studentone','AUTH1')['Ok'])
        test('AUTH05 Дубль логіна',not register('studentone','AUTH2')['Ok'])
        test('AUTH06 Дубль квитка',not register('studenttwo','AUTH1')['Ok'])
        test('AUTH07 Другий студент',register('studenttwo','AUTH2')['Ok'])
        u1=req('LOGIN',Login='studentone',Password='Student123!')['Data'];u2=req('LOGIN',Login='studenttwo',Password='Student123!')['Data'];t1=u1['Token'];t2=u2['Token']
        test('AUTH08 Роль студента не можна підмінити',u1['Role']=='student' and not req('ADD_ROOM',Token=t1,Number='999',Capacity=1)['Ok'])
        test('AUTH09 Студент не читає чужі дані',not req('STUDENTS',Token=t1)['Ok'] and not req('SETTLEMENTS',Token=t1)['Ok'])
        test('AUTH10 Подання заявки',req('APPLY',Token=t1,RoomId=2)['Ok'])
        test('AUTH11 Повторна заявка заборонена',not req('APPLY',Token=t1,RoomId=2)['Ok'])
        test('AUTH12 Інший студент не бачить заявку',req('APPLICATIONS',Token=t2)['Data']==[])
        aid=req('APPLICATIONS',Token=t1)['Data'][0]['Id'];test('AUTH13 Студент не підтверджує заявку',not req('APPROVE',Token=t1,ApplicationId=aid)['Ok'])
        test('AUTH14 Адміністратор підтверджує',req('APPROVE',ApplicationId=aid)['Ok'])
        test('AUTH15 Заявка і поселення узгоджені',req('APPLICATIONS',Token=t1)['Data'][0]['Status']=='approved' and len(req('MY_SETTLEMENTS',Token=t1)['Data'])==1)
        test('AUTH16 Повторне рішення заборонено',not req('REJECT',ApplicationId=aid)['Ok'])
        test('AUTH17 Подання після поселення заборонено',not req('APPLY',Token=t1,RoomId=2)['Ok'])
        test('AUTH18 Друга заявка',req('APPLY',Token=t2,RoomId=2)['Ok'])
        bid=req('APPLICATIONS',Token=t2)['Data'][0]['Id'];test('AUTH19 Відхилення',req('REJECT',ApplicationId=bid)['Ok'] and req('APPLICATIONS',Token=t2)['Data'][0]['Status']=='rejected')
        test('AUTH20 Відхилення не створює поселення',req('MY_SETTLEMENTS',Token=t2)['Data']==[])
        test('AUTH21 Вихід анулює токен',req('LOGOUT',Token=t1)['Ok'] and not req('ROOMS',Token=t1)['Ok'])
        with sqlite3.connect(db) as c:
            hashes=c.execute('SELECT Salt,PasswordHash FROM Users').fetchall();test('AUTH22 Паролі хешовані, солі унікальні',len(hashes)==3 and len({a for a,b in hashes})==3 and all(len(b)==64 for a,b in hashes))
        test('AUTH23 Створення кімнати на одне місце',req('ADD_ROOM',Number='RACE',Capacity=1)['Ok']);race=next(x['Id'] for x in req('ROOMS')['Data'] if x['Number']=='RACE')
        test('AUTH24 Дві заявки на останнє місце',req('APPLY',Token=t2,RoomId=race)['Ok'] and register('studentthree','AUTH3')['Ok']);t3=req('LOGIN',Login='studentthree',Password='Student123!')['Data']['Token'];test('AUTH25 Третій студент подає заявку',req('APPLY',Token=t3,RoomId=race)['Ok'])
        ids=[x['Id'] for x in req('APPLICATIONS')['Data'] if x['RoomId']==race];
        with ThreadPoolExecutor(max_workers=2) as pool: result=list(pool.map(lambda i:req('APPROVE',ApplicationId=i),ids))
        test('AUTH26 Конкурентне підтвердження: рівно одне успішне',sum(x['Ok'] for x in result)==1)
        test('AUTH27 Переповнення немає',next(x for x in req('ROOMS')['Data'] if x['Id']==race)['Occupied']==1)
        with ThreadPoolExecutor(max_workers=8) as pool: result=list(pool.map(lambda _:req('ROOMS'),range(16)))
        test('AUTH28 16 одночасних запитів',all(x['Ok'] for x in result))
        print(f'Результат: {sum(results)}/{len(results)}; implementation: '+('Python portable' if portable else 'C#'))
        if not all(results):sys.exit(1)
    finally:
        p.terminate();p.wait(timeout=10);log.close()
