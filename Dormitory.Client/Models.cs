using System.Text.Json;
namespace Dormitory.Client;
public class Room { public int Id {get;set;} public string Number {get;set;}=""; public int Capacity {get;set;} public int Occupied {get;set;} public int Free {get;set;} public string Label => $"{Number} (вільно: {Free})"; }
public class Student { public int Id {get;set;} public string FullName {get;set;}=""; public string GroupName {get;set;}=""; public string Card {get;set;}=""; public string Label => $"{FullName} / {Card}"; }
public class Settlement { public int Id {get;set;} public int StudentId {get;set;} public int RoomId {get;set;} public string FullName {get;set;}=""; public string RoomNumber {get;set;}=""; public string CheckIn {get;set;}=""; public string? CheckOut {get;set;} }
public record Request(string Command, string? FullName=null,string? GroupName=null,string? Card=null,int StudentId=0,int RoomId=0,int SettlementId=0, string? Number=null, int Capacity=0,string? Login=null,string? Password=null,string? Token=null,int ApplicationId=0);
public record Reply(bool Ok,string Message,JsonElement? Data=null);

public class ApplicationRow { public int Id {get;set;} public string FullName {get;set;}=""; public string RoomNumber {get;set;}=""; public string Status {get;set;}=""; public string CreatedAt {get;set;}=""; public string DisplayStatus=>Status switch {"pending"=>"На розгляді","approved"=>"Підтверджено","rejected"=>"Відхилено",_=>Status}; }
public record UserSession(int Id,string Login,string Role,int? StudentId,string Token);
