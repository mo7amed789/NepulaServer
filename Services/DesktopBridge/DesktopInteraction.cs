using NebulaServer.Desktop;
using NebulaServer.Services.Cookies;

namespace NebulaServer.Services.DesktopBridge;

/// <summary>Decouples HTTP endpoints from static desktop-UI entry points.</summary>
public interface IDesktopInteraction
{
    void RequestShowWindow();
    (bool Opened, string Mode, string Message) OpenYouTubeLogin();
}

public sealed class DesktopInteraction : IDesktopInteraction
{
    private readonly IYouTubeLoginHost _loginHost;

    public DesktopInteraction(IYouTubeLoginHost loginHost)
    {
        _loginHost = loginHost;
    }

    public void RequestShowWindow() => DesktopApplication.RequestShowWindow();

    public (bool Opened, string Mode, string Message) OpenYouTubeLogin()
    {
        if (DesktopApplication.HasUiThread)
        {
            DesktopApplication.RequestOpenYouTubeLogin();
            return (true, "desktop", "A Google sign-in window just opened on the server. Sign in there - cookies sync automatically and downloads unlock.");
        }

        var (opened, message) = _loginHost.TryOpen();
        return (opened, "headless", message);
    }
}
