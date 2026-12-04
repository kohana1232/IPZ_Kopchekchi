using System.Windows;
namespace Dormitory.Client;
public partial class CheckInDialog:Window {
 public IEnumerable<Student> Students {get;} public IEnumerable<Room> Rooms {get;} public int StudentId {get;private set;} public int RoomId {get;private set;}
 public CheckInDialog(IEnumerable<Student> students,IEnumerable<Room> rooms){Students=students;Rooms=rooms;InitializeComponent();DataContext=this;}
 private void Save(object sender,RoutedEventArgs e){if(StudentBox.SelectedValue is not int s||RoomBox.SelectedValue is not int r){MessageBox.Show(this,"Оберіть студента та кімнату.");return;}StudentId=s;RoomId=r;DialogResult=true;}
}
