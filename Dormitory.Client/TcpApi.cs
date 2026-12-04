using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
namespace Dormitory.Client;
public static class TcpApi {
 public static UserSession? User {get;set;}
 public static async Task<Reply> Send(Request request) {
  using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(5));
  using var client=new TcpClient(); await client.ConnectAsync("127.0.0.1",5050,timeout.Token);
  using var stream=client.GetStream(); using var writer=new StreamWriter(stream,new UTF8Encoding(false)){AutoFlush=true}; using var reader=new StreamReader(stream,new UTF8Encoding(false));
  await writer.WriteLineAsync(JsonSerializer.Serialize(request with {Token=User?.Token}).AsMemory(),timeout.Token);
  string line=await reader.ReadLineAsync(timeout.Token) ?? throw new IOException("Сервер не надіслав відповідь.");
  return JsonSerializer.Deserialize<Reply>(line) ?? throw new IOException("Порожня відповідь.");
 }
 public static async Task<List<T>> Get<T>(string command) {
  var reply=await Send(new(command)); if(!reply.Ok) throw new InvalidOperationException(reply.Message);
  return reply.Data?.Deserialize<List<T>>() ?? throw new IOException("Немає даних.");
 }
}
