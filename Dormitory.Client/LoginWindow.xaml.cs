using System.Windows;
using System.Text.Json;
namespace Dormitory.Client;
public partial class LoginWindow: Window {
 bool busy;
 public LoginWindow(){InitializeComponent();}
 async void EnterClick(object sender,RoutedEventArgs e){if(busy)return;busy=true;try{var r=await TcpApi.Send(new("LOGIN",Login:Login.Text,Password:Password.Password));if(!r.Ok)throw new InvalidOperationException(r.Message);TcpApi.User=r.Data?.Deserialize<UserSession>()??throw new InvalidOperationException("Немає сесії.");var next=new MainWindow();Application.Current.MainWindow=next;next.Show();Close();}catch(Exception ex){Status.Text=ex.Message;}finally{busy=false;}}
 async void RegisterClick(object sender,RoutedEventArgs e){if(busy)return;busy=true;try{var r=await TcpApi.Send(new("REGISTER",FullName:FullName.Text,GroupName:GroupName.Text,Card:Card.Text,Login:Login.Text,Password:Password.Password));Status.Text=r.Message;}catch(Exception ex){Status.Text=ex.Message;}finally{busy=false;}}
}
