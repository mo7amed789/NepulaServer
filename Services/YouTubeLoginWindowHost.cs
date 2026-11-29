using System;
using System.Threading;
using System.Windows.Forms;
using Serilog;

namespace NebulaServer.Services;

/// <summary>
/// Hosts the WebView2 "Sign in with Google" window when the desktop UI is not
/// running (--headless): the window needs an STA thread with its own message
/// loop, which ASP.NET request threads do not have. Only one window is ever
/// open; repeated requests are refused with a clear message.
/// </summary>
public static class YouTubeLoginWindowHost
{
    private const int Idle = 0;
    private const int Open = 1;
    private static int _state = Idle;

    /// <summary>
    /// Opens the sign-in window on a dedicated STA thread. Returns false when a
    /// window is already open. The window appears on the server's interactive
    /// desktop — the same screen the operator sees over RDP.
    /// </summary>
    public static (bool Opened, string Message) TryOpen()
    {
        if (Interlocked.CompareExchange(ref _state, Open, Idle) != Idle)
        {
            return (false, "A YouTube sign-in window is already open on the server. Sign in there; cookies sync automatically when you finish.");
        }

        var thread = new Thread(() =>
        {
            Log.Information("YouTube sign-in host: STA thread started");
            try
            {
                Application.EnableVisualStyles();
                using var context = new ApplicationContext();
                YouTubeCookieService.ShowLoginWindow(null, null, context);
                Log.Information("YouTube sign-in host: entering message loop");
                Application.Run(context);
                Log.Information("YouTube sign-in host: message loop exited");
            }
            catch (Exception ex)
            {
                Log.Error(ex, "Failed to open the YouTube sign-in window (headless host).");
            }
            finally
            {
                Interlocked.Exchange(ref _state, Idle);
                Log.Information("YouTube sign-in host: state reset to idle");
            }
        })
        {
            Name = "Tanzeel YouTube sign-in",
            IsBackground = false
        };
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();

        return (true, "A Google sign-in window just opened on the server. Sign in there — cookies sync automatically and downloads unlock.");
    }

    public static bool IsWindowOpen => Volatile.Read(ref _state) == Open;
}
