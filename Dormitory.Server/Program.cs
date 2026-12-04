using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

Console.OutputEncoding = Encoding.UTF8;
var db = new Store(args.Length > 0 ? Path.GetFullPath(args[0]) : Path.Combine(AppContext.BaseDirectory,"dormitory.db"));
int port = args.Length > 1 ? int.Parse(args[1]) : 5050;
var listener = new TcpListener(IPAddress.Loopback, port);
var auth = new AuthStore(db);
listener.Start();
Console.WriteLine($"Dormitory server: 127.0.0.1:{port}\nDatabase: {db.Path}");
while (true) {
    var client = await listener.AcceptTcpClientAsync();
    _ = Task.Run(() => Serve(client));
}
async Task Serve(TcpClient connection) {
    using var client = connection;
    using var stream = client.GetStream();
    using var reader = new StreamReader(stream, new UTF8Encoding(false));
    using var writer = new StreamWriter(stream, new UTF8Encoding(false)) { AutoFlush = true };
    try {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        string? line = await reader.ReadLineAsync(timeout.Token);
        if (line is null) return;
        var request = JsonSerializer.Deserialize<Request>(line) ?? throw new InvalidOperationException("Порожній запит.");
        var response = auth.Handle(request);
        await writer.WriteLineAsync(JsonSerializer.Serialize(response));
        Console.WriteLine($"[{DateTime.Now:HH:mm:ss}] {request.Command} -> {(response.Ok ? "OK" : response.Message)}");
    } catch (Exception e) {
        Console.WriteLine(e.Message);
        try { await writer.WriteLineAsync(JsonSerializer.Serialize(new Reply(false,"Некоректний запит або помилка сервера."))); } catch (IOException) {} catch (SocketException) {}
    }
}

