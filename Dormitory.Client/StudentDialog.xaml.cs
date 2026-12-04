using System.Windows;
namespace Dormitory.Client;
public partial class StudentDialog:Window {
 public Student Item {get;}=new(); public StudentDialog(){InitializeComponent();DataContext=Item;}
 private void Save(object sender,RoutedEventArgs e){if(string.IsNullOrWhiteSpace(Item.FullName)||string.IsNullOrWhiteSpace(Item.GroupName)||string.IsNullOrWhiteSpace(Item.Card)){MessageBox.Show(this,"Заповніть усі поля.");return;}DialogResult=true;}
}
