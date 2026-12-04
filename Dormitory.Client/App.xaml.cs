using System.Windows;
namespace Dormitory.Client;
public partial class App : Application { private void Start(object sender, StartupEventArgs e){ Window w=e.Args.Contains("--preview")?new MainWindow():new LoginWindow();MainWindow=w;w.Show();} }