record Request(string Command, string? FullName = null, string? GroupName = null, string? Card = null, int StudentId = 0, int RoomId = 0, int SettlementId=0, string? Number=null, int Capacity=0, string? Login=null, string? Password=null, string? Token=null, int ApplicationId=0);
record Reply(bool Ok, string Message, object? Data = null);
sealed class Store {
    public string Path { get; }
    public Store(string path) {
        Path = path;
        Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
        using var c = Open();
        using var tx = c.BeginTransaction();
        foreach (var file in new[]{"schema.sql","seed.sql"}) {
            using var cmd = c.CreateCommand(); cmd.Transaction=tx; cmd.CommandText=File.ReadAllText(System.IO.Path.Combine(AppContext.BaseDirectory,file)); cmd.ExecuteNonQuery();
        }
        tx.Commit();
    }
    SqliteConnection Open() {
        var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource=Path, ForeignKeys=true }.ToString()); c.Open(); return c;
    }
    static SqliteCommand Command(SqliteConnection c, string sql, params (string Name,object Value)[] args) {
        var cmd=c.CreateCommand(); cmd.CommandText=sql; foreach(var a in args) cmd.Parameters.AddWithValue(a.Name,a.Value); return cmd;
    }
    static List<Dictionary<string,object?>> Read(SqliteConnection c,string sql) {
        using var cmd=Command(c,sql); using var r=cmd.ExecuteReader(); var rows=new List<Dictionary<string,object?>>();
        while(r.Read()) { var row=new Dictionary<string,object?>(); for(int i=0;i<r.FieldCount;i++) row[r.GetName(i)]=r.IsDBNull(i)?null:r.GetValue(i); rows.Add(row); } return rows;
    }
    public Reply Handle(Request r) {
        try {
            using var c=Open();
            switch(r.Command) {
                case "PING": return new(true,"Сервер доступний.");
                case "ROOMS": return new(true,"Кімнати",Read(c,"SELECT * FROM RoomSummary ORDER BY Number"));
                case "STUDENTS": return new(true,"Студенти",Read(c,"SELECT * FROM Students ORDER BY Id"));
                case "SETTLEMENTS": return new(true,"Історія",Read(c,"SELECT * FROM SettlementSummary ORDER BY Id DESC"));
                case "ADD_STUDENT":
                    if(string.IsNullOrWhiteSpace(r.FullName)||string.IsNullOrWhiteSpace(r.GroupName)||string.IsNullOrWhiteSpace(r.Card)) return new(false,"Заповніть усі поля.");
                    using(var cmd=Command(c,"INSERT INTO Students(FullName,GroupName,Card) VALUES($n,$g,$c)",("$n",r.FullName.Trim()),("$g",r.GroupName.Trim()),("$c",r.Card.Trim().ToUpperInvariant()))) cmd.ExecuteNonQuery();
                    return new(true,"Студента додано.");
                case "ADD_ROOM":
                    if(string.IsNullOrWhiteSpace(r.Number)||r.Capacity<=0) return new(false,"Введіть номер і додатну місткість.");
                    using(var cmd=Command(c,"INSERT INTO Rooms(Number,Capacity) VALUES($n,$c)",("$n",r.Number.Trim()),("$c",r.Capacity))) cmd.ExecuteNonQuery();
                    return new(true,"Кімнату додано.");
                case "UPDATE_ROOM":
                    if(string.IsNullOrWhiteSpace(r.Number)||r.Capacity<=0) return new(false,"Введіть номер і додатну місткість.");
                    using(var cmd=Command(c,"UPDATE Rooms SET Number=$n,Capacity=$c WHERE Id=$id AND NOT EXISTS(SELECT 1 FROM ArchivedRooms WHERE RoomId=$id)",("$n",r.Number.Trim()),("$c",r.Capacity),("$id",r.RoomId)))
                        return cmd.ExecuteNonQuery()==1 ? new(true,"Кімнату оновлено.") : new(false,"Кімнату не знайдено.");
                case "DELETE_ROOM": {
                    using var tx=c.BeginTransaction();
                    using var check=Command(c,"SELECT Occupied FROM RoomSummary WHERE Id=$id",("$id",r.RoomId));check.Transaction=tx;
                    var occupied=check.ExecuteScalar();
                    if(occupied is null) return new(false,"Кімнату не знайдено.");
                    if(Convert.ToInt64(occupied)>0) return new(false,"Не можна видалити зайняту кімнату.");
                    using var history=Command(c,"SELECT COUNT(*) FROM Settlements WHERE RoomId=$id",("$id",r.RoomId));history.Transaction=tx;
                    bool archive=Convert.ToInt64(history.ExecuteScalar())>0;
                    using var remove=Command(c,archive?"INSERT INTO ArchivedRooms(RoomId) VALUES($id)":"DELETE FROM Rooms WHERE Id=$id",("$id",r.RoomId));remove.Transaction=tx;
                    remove.ExecuteNonQuery();tx.Commit();
                    return new(true,archive?"Кімнату архівовано. Історію збережено.":"Кімнату видалено.");
                }
                case "CHECK_IN":
                    if(r.StudentId<=0||r.RoomId<=0) return new(false,"Оберіть студента та кімнату.");
                    using(var cmd=Command(c,"INSERT INTO Settlements(StudentId,RoomId) VALUES($s,$r)",("$s",r.StudentId),("$r",r.RoomId))) cmd.ExecuteNonQuery();
                    return new(true,"Поселення оформлено.");
                case "CHECK_OUT":
                    using(var cmd=Command(c,"UPDATE Settlements SET CheckOut=datetime('now','localtime') WHERE Id=$id AND CheckOut IS NULL",("$id",r.SettlementId)))
                        return cmd.ExecuteNonQuery()==1 ? new(true,"Виселення оформлено.") : new(false,"Активне поселення не знайдено.");
                default: return new(false,"Невідома команда.");
            }
        } catch(SqliteException e) {
            string msg=e.Message.Contains("Rooms.Number")?"Такий номер кімнати вже існує (можливо, в архіві).":e.Message.Contains("ROOM_ARCHIVED")?"Кімната архівована.":e.Message.Contains("ROOM_OCCUPIED")?"Не можна видалити зайняту кімнату.":e.Message.Contains("CAPACITY_BELOW_OCCUPIED")?"Місткість менша за кількість поселених студентів.":e.Message.Contains("ROOM_FULL")?"У кімнаті немає вільних місць.":e.Message.Contains("Settlements.StudentId")?"Студент уже поселений.":e.Message.Contains("Students.Card")?"Такий номер квитка вже існує.":e.Message.Contains("FOREIGN KEY")?"Студент або кімната не існує.":"Помилка бази даних.";
            Console.WriteLine(e.Message); return new(false,msg);
        } catch(Exception e) { Console.WriteLine(e.Message); return new(false,"Помилка сервера."); }
    }
}
