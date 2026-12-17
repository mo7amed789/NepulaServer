using System.Windows.Forms;
using Microsoft.Extensions.Logging;

namespace NebulaServer.Services.Cookies;

public interface IYouTubeLoginHost
{
    (bool Opened, string Message) TryOpen();
    bool IsWindowOpen { get; }
}

/// <summary>
/// Hosts the WebView2 "Sign in with Google" window when the desktop UI is not
/// running (--headless): the window needs an STA thread with its own message
/// loop, which ASP.NET request threads do not have. Only one window is ever
/// open; repeated requests are refused with a clear message.
/// </summary>
public sealed class YouTubeLoginWindowHost : IYouTubeLoginHost
{
    private const int Idle = 0;
    private const int Open = 1;

    private readonly ICookieService _cookies;
    private readonly ILogger<YouTubeLoginWindowHost> _logger;
    private int _state = Idle;

    public YouTubeLoginWindowHost(ICookieService cookies, ILogger<YouTubeLoginWindowHost> logger)
    {
        _cookies = cookies;
        _logger = logger;
    }

    /// <summary>
    /// Opens the sign-in window on a dedicated STA thread. Returns false when a
    /// window is already open. The window appears on the server's interactive
    /// desktop - the same screen the operator sees over RDP.
    /// </summary>
    public (bool Opened, string Message) TryOpen()
    {
        if (Interlocked.CompareExchange(ref _state, Open, Idle) != Idle)
        {
            return (false, "A YouTube sign-in window is already open on the server. Sign in there; cookies sync automatically when you finish.");
        }

        var thread = new Thread(() =>
        {
            _logger.LogInformation("YouTube sign-in host: STA thread started");
            try
            {
                Application.EnableVisualStyles();
                using var context = new ApplicationContext();
                _cookies.ShowLoginWindow(null, null, context);
                _logger.LogInformation("YouTube sign-in host: entering message loop");
                Application.Run(context);
                _logger.LogInformation("YouTube sign-in host: message loop exited");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to open the YouTube sign-in window (headless host).");
            }
            finally
            {
                Interlocked.Exchange(ref _state, Idle);
                _logger.LogInformation("YouTube sign-in host: state reset to idle");
            }
        })
        {
            Name = "Tanzeel YouTube sign-in",
            IsBackground = false
        };
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();

        return (true, "A Google sign-in window just opened on the server. Sign in there - cookies sync automatically and downloads unlock.");
    }

    public bool IsWindowOpen => Volatile.Read(ref _state) == Open;
}
