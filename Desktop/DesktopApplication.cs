using System.Windows.Forms;

namespace NebulaServer.Desktop;

public static class DesktopApplication
{
    private static Action? _showWindow;
    private static Action? _openYouTubeLogin;

    public static Task RunAsync(IServiceProvider services, bool startInBackground, CancellationToken stoppingToken)
    {
        var completion = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var thread = new Thread(() =>
        {
            try
            {
                Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                using var form = new MainForm(services);
                // Create the dispatcher even for a hidden startup. No web surface is involved.
                _ = form.Handle;
                void Post(Action action)
                {
                    try { if (!form.IsDisposed) form.BeginInvoke(action); }
                    catch (InvalidOperationException) { /* Window is shutting down. */ }
                }
                Volatile.Write(ref _showWindow, () => Post(form.ShowMainWindow));
                Volatile.Write(ref _openYouTubeLogin, () => Post(form.OpenYouTubeLogin));
                using var context = new ApplicationContext();
                form.FormClosed += (_, _) => context.ExitThread();
                using var shutdown = stoppingToken.Register(() => Post(form.Shutdown));
                if (!startInBackground && !stoppingToken.IsCancellationRequested) form.Show();
                Application.Run(context);
                completion.TrySetResult();
            }
            catch (Exception ex) { completion.TrySetException(ex); }
            finally
            {
                Volatile.Write(ref _showWindow, null);
                Volatile.Write(ref _openYouTubeLogin, null);
            }
        }) { Name = "Tanzeel desktop", IsBackground = false };
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
        return completion.Task;
    }

    public static void RequestShowWindow() => Volatile.Read(ref _showWindow)?.Invoke();
    public static void RequestOpenYouTubeLogin() => Volatile.Read(ref _openYouTubeLogin)?.Invoke();

    /// <summary>True when the desktop UI thread is running and can host windows
    /// (false in --headless mode, where the web layer must host them itself).</summary>
    public static bool HasUiThread => Volatile.Read(ref _openYouTubeLogin) is not null;
}
