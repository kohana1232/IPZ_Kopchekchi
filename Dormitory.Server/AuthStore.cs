using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;

sealed class AuthStore {
    readonly Store store;
    record Session(long Id,string Login,string Role,long? StudentId,DateTime Expires);
    readonly ConcurrentDictionary<string,Session> sessions = new();
    SqliteConnection Open(){var c=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=store.Path,ForeignKeys=true,DefaultTimeout=10}.ToString());c.Open();return c;}
    static SqliteCommand Cmd(SqliteConnection c,SqliteTransaction? tx,string sql,params object?[] args){var cmd=c.CreateCommand();cmd.Transaction=tx;cmd.CommandText=sql;for(int i=0;i<args.Length;i++)cmd.Parameters.AddWithValue("$p"+i,args[i]??DBNull.Value);return cmd;}
    static object? Scalar(SqliteConnection c,SqliteTransaction? tx,string sql,params object?[] args){using var cmd=Cmd(c,tx,sql,args);return cmd.ExecuteScalar();}
    static void Exec(SqliteConnection c,SqliteTransaction? tx,string sql,params object?[] args){using var cmd=Cmd(c,tx,sql,args);cmd.ExecuteNonQuery();}
    static List<Dictionary<string,object?>> Rows(SqliteConnection c,SqliteTransaction? tx,string sql,params object?[] args){using var cmd=Cmd(c,tx,sql,args);using var r=cmd.ExecuteReader();var rows=new List<Dictionary<string,object?>>();while(r.Read()){var row=new Dictionary<string,object?>();for(int i=0;i<r.FieldCount;i++)row[r.GetName(i)]=r.IsDBNull(i)?null:r.GetValue(i);rows.Add(row);}return rows;}
    static string Hex(int size)=>Convert.ToHexString(RandomNumberGenerator.GetBytes(size)).ToLowerInvariant();
    static string Hash(string pass,string salt)=>Convert.ToHexString(Rfc2898DeriveBytes.Pbkdf2(Encoding.UTF8.GetBytes(pass),Convert.FromHexString(salt),210000,HashAlgorithmName.SHA256,32)).ToLowerInvariant();
    public AuthStore(Store store){this.store=store;using var c=Open();Exec(c,null,"PRAGMA journal_mode=WAL");using var tx=c.BeginTransaction();if(Scalar(c,tx,"SELECT 1 FROM Users WHERE Role='admin'")==null){var salt=Hex(16);Exec(c,tx,"INSERT INTO Users(Login,Salt,PasswordHash,Role) VALUES($p0,$p1,$p2,'admin')","admin",salt,Hash(Environment.GetEnvironmentVariable("DORM_ADMIN_PASSWORD")??"Admin123!",salt));}tx.Commit();}
    public Reply Handle(Request r){try {
        if(r.Command=="PING")return new(true,"Сервер доступний.");
        using var c=Open();
        if(r.Command is "LOGIN" or "REGISTER"){
            string login=(r.Login??"").Trim().ToLowerInvariant(), pass=r.Password??"";
            if(!Regex.IsMatch(login,@"^[a-z0-9_.-]{3,40}$")||pass.Length<8||pass.Length>128)return new(false,"Логін: 3–40 латинських символів/цифр. Пароль: 8–128 символів.");
            if(r.Command=="REGISTER"){
                if(new[]{r.FullName,r.GroupName,r.Card}.Any(x=>string.IsNullOrWhiteSpace(x)||x.Length>120))return new(false,"Заповніть ПІБ, групу та квиток.");
                var salt=Hex(16);var hash=Hash(pass,salt);using var tx=c.BeginTransaction();
                Exec(c,tx,"INSERT INTO Students(FullName,GroupName,Card) VALUES($p0,$p1,$p2)",r.FullName!.Trim(),r.GroupName!.Trim(),r.Card!.Trim().ToUpperInvariant());
                var id=Scalar(c,tx,"SELECT last_insert_rowid()");Exec(c,tx,"INSERT INTO Users(Login,Salt,PasswordHash,Role,StudentId) VALUES($p0,$p1,$p2,'student',$p3)",login,salt,hash,id);tx.Commit();return new(true,"Студента зареєстровано. Тепер увійдіть.");
            }
            var u=Rows(c,null,"SELECT * FROM Users WHERE Login=$p0",login).FirstOrDefault();
            if(u==null||!CryptographicOperations.FixedTimeEquals(Convert.FromHexString(Hash(pass,(string)u["Salt"]!)),Convert.FromHexString((string)u["PasswordHash"]!)))return new(false,"Невірний логін або пароль.");
            var token=Hex(32);var session=new Session(Convert.ToInt64(u["Id"]),login,(string)u["Role"]!,u["StudentId"] is null?null:Convert.ToInt64(u["StudentId"]),DateTime.UtcNow.AddHours(8));
            foreach(var item in sessions)if(item.Value.Expires<DateTime.UtcNow)sessions.TryRemove(item.Key,out _);sessions[token]=session;
            return new(true,"Вхід виконано.",new{session.Id,session.Login,session.Role,session.StudentId,Token=token});
        }
        if(r.Token==null||!sessions.TryGetValue(r.Token,out var user)||user.Expires<DateTime.UtcNow)return new(false,"Потрібно увійти в систему.");
        if(r.Command=="LOGOUT"){sessions.TryRemove(r.Token,out _);return new(true,"Вихід виконано.");}
        bool admin=user.Role=="admin";
        if(r.Command=="ROOMS" || admin && (r.Command is "STUDENTS" or "SETTLEMENTS" or "ADD_STUDENT" or "ADD_ROOM" or "UPDATE_ROOM" or "DELETE_ROOM" or "CHECK_IN" or "CHECK_OUT"))return store.Handle(r);
        if(r.Command=="APPLICATIONS")return new(true,"APPLICATIONS",admin?Rows(c,null,"SELECT * FROM ApplicationSummary ORDER BY Id DESC"):Rows(c,null,"SELECT * FROM ApplicationSummary WHERE StudentId=$p0 ORDER BY Id DESC",user.StudentId));
        if(r.Command=="MY_SETTLEMENTS"&&!admin)return new(true,"MY_SETTLEMENTS",Rows(c,null,"SELECT * FROM SettlementSummary WHERE StudentId=$p0 ORDER BY Id DESC",user.StudentId));
        if(r.Command=="APPLY"&&!admin){using var tx=c.BeginTransaction();var room=Rows(c,tx,"SELECT * FROM RoomSummary WHERE Id=$p0 AND Free>0",r.RoomId).FirstOrDefault();if(room==null)return new(false,"Кімната недоступна або заповнена.");if(Scalar(c,tx,"SELECT 1 FROM Settlements WHERE StudentId=$p0 AND CheckOut IS NULL",user.StudentId)!=null)return new(false,"Ви вже поселені.");Exec(c,tx,"INSERT INTO Applications(StudentId,RoomId,RoomNumber) VALUES($p0,$p1,$p2)",user.StudentId,r.RoomId,room["Number"]);tx.Commit();return new(true,"Заявку подано.");}
        if(admin&&(r.Command is "APPROVE" or "REJECT")){using var tx=c.BeginTransaction();var a=Rows(c,tx,"SELECT * FROM Applications WHERE Id=$p0 AND Status='pending'",r.ApplicationId).FirstOrDefault();if(a==null)return new(false,"Активну заявку не знайдено.");if(r.Command=="APPROVE"){if(a["RoomId"]==null)return new(false,"Кімнату видалено. Відхиліть заявку.");Exec(c,tx,"INSERT INTO Settlements(StudentId,RoomId) VALUES($p0,$p1)",a["StudentId"],a["RoomId"]);}Exec(c,tx,"UPDATE Applications SET Status=$p0,DecidedAt=datetime('now','localtime'),DecidedBy=$p1 WHERE Id=$p2",r.Command=="APPROVE"?"approved":"rejected",user.Id,r.ApplicationId);tx.Commit();return new(true,r.Command=="APPROVE"?"Заявку підтверджено.":"Заявку відхилено.");}
        return new(false,"Доступ заборонено або невідома команда.");
    }catch(SqliteException e){var msg=e.Message;return new(false,msg.Contains("Users.Login")?"Логін вже зайнятий.":msg.Contains("Students.Card")?"Квиток вже зареєстровано.":msg.Contains("Applications.StudentId")?"Вже є заявка на розгляді.":msg.Contains("ROOM_FULL")?"Кімната заповнена.":msg.Contains("ROOM_ARCHIVED")?"Кімната архівована.":msg.Contains("Settlements.StudentId")?"Студент уже поселений.":"Операцію відхилено базою даних.");}catch(Exception){return new(false,"Помилка сервера.");}}
}
