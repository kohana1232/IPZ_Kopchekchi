using System.Windows;
namespace Dormitory.Client;
public partial class RoomDialog : Window {
 public string Number {get;set;}="";
 public string CapacityText {get;set;}="";
 public int Capacity {get;private set;}
 public RoomDialog(Room? room=null){InitializeComponent();Title=room is null?"Додати кімнату":"Редагувати кімнату";if(room is not null){Number=room.Number;CapacityText=room.Capacity.ToString();}DataContext=this;}
 private void Save(object sender,RoutedEventArgs e){if(string.IsNullOrWhiteSpace(Number)||!int.TryParse(CapacityText,out int capacity)||capacity<=0){MessageBox.Show(this,"Введіть номер кімнати та додатну цілу місткість.");return;}Number=Number.Trim();Capacity=capacity;DialogResult=true;}
}
