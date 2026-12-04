using System.Collections.ObjectModel;
using System.Windows;
using System.Windows.Threading;
namespace Dormitory.Client;
public partial class MainWindow : Window {
 public ObservableCollection<Room> Rooms {get;}=new(); public ObservableCollection<Student> Students {get;}=new(); public ObservableCollection<Settlement> Settlements {get;}=new();
 private readonly bool preview=Environment.GetCommandLineArgs().Contains("--preview");
 public ObservableCollection<ApplicationRow> Applications {get;}=new();
 private readonly DispatcherTimer timer=new(){Interval=TimeSpan.FromSeconds(3)};
 private bool admin=>preview||TcpApi.User?.Role=="admin";
 private bool busy;
 public MainWindow(){InitializeComponent();DataContext=this;ApplyButton.Visibility=admin?Visibility.Collapsed:Visibility.Visible;ApproveButton.Visibility=RejectButton.Visibility=admin?Visibility.Visible:Visibility.Collapsed;if(!admin){Heading.Text="Кабінет студента";StudentsTab.Visibility=AddStudentButton.Visibility=InButton.Visibility=OutButton.Visibility=RoomButtons.Visibility=Visibility.Collapsed;}timer.Tick+=async (_,_)=>{if(busy||Application.Current.Windows.OfType<Window>().Any(w=>w.Owner==this&&w.IsVisible))return;busy=true;try{await Refresh();}catch(Exception ex){Status.Text=ex.Message;}finally{busy=false;}};Closed+=(_,_)=>timer.Stop();}
 private static void Replace<T>(ObservableCollection<T> dest,IEnumerable<T> source){dest.Clear();foreach(var item in source)dest.Add(item);}
 private async Task Refresh(){
  if(preview){Replace(Rooms,new[]{new Room{Id=1,Number="101",Capacity=2,Occupied=1,Free=1},new Room{Id=2,Number="102",Capacity=3,Free=3},new Room{Id=3,Number="201",Capacity=1,Free=1}});Replace(Students,new[]{new Student{Id=1,FullName="Іван Петренко",GroupName="КІ-302",Card="ST001"},new Student{Id=2,FullName="Олена Коваль",GroupName="КІ-301",Card="ST002"},new Student{Id=3,FullName="Андрій Бондар",GroupName="КІ-303",Card="ST003"}});Replace(Settlements,new[]{new Settlement{Id=1,StudentId=1,RoomId=1,FullName="Іван Петренко",RoomNumber="101",CheckIn="2026-09-01 09:00:00"}});}
  else{var roomId=(RoomGrid.SelectedItem as Room)?.Id;var settlementId=(HistoryGrid.SelectedItem as Settlement)?.Id;var applicationId=(ApplicationGrid.SelectedItem as ApplicationRow)?.Id;var rooms=await TcpApi.Get<Room>("ROOMS");var students=admin?await TcpApi.Get<Student>("STUDENTS"):new List<Student>();var settlements=await TcpApi.Get<Settlement>(admin?"SETTLEMENTS":"MY_SETTLEMENTS");var apps=await TcpApi.Get<ApplicationRow>("APPLICATIONS");Replace(Rooms,rooms);Replace(Students,students);Replace(Settlements,settlements);Replace(Applications,apps);RoomGrid.SelectedItem=Rooms.FirstOrDefault(x=>x.Id==roomId);HistoryGrid.SelectedItem=Settlements.FirstOrDefault(x=>x.Id==settlementId);ApplicationGrid.SelectedItem=Applications.FirstOrDefault(x=>x.Id==applicationId);}
  Stats.Text=$"Кімнат: {Rooms.Count}    |    Вільних місць: {Rooms.Sum(r=>r.Free)}    |    Заявок: {Applications.Count}";
  Status.Text=preview?"Режим макета (лабораторна №2) — без сервера":"Підключено до сервера. Дані оновлено.";
 }
 private async Task Run(Func<Task> action){if(busy)return;busy=true;try{await action();}catch(Exception e){Status.Text=e.Message;MessageBox.Show(this,e.Message,"Помилка",MessageBoxButton.OK,MessageBoxImage.Warning);}finally{busy=false;}}
 private async Task Change(Request r){if(preview){Status.Text="Макет: команда "+r.Command+"; запис до БД вимкнено.";return;}var reply=await TcpApi.Send(r);if(!reply.Ok)throw new InvalidOperationException(reply.Message);await Refresh();Status.Text=reply.Message;}
 private async void OnLoaded(object sender,RoutedEventArgs e){await Run(Refresh);if(!preview)timer.Start();}
 private async void RefreshClick(object sender,RoutedEventArgs e)=>await Run(Refresh);
 private async void AddClick(object sender,RoutedEventArgs e){if(busy)return;var d=new StudentDialog{Owner=this};if(d.ShowDialog()==true)await Run(()=>Change(new("ADD_STUDENT",d.Item.FullName,d.Item.GroupName,d.Item.Card)));}
 private async void InClick(object sender,RoutedEventArgs e){if(busy)return;var d=new CheckInDialog(Students,Rooms){Owner=this};if(d.ShowDialog()==true)await Run(async()=>{await Change(new("CHECK_IN",StudentId:d.StudentId,RoomId:d.RoomId));Tabs.SelectedIndex=2;});}
 private async void AddRoomClick(object sender,RoutedEventArgs e){if(busy)return;Tabs.SelectedIndex=0;var d=new RoomDialog(){Owner=this};if(d.ShowDialog()==true)await Run(()=>Change(new("ADD_ROOM",Number:d.Number,Capacity:d.Capacity)));}
 private async void EditRoomClick(object sender,RoutedEventArgs e){if(busy)return;Tabs.SelectedIndex=0;if(RoomGrid.SelectedItem is not Room room){MessageBox.Show(this,"Оберіть кімнату у таблиці.");return;}var d=new RoomDialog(room){Owner=this};if(d.ShowDialog()==true)await Run(()=>Change(new("UPDATE_ROOM",RoomId:room.Id,Number:d.Number,Capacity:d.Capacity)));}
 private async void DeleteRoomClick(object sender,RoutedEventArgs e){if(busy)return;Tabs.SelectedIndex=0;if(RoomGrid.SelectedItem is not Room room){MessageBox.Show(this,"Оберіть кімнату у таблиці.");return;}if(room.Occupied>0){MessageBox.Show(this,"Спочатку виселіть усіх студентів з кімнати.");return;}if(MessageBox.Show(this,$"Видалити кімнату {room.Number}? Історію поселень буде збережено.","Підтвердження",MessageBoxButton.YesNo)==MessageBoxResult.Yes)await Run(()=>Change(new("DELETE_ROOM",RoomId:room.Id)));}
 private async void OutClick(object sender,RoutedEventArgs e){if(busy)return;Tabs.SelectedIndex=2;if(HistoryGrid.SelectedItem is not Settlement s || s.CheckOut!=null){MessageBox.Show(this,"Оберіть активне поселення у таблиці історії.");return;}if(MessageBox.Show(this,$"Виселити {s.FullName}?","Підтвердження",MessageBoxButton.YesNo)==MessageBoxResult.Yes)await Run(()=>Change(new("CHECK_OUT",SettlementId:s.Id)));}
 private async void ApplyClick(object sender,RoutedEventArgs e){if(busy)return;if(RoomGrid.SelectedItem is not Room room){MessageBox.Show(this,"Оберіть кімнату.");return;}await Run(()=>Change(new("APPLY",RoomId:room.Id)));}
 private async Task Decide(string command){if(ApplicationGrid.SelectedItem is not ApplicationRow a){MessageBox.Show(this,"Оберіть заявку.");return;}await Run(()=>Change(new(command,ApplicationId:a.Id)));}
 private async void ApproveClick(object sender,RoutedEventArgs e)=>await Decide("APPROVE");
 private async void RejectClick(object sender,RoutedEventArgs e)=>await Decide("REJECT");
 private async void LogoutClick(object sender,RoutedEventArgs e){if(busy)return;if(preview){Close();return;}busy=true;timer.Stop();try{await TcpApi.Send(new("LOGOUT"));}catch{}TcpApi.User=null;var login=new LoginWindow();Application.Current.MainWindow=login;login.Show();Close();}
}
